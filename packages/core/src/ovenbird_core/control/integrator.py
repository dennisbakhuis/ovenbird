"""The room PI's integrator: freezes, anti-windup and the silent-device rollback (stage 7).

The integrator integrates only when nothing saturates in the direction of the error
(feedback clamp, safety clamp, start ramp, cycling floor) and nothing freezes it
(defrost, DHW, stale or implausible room, wood stove, the summer switch, a pump
switched off, override, ovenbird not in control, reduced cooling authority). Once an
``on_change`` room sensor has been silent beyond ``alive_decay_start_s``, or its value
went stale or implausible, the cooling integrated since its last proof of life is undone.

**Not in control.** Whenever ovenbird's setpoint does not reach the pump the room says
nothing about it, so the integrator holds (``not_in_control``) and nothing rolls it
back: in ``shadow`` (configured, or an ``auto`` installation that is paused, reset or
releasing control), in ``off``, on a refused tick, and in ``auto`` while the command
adapter holds (a foreign writer, a failed verification, a latch), the daily write
budget is used up or no adapter publishes (:class:`~ovenbird_core.control.ControlGap`).
The proportional part still acts, so a Shadow decision shows what ovenbird would ask
with the held integrator.

**Go-live.** At the first controlled tick after such a gap (:func:`go_live`) the
integrator starts at 0 only when another controller may have steered the room
meanwhile: always after a configured ``shadow`` or ``off``; after a pause, a
foreign-writer hold or a missing adapter once the gap lasted ``go_live_reset_after_s``
(6 h; 0 turns this length-based reset off, never the one after ``shadow`` or ``off``).
Refusals (a dead HeishaMon, the pump off at the panel, stale inputs), a failed
verification and a spent budget freeze the integrator but never reset it: nobody else
acted. The state keeps since when that may have happened (:func:`outside_control`):
from the first such tick of the gap, so a refusal inside a long pause counts towards
its length.

**With the house curve.** While the house curve drives the curve term the integrator is
clamped to the house curve's ``integral_limit_k`` instead of the feedback's own
(:func:`~ovenbird_core.control.housecurve.room_pi`).
"""

from __future__ import annotations

from dataclasses import replace
from typing import Final

from ovenbird_core.control.config import OvenbirdConfig
from ovenbird_core.control.housecurve import room_pi
from ovenbird_core.control.notes import HARD_HIGH
from ovenbird_core.control.safety import EPSILON, SafetyBounds
from ovenbird_core.control.stages import round_half_up
from ovenbird_core.control.state import ControlGap, OvenbirdState
from ovenbird_core.control.terms import Feedback
from ovenbird_core.control.types import ControlInputs, Mode, ReasonCode, RoomInput

RESETTING_GAPS: Final = frozenset({ControlGap.SHADOW, ControlGap.OFF})
ACTED_GAPS: Final = RESETTING_GAPS | {
    ControlGap.PAUSED,
    ControlGap.FOREIGN_WRITER,
    ControlGap.NO_ADAPTER,
}


def control_gap(inputs: ControlInputs, refusal: ReasonCode | None) -> ControlGap | None:
    """Return why ovenbird does not control this tick, ``None`` when it does.

    A reason that marks the gap (:data:`ACTED_GAPS`) names it before a refusal does:
    ``off``, then ``shadow`` or ``paused``, then a foreign-writer hold or a missing
    adapter in ``auto``, then ``refused``, then the other adapter reasons (``hold``,
    ``budget``); so a refusal inside a configured ``shadow`` still resets at go-live and
    one inside a pause or a foreign-writer hold still counts towards its length.

    Parameters
    ----------
    inputs
        Controller inputs of this tick (the effective mode and why the service keeps
        ovenbird's setpoint from the pump, if it does).
    refusal
        Reason code of this tick's refusal, if a gate refused control.
    """
    if refusal is ReasonCode.MODE_OFF:
        return ControlGap.OFF
    reason = inputs.uncontrolled_reason
    if inputs.mode is Mode.SHADOW:
        return ControlGap.PAUSED if reason is ControlGap.PAUSED else ControlGap.SHADOW
    if inputs.mode is not Mode.AUTO:
        reason = None
    if reason in ACTED_GAPS:
        return reason
    if refusal is not None:
        return ControlGap.REFUSED
    return reason


def outside_control(state: OvenbirdState, gap: ControlGap | None, now: float) -> OvenbirdState:
    """Return ``state`` marking a tick without control (unchanged when ovenbird controls).

    Only a gap in which another controller may have acted (``shadow``, ``off``, a pause,
    a foreign-writer hold, no adapter) is marked; a refusal, any other adapter hold or a
    spent budget leaves the marks as they are.

    Parameters
    ----------
    state
        Controller state after this tick's tracking.
    gap
        Why ovenbird does not control this tick, ``None`` when it does.
    now
        Monotonic time of this tick, in s.
    """
    if gap not in ACTED_GAPS:
        return state
    since = state.uncontrolled_since if state.uncontrolled_since is not None else now
    resets = state.uncontrolled_resets or gap in RESETTING_GAPS
    if since == state.uncontrolled_since and resets == state.uncontrolled_resets:
        return state
    return replace(state, uncontrolled_since=since, uncontrolled_resets=resets)


def go_live(
    cfg: OvenbirdConfig, state: OvenbirdState, now: float
) -> tuple[OvenbirdState, float | None]:
    """Return the state at a controlled tick, ending a gap in control, and what it reset.

    After a configured ``shadow`` or ``off`` the integrator (with its proof-of-life mark
    and a wood-stove episode's held value) starts at 0, whatever
    ``go_live_reset_after_s``; after a pause, a foreign-writer hold or a missing adapter
    only once the gap lasted ``go_live_reset_after_s`` (0: never).

    Parameters
    ----------
    cfg
        Controller configuration.
    state
        Controller state after this tick's tracking.
    now
        Monotonic time of this tick, in s.

    Returns
    -------
    tuple[OvenbirdState, float | None]
        The state without the gap's marks and the integrator the go-live reset, in K
        (``None``: no gap ended or the integrator was kept).
    """
    since = state.uncontrolled_since
    if since is None:
        return state, None
    cleared = replace(state, uncontrolled_since=None, uncontrolled_resets=False)
    after = cfg.feedback.go_live_reset_after_s
    long_enough = after > 0.0 and now - since >= after
    if not (state.uncontrolled_resets or long_enough):
        return cleared, None
    reset = replace(
        cleared,
        integral_k=0.0,
        integral_at_life_k=None if state.integral_at_life_k is None else 0.0,
        stove_integral_k=None if state.stove_integral_k is None else 0.0,
    )
    return reset, state.integral_k


def freezes(
    *,
    defrost: bool,
    dhw: bool,
    implausible: bool,
    room: RoomInput | None,
    seen: RoomInput | None,
    stove: bool,
    manual: bool,
    summer: bool = False,
    pump_off: bool = False,
    not_in_control: bool = False,
) -> list[str]:
    """Return what freezes the integrator this tick, in the order the record lists it.

    The order is fixed: ``defrost``, ``dhw``, the room value (``room_implausible``,
    ``room_stale`` or ``no_room_sensor``), ``stove``, ``summer``, ``pump_off``,
    ``override``, ``not_in_control``; :func:`integrate` and :func:`rollback` append
    theirs after these.

    Parameters
    ----------
    defrost
        The heat pump is defrosting.
    dhw
        The heat pump is making domestic hot water.
    implausible
        The room value failed the plausibility cross-check.
    room
        Trusted room value, ``None`` when unusable.
    seen
        Room input as received, possibly stale.
    stove
        A wood-stove episode is active.
    manual
        A manual setpoint override is active.
    summer
        The summer switch is on.
    pump_off
        The pump is switched off (by ovenbird; an off at the panel refuses control).
    not_in_control
        ovenbird does not control (``shadow``, a pause, a release of control, an
        adapter hold, a spent budget, no adapter): its setpoint does not reach the pump.
    """
    frozen_by: list[str] = []
    if defrost:
        frozen_by.append("defrost")
    if dhw:
        frozen_by.append("dhw")
    if implausible:
        frozen_by.append("room_implausible")
    elif room is None:
        frozen_by.append("room_stale" if seen is not None else "no_room_sensor")
    if stove:
        frozen_by.append("stove")
    if summer:
        frozen_by.append("summer")
    if pump_off:
        frozen_by.append("pump_off")
    if manual:
        frozen_by.append("override")
    if not_in_control:
        frozen_by.append("not_in_control")
    return frozen_by


def integrate(
    cfg: OvenbirdConfig,
    integral: float,
    feedback: Feedback,
    frozen_by: list[str],
    *,
    pre_clamp: float,
    pre_round: float,
    bounds: SafetyBounds,
    final: int,
    binding: str | None,
    ramp: float,
    cycling: float,
    dt: float,
) -> tuple[float, list[str]]:
    """Advance the integrator unless frozen or saturated (anti-windup).

    Parameters
    ----------
    cfg
        Controller configuration.
    integral
        Current integrator value, in K.
    feedback
        Room feedback of this tick.
    frozen_by
        Reasons the integrator is already frozen.
    pre_clamp
        Sum of the terms before the safety clamp, in °C.
    pre_round
        Safety-clamped continuous setpoint, in °C.
    bounds
        Safety envelope at the current outside temperature.
    final
        Issued integer setpoint, in °C.
    binding
        Constraint that bound the setpoint, if any.
    ramp
        Start-ramp term, in K (at most 0).
    cycling
        Cycling-floor term, in K (at least 0).
    dt
        Time since the previous tick, in s.

    Returns
    -------
    tuple[float, list[str]]
        The new integrator and ``frozen_by`` with ``anti_windup`` or
        ``room_authority`` appended when one of them stopped the integration.
    """
    fb = room_pi(cfg)
    error = feedback.error
    u_raw = feedback.u_raw
    frozen = list(frozen_by)
    if error is not None and not frozen:
        saturated = (
            (u_raw > fb.high_k and error > 0.0)
            or (u_raw < -fb.low_k and error < 0.0)
            or (pre_clamp > bounds.high + EPSILON and error > 0.0)
            or (pre_clamp < bounds.low - EPSILON and error < 0.0)
            or (final < round_half_up(pre_round) and binding in HARD_HIGH and error > 0.0)
            or (ramp < 0.0 and error > 0.0)
            or ((cycling > 0.0 or binding == "cycling_floor") and error < 0.0)
        )
        if saturated:
            frozen.append("anti_windup")
        elif feedback.authority < 1.0 and feedback.e_int < 0.0:
            frozen.append("room_authority")
        else:
            step_s = min(dt, fb.max_integration_step_s)
            integral = fb.clamp_integral(integral + fb.ki_per_s * feedback.e_int * step_s)
    return integral, frozen


def integral_at_life(
    cfg: OvenbirdConfig,
    state: OvenbirdState,
    room: RoomInput | None,
    dt: float,
    *,
    lost: bool = False,
) -> float | None:
    """Return the integrator at the room sensor's last proof of life.

    A proof of life since the previous tick (an age below the tick interval)
    takes the integrator as it stood before this tick; a ``lost`` (stale or
    implausible) value keeps the mark it had; without a usable ``on_change``
    value nothing is kept.

    Parameters
    ----------
    cfg
        Controller configuration.
    state
        Controller state before this tick.
    room
        Trusted room value, ``None`` when unusable.
    dt
        Time since the previous tick, in s.
    lost
        Whether the room value went stale or implausible.
    """
    if room is None and lost:
        return state.integral_at_life_k
    if room is None or not cfg.room.held or room.age is None:
        return None
    if state.integral_at_life_k is None or room.age < dt:
        return state.integral_k
    return state.integral_at_life_k


def silent(room: RoomInput, cfg: OvenbirdConfig) -> bool:
    """Whether a held room value has had no proof of life for the alive decay start."""
    return room.age is not None and room.age > cfg.room.alive_decay_start_s


def rollback(
    cfg: OvenbirdConfig,
    integral: float,
    at_life: float | None,
    pi_room: RoomInput | None,
    frozen_by: list[str],
    *,
    defrost: bool,
    dhw: bool,
    stove: bool = False,
    lost: bool = False,
    held: bool = False,
) -> tuple[float, list[str]]:
    """Undo the cooling integrated since the last proof of life of a silent or lost device.

    A value that went stale or implausible before the device fell silent long
    enough (a stuck reading the cross-check flags within its sustain time) keeps
    no cooling nothing confirmed either. Defrost, DHW, a wood-stove episode and a
    tick without control defer the undo (the mark is kept); it never goes beyond
    the integrator clamp.

    Parameters
    ----------
    cfg
        Controller configuration.
    integral
        Integrator after this tick's update, in K.
    at_life
        Integrator at the last proof of life, in K, or ``None``.
    pi_room
        Room value driving the feedback, if any.
    frozen_by
        Reasons the integrator is already frozen.
    defrost
        The heat pump is defrosting.
    dhw
        The heat pump is making domestic hot water.
    stove
        A wood-stove episode is active.
    lost
        Whether the room value went stale or implausible.
    held
        ovenbird does not control this tick (the integrator holds).
    """
    if defrost or dhw or stove or held or at_life is None or integral >= at_life:
        return integral, frozen_by
    at_life = room_pi(cfg).clamp_integral(at_life)
    if integral >= at_life:
        return integral, frozen_by
    if lost:
        return at_life, [*frozen_by, "room_lost_rollback"]
    if pi_room is not None and silent(pi_room, cfg):
        return at_life, [*frozen_by, "room_silent_rollback"]
    return integral, frozen_by
