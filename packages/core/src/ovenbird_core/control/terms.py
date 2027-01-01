"""The terms of the ovenbird water setpoint, one function per term (pipeline stage 3-4).

Each function returns its contribution before and after its own clamp together with
the :class:`~ovenbird_core.control.record.Term` that records it. The controller adds
them in the order of :data:`~ovenbird_core.control.notes.TERMS`; the ``stove`` term
lives in :mod:`ovenbird_core.control.stove`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from ovenbird_core.control.config import CyclingConfig, OvenbirdConfig, SummerConfig
from ovenbird_core.control.curve import room_offset_to_water
from ovenbird_core.control.housecurve import (
    FALLBACK_TEXT,
    ClampBasis,
    HouseCurveClamp,
    HouseCurveStep,
)
from ovenbird_core.control.notes import SECONDS_PER_HOUR, duration_text, kept, room_status, signed
from ovenbird_core.control.record import Term
from ovenbird_core.control.safety import EPSILON, SafetyBounds
from ovenbird_core.control.state import OvenbirdState, RampPhase
from ovenbird_core.control.trend import RoomTrend
from ovenbird_core.control.types import Override, OverrideKind, PlanSlice, PlanSource, RoomInput
from ovenbird_core.instant import Instant

HELD_INTEGRAL_FADE_S: Final = 24 * 3600.0


class PlanPause(StrEnum):
    """Why an active plan slice has no effect this tick."""

    STOVE = "stove"
    STOVE_TAIL = "stove_tail"
    SUMMER = "summer"
    ROOM_TARGET = "room_target"
    ROOM_UNTRUSTED = "room_untrusted"
    SCHEDULE = "schedule"


PLAN_PAUSE_NOTES: Final = {
    PlanPause.STOVE: "paused by wood-stove mode",
    PlanPause.STOVE_TAIL: (
        "paused: the room is still warm after a wood-stove episode (until it has cooled "
        "below the stove's exit threshold)"
    ),
    PlanPause.SUMMER: "paused by the summer switch",
    PlanPause.ROOM_TARGET: "paused: a manual room target or away is active",
    PlanPause.ROOM_UNTRUSTED: "paused: room value not trusted",
    PlanPause.SCHEDULE: "paused: the schedule has the day shift off",
}
ROOM_KINDS: Final = frozenset({OverrideKind.ROOM_TARGET, OverrideKind.AWAY})
ROOM_LABELS: Final = {OverrideKind.ROOM_TARGET: "manual room target", OverrideKind.AWAY: "away"}


@dataclass(frozen=True, slots=True)
class PlanShift:
    """The active plan slice of one tick after its bound, and whether it applies.

    Parameters
    ----------
    slice
        The active slice as the planner sent it.
    offset_k
        Its room offset within the bound (a rule slice is clamped to
        ``plan_rule_max_k``; an optimiser slice is not).
    limit_k
        The bound applied (``None`` for an optimiser slice).
    paused
        Why it has no effect this tick (``None``: it applies).
    """

    slice: PlanSlice
    offset_k: float
    limit_k: float | None
    paused: PlanPause | None = None

    @property
    def clamped(self) -> bool:
        """Whether the bound cut the slice's offset."""
        return self.offset_k != self.slice.room_offset_k

    @property
    def applied(self) -> PlanSlice | None:
        """The slice when it applies this tick, else ``None``."""
        return self.slice if self.paused is None else None

    def clamp_text(self) -> str:
        """Return the clause that tells a clamped slice apart (empty when not clamped)."""
        if not self.clamped or self.limit_k is None:
            return ""
        return f" (slice {signed(self.slice.room_offset_k)} K clamped to ±{self.limit_k:g} K)"


def bounded_offset(cfg: OvenbirdConfig, plan: PlanSlice) -> tuple[float, float | None]:
    """Return a slice's room offset within the rule bound, and the bound applied.

    A rule slice is clamped to ``±plan_rule_max_k`` whatever the planner sent; an
    optimiser slice keeps its offset (bound ``None``).
    """
    if plan.source is PlanSource.RULE:
        return clamp(plan.room_offset_k, cfg.plan_rule_max_k), cfg.plan_rule_max_k
    return plan.room_offset_k, None


def plan_shift(
    cfg: OvenbirdConfig,
    plan: PlanSlice | None,
    *,
    stove: bool,
    stove_tail: bool,
    seen: RoomInput | None,
    room: RoomInput | None,
    summer: bool = False,
    room_target: bool = False,
    day_shift_off: bool = False,
) -> PlanShift | None:
    """Return the tick's active plan slice after its bound, paused where it may not act.

    Parameters
    ----------
    cfg
        Controller configuration.
    plan
        The slice active at this tick (``None`` without one).
    stove
        A wood-stove episode is active.
    stove_tail
        The stove detection waits for the room to cool below its exit threshold after
        an episode (the cap or a manual stop ended it while the room was still warm).
    seen
        The room input as received (``None`` without a room sensor).
    room
        The trusted room value (fresh and plausible).
    summer
        The summer switch is on.
    room_target
        A manual room target or away applies this tick (it replaces the plan).
    day_shift_off
        The time schedule has the day shift off (a ``rule`` slice is paused).

    Returns
    -------
    PlanShift or None
        ``None`` without an active slice. A slice is paused during an episode, in its
        tail, while the summer switch is on, while a manual room target applies, while
        the schedule has the day shift off (a rule slice) and while a room sensor exists
        but its value is not trusted; without a room sensor it applies (mapped to water
        by :func:`plan_term`).
    """
    if plan is None:
        return None
    offset, limit = bounded_offset(cfg, plan)
    paused: PlanPause | None = None
    if stove:
        paused = PlanPause.STOVE
    elif stove_tail:
        paused = PlanPause.STOVE_TAIL
    elif summer:
        paused = PlanPause.SUMMER
    elif room_target:
        paused = PlanPause.ROOM_TARGET
    elif day_shift_off and plan.source is PlanSource.RULE:
        paused = PlanPause.SCHEDULE
    elif seen is not None and room is None:
        paused = PlanPause.ROOM_UNTRUSTED
    return PlanShift(plan, offset, limit, paused)


def plan_clause(shift: PlanShift | None, plan_w: float) -> str | None:
    """Return the plan's clause of the decision note (``None`` without an active slice)."""
    if shift is None:
        return None
    if shift.paused is not None:
        return f"plan {signed(shift.slice.room_offset_k)} K room {PLAN_PAUSE_NOTES[shift.paused]}"
    return f"plan {signed(shift.offset_k)} K room{shift.clamp_text()} ({signed(plan_w)} K water)"


@dataclass(frozen=True, slots=True)
class Feedback:
    """The room feedback of one tick.

    Parameters
    ----------
    error
        Room target minus room value (``None`` without a trusted room value).
    e_int
        Error the integrator sees (one sensor step less, see the dead zone).
    authority
        Cooling authority of the room value.
    status
        One-line state of the room value for the notes.
    u_raw, u_lim, u
        PI output before the clamp, after it, and after the cooling authority.
    held_offset
        Offset kept (fading) while the room value is stale or implausible
        (:func:`held_offset`).
    term
        The ``room_feedback`` term.
    trend
        The room trend term of the tick (``None`` while it is off).
    """

    error: float | None
    e_int: float
    authority: float
    status: str | None
    u_raw: float
    u_lim: float
    u: float
    held_offset: float
    term: Term
    trend: RoomTrend | None = None


@dataclass(frozen=True, slots=True)
class Ramp:
    """The start ramp of one tick: its phase and cap carried on, and its term."""

    phase: RampPhase
    cap: float | None
    raw: float
    value: float
    term: Term


class FloorPhase(StrEnum):
    """Where the late raise of the cycling floor stands: in the window or releasing after it."""

    WINDOW = "window"
    RELEASE = "release"


@dataclass(frozen=True, slots=True)
class Floor:
    """The cycling floor of one tick (``floor`` is ``None`` outside the min-run window).

    ``phase``, ``window_at``, ``warm``, ``step_at`` and ``overdue`` belong to the late
    raise and keep their defaults without it: where the floor comes from this tick, the
    window start, the warm latch and the last release step the state keeps, and whether
    the release is past its time bound (it steps on without the outlet guard then).
    """

    floor: float | None
    cycling: float
    term: Term
    phase: FloorPhase | None = None
    window_at: float | None = None
    warm: bool = False
    step_at: float | None = None
    overdue: bool = False

    @property
    def release(self) -> bool:
        """Whether the floor is the late raise's stepped release after the window."""
        return self.phase is FloorPhase.RELEASE


def clamp(value: float, limit: float) -> float:
    """Clamp ``value`` to ``[-limit, limit]``."""
    return min(max(value, -limit), limit)


def house_curve_text(house: HouseCurveStep) -> str:
    """Return how a note names the house curve's value and its parts.

    ``house curve 30.2 °C: target 21.5 °C, loss 3.1 kW at 6.5 °C expected (forecast),
    floor +5.1 K, cycling +0.9 K``, with the deviation clamp when it limited the value.

    Parameters
    ----------
    house
        The tick's house curve.
    """
    result = house.result
    if result is None:
        return "house curve not computed"
    where = "expected (forecast)" if house.outside_source == "forecast" else "outside (measured)"
    target = f"target {result.target_c:.1f} °C"
    room = house.room_target_c
    if room is not None and abs(room - result.target_c) > 1e-9:
        target += f" (moving to {room:.1f} °C)"
    text = (
        f"house curve {result.value_c:.1f} °C: {target}, loss "
        f"{result.q_w / 1000.0:.1f} kW at {result.outside_c:.1f} °C {where}"
    )
    if result.sun_w > 0.0:
        text += f", sun {result.sun_w / 1000.0:.1f} kW"
    text += (
        f", floor {signed(result.floor_k)} K (K_s {result.k_s_w_per_k:.0f} W/K at "
        f"{result.flow_lpm:.1f} l/min), cycling {signed(result.cycling_k)} K"
    )
    if result.clamp is not None:
        side = "below" if result.clamp is HouseCurveClamp.DEVIATION_LOW else "above"
        centre = result.configured_c
        where = ""
        if result.clamp_basis is ClampBasis.MEASURED and result.measured_configured_c is not None:
            centre = result.measured_configured_c
            if abs(centre - result.configured_c) > 1e-9:
                where = " at the measured outside temperature"
        limit = abs(result.value_c - centre)
        text += (
            f" ({result.water_c:.1f} °C held at {limit:g} K {side} the configured "
            f"{centre:.1f} °C{where})"
        )
    return text


def curve_term(
    cfg: OvenbirdConfig,
    outside_f: float,
    outside: float,
    source: str | None = None,
    house: HouseCurveStep | None = None,
) -> tuple[float, Term]:
    """Return the base water setpoint (curve, house curve or fixed) and its term.

    The term keeps the name ``curve`` in every case; its note says which applies and,
    with a chosen outside sensor, where the raw value came from (``source``). With the
    house curve applied (mode ``on``, valid parameters) the term is the house curve:
    ``raw`` before and ``value`` after its deviation clamp. In ``advise`` and on a
    fallback the value is the configured curve's and the note only says what the house
    curve would ask or why it is not used.

    Parameters
    ----------
    cfg
        Controller configuration.
    outside_f
        Filtered outside temperature, in °C.
    outside
        Raw outside temperature, in °C.
    source
        Name of the chosen outside sensor, ``None`` for the pump's own.
    house
        The house curve of this tick (``None``: mode ``off``).
    """
    curve_sp = cfg.base_water(outside_f)
    if cfg.weather_compensation:
        raw = f"{outside:g} °C raw" if source is None else f"{outside:g} °C raw {source}"
        note = f"curve at {outside_f:.2f} °C filtered outside ({raw})"
    else:
        note = "fixed water temperature (weather-dependent control off)"
    if house is None:
        return curve_sp, Term("curve", curve_sp, curve_sp, "°C", note)
    result = house.result
    if house.applied and result is not None:
        text = f"{house_curve_text(house)}; configured {note}"
        return result.value_c, Term("curve", result.water_c, result.value_c, "°C", text)
    if result is not None:
        asked = house_curve_text(house).replace("house curve", "house curve would ask", 1)
        note = f"{note}; {asked}"
    elif house.reason is not None:
        note = f"{note}; house curve not used: {FALLBACK_TEXT[house.reason]}"
    return curve_sp, Term("curve", curve_sp, curve_sp, "°C", note)


def held_offset(cfg: OvenbirdConfig, state: OvenbirdState, room: RoomInput) -> float:
    """Return the offset over the curve kept while the room value is not trusted.

    The positive integrator plus the proportional part of one sensor step, the
    latter at most ``held_step_max_k`` and the sum at most the feedback's upper limit.
    Inside the integrator's dead zone the P part carries the room by up to
    ``kp * quantum_k``, which the integrator alone misses; without a room value
    the loop is open and cannot see the room drifting low, so the estimate takes
    the warm edge of that band. The bound keeps a coarse sensor's step (up to
    2 K) from turning into a large bias: 0.4 K water is about 0.15-0.2 K room
    through the curve, and the mean P part measured inside the dead zone stayed
    within ±0.45 K. It is a constant, never integrated.
    """
    fb = cfg.feedback
    step = min(fb.held_step_max_k, fb.kp * room.quantum_k)
    return min(fb.high_k, state.held_integral_k + step)


def room_feedback(
    cfg: OvenbirdConfig,
    state: OvenbirdState,
    target: float,
    *,
    stove: bool,
    room: RoomInput | None,
    fresh_room: RoomInput | None,
    implausible: bool,
    deviation: float | None,
    seen: RoomInput | None,
    fade: float,
    lost_for: float,
    summer: bool = False,
    fallback: str | None = None,
    trend: RoomTrend | None = None,
) -> Feedback:
    """Return the room feedback (PI) of one tick (see the room value guards).

    ``room`` is the trusted room value, ``fresh_room`` the fresh one (implausible or
    not) and ``seen`` the room input as received (possibly stale). While the summer
    switch is on the feedback is paused with its integrator held, as in wood-stove mode.
    With the room trend term on, ``u_raw = kp * (error + trend_k) + I``; it enters before
    the clamp, so a cooling output is scaled by the cooling authority as before.

    Parameters
    ----------
    cfg
        Controller configuration.
    state
        Controller state after tracking.
    target
        Room target, in °C.
    stove
        A wood-stove episode is active.
    room
        Trusted room value, ``None`` when unusable.
    fresh_room
        Fresh room value, plausible or not.
    implausible
        The room value failed the plausibility cross-check.
    deviation
        Deviation found by the cross-check, in K, if any.
    seen
        Room input as received, possibly stale.
    fade
        Share of the held integral still kept after the value was lost, 0 to 1.
    lost_for
        Time the room value has been unusable, in s.
    summer
        The summer switch is on.
    fallback
        Clause naming the fallback room input when ``room`` is the pump's thermostat
        (``None``: the room sensor's own value).
    trend
        The room trend term of this tick (``None`` while it is off;
        :func:`~ovenbird_core.control.trend.room_trend`).
    """
    fb = cfg.feedback
    error: float | None = None
    e_int = 0.0
    authority = 1.0
    status: str | None = None
    u_raw = u_lim = u = 0.0
    held = 0.0
    if stove:
        fb_note = f"paused by wood-stove mode; integrator held at {signed(state.integral_k)} K"
        if room is not None:
            status = room_status(room, cfg.room.authority(room.held_s, room.age))
            fb_note += f"; {status}"
    elif summer:
        fb_note = f"paused by the summer switch; integrator held at {signed(state.integral_k)} K"
        if room is not None:
            status = room_status(room, cfg.room.authority(room.held_s, room.age))
            fb_note += f"; {status}"
    elif room is not None:
        error = target - room.value
        e_int = math.copysign(max(0.0, abs(error) - room.quantum_k), error)
        authority = cfg.room.authority(room.held_s, room.age)
        if trend is None:
            u_raw = fb.kp * error + state.integral_k
        else:
            u_raw = fb.kp * (error + trend.trend_k) + state.integral_k
        u_lim = fb.clamp_output(u_raw)
        if u_lim < 0.0:
            u = u_lim * authority + (1.0 - authority) * held_offset(cfg, state, room)
        else:
            u = u_lim
        status = room_status(room, authority, cooling=u_lim < 0.0)
        if trend is None:
            parts = f"P {signed(fb.kp * error)} K + I {signed(state.integral_k)} K"
        else:
            parts = (
                f"P {signed(fb.kp * error)} K + trend {signed(fb.kp * trend.trend_k)} K + "
                f"I {signed(state.integral_k)} K"
            )
        fb_note = f"room {room.value:.2f} °C vs target {target:.2f} °C: {parts}; {status}"
        if trend is not None:
            fb_note += f"; {trend.clause()}"
        if fallback is not None:
            fb_note = f"{fallback}: {fb_note}"
    elif implausible and fresh_room is not None:
        held = held_offset(cfg, state, fresh_room) * fade
        u_raw = u_lim = u = held
        fb_note = (
            f"room value {fresh_room.value:.1f} °C implausible: {cfg.room.crosscheck} "
            f"disagrees by {signed(deviation or 0.0)} K after its learned offset; "
            f"feedback off{kept(held, lost_for, 'implausible', HELD_INTEGRAL_FADE_S)}"
        )
    elif seen is not None:
        held = held_offset(cfg, state, seen) * fade
        u_raw = u_lim = u = held
        fb_note = (
            f"room sensor {seen.source} stale (last proof of life "
            f"{duration_text(seen.age)} ago); feedback off"
            f"{kept(held, lost_for, 'stale', HELD_INTEGRAL_FADE_S)}"
        )
    else:
        fb_note = "no room sensor; feedback off (curve only)"
    term = Term("room_feedback", u_raw, u, "K", fb_note)
    return Feedback(error, e_int, authority, status, u_raw, u_lim, u, held, term, trend)


def plan_term(
    cfg: OvenbirdConfig,
    shift: PlanShift | None,
    outside_f: float,
    *,
    pi_room: RoomInput | None,
) -> tuple[float, float, Term]:
    """Return the plan's water offset before and after its clamp, and its term.

    With an active room PI the bounded slice shifts the room target instead (no water
    offset); a paused slice has no effect; without a room sensor the bounded offset
    maps to water through the curve slope, clamped to ``plan_max_water_k``.

    Parameters
    ----------
    cfg
        Controller configuration.
    shift
        Plan's bounded room shift, ``None`` without a plan.
    outside_f
        Filtered outside temperature, in °C.
    pi_room
        Room value driving the feedback, ``None`` without one.
    """
    plan_raw = plan_w = 0.0
    if shift is None:
        plan_note = "no plan"
    elif shift.paused is not None:
        plan_note = PLAN_PAUSE_NOTES[shift.paused]
    elif pi_room is not None:
        plan_note = f"shifts room target by {signed(shift.offset_k)} K{shift.clamp_text()}"
    else:
        plan_raw = room_offset_to_water(cfg.curve, outside_f, shift.offset_k)
        plan_w = clamp(plan_raw, cfg.plan_max_water_k)
        plan_note = (
            f"room offset {signed(shift.offset_k)} K mapped via curve slope "
            f"{cfg.curve.sensitivity(outside_f):.2f}{shift.clamp_text()}"
        )
    return plan_raw, plan_w, Term("plan", plan_raw, plan_w, "K", plan_note)


@dataclass(frozen=True, slots=True)
class RoomShift:
    """The tick's manual room target (a boost, a cooler room or away) and whether it applies.

    Parameters
    ----------
    override
        The active ``room_target`` or ``away`` override; its value is the shift of the
        comfort room target in K.
    paused
        Why it has no effect this tick (``None``: it applies).
    """

    override: Override
    paused: PlanPause | None = None

    @property
    def offset_k(self) -> float:
        """The shift of the comfort room target in K."""
        return self.override.value

    @property
    def applied(self) -> bool:
        """Whether the shift applies this tick."""
        return self.paused is None

    @property
    def label(self) -> str:
        """What the decision note calls it (``manual room target`` or ``away``)."""
        return ROOM_LABELS[self.override.kind]


def active_room_override(override: Override | None, now: Instant) -> Override | None:
    """Return ``override`` when it is a room-target kind active at ``now``, else ``None``."""
    if override is None or override.kind not in ROOM_KINDS or not override.active(now):
        return None
    return override


def room_shift(override: Override | None, *, stove: bool, summer: bool) -> RoomShift | None:
    """Return the tick's manual room target, paused during a wood-stove episode or summer."""
    if override is None:
        return None
    paused: PlanPause | None = None
    if stove:
        paused = PlanPause.STOVE
    elif summer:
        paused = PlanPause.SUMMER
    return RoomShift(override, paused)


def room_target_term(
    cfg: OvenbirdConfig,
    shift: RoomShift | None,
    outside_f: float,
    *,
    pi_room: RoomInput | None,
) -> tuple[float, float, Term | None]:
    """Return the manual room target's water offset before and after its clamp, and its term.

    With an active room PI the shift moves the room target instead (no water offset); a
    paused shift has no effect; without a trusted room value the shift maps to water
    through the curve slope, clamped to ``plan_max_water_k`` (as a plan slice does).

    Parameters
    ----------
    cfg
        Controller configuration.
    shift
        Manual room-target shift, ``None`` without one.
    outside_f
        Filtered outside temperature, in °C.
    pi_room
        Room value driving the feedback, ``None`` without one.
    """
    if shift is None:
        return 0.0, 0.0, None
    raw = water = 0.0
    who = f"{shift.label} {signed(shift.offset_k)} K by {shift.override.actor}"
    if shift.paused is not None:
        note = f"{who} {PLAN_PAUSE_NOTES[shift.paused]}"
    elif pi_room is not None:
        note = f"{who}: shifts the room target"
    else:
        raw = room_offset_to_water(cfg.curve, outside_f, shift.offset_k)
        water = clamp(raw, cfg.plan_max_water_k)
        note = f"{who}: mapped via curve slope {cfg.curve.sensitivity(outside_f):.2f}"
    return raw, water, Term("room_target", raw, water, "K", note)


def room_target_clause(shift: RoomShift | None, water: float) -> str | None:
    """Return the manual room target's clause of the decision note (``None`` without one)."""
    if shift is None:
        return None
    if shift.paused is not None:
        return f"{shift.label} {signed(shift.offset_k)} K room {PLAN_PAUSE_NOTES[shift.paused]}"
    if water:
        return f"{shift.label} {signed(shift.offset_k)} K room ({signed(water)} K water)"
    return f"{shift.label} {signed(shift.offset_k)} K room"


@dataclass(frozen=True, slots=True)
class ScheduleShift:
    """The room target the time schedule sets this tick, and whether it applies.

    Parameters
    ----------
    target_c
        The scheduled room target in °C.
    offset_k
        Its shift of the comfort target in K.
    text
        What the decision note calls it (``schedule: setback 18.0 °C since 23:00 (Mon-Fri
        entry 3)``).
    paused
        Why it has no effect this tick (``None``: it applies): a wood-stove episode, the
        summer switch, or a manual room target or away, which win over the schedule.
    """

    target_c: float
    offset_k: float
    text: str
    paused: PlanPause | None = None

    @property
    def applied(self) -> bool:
        """Whether the scheduled target applies this tick."""
        return self.paused is None


def schedule_term(
    cfg: OvenbirdConfig,
    shift: ScheduleShift | None,
    outside_f: float,
    *,
    pi_room: RoomInput | None,
) -> tuple[float, float, Term | None]:
    """Return the scheduled room target's water offset before and after its clamp, and its term.

    With an active room PI the schedule moves the room target (no water offset); a paused
    one has no effect; without a trusted room value its shift of the comfort target maps
    to water through the curve slope, clamped to ``plan_max_water_k`` (as a plan slice).

    Parameters
    ----------
    cfg
        Controller configuration.
    shift
        The scheduled room target, ``None`` without one.
    outside_f
        Filtered outside temperature, in °C.
    pi_room
        Room value driving the feedback, ``None`` without one.
    """
    if shift is None:
        return 0.0, 0.0, None
    raw = water = 0.0
    if shift.paused is not None:
        note = f"{shift.text} {PLAN_PAUSE_NOTES[shift.paused]}"
    elif pi_room is not None:
        note = f"{shift.text}: room target {signed(shift.offset_k)} K from comfort"
    else:
        raw = room_offset_to_water(cfg.curve, outside_f, shift.offset_k)
        water = clamp(raw, cfg.plan_max_water_k)
        note = (
            f"{shift.text}: {signed(shift.offset_k)} K room mapped via curve slope "
            f"{cfg.curve.sensitivity(outside_f):.2f}"
        )
    return raw, water, Term("schedule", raw, water, "K", note)


def schedule_clause(shift: ScheduleShift | None, water: float) -> str | None:
    """Return the scheduled room target's clause of the decision note (``None`` without one)."""
    if shift is None:
        return None
    if shift.paused is not None:
        return f"{shift.text} {PLAN_PAUSE_NOTES[shift.paused]}"
    if water:
        return f"{shift.text} ({signed(water)} K water)"
    return shift.text


def summer_term(
    summer: SummerConfig | None,
    active: bool,
    mean_c: float | None,
    pre_summer: float,
    bounds: SafetyBounds,
) -> tuple[float, Term | None]:
    """Return the summer switch's water offset and its term (``None`` without the switch).

    While on, the offset takes the sum of the terms before it down to the safety
    minimum ``bounds.low`` (never up): ovenbird never switches the pump off, "no space
    heating" is the lowest allowed setpoint, as wood-stove mode's ``to_minimum``.

    Parameters
    ----------
    summer
        Summer switch configuration, ``None`` without the switch.
    active
        Whether the switch is currently on.
    mean_c
        Slow outside mean, in °C, if known.
    pre_summer
        Sum of the terms before this one, in °C.
    bounds
        Safety envelope at the current outside temperature.
    """
    if summer is None:
        return 0.0, None
    mean = "unknown" if mean_c is None else f"{mean_c:.1f} °C"
    if not active:
        note = f"inactive (slow outside mean {mean}; heating off above {summer.off_c:g} °C)"
        return 0.0, Term("summer", 0.0, 0.0, "K", note)
    value = min(0.0, bounds.low - pre_summer)
    note = (
        f"no space heating: slow outside mean {mean} above {summer.off_c:g} °C (resumes "
        f"below {summer.on_c:g} °C); water to the safety minimum {bounds.low:.1f} °C"
    )
    return value, Term("summer", value, value, "K", note)


def boost_term(override: Override | None, boost: float) -> Term | None:
    """Return the ``boost`` term while a boost override is active."""
    if override is not None and override.kind is OverrideKind.BOOST:
        return Term("boost", boost, boost, "K", f"boost by {override.actor}")
    return None


def start_ramp(
    cfg: OvenbirdConfig,
    state: OvenbirdState,
    *,
    running: bool,
    defrost: bool,
    dhw: bool,
    outlet: float,
    curve_sp: float,
    base: float,
    dt: float,
) -> Ramp:
    """Return the start ramp (≤ 0): a cap tracking the outlet after a compressor start.

    No cap is set during the first ``settle_s`` of run time, while the outlet surges
    from the cold loop (a surge above ``base`` does not end the ramp either). The
    cap holds for ``hold_s`` (restarted by the tracking while the compressor has
    not relaxed, see :class:`~ovenbird_core.control.config.StartRampConfig`) and then
    rises at ``release_k_per_h``; it never falls below the outlet rounded up to a whole
    degree minus ``below_outlet_k`` (as HeishaMoNR's soft start does, so rounding
    cannot put the setpoint 1.5 K under the outlet) or the curve minus
    ``max_below_curve_k``, and is frozen during defrost and DHW. The ramp ends once
    the cap is no longer below ``base``.

    Parameters
    ----------
    cfg
        Controller configuration.
    state
        Controller state after tracking.
    running
        The compressor runs.
    defrost
        The heat pump is defrosting.
    dhw
        The heat pump is making domestic hot water.
    outlet
        Water outlet temperature, in °C.
    curve_sp
        Curve setpoint, in °C.
    base
        Sum of the terms before the ramp, in °C.
    dt
        Time since the previous tick, in s.
    """
    phase, cap = state.ramp_phase, state.ramp_cap
    ramp_raw = ramp = 0.0
    ramp_note = "no ramp"
    if phase is not RampPhase.IDLE and running:
        rc = cfg.ramp
        floor_curve = curve_sp - rc.max_below_curve_k
        track = math.ceil(outlet) - rc.below_outlet_k
        phase = RampPhase.RELEASE if state.ramp_elapsed_s >= rc.hold_s else RampPhase.HOLD
        if cap is None and state.ramp_elapsed_s < rc.settle_s:
            ramp_note = (
                f"settling, {state.ramp_elapsed_s:.0f} of {rc.settle_s:.0f} s run before the cap"
            )
            return Ramp(phase, None, 0.0, 0.0, Term("start_ramp", 0.0, 0.0, "K", ramp_note))
        if defrost or dhw:
            cap = cap if cap is not None else max(track, floor_curve)
        else:
            candidates = [track, floor_curve]
            if cap is not None:
                rise = rc.release_k_per_h * dt / SECONDS_PER_HOUR
                candidates.append(cap + (rise if phase is RampPhase.RELEASE else 0.0))
            cap = max(candidates)
        ramp_raw = cap - base
        if ramp_raw >= 0.0:
            phase, cap = RampPhase.IDLE, None
            ramp_note = "ramp released"
        else:
            ramp = ramp_raw
            ramp_note = (
                f"{phase.value} phase, cap {cap:.2f} °C ({state.ramp_elapsed_s / 60:.0f} min run)"
            )
            if state.ramp_restarts:
                ramp_note += (
                    f"; hold restarted {state.ramp_restarts} of {rc.max_restarts} times, the "
                    "compressor had not relaxed (minutes count from the last restart)"
                )
    term = Term("start_ramp", ramp_raw, ramp, "K", ramp_note)
    return Ramp(phase, cap, ramp_raw, ramp, term)


def override_term(manual_setpoint: Override, raw_sum: float) -> Term:
    """Return the ``override`` term replacing the sum by a manual setpoint."""
    return Term(
        "override",
        manual_setpoint.value - raw_sum,
        manual_setpoint.value - raw_sum,
        "K",
        f"setpoint {manual_setpoint.value:g} °C by {manual_setpoint.actor}",
    )


def cycling_floor(
    cfg: OvenbirdConfig,
    state: OvenbirdState,
    now: float,
    *,
    manual: bool,
    running: bool,
    defrost: bool,
    dhw: bool,
    outlet: float,
    base: float,
    raw_sum: float,
    reference: int | None = None,
    room_warm: bool = False,
    paused: bool = False,
    restored: bool = False,
    lowest: float | None = None,
) -> Floor:
    """Return the cycling floor (≥ 0) inside the compressor's minimum-run window.

    With the late raise (:attr:`~ovenbird_core.control.config.CyclingConfig.raise_mode`
    ``late``) see :func:`late_floor`.

    Parameters
    ----------
    cfg
        Controller configuration.
    state
        Controller state after tracking.
    now
        Monotonic time of this tick, in s.
    manual
        A manual setpoint is active.
    running
        The compressor runs.
    defrost
        The heat pump is defrosting.
    dhw
        The heat pump is making domestic hot water.
    outlet
        Water outlet temperature, in °C.
    base
        Sum of the terms before the floor, in °C.
    raw_sum
        Sum of all terms before the floor, in °C.
    reference
        Setpoint currently in force, in °C, if known (the late raise only).
    room_warm
        The room lies above its target beyond one sensor step (the late raise's release
        only).
    paused
        A wood-stove episode or its tail, or the summer switch, acts this tick (no
        release with the late raise).
    restored
        Some inputs come from before a service restart, so nothing is written (the late
        raise's release holds).
    lowest
        Lower safety bound at this outside temperature, in °C (the late raise's release
        ends at it).
    """
    cc = cfg.cycling
    if cc.late:
        quiet = cc.enabled and not manual and running and not defrost and not dhw
        return late_floor(
            cc,
            state.floor_window_at if quiet else None,
            now,
            outlet=outlet,
            base=base,
            raw_sum=raw_sum,
            reference=reference,
            room_warm=room_warm,
            paused=paused,
            keep=state.floor_window_at,
            latched=state.floor_warm,
            step_at=state.floor_step_at,
            restored=restored,
            undo_s=cfg.stages.ramp_dwell_s,
            lowest=lowest,
        )
    floor: float | None = None
    cycling = 0.0
    if (
        cc.enabled
        and not manual
        and running
        and not defrost
        and not dhw
        and state.run_started_at is not None
        and now - state.run_started_at < cc.min_run_s
    ):
        floor = min(outlet - cc.stop_delta_k + cc.margin_k, base + cc.max_raise_k)
        cycling = max(0.0, floor - raw_sum)
        cyc_note = f"min-run window: keep ≥ {floor:.2f} °C (outlet {outlet:g} °C)"
    else:
        cyc_note = "outside min-run window"
    term = Term("cycling_floor", 0.0 if floor is None else floor - raw_sum, cycling, "K", cyc_note)
    return Floor(floor, cycling, term)


def late_floor(
    cc: CyclingConfig,
    window_at: float | None,
    now: float,
    *,
    outlet: float,
    base: float,
    raw_sum: float,
    reference: int | None,
    room_warm: bool,
    paused: bool,
    keep: float | None,
    latched: bool = False,
    step_at: float | None = None,
    restored: bool = False,
    undo_s: float = 0.0,
    lowest: float | None = None,
) -> Floor:
    """Return the late raise's cycling floor: a late raise in the window, then a stepped release.

    Inside the window (``min_run_s`` from ``window_at``) the setpoint is kept at or above
    ``outlet - late_raise_at_k``, so the pump lowers its own frequency before the floor
    acts. Once the outlet lies more than ``late_raise_at_k`` above ``reference`` the floor
    lifts to ``outlet - stop_delta_k + margin_k`` as well, so the raise puts the pump back
    inside its hold band in one write rather than chasing each 0.25 K outlet step; the
    floor never lies more than ``max_raise_k`` above ``base``.

    After the window, for ``release_max_s``, the setpoint comes down at most 1 K at a
    time (the stages space the steps by ``ramp_dwell_s``) and, unless the room is warm,
    not below ``outlet - stop_delta_k + margin_k``; with the room not warm an outlet more
    than ``late_raise_at_k`` above ``reference`` raises it there as in the window, within
    ``max_raise_k`` of ``base``, but not within ``undo_s`` of the release's last step
    down unless the outlet already meets the pump's stop rule (``stop_delta_k`` above
    ``reference``). The room is warm once it lies above its target beyond one sensor step during
    the release, and stays so for the rest of it (``latched``), so a room hovering at
    its target cannot flip the guard on and off. Past ``release_max_s`` the release
    goes on in 1 K steps without the outlet guard and without a raise, so its last
    part takes at most the raise's size times ``ramp_dwell_s`` rather than one drop.
    While inputs are restored after a restart (nothing is written) the release holds
    the setpoint. The release ends for good once the floor no longer lifts the
    calculated value or would step below the lower safety bound (``lowest``), on a
    wood-stove episode or its tail or the summer switch, or without a known setpoint;
    ``release_max_s`` 0 has no release.

    Parameters
    ----------
    cc
        Cycling settings.
    window_at
        Start of the current window, ``None`` without one or while the floor does not
        apply (no floor then).
    now
        Monotonic time of this tick, in s.
    outlet
        Water outlet temperature, in °C.
    base
        Sum of the terms before the ramp, in °C.
    raw_sum
        Sum of all terms before the floor, in °C.
    reference
        Setpoint currently in force, in °C, if known.
    room_warm
        The room lies above its target beyond one sensor step this tick.
    paused
        A wood-stove episode or its tail, or the summer switch, acts (no release).
    keep
        The window start the state keeps while the floor does not apply this tick.
    latched
        The room was warm earlier in this release.
    step_at
        When this release last lowered the setpoint, in monotonic s (``None``: not yet).
    restored
        Some inputs come from before a service restart (the release holds).
    undo_s
        Time after a release step before a release raise may undo it, in s.
    lowest
        Lower safety bound, in °C (``None``: none); a release that would step below it
        ends there.
    """
    if window_at is None:
        note = "outside min-run window"
        term = Term("cycling_floor", 0.0, 0.0, "K", note)
        kept_warm = latched and keep is not None
        kept_step = step_at if keep is not None else None
        return Floor(None, 0.0, term, window_at=keep, warm=kept_warm, step_at=kept_step)
    age = now - window_at
    if age < cc.min_run_s:
        return _late_raise(cc, window_at, outlet, base, raw_sum, reference)
    left = cc.min_run_s + cc.release_max_s - age
    if cc.release_max_s <= 0.0 or paused or reference is None:
        note = "stepped release ended" if cc.release_max_s > 0.0 else "outside min-run window"
        return Floor(None, 0.0, Term("cycling_floor", 0.0, 0.0, "K", note))
    overdue = left <= 0.0
    warm = latched or room_warm
    undo = step_at is not None and now - step_at < undo_s - EPSILON
    step = reference - 1.0
    held = False
    if restored:
        floor = float(reference)
    else:
        guard = None if warm or overdue else outlet - cc.hold_k
        floor = min(float(reference), step if guard is None else max(step, guard))
        lift = None if guard is None else min(guard, base + cc.max_raise_k)
        rising = outlet - cc.late_raise_at_k > reference + EPSILON
        stopping = outlet - cc.stop_delta_k > reference + EPSILON
        if lift is not None and rising and lift > reference + EPSILON:
            if undo and not stopping:
                held = True
            else:
                floor = lift
    if floor <= raw_sum + EPSILON and not held:
        note = "stepped release ended: the calculated setpoint needs no floor"
        return Floor(None, 0.0, Term("cycling_floor", 0.0, 0.0, "K", note))
    if lowest is not None and floor <= lowest + EPSILON and not held:
        note = "stepped release ended: it reached the safety minimum"
        return Floor(None, 0.0, Term("cycling_floor", 0.0, 0.0, "K", note))
    cycling = max(0.0, floor - raw_sum)
    target = math.ceil(floor - EPSILON)
    if restored:
        note = f"stepped release holds {reference} °C: inputs from before the restart"
    elif target > reference:
        note = (
            f"stepped release: outlet {outlet:g} ≥ sp {reference} + {cc.late_raise_at_k:g} "
            f"→ keep ≥ {floor:.2f} °C"
        )
    elif target < reference:
        note = f"stepped release {reference} → {target} °C"
    else:
        note = f"stepped release holds {reference} °C (outlet {outlet:g} °C, floor {floor:.2f} °C)"
    if held:
        note += f"; no raise within {undo_s / 60.0:g} min of a step"
    if overdue:
        note += f"; past its {cc.release_max_s / 60.0:.0f} min bound, no outlet guard"
    else:
        if warm:
            note += "; room above target, no outlet guard"
        note += f"; {left / 60.0:.0f} min left"
    term = Term("cycling_floor", floor - raw_sum, cycling, "K", note)
    return Floor(
        floor,
        cycling,
        term,
        FloorPhase.RELEASE,
        window_at,
        warm=warm,
        step_at=step_at,
        overdue=overdue,
    )


def _late_raise(
    cc: CyclingConfig,
    window_at: float,
    outlet: float,
    base: float,
    raw_sum: float,
    reference: int | None,
) -> Floor:
    """Return the late raise's floor inside the window (see :func:`late_floor`).

    Parameters
    ----------
    cc
        Cycling settings.
    window_at
        Start of the current window.
    outlet
        Water outlet temperature, in °C.
    base
        Sum of the terms before the ramp, in °C.
    raw_sum
        Sum of all terms before the floor, in °C.
    reference
        Setpoint currently in force, in °C, if known.
    """
    keep = outlet - cc.late_raise_at_k
    raising = reference is not None and keep > reference + EPSILON
    target = max(keep, outlet - cc.hold_k) if raising else keep
    cap = base + cc.max_raise_k
    floor = min(target, cap)
    if reference is None:
        note = f"late raise: min-run window, keep ≥ {floor:.2f} °C (outlet {outlet:g} °C)"
    elif raising:
        note = (
            f"late raise: outlet {outlet:g} ≥ sp {reference} + {cc.late_raise_at_k:g} → "
            f"keep ≥ {floor:.2f} °C"
        )
    else:
        note = (
            f"late raise: outlet {outlet:g} within sp {reference} + {cc.late_raise_at_k:g}, "
            f"keep ≥ {floor:.2f} °C"
        )
    if target > cap + EPSILON:
        note += f" (at most +{cc.max_raise_k:g} K)"
    cycling = max(0.0, floor - raw_sum)
    term = Term("cycling_floor", floor - raw_sum, cycling, "K", note)
    return Floor(floor, cycling, term, FloorPhase.WINDOW, window_at)


def safety_term(bounds: SafetyBounds, pre_clamp: float, outside: float) -> tuple[float, Term]:
    """Return the continuous value clamped to the safety envelope (``pre_round``) and its term."""
    pre_round = bounds.clamp(pre_clamp)
    note = f"allowed [{bounds.low:.2f}, {bounds.high:.2f}] °C at {outside:g} °C outside"
    return pre_round, Term("safety", pre_clamp, pre_round, "°C", note)
