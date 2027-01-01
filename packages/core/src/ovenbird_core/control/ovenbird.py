"""The ovenbird controller: curve + room feedback + plan + start ramp, then safety.

**Pipeline of one tick**
1. **Tracking** (every tick, also when refusing): compressor start/stop detection,
   start-ramp clock (paused in defrost) and the outside-temperature filter.
2. **Gates**: ``off`` mode, a dead HeishaMon, a pump switched off at the panel
   (``Heatpump_State`` 0 that ovenbird did not cause, see
   :mod:`ovenbird_core.control.power`), an unknown or wrong ``Heating_Mode`` (not
   Direct) or ``Operating_Mode_State`` (not heat) refuse: no intents at all. Missing
   required inputs hold: the last intents are repeated (a power intent of ovenbird's
   own off episode included).
3. **Terms**: ``curve(filtered outside)`` + ``room_feedback`` (PI, with the optional
   room trend term of :mod:`ovenbird_core.control.trend`) + ``plan`` (+ ``boost``) +
   ``start_ramp`` (≤ 0) + ``cycling_floor`` (≥ 0), each recorded before and after its
   own clamp.
4. **Safety** clamps the continuous value to the envelope (``pre_round``).
5. **Rounding with hysteresis, deadband, dwell**: the issued integer setpoint keeps
   its value while ``pre_round`` stays within ``0.5 + hysteresis`` (rounding) or
   ``deadband`` (≥ 1 K) of it; a change also waits for the dwell time since the
   previous change (a shorter one while a start ramp caps, none on the ramp's
   first cap or when the compressor stops under the cap); during defrost and DHW the
   setpoint never decreases. With the floor-stop rule
   (:attr:`~ovenbird_core.control.config.CyclingConfig.floor_stop`, off by default) a
   decrease at a compressor frequency floor that would meet the pump's stop rule is
   held (``floor_hold``) unless it is a deliberate stop (``deliberate_stop``; see
   :func:`~ovenbird_core.control.stages.floor_stop`); nothing is checked during a
   wood-stove episode or its tail or while the summer switch is on.
6. **Hard constraints** bypass stage 5: the cycling floor (inside the minimum-run
   window; a decrease there must also keep extra headroom so outlet jitter cannot
   flip the setpoint) and the safety envelope on the integer value, which always
   has the last word.
7. **Anti-windup**: the integrator integrates only when nothing saturates in the
   direction of the error (feedback clamp, safety clamp, start ramp, cycling
   floor) and nothing freezes it (defrost, DHW, stale room, override, a pump
   ovenbird switched off, hold, refusal, shadow: ovenbird not in control). The
   integrator itself is clamped as well; at the go-live after a gap in control it
   starts at 0 (:mod:`ovenbird_core.control.integrator`).
8. **Pump duty** (optional): the heat duty while the compressor runs or a DHW run
   is active (never lowered then), the idle duty after the compressor has been
   stopped for ``idle_delay_s``. During a defrost the pump drives its own duty and
   ignores the setting, so no pump-duty intent is issued (the desired duty is kept
   for after the defrost).
9. **Pump power** (:mod:`ovenbird_core.control.power`): with the power-off rule the
   pump is switched off during a wood-stove episode above the off threshold or while
   the summer switch is on (``pump_power`` intent), and on again afterwards.

**Room value guards**
* **Integrator dead zone**: the integrator integrates
  ``sign(e) * max(0, |e| - quantum_k)``, one full sensor step less than the error
  (the proportional part sees the full error). A room value is only known to
  within one step, so on a sensor grid offset from the target (20.9/21.1 around
  21.0) the dead zone is symmetric, and a value held for many hours just outside
  the target cannot wind the integrator up.
* **Stuck-warm protection** (``on_change`` sensors): the cooling (negative)
  feedback is scaled by an authority, the smaller of a ramp on the proof-of-life
  age (1 up to 3 h, 0 from 8 h) and a ramp on the held time (1 up to 12 h, 0 at
  the silence limit), so a sensor that died at a warm reading cannot keep the
  water below the curve for long; the integrator does not integrate cooling while
  the authority is reduced. What the reduced authority takes away is replaced by
  the held offset ``H`` (below), ``u = u_lim * a + (1 - a) * H`` for a cooling
  ``u_lim``, so at zero authority the water keeps the house's learned offset over
  the curve instead of dropping to the bare curve (the same value the stale
  fallback starts from). Heating feedback is never reduced (the comfort-floor
  monitor and the curve bound that side).
* **Provisional cooling on a silent device** (``on_change``): the integrator at
  the last proof of life is remembered; once the device has been silent longer
  than ``alive_decay_start_s`` (3 h, where its cooling authority starts to decay),
  or as soon as its value goes stale or implausible (a stuck warm reading the
  cross-check flags before then), cooling the integrator did since then is undone
  and the integrator stays at or above that mark until the device reports again,
  so a reading nothing confirms cannot wind down the house's learned offset.
  Defrost, DHW and a wood-stove episode (which holds the integrator itself) defer
  the undo to their end; the mark is kept meanwhile. While the room-sensor
  fallback drives the feedback there is no undo and no mark: the integrator
  follows the pump's thermostat like a live sensor.
* **Plausibility cross-check** (optional): when the room value and the
  cross-check signal minus their slowly learned offset disagree by more than the
  threshold (1.5 K) for the sustain time (2 h), the room input counts as
  implausible: feedback off (curve plus the held offset, as for a stale
  value), integrator frozen. A disagreement ends only below the threshold minus
  ``CROSSCHECK_HYSTERESIS_K`` (0.5 K), so an integer cross-check signal flipping
  by one step does not restart the clock, and the
  verdict is latched until the room value has changed and agrees with the
  cross-check again (below that lower threshold), so a sensor that is stuck, or
  fails high and keeps reporting, stays flagged. The offset is learned
  only while the two agree (below that lower threshold) and the room value changed
  recently (held less than 6 h).
* **Held offset on a stale or implausible room value**: when the room value goes
  stale or implausible (curve only), the held offset
  ``H = min(output_limit, max(0, I) + min(held_step_max_k, kp * quantum_k))``
  keeps being applied,
  frozen, and fades linearly to zero over ``HELD_INTEGRAL_FADE_S`` (24 h) from the
  moment the value was lost, so losing the sensor or the HA link does not drop the
  water to the bare curve at once. A negative integrator (typically the passive
  gains of a sunny day) is not applied. Inside the integrator's dead zone the P
  part carries the room by up to ``kp * quantum_k``, which the integrator alone
  misses; without a room value the loop is open and cannot see the room drifting
  low, so ``H`` takes the warm edge of that band; ``held_step_max_k`` (0.4 K)
  keeps a coarse sensor's step from becoming a large bias. It is a constant,
  never integrated.

**Plan slices**
An active :class:`~ovenbird_core.control.types.PlanSlice` shifts the room target the PI
works on (``room_target_c``); without a room sensor its offset maps to water through
the curve slope (``plan_max_water_k``). A rule slice is clamped to
``±plan_rule_max_k`` first (default 1 K, at most 1.5 K), whatever the planner sent; the
``plan`` term and the decision note say so. An expired or future slice has no effect.
A slice is paused (no effect, noted in the ``plan`` term) during a wood-stove episode,
in its tail (the detection waits for the room to cool below the exit threshold after
the cap or a manual stop) and while a room sensor exists but its value is not trusted
(stale or implausible). A raised target lifts the stove's entry thresholds by the
same bounded amount; the start ramp, the cycling floor, the stages, the defrost/DHW
rules and the safety envelope apply to the shifted sum as always. The target steps
with the slice: its P part moves the water by ``kp`` times the step at once and the
integrator only winds while the room is more than one sensor step off the new target.

**Wood-stove mode**
See :mod:`ovenbird_core.control.stove`: while an episode is active the room PI is
frozen with its integrator held, the plan is paused and the ``stove`` term lowers
the curve; every other stage applies as always.

**Manual room target and away**
A ``room_target`` override (a manual boost or a cooler room) or an ``away`` override
in :attr:`~ovenbird_core.control.types.ControlInputs.room_override` shifts the comfort
room target by its value for as long as it is active, exactly as a plan slice does: the
PI works on the shifted target, and without a trusted room value the shift maps to
water through the curve slope (``plan_max_water_k``). It replaces the plan (a slice is
paused meanwhile), raises the stove's entry thresholds by a positive shift, and is
itself paused (no effect, noted in the ``room_target`` term) during a wood-stove episode
and while the summer switch is on. Ramp, cycling floor, stages, defrost/DHW rules and
the safety envelope apply to the shifted sum as always. Without such an override
nothing of this appears in the record.

**Summer switch**
With :class:`~ovenbird_core.control.config.SummerConfig` the controller keeps a slow
mean of the curve's outside temperature (an exponential filter, 24 h by default). Once
it is above ``off_c`` (after the filter has run for its time constant) the switch is on
until the mean falls below ``off_c - hysteresis_k``. While on, no space heating is
requested: the ``summer`` term takes the setpoint down to the safety minimum (the pump
is switched off only with the power-off rule's summer cause), the room PI is paused
with its integrator held and the
plan and a manual room target are paused. The cycling floor and the safety envelope
still apply, so a running compressor is not cut inside its minimum-run window.

**Quiet mode around a start**
With :class:`~ovenbird_core.control.config.QuietStartConfig` the quiet-mode intent is,
for ``duration_s`` after a detected compressor start, the quieter (higher) of the start
level and the scheduled level; outside that window the schedule applies (level 0
outside its windows). With ``arm_before_start`` the start level is also requested while
the compressor is known to be off, so the next run starts quiet instead of being capped a
tick or more into its first minutes. Neither applies while the filtered outside
temperature is below ``min_outside_c`` or a hot-water run is active. During a defrost the
quiet level is not changed.

Because deadband and dwell keep the issued setpoint below or above ``pre_round``
for a while, the integrator keeps integrating through them; this is intended (it
is what eventually moves the setpoint by one step) and bounded by its clamp.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import StrEnum
from typing import Final

from ovenbird_core.catalogue import HeishaSignal
from ovenbird_core.control import power as power_mode
from ovenbird_core.control import schedule as schedule_mode
from ovenbird_core.control import stove as stove_mode
from ovenbird_core.control.config import (
    FloorStopMode,
    OutsideSource,
    OvenbirdConfig,
    QuietDefrost,
    RoomFallbackConfig,
)
from ovenbird_core.control.curve import filter_outside
from ovenbird_core.control.forecast import (
    EffectiveOutside,
    OutsideBasis,
    effective_entries,
    lead_outside,
)
from ovenbird_core.control.housecurve import (
    HouseCurveMode,
    HouseCurveStep,
    house_curve_active,
    house_curve_entries,
    house_curve_step,
    ramp_target,
    room_pi,
    track_flow,
)
from ovenbird_core.control.integrator import (
    control_gap,
    freezes,
    go_live,
    integral_at_life,
    integrate,
    outside_control,
    rollback,
)
from ovenbird_core.control.notes import (
    SECONDS_PER_MINUTE,
    NoteInputs,
    decision_note,
    flip_distance,
    reason_code,
    signed,
    soft_binding,
)
from ovenbird_core.control.observe import as_number
from ovenbird_core.control.protocol import StepResult
from ovenbird_core.control.record import DecisionRecord, InputRef, StateValue, Term
from ovenbird_core.control.restart import restored_clause
from ovenbird_core.control.safety import EPSILON, SafetyBounds
from ovenbird_core.control.schedule import ScheduleSlot, ScheduleStep
from ovenbird_core.control.stages import (
    FloorStop,
    Stages,
    dwell_time,
    floor_stop,
    hard_constraints,
    soften,
)
from ovenbird_core.control.state import ControlGap, OvenbirdState, RampPhase
from ovenbird_core.control.stove import (
    StoveStep,
)
from ovenbird_core.control.terms import (
    HELD_INTEGRAL_FADE_S,
    Feedback,
    Floor,
    PlanPause,
    PlanShift,
    Ramp,
    RoomShift,
    ScheduleShift,
    active_room_override,
    boost_term,
    bounded_offset,
    curve_term,
    cycling_floor,
    override_term,
    plan_clause,
    plan_shift,
    plan_term,
    room_feedback,
    room_shift,
    room_target_clause,
    room_target_term,
    safety_term,
    schedule_clause,
    schedule_term,
    start_ramp,
    summer_term,
)
from ovenbird_core.control.trend import RoomTrend, freeze_reason, room_trend
from ovenbird_core.control.types import (
    ActualValue,
    CommandIntent,
    ControlInputs,
    FrequencyRegime,
    IntentKind,
    LadderLevel,
    Mode,
    Override,
    OverrideKind,
    PlanSlice,
    PlanSource,
    PowerCommand,
    ReasonCode,
    RoomInput,
    RoomProfile,
)
from ovenbird_core.derived import compressor_running, defrost_active, dhw_active
from ovenbird_core.pumpmodel import frequency_regime
from ovenbird_core.readings import SignalId
from ovenbird_core.store import SignalView, Snapshot

CONTROLLER_NAME: Final = "ovenbird"
STATS_SIGNAL: Final = "stats"
CROSSCHECK_LEARN_HELD_S: Final = 6 * 3600.0
CROSSCHECK_HYSTERESIS_K: Final = 0.5


def carry_state(
    state: OvenbirdState,
    old: OvenbirdConfig,
    new: OvenbirdConfig,
    *,
    room_signal_changed: bool = False,
) -> OvenbirdState:
    """Carry the controller state over a configuration change without a setpoint jump.

    The issued setpoint, its change time (dwell timer), the run and filter state
    survive, so a new configuration moves the setpoint only through deadband and
    dwell (or a hard constraint). The integrator and its mark at the room
    sensor's last proof of life are clamped to the new limits (the house curve's
    integral limit while it drives the curve term, which also clamps the integral a
    wood-stove episode holds), and reset (the mark forgotten) when
    the new configuration has no integral part; a configuration with the house curve
    ``off`` forgets its live flow and its rate-limited target; a disabled start ramp
    ends a running ramp; a configuration without the room-sensor fallback forgets
    since when the room sensor is untrusted; a changed cross-check signal forgets the
    learned offset; a configuration without wood-stove mode ends an episode and
    forgets its state (an episode otherwise continues under the new thresholds); a
    configuration without the summer switch forgets its slow mean and turns it off; a
    configuration without a time schedule forgets its latched condition verdicts (a
    changed schedule drops them at its next tick, see
    :func:`~ovenbird_core.control.schedule.advance`); a configuration with the room trend
    term off, another room sensor, or a room profile of another kind or step forgets the
    trend's filters (they would compare two sensors); a configuration with the floor-stop
    rule and the late raise off forgets the frequency regime; a configuration with the
    late raise off forgets its window, and switching it on during a run opens the window
    at the run's start.

    Parameters
    ----------
    state
        State after the last tick under ``old``.
    old, new
        Previous and new configuration.
    room_signal_changed
        The room sensor's signal differs between the two (the signal is the caller's).

    Returns
    -------
    OvenbirdState
        The state to continue with under ``new``.
    """
    feedback = room_pi(new)
    proportional_only = feedback.ki_per_s == 0.0
    integral = 0.0 if proportional_only else feedback.clamp_integral(state.integral_k)
    mark = state.integral_at_life_k
    if mark is not None:
        mark = None if proportional_only else feedback.clamp_integral(mark)
    carried = replace(state, integral_k=integral, integral_at_life_k=mark)
    if state.stove_integral_k is not None and house_curve_active(new):
        carried = replace(carried, stove_integral_k=feedback.clamp_integral(state.stove_integral_k))
    if not new.ramp.enabled and carried.ramp_phase is not RampPhase.IDLE:
        carried = replace(
            carried,
            ramp_phase=RampPhase.IDLE,
            ramp_elapsed_s=0.0,
            ramp_cap=None,
            ramp_restarts=0,
        )
    if new.room_fallback is None:
        carried = replace(carried, room_untrusted_since=None)
    if old.room.crosscheck != new.room.crosscheck:
        carried = replace(
            carried, crosscheck_offset_k=None, crosscheck_since=None, crosscheck_latched=None
        )
    if new.stove is None:
        carried = stove_mode.stove_cleared(carried)
    if new.summer is None:
        carried = replace(
            carried,
            summer_mean_c=None,
            summer_mean_at=None,
            summer_mean_from=None,
            summer_active=False,
        )
    if new.schedule is None:
        carried = replace(carried, schedule_met=0, schedule_checked_at=None, schedule_sig=None)
    if new.house_curve.mode is HouseCurveMode.OFF:
        carried = replace(
            carried,
            house_flow_lpm=None,
            house_flow_at=None,
            house_target_c=None,
            house_target_at=None,
            house_target_pi=None,
        )
    room_moved = room_signal_changed or (old.room.kind, old.room.step_k) != (
        new.room.kind,
        new.room.step_k,
    )
    if not new.feedback.trend_on or room_moved:
        carried = replace(carried, room_fast_c=None, room_slow_c=None, room_trend_at=None)
    if not new.cycling.tracks_regime:
        carried = replace(carried, freq_regime=None, floor_since=None)
    if not new.cycling.late:
        carried = replace(
            carried,
            floor_window_at=None,
            floor_flipped=False,
            floor_warm=False,
            floor_step_at=None,
        )
    elif not old.cycling.late and carried.running is True:
        carried = replace(carried, floor_window_at=carried.run_started_at)
    return carried


class OutsideReason(StrEnum):
    """Why the curve does not use the chosen outside sensor this tick."""

    MISSING = "missing"
    STALE = "stale"
    IMPLAUSIBLE = "implausible"
    DEVIATES = "deviates"


@dataclass(frozen=True, slots=True)
class CurveOutside:
    """The outside temperature the heating curve uses this tick.

    Parameters
    ----------
    value
        Raw value in °C (``None`` when neither the chosen sensor nor the pump has one).
    source
        Signal it came from.
    fallback
        The chosen outside sensor was not used, so the pump's sensor is.
    note
        Clause for the curve term's note (``None`` without a chosen sensor).
    reason
        Why the chosen sensor was not used (``None`` when it was, or without one).
    """

    value: float | None
    source: SignalId
    fallback: bool = False
    note: str | None = None
    reason: OutsideReason | None = None


def curve_outside(
    source: OutsideSource | None, snapshot: Snapshot, pump: float | None
) -> CurveOutside:
    """Return the outside temperature for the curve: the chosen sensor's or the pump's.

    Parameters
    ----------
    source
        The chosen outside sensor; ``None`` uses the pump's ``main/Outside_Temp``.
    snapshot
        The tick's snapshot.
    pump
        The pump's fresh outside temperature (``None`` when it has none).

    Returns
    -------
    CurveOutside
        The value, where it came from and, when it fell back to the pump's sensor, why.
    """
    if source is None:
        return CurveOutside(pump, HeishaSignal.OUTSIDE_TEMP)
    checked = _check_outside(source, snapshot.get(source.signal), pump)
    if isinstance(checked, float):
        return CurveOutside(checked, source.signal, note=f"from {source.signal}")
    reason, why = checked
    return CurveOutside(
        pump,
        HeishaSignal.OUTSIDE_TEMP,
        fallback=True,
        note=f"from the pump: {source.signal} {why}",
        reason=reason,
    )


def _check_outside(
    source: OutsideSource, view: SignalView | None, pump: float | None
) -> float | tuple[OutsideReason, str]:
    """Return the usable outside value of ``source`` or why it was rejected.

    Parameters
    ----------
    source
        Configuration of the chosen outside sensor (age and plausibility limits).
    view
        Latest reading of the sensor's signal.
    pump
        The pump's own outside temperature in °C for the deviation check, if fresh.

    Returns
    -------
    float | tuple[OutsideReason, str]
        The value in °C, or the rejection reason with a note.
    """
    if view is None or view.age is None:
        return OutsideReason.MISSING, "has no value"
    if view.reason is not None:
        return OutsideReason.MISSING, f"has no usable value, {view.reason}"
    if not view.fresh or view.age > source.max_age_s:
        return OutsideReason.STALE, f"is stale, {view.age / SECONDS_PER_MINUTE:.0f} min old"
    value = as_number(view.value)
    if value is None:
        return OutsideReason.IMPLAUSIBLE, "is implausible, not a finite number"
    low, high = source.plausible_min_c, source.plausible_max_c
    if not low <= value <= high:
        why = f"is implausible, {value:g} °C is outside {low:g}…{high:g} °C"
        return OutsideReason.IMPLAUSIBLE, why
    if pump is not None and abs(value - pump) > source.max_deviation_k:
        why = (
            f"is too far from the pump, {value:g} °C against {pump:g} °C, "
            f"more than {source.max_deviation_k:g} K apart"
        )
        return OutsideReason.DEVIATES, why
    return value


@dataclass(frozen=True, slots=True)
class _Observed:
    """What one tick reads from the snapshot and the caller's inputs."""

    outside: float | None
    curve: CurveOutside
    outlet: float | None
    frequency: float | None
    running: bool | None
    defrost: bool | None
    dhw: bool | None
    heating_mode: int | None
    operating_mode: int | None
    alive: bool
    pump: bool | None
    room: RoomInput | None
    refs: tuple[InputRef, ...]
    missing: tuple[str, ...]
    flow: float | None = None


@dataclass(frozen=True, slots=True)
class _Check:
    """Outcome of the room plausibility cross-check: offset, onset, verdict and latch."""

    offset: float | None
    since: float | None
    plausible: bool
    deviation: float | None = None
    latched: float | None = None


def _fresh_number(view: SignalView | None) -> float | None:
    """Return the numeric value of ``view`` when present and fresh, else ``None``."""
    if view is None or not view.fresh:
        return None
    return as_number(view.value)


def _view_ref(snapshot: Snapshot, signal: SignalId) -> InputRef:
    """Return the input reference recording ``signal``'s reading in ``snapshot``."""
    view = snapshot.get(signal)
    if view is None:
        return InputRef(signal, None, None, False)
    return InputRef(signal, view.value, view.age, view.fresh, view.source.value)


def _actual_ref(actual: ActualValue | None, signal: SignalId) -> InputRef:
    """Return the input reference for the applied (read-back) value of ``signal``."""
    if actual is None:
        return InputRef(signal, None, None, False)
    return InputRef(actual.signal, actual.value, actual.age, actual.fresh, "actual")


def _fresh_int(actual: ActualValue | None) -> int | None:
    """Return the applied integer value when present and fresh, else ``None``."""
    return actual.value if actual is not None and actual.fresh else None


def _powered(actual: ActualValue | None) -> bool | None:
    """Return whether the pump reports on (``Heatpump_State`` 1), off (0) or nothing fresh."""
    value = _fresh_int(actual)
    if value == 1:
        return True
    if value == 0:
        return False
    return None


def _thermostat(fc: RoomFallbackConfig, view: SignalView | None) -> tuple[float | None, str]:
    """Return the pump thermostat's usable value, or ``None`` and why it is not used.

    Parameters
    ----------
    fc
        Fallback configuration (plausible range, longest unchanged time).
    view
        Latest reading of the thermostat's signal.
    """
    if view is None or view.age is None:
        return None, "has no value"
    if view.reason is not None or not view.fresh:
        return None, "is stale"
    value = as_number(view.value)
    if value is None:
        return None, "is not a number"
    if not fc.plausible_min_c <= value <= fc.plausible_max_c:
        return None, (
            f"is implausible, {value:g} °C is outside "
            f"{fc.plausible_min_c:g}…{fc.plausible_max_c:g} °C"
        )
    if view.held is None:
        return None, "has no known change time yet"
    if view.held > fc.max_held_s:
        return None, "has not changed for too long (a constant default)"
    return value, ""


@dataclass(frozen=True, slots=True)
class _Tick:
    """What one controlled tick sees before any term is computed."""

    now: float
    dt: float
    outside: float
    outlet: float
    outside_f: float
    curve: CurveOutside
    defrost: bool
    dhw: bool
    running: bool
    plan: PlanShift | None
    override: Override | None
    room_shift: RoomShift | None
    summer: bool
    manual_setpoint: Override | None
    boost: float
    seen: RoomInput | None
    fresh_room: RoomInput | None
    check: _Check
    room: RoomInput | None
    implausible: bool
    reference_c: float | None
    stove: StoveStep
    pi_room: RoomInput | None
    room_lost_at: float | None
    lost_for: float
    fade: float
    pump_off: bool = False
    fallback: _Fallback | None = None
    schedule: ScheduleStep | None = None
    schedule_shift: ScheduleShift | None = None
    stove_config: OvenbirdConfig | None = None
    effective: EffectiveOutside | None = None
    state: OvenbirdState = field(default_factory=OvenbirdState)
    issued_ts: float | None = None
    trend: RoomTrend | None = None
    frequency: float | None = None
    restored: bool = False

    @property
    def control_room(self) -> RoomInput | None:
        """The room value the feedback works on: the trusted one, else the fallback's."""
        if self.room is not None:
            return self.room
        return None if self.fallback is None else self.fallback.room

    @property
    def on_fallback(self) -> bool:
        """Whether the pump's thermostat stands in for the room sensor this tick.

        The lost sensor's rollback and its at-life mark do not apply then: the
        integrator follows the fallback like a live sensor.
        """
        return self.room is None and self.fallback is not None and self.fallback.room is not None


@dataclass(frozen=True, slots=True)
class _Fallback:
    """The room-sensor fallback of one tick (only with the fallback configured).

    Parameters
    ----------
    since
        Since when the room sensor has given no trusted value (``None``: it is trusted).
    room
        The fallback room input when it is used this tick.
    reason
        Why the thermostat is not used although the fallback is due.
    held_s
        Seconds since the thermostat's value last changed, if known.
    offset_k
        The cross-check's learned offset taken off the thermostat, if any.
    untrusted_s
        How long the room sensor has given no trusted value.
    """

    since: float | None
    room: RoomInput | None = None
    reason: str | None = None
    held_s: float | None = None
    offset_k: float | None = None
    untrusted_s: float | None = None

    @property
    def clause(self) -> str | None:
        """The note's clause naming the fallback input (``None`` while it is not used)."""
        if self.room is None:
            return None
        hours = (self.untrusted_s or 0.0) / 3600.0
        text = (
            f"fallback room input {self.room.source} (no trusted room sensor value for "
            f"{hours:.1f} h"
        )
        if self.offset_k is not None:
            text += f"; cross-check offset {signed(self.offset_k)} K taken off"
        return text + ")"


@dataclass(frozen=True, slots=True)
class _Sum:
    """The terms of one tick and their sum before and after the safety clamp."""

    terms: tuple[Term, ...]
    curve_sp: float
    target: float
    feedback: Feedback
    plan_raw: float
    plan_w: float
    room_raw: float
    room_w: float
    schedule_raw: float
    schedule_w: float
    stove_value: float
    summer_value: float
    bounds: SafetyBounds
    ramp: Ramp
    floor: Floor
    pre_clamp: float
    pre_round: float
    house: HouseCurveStep | None = None


@dataclass(frozen=True, slots=True)
class _Setpoint:
    """The issued integer setpoint of one tick and what decided it."""

    final: int
    binding: str | None
    integer_clamp: tuple[int, int] | None
    reference: int | None
    dwell: float
    last_change_at: float | None
    floor: FloorStop | None = None


_PLAN_LADDER: Final = {
    PlanSource.OPTIMISER: LadderLevel.OPTIMISER_PLAN,
    PlanSource.RULE: LadderLevel.RULE_PLAN,
}


def _ladder(plan: PlanSlice | None, room: RoomInput | None) -> LadderLevel:
    """Return the ladder level: the plan's source, else curve with feedback, else curve only."""
    if plan is not None:
        return _PLAN_LADDER[plan.source]
    if room is not None:
        return LadderLevel.SCHEDULE_CURVE_FEEDBACK
    return LadderLevel.CURVE_ONLY


@dataclass(frozen=True, slots=True)
class OvenbirdController:
    """The ovenbird controller (see the module docstring for the pipeline).

    Parameters
    ----------
    config
        Controller configuration.
    name
        Controller name recorded in every decision.
    """

    config: OvenbirdConfig = field(default_factory=lambda: OvenbirdConfig.preset("mixed"))
    name: str = CONTROLLER_NAME

    def initial_state(self) -> OvenbirdState:
        """Return the state before the first tick."""
        return OvenbirdState()

    def step(self, state: OvenbirdState, inputs: ControlInputs) -> StepResult[OvenbirdState]:
        """Advance one tick.

        Parameters
        ----------
        state
            State returned by the previous tick (or :meth:`initial_state`).
        inputs
            The tick's inputs.

        Returns
        -------
        StepResult[OvenbirdState]
            New state, intents and the decision record.
        """
        observed = self._observe(inputs)
        tracked = self._track(state, observed, inputs.now.monotonic, inputs.power_command)
        refusal = self._refusal(inputs, observed, tracked)
        gap = control_gap(inputs, None if refusal is None else refusal[0])
        tracked = outside_control(tracked, gap, inputs.now.monotonic)
        if refusal is not None:
            return self._refuse(tracked, inputs, observed, *refusal, gap=gap)
        if observed.missing:
            detail = "missing or stale: " + ", ".join(observed.missing)
            return self._hold(tracked, inputs, observed, ReasonCode.INPUTS_MISSING, detail, gap=gap)
        override = (
            inputs.override if inputs.override and inputs.override.active(inputs.now) else None
        )
        if inputs.mode is Mode.MANUAL and (
            override is None or override.kind != OverrideKind.SETPOINT
        ):
            detail = "manual mode without an active setpoint override"
            return self._hold(
                tracked, inputs, observed, ReasonCode.OVERRIDE_MISSING, detail, gap=gap
            )
        return self._control(state, tracked, inputs, observed, gap)

    def _observe(self, inputs: ControlInputs) -> _Observed:
        """Read the pump states, outside and outlet values and input references of a tick.

        Parameters
        ----------
        inputs
            Controller inputs of this tick.

        Returns
        -------
        _Observed
            The values and references this tick works with, and what was missing.
        """
        snapshot = inputs.snapshot
        actual = inputs.actual
        running = compressor_running(snapshot, min_frequency_hz=self.config.compressor_min_hz)
        defrost = defrost_active(snapshot)
        dhw = dhw_active(snapshot)
        outside = _fresh_number(snapshot.get(HeishaSignal.OUTSIDE_TEMP))
        outlet = _fresh_number(snapshot.get(HeishaSignal.OUTLET_TEMP))
        required: tuple[tuple[str, object], ...] = (
            (HeishaSignal.OUTSIDE_TEMP, outside),
            (HeishaSignal.OUTLET_TEMP, outlet),
            (HeishaSignal.COMPRESSOR_FREQ, running.value),
            (HeishaSignal.DEFROSTING_STATE, defrost.value),
            (HeishaSignal.THREEWAY_VALVE_STATE, dhw.value),
        )
        refs = [
            _view_ref(snapshot, signal)
            for signal in (
                HeishaSignal.OUTSIDE_TEMP,
                HeishaSignal.OUTLET_TEMP,
                HeishaSignal.INLET_TEMP,
                HeishaSignal.COMPRESSOR_FREQ,
                HeishaSignal.DEFROSTING_STATE,
                HeishaSignal.THREEWAY_VALVE_STATE,
            )
        ]
        refs.append(_actual_ref(actual.heating_mode, HeishaSignal.HEATING_MODE))
        refs.append(_actual_ref(actual.operating_mode, HeishaSignal.OPERATING_MODE_STATE))
        refs.append(_actual_ref(actual.water_target, HeishaSignal.Z1_WATER_TARGET_TEMP))
        refs.append(_actual_ref(actual.max_pump_duty, HeishaSignal.MAX_PUMP_DUTY))
        pump = _powered(actual.heatpump_state)
        if self.config.power is not None or pump is False:
            refs.append(_actual_ref(actual.heatpump_state, HeishaSignal.HEATPUMP_STATE))
        crosscheck = self.config.room.crosscheck
        if crosscheck is not None:
            refs.append(_view_ref(snapshot, crosscheck))
        fallback = self.config.room_fallback
        if fallback is not None and fallback.signal != crosscheck:
            refs.append(_view_ref(snapshot, fallback.signal))
        stove = self.config.stove
        if stove is not None and stove.reference is not None:
            refs.append(_view_ref(snapshot, stove.reference))
        if self.config.outside is not None:
            refs.append(_view_ref(snapshot, self.config.outside.signal))
        house = self.config.house_curve.mode is not HouseCurveMode.OFF
        if house:
            refs.append(_view_ref(snapshot, HeishaSignal.PUMP_FLOW))
        heartbeat = snapshot.heishamon
        refs.append(
            InputRef(STATS_SIGNAL, heartbeat.alive, heartbeat.heartbeat_age, heartbeat.alive)
        )
        room = inputs.room
        if room is not None:
            refs.append(InputRef(room.source, room.value, room.age, room.fresh, "room"))
        return _Observed(
            outside=outside,
            curve=curve_outside(self.config.outside, snapshot, outside),
            outlet=outlet,
            frequency=_fresh_number(snapshot.get(HeishaSignal.COMPRESSOR_FREQ)),
            running=running.value,
            defrost=defrost.value,
            dhw=dhw.value,
            heating_mode=_fresh_int(actual.heating_mode),
            operating_mode=_fresh_int(actual.operating_mode),
            alive=heartbeat.alive,
            pump=pump,
            room=room,
            refs=tuple(refs),
            missing=tuple(str(signal) for signal, value in required if value is None),
            flow=_fresh_number(snapshot.get(HeishaSignal.PUMP_FLOW)) if house else None,
        )

    def _track(
        self,
        state: OvenbirdState,
        observed: _Observed,
        now: float,
        command: PowerCommand = PowerCommand.NONE,
    ) -> OvenbirdState:
        """Return the state after tracking the compressor run, start-ramp clock and outside filter.

        Parameters
        ----------
        state
            State before this tick.
        observed
            What this tick read from the snapshot.
        now
            Monotonic time of this tick, in s.
        command
            What became of ovenbird's switch-off command (pump power ownership).
        """
        dt = 0.0 if state.last_tick_at is None else max(0.0, now - state.last_tick_at)
        running, started, stopped = state.running, state.run_started_at, state.stopped_at
        phase, elapsed, cap = state.ramp_phase, state.ramp_elapsed_s, state.ramp_cap
        restarts = state.ramp_restarts
        if observed.running is True:
            if state.running is False:
                started = now
                phase, elapsed, cap, restarts = RampPhase.IDLE, 0.0, None, 0
                quiet_start = observed.dhw is False and observed.defrost is False
                if self.config.ramp.enabled and quiet_start:
                    phase = RampPhase.HOLD
            elif state.running is True and phase is not RampPhase.IDLE:
                if observed.defrost is not True:
                    before = elapsed
                    elapsed += dt
                    if self._restarts_hold(before, elapsed, restarts, observed):
                        elapsed, restarts = 0.0, restarts + 1
            running = True
        elif observed.running is False:
            if state.running is True:
                stopped = now
            started, phase, elapsed, cap, restarts = None, RampPhase.IDLE, 0.0, None, 0
            running = False
        outside_filtered, outside_at = state.outside_filtered, state.outside_at
        if observed.curve.value is not None:
            outside_filtered = filter_outside(
                state.outside_filtered,
                state.outside_at,
                observed.curve.value,
                now,
                self.config.outside_filter_tau_s,
            )
            outside_at = now
        summer = self._track_summer(state, observed, now)
        regime, floor_since = self._track_regime(state, observed, now)
        window_at, flipped = self._track_window(state, observed, now, regime)
        flow, flow_at = state.house_flow_lpm, state.house_flow_at
        if self.config.house_curve.mode is not HouseCurveMode.OFF:
            heating = (
                observed.running is True and observed.defrost is False and observed.dhw is False
            )
            flow, flow_at = track_flow(flow, flow_at, observed.flow, now, heating=heating)
        power = self.config.power
        state = power_mode.track(
            state,
            observed.pump,
            now,
            command=command,
            dwell=power is not None and power.enabled,
        )
        return replace(
            state,
            last_tick_at=now,
            running=running,
            run_started_at=started,
            stopped_at=stopped,
            ramp_phase=phase,
            ramp_elapsed_s=elapsed,
            ramp_cap=cap,
            ramp_restarts=restarts,
            outside_filtered=outside_filtered,
            outside_at=outside_at,
            summer_mean_c=summer[0],
            summer_mean_at=summer[1],
            summer_mean_from=summer[2],
            summer_active=summer[3],
            house_flow_lpm=flow,
            house_flow_at=flow_at,
            freq_regime=regime,
            floor_since=floor_since,
            floor_window_at=window_at,
            floor_flipped=flipped,
        )

    def _track_regime(
        self, state: OvenbirdState, observed: _Observed, now: float
    ) -> tuple[FrequencyRegime | None, float | None]:
        """Return the compressor's frequency regime and since when it is at a floor.

        Both are ``None`` while the floor-stop rule and the late raise are off; the time
        at the floor runs on across a switch between the two floors.
        """
        cc = self.config.cycling
        if not cc.tracks_regime:
            return None, None
        regime = frequency_regime(
            observed.outside, observed.frequency, observed.running, cc.floors, state.freq_regime
        )
        if not regime.at_floor:
            return regime, None
        return regime, now if state.floor_since is None else state.floor_since

    def _track_window(
        self,
        state: OvenbirdState,
        observed: _Observed,
        now: float,
        regime: FrequencyRegime | None,
    ) -> tuple[float | None, bool]:
        """Return when the late raise's minimum-run window started and whether a flip opened one.

        A compressor start opens a window (``None``: no window), and so does the first
        flip of the run from the mild to the cold frequency floor while the compressor
        runs (the pump's outside reading fell to the cold side and the frequency stepped
        up to the cold floor, which overshoots the outlet). Later flips of the same run
        open none, so a compressor that follows a 4/5 °C toggle gets at most two windows
        per run (its start and one flip); a stop ends the window and the run's flip.
        ``None`` and ``False`` always with the late raise off.

        Parameters
        ----------
        state
            State before this tick.
        observed
            What this tick read from the snapshot.
        now
            Monotonic time of this tick, in s.
        regime
            The compressor's frequency regime after this tick's tracking.
        """
        if not self.config.cycling.late or observed.running is False:
            return None, False
        if observed.running is not True:
            return state.floor_window_at, state.floor_flipped
        if state.running is False:
            return now, False
        flip = state.freq_regime is FrequencyRegime.MILD_FLOOR
        flip = flip and regime is FrequencyRegime.COLD_FLOOR and state.running is True
        if flip and not state.floor_flipped:
            return now, True
        return state.floor_window_at, state.floor_flipped

    def _restarts_hold(
        self, before: float, elapsed: float, restarts: int, observed: _Observed
    ) -> bool:
        """Whether the start ramp's hold phase starts again at this tick.

        With the frequency-based restart, when the hold ends at this tick (its run time
        crosses ``hold_s``) while the compressor still runs above its relaxed frequency
        and fewer than ``max_restarts`` restarts happened in this run.

        Parameters
        ----------
        before, elapsed
            Hold run time before and after this tick, in s.
        restarts
            Restarts so far in this run.
        observed
            What this tick read from the snapshot (frequency, outside temperature).
        """
        rc = self.config.ramp
        if not rc.restart or restarts >= rc.max_restarts or observed.frequency is None:
            return False
        if not before < rc.hold_s <= elapsed:
            return False
        return observed.frequency > rc.threshold_hz(observed.outside)

    def _track_summer(
        self, state: OvenbirdState, observed: _Observed, now: float
    ) -> tuple[float | None, float | None, float | None, bool]:
        """Advance the summer switch's slow outside mean and its on/off state.

        Returns
        -------
        tuple
            The mean, its sample time, the time of its first sample and whether the
            switch is on (unchanged without a curve outside value or without the switch).
        """
        sc = self.config.summer
        mean, at, since, active = (
            state.summer_mean_c,
            state.summer_mean_at,
            state.summer_mean_from,
            state.summer_active,
        )
        sample = observed.curve.value
        if sc is None or sample is None:
            return mean, at, since, active
        mean = filter_outside(mean, at, sample, now, sc.mean_tau_s)
        since = now if since is None else since
        if active and mean < sc.on_c - EPSILON:
            active = False
        elif not active and mean > sc.off_c + EPSILON and now - since >= sc.mean_tau_s:
            active = True
        return mean, now, since, active

    def _refusal(
        self, inputs: ControlInputs, observed: _Observed, state: OvenbirdState
    ) -> tuple[ReasonCode, str] | None:
        """Return the reason code and detail for refusing control, ``None`` when the gates pass.

        Parameters
        ----------
        inputs
            Controller inputs of this tick (snapshot, applied values, mode, plan).
        observed
            What this tick read from the snapshot.
        state
            State after this tick's tracking (who switched the pump off).
        """
        if inputs.mode is Mode.OFF:
            return ReasonCode.MODE_OFF, "controller is off"
        if not observed.alive:
            return ReasonCode.HEISHAMON_DEAD, "no live HeishaMon heartbeat"
        panel = power_mode.PumpPower.OFF_PANEL
        if power_mode.pump_power(state, observed.pump, inputs.power_command) is panel:
            return (
                ReasonCode.PUMP_OFF_PANEL,
                "the pump is switched off at the panel (Heatpump_State 0), not by ovenbird; "
                "the whole system counts as off",
            )
        if observed.heating_mode is None or observed.operating_mode is None:
            return ReasonCode.MODE_UNKNOWN, "heating or operating mode not freshly known"
        if observed.heating_mode != self.config.direct_heating_mode:
            return ReasonCode.MODE_MISMATCH, f"Heating_Mode is {observed.heating_mode}, not Direct"
        if observed.operating_mode not in self.config.allowed_operating_modes:
            return (
                ReasonCode.MODE_MISMATCH,
                f"Operating_Mode_State is {observed.operating_mode}, not heat",
            )
        return None

    def _record(
        self,
        state: OvenbirdState,
        inputs: ControlInputs,
        observed: _Observed,
        *,
        ladder: LadderLevel,
        reason: ReasonCode,
        note: str,
        intents: tuple[CommandIntent, ...],
        extra: dict[str, StateValue] | None = None,
        terms: tuple[Term, ...] = (),
        pre_round: float | None = None,
        setpoint: int | None = None,
        binding: str | None = None,
        flip: tuple[float, str] | None = None,
        actor: str | None = None,
    ) -> DecisionRecord:
        """Build the decision record of a tick from its state, inputs and outcome.

        Parameters
        ----------
        state
            State whose flat form the record carries.
        inputs
            Controller inputs of this tick (snapshot, applied values, mode, plan).
        observed
            What this tick read from the snapshot.
        ladder
            Decision-ladder level reached.
        reason
            Reason code of the decision.
        note
            Human-readable explanation.
        intents
            Intents issued by the decision.
        extra
            Additional flat controller-state entries.
        terms
            Terms of the setpoint sum.
        pre_round
            Continuous setpoint before rounding, in °C.
        setpoint
            Issued integer setpoint, in °C.
        binding
            Constraint that bound the setpoint, if any.
        flip
            Distance to the nearest decision flip and the input that causes it.
        actor
            Who caused a manual override, if any.
        """
        flat = state.as_flat()
        flat.update(extra or {})
        flat.update(effective_entries(self._effective(inputs, state.outside_filtered)))
        if inputs.restored:
            note = f"{note} {restored_clause(inputs.restored)}"
        return DecisionRecord(
            at=inputs.now,
            controller=self.name,
            mode=inputs.mode,
            ladder=ladder,
            terms=terms,
            pre_round=pre_round,
            setpoint=setpoint,
            binding=binding,
            flip_distance=None if flip is None else flip[0],
            flip_input=None if flip is None else flip[1],
            inputs_used=observed.refs,
            controller_state=flat,
            reason=reason,
            note=note,
            intents=intents,
            actor=actor,
        )

    def _refuse(
        self,
        state: OvenbirdState,
        inputs: ControlInputs,
        observed: _Observed,
        reason: ReasonCode,
        detail: str,
        *,
        gap: ControlGap | None = None,
    ) -> StepResult[OvenbirdState]:
        """Return the result of refusing control: no intents and a record saying why.

        Parameters
        ----------
        state
            State to keep unchanged.
        inputs
            Controller inputs of this tick (snapshot, applied values, mode, plan).
        observed
            What this tick read from the snapshot.
        reason
            Reason code of the refusal.
        detail
            Explanation placed in the record's note.
        gap
            Why ovenbird does not control this tick (``control_gap`` in the record).
        """
        note = f"Refusing control: {detail}; no intents, integrator frozen."
        extra: dict[str, StateValue] = {"frozen_by": reason.value}
        if gap is not None:
            extra["control_gap"] = gap.value
        if reason is ReasonCode.PUMP_OFF_PANEL:
            extra["pump_power"] = power_mode.PumpPower.OFF_PANEL.value
        record = self._record(
            state,
            inputs,
            observed,
            ladder=LadderLevel.REFUSE,
            reason=reason,
            note=note,
            intents=(),
            extra=extra,
        )
        return StepResult(state, (), record)

    def _hold(
        self,
        state: OvenbirdState,
        inputs: ControlInputs,
        observed: _Observed,
        reason: ReasonCode,
        detail: str,
        *,
        gap: ControlGap | None = None,
    ) -> StepResult[OvenbirdState]:
        """Repeat the last setpoint and quiet level; the pump duty follows the compressor.

        The held setpoint is clamped to the safety bounds at the current raw
        ``Outside_Temp`` when that is fresh (the bounds move with the outside
        temperature; the clamp is the decision's binding). The pump duty depends only
        on the compressor, defrost and DHW states, so it is decided as usual when
        those are known (a held idle duty would otherwise stay while the compressor
        starts); otherwise the last duty is repeated, and during a defrost none is
        asked for.

        Parameters
        ----------
        state
            State after this tick's tracking.
        inputs
            Controller inputs of this tick (snapshot, applied values, mode, plan).
        observed
            What this tick read from the snapshot.
        reason
            Reason code of the held intents.
        detail
            Explanation placed in the record's note.
        gap
            Why ovenbird does not control this tick (``control_gap`` in the record).
        """
        extra: dict[str, StateValue] = {"frozen_by": reason.value}
        if gap is not None:
            extra["control_gap"] = gap.value
        binding: str | None = None
        clamp_note: str | None = None
        held = state.setpoint
        if held is not None and observed.outside is not None:
            bounds = self.config.safety.bounds(observed.outside)
            extra |= {"safety_low_c": bounds.low, "safety_high_c": bounds.high}
            clamped = bounds.clamp_int(held)
            if clamped != held:
                binding = (bounds.high_source if clamped < held else bounds.low_source).value
                clamp_note = f"safety bound {binding} clamps the held {held} → {clamped} °C"
                state = replace(state, setpoint=clamped, last_change_at=inputs.now.monotonic)
        known = (observed.running, observed.defrost, observed.dhw)
        if self.config.pump_duty is not None and all(flag is not None for flag in known):
            duty, duty_reason = self._pump_duty(state, inputs, observed)
            state = replace(state, pump_duty=duty)
        else:
            duty_reason = None if observed.defrost is True else reason
        intents = self._held_intents(state, reason, duty_reason)
        power = power_mode.held_intent(state, self.config.power)
        if power is not None:
            intents = (*intents, power)
        kept = "keeping the last intents" if intents else "no previous intent to keep"
        parts = [f"Holding: {detail}; {kept}"]
        if clamp_note is not None:
            parts.append(clamp_note)
        if observed.defrost is True and self.config.pump_duty is not None:
            parts.append("defrost: the pump sets its own duty; no duty command")
        note = "; ".join(parts) + "."
        record = self._record(
            state,
            inputs,
            observed,
            ladder=LadderLevel.HOLD,
            reason=reason,
            note=note,
            intents=intents,
            setpoint=state.setpoint,
            binding=binding,
            extra=extra,
        )
        return StepResult(state, intents, record)

    @staticmethod
    def _held_intents(
        state: OvenbirdState, reason: ReasonCode, duty_reason: ReasonCode | None = None
    ) -> tuple[CommandIntent, ...]:
        """Return the last setpoint, pump duty and quiet level of ``state`` as intents.

        Parameters
        ----------
        state
            State holding the last issued values.
        reason
            Reason code of the setpoint and quiet intents.
        duty_reason
            Reason code of the pump-duty intent; ``None`` asks for none.
        """
        intents: list[CommandIntent] = []
        if state.setpoint is not None:
            intents.append(CommandIntent(IntentKind.WATER_SETPOINT, state.setpoint, reason))
        if state.pump_duty is not None and duty_reason is not None:
            intents.append(CommandIntent(IntentKind.MAX_PUMP_DUTY, state.pump_duty, duty_reason))
        if state.quiet_level is not None:
            intents.append(CommandIntent(IntentKind.QUIET_MODE, state.quiet_level, reason))
        return tuple(intents)

    def _control(
        self,
        previous: OvenbirdState,
        state: OvenbirdState,
        inputs: ControlInputs,
        observed: _Observed,
        gap: ControlGap | None = None,
    ) -> StepResult[OvenbirdState]:
        """Run the control stages for one tick and return the new state, intents and record.

        Parameters
        ----------
        previous
            State before this tick's tracking.
        state
            Controller state after this tick's tracking.
        inputs
            Controller inputs of this tick (snapshot, applied values, mode, plan).
        observed
            What this tick read from the snapshot.
        gap
            Why ovenbird does not control this tick (``None``: it does; a gap before
            it ends here, see :func:`~ovenbird_core.control.integrator.go_live`).
        """
        outside, outlet, outside_f = observed.outside, observed.outlet, state.outside_filtered
        if outside is None or outlet is None or outside_f is None:
            detail = "outside or outlet temperature unavailable"
            return self._hold(state, inputs, observed, ReasonCode.INPUTS_MISSING, detail, gap=gap)
        reset_from: float | None = None
        live = gap is None and state.uncontrolled_since is not None
        if gap is None:
            state, reset_from = go_live(self.config, state, inputs.now.monotonic)
        tick = self._tick(
            previous, state, inputs, observed, outside, outlet, outside_f, go_live=live
        )
        total = self._sum(state, tick)
        setpoint = self._setpoint(previous, state, inputs, tick, total)
        integral, frozen_by, at_life = self._integrator(
            state, tick, total, setpoint, held=gap is not None
        )
        duty, duty_reason = self._pump_duty(state, inputs, observed)
        quiet, quiet_reason = self._quiet(state, inputs, observed, tick.schedule)
        power = self._power(state, inputs, observed, tick)
        scheduled = tick.schedule
        if scheduled is not None:
            power = replace(
                power,
                state=replace(
                    power.state,
                    schedule_met=scheduled.met,
                    schedule_checked_at=scheduled.checked_at,
                    schedule_sig=scheduled.signature,
                ),
            )
        new_state = stove_mode.with_stove(
            replace(
                power.state,
                setpoint=setpoint.final,
                last_change_at=setpoint.last_change_at,
                integral_k=integral,
                ramp_phase=total.ramp.phase,
                ramp_cap=total.ramp.cap,
                pump_duty=duty,
                quiet_level=quiet,
                room_untrusted_since=None if tick.fallback is None else tick.fallback.since,
                crosscheck_offset_k=tick.check.offset,
                crosscheck_since=tick.check.since,
                crosscheck_latched=tick.check.latched,
                room_lost_at=tick.room_lost_at,
                integral_at_life_k=at_life,
                floor_window_at=total.floor.window_at,
                floor_warm=total.floor.warm,
                floor_step_at=self._release_step(total.floor, setpoint, tick.now),
                house_target_c=(
                    state.house_target_c if total.house is None else total.house.target_c
                ),
                house_target_at=state.house_target_at if total.house is None else tick.now,
                house_target_pi=(
                    state.house_target_pi if total.house is None else tick.pi_room is not None
                ),
            ),
            tick.stove,
        )
        if tick.trend is not None:
            new_state = tick.trend.state(new_state)
        reason = reason_code(
            setpoint.binding,
            tick.override is not None,
            None if tick.plan is None else tick.plan.applied,
            tick.defrost,
            tick.dhw,
            tick.control_room,
            inputs,
            tick.implausible,
            stove=tick.stove.active,
            summer=tick.summer,
            fallback=tick.on_fallback,
            room_target=(
                tick.room_shift.override.kind
                if tick.room_shift is not None and tick.room_shift.applied
                else None
            ),
            schedule=(
                tick.schedule_shift is not None
                and tick.schedule_shift.applied
                and tick.schedule_shift.offset_k != 0.0
            ),
        )
        intents: list[CommandIntent] = [
            CommandIntent(IntentKind.WATER_SETPOINT, setpoint.final, reason)
        ]
        if duty is not None and duty_reason is not None:
            intents.append(CommandIntent(IntentKind.MAX_PUMP_DUTY, duty, duty_reason))
        if quiet is not None:
            intents.append(CommandIntent(IntentKind.QUIET_MODE, quiet, quiet_reason))
        if power.intent is not None:
            intents.append(power.intent)
        record = self._explain(
            new_state,
            state,
            inputs,
            observed,
            tick,
            total,
            setpoint,
            frozen_by,
            reason,
            intents,
            power,
            gap=gap,
            reset_from=reset_from,
        )
        return StepResult(new_state, tuple(intents), record)

    def _power(
        self, state: OvenbirdState, inputs: ControlInputs, observed: _Observed, tick: _Tick
    ) -> power_mode.PowerStep:
        """Decide the pump's power for this tick (see :mod:`ovenbird_core.control.power`).

        Parameters
        ----------
        state
            Controller state after this tick's tracking.
        inputs
            Controller inputs of this tick (mode, manual room target).
        observed
            What this tick read from the snapshot (the pump's power).
        tick
            What this tick sees (stove, summer, trusted room, defrost, DHW).
        """
        shift = tick.room_shift
        scheduled = tick.schedule_shift
        offset = scheduled.offset_k if scheduled is not None else None
        if shift is not None:
            offset = shift.offset_k
        started = state.run_started_at
        schedule = tick.schedule
        summer_allowed = schedule is None or schedule.allows(ScheduleSlot.SUMMER)
        seen = power_mode.PowerInputs(
            pump=observed.pump,
            mode=inputs.mode,
            stove=tick.stove.active,
            summer=tick.summer,
            room=tick.room,
            target_c=power_mode.target_c(self.config.comfort_room_c, offset),
            defrost=tick.defrost,
            dhw=tick.dhw,
            now=tick.now,
            command=inputs.power_command,
            run_for_s=None if not tick.running or started is None else tick.now - started,
            min_run_s=self.config.cycling.min_run_s,
            summer_settling=summer_allowed and self._summer_settling(state, tick.now),
            scheduled_off=schedule is not None and schedule.power_off,
        )
        return power_mode.decide(self.config.power, state, seen)

    def _summer_settling(self, state: OvenbirdState, now: float) -> bool:
        """Whether the summer switch's slow mean is too young to say that summer is over.

        After a reset (a restart with a stale state) the mean warms up for one time
        constant and the switch stays off meanwhile; a summer power-off of ovenbird's
        is kept through it unless the young mean already lies below the on threshold.
        """
        sc = self.config.summer
        if sc is None:
            return False
        since = state.summer_mean_from
        if since is not None and now - since >= sc.mean_tau_s:
            return False
        mean = state.summer_mean_c
        return mean is None or mean >= sc.on_c - EPSILON

    def _tick(
        self,
        previous: OvenbirdState,
        state: OvenbirdState,
        inputs: ControlInputs,
        observed: _Observed,
        outside: float,
        outlet: float,
        outside_f: float,
        *,
        go_live: bool = False,
    ) -> _Tick:
        """Gather what this tick sees: overrides, the trusted room value and the stove.

        Parameters
        ----------
        previous
            State before this tick's tracking.
        state
            Controller state after this tick's tracking.
        inputs
            Controller inputs of this tick (snapshot, applied values, mode, plan).
        observed
            What this tick read from the snapshot.
        outside
            Raw outside temperature, in °C.
        outlet
            Water outlet temperature, in °C.
        outside_f
            Filtered outside temperature, in °C.
        go_live
            This tick ends a gap in control (the room trend term starts again).
        """
        cfg = self.config
        now = inputs.now.monotonic
        dt = 0.0 if previous.last_tick_at is None else max(0.0, now - previous.last_tick_at)
        plan = inputs.plan if inputs.plan is not None and inputs.plan.active(inputs.now) else None
        override = (
            inputs.override if inputs.override and inputs.override.active(inputs.now) else None
        )
        manual_setpoint = override if override and override.kind is OverrideKind.SETPOINT else None
        boost = override.value if override and override.kind is OverrideKind.BOOST else 0.0
        room_override = active_room_override(inputs.room_override, inputs.now)
        fresh_room = inputs.room if inputs.room is not None and inputs.room.fresh else None
        check = self._crosscheck(
            state, fresh_room, inputs.snapshot, now, dt, stove=state.stove_active
        )
        room = fresh_room if check.plausible else None
        implausible = fresh_room is not None and room is None
        fallback = self._fallback(state, inputs, room, check, now)
        control_room = room if room is not None or fallback is None else fallback.room
        curve_c = observed.curve.value if observed.curve.value is not None else outside
        schedule = self._schedule(state, inputs, curve_c, control_room)
        summer = cfg.summer is not None and state.summer_active
        summer = summer and (schedule is None or schedule.allows(ScheduleSlot.SUMMER))
        day_shift_off = schedule is not None and not schedule.allows(ScheduleSlot.DAY_SHIFT)
        target = self._scheduled_target(schedule)
        reference_c = stove_mode.reference_temperature(cfg, inputs.snapshot)
        plan_raise = 0.0
        if plan is not None and not (day_shift_off and plan.source is PlanSource.RULE):
            plan_raise = bounded_offset(cfg, plan)[0]
        scheduled_k = 0.0 if target is None else target - cfg.comfort_room_c
        entry_shift = max(0.0, scheduled_k + plan_raise)
        if room_override is not None:
            entry_shift = max(0.0, room_override.value)
        stove_config = self._stove_config(schedule)
        stove = stove_mode.advance(
            stove_config, state, room, override, now, reference_c, entry_shift
        )
        shift = room_shift(room_override, stove=stove.active, summer=summer)
        if stove.active and not state.stove_active:
            check = replace(check, since=None)
        stale = inputs.room is not None and fresh_room is None
        room_lost_at = (
            (state.room_lost_at if state.room_lost_at is not None else now)
            if stale or implausible
            else None
        )
        lost_for = 0.0 if room_lost_at is None else now - room_lost_at
        trend = room_trend(
            cfg.feedback,
            state,
            None if room is None else room.value,
            now,
            freeze_reason(
                room=None if room is None else room.value,
                seen=inputs.room is not None,
                fallback=room is None and fallback is not None and fallback.room is not None,
                stove=stove.active,
                stove_tail=stove.blocked or stove.level_blocked,
                summer=summer,
                go_live=go_live,
            ),
        )
        return _Tick(
            now=now,
            dt=dt,
            outside=outside,
            outlet=outlet,
            outside_f=outside_f,
            curve=observed.curve,
            defrost=observed.defrost is True,
            dhw=observed.dhw is True,
            running=observed.running is True,
            plan=plan_shift(
                cfg,
                plan,
                stove=stove.active,
                stove_tail=stove.blocked or stove.level_blocked,
                seen=inputs.room,
                room=room,
                summer=summer,
                room_target=shift is not None and shift.applied,
                day_shift_off=day_shift_off,
            ),
            override=override,
            room_shift=shift,
            summer=summer,
            manual_setpoint=manual_setpoint,
            boost=boost,
            seen=inputs.room,
            fresh_room=fresh_room,
            check=check,
            room=room,
            implausible=implausible,
            reference_c=reference_c,
            stove=stove,
            pi_room=None if stove.active or summer else control_room,
            room_lost_at=room_lost_at,
            lost_for=lost_for,
            fade=max(0.0, 1.0 - lost_for / HELD_INTEGRAL_FADE_S),
            pump_off=observed.pump is False,
            fallback=fallback,
            schedule=schedule,
            schedule_shift=self._schedule_shift(
                schedule,
                target,
                inputs.now.wall,
                stove=stove.active,
                summer=summer,
                replaced=room_override is not None,
            ),
            stove_config=None if stove_config is cfg else stove_config,
            effective=self._effective(inputs, outside_f),
            state=state,
            issued_ts=None if inputs.forecast is None else inputs.forecast.issued_ts,
            trend=trend,
            frequency=observed.frequency,
            restored=bool(inputs.restored),
        )

    def _effective(
        self, inputs: ControlInputs, measured_c: float | None
    ) -> EffectiveOutside | None:
        """Return the forecast-effective outside temperature of a tick (``None`` while off).

        A recorded one in the inputs (a replay) is used as it is; a recorded ``measured``
        fallback takes this tick's filtered value.

        Parameters
        ----------
        inputs
            Controller inputs of this tick (the forecast, a recorded effective value).
        measured_c
            The filtered outside temperature of this tick, in °C.
        """
        lead = self.config.forecast_lead
        if not lead.enabled:
            return None
        given = inputs.outside_effective
        if given is None:
            return lead_outside(lead, inputs.forecast, inputs.now.wall, measured_c)
        if given.source is OutsideBasis.MEASURED:
            return replace(given, value_c=measured_c)
        return given

    def _house(self, tick: _Tick, target: float) -> HouseCurveStep | None:
        """Return the house curve of this tick (``None`` while it is ``off``).

        It follows the room target the PI works on and the forecast-effective outside
        temperature while the forecast lead is on (else the filtered one). The target is
        taken as it is, not ramped, when the room PI gained or lost its room value since
        the last tick: the room-target offsets then move between the target and the
        curve's slope, and a ramp would count them twice.

        Parameters
        ----------
        tick
            What this tick sees (the filtered and the effective outside temperature).
        target
            The room target of this tick, in °C.
        """
        hc = self.config.house_curve
        if hc.mode is HouseCurveMode.OFF:
            return None
        effective = tick.effective
        outside, source = tick.outside_f, OutsideBasis.MEASURED.value
        sun: float | None = None
        if effective is not None and effective.value_c is not None:
            outside, source = effective.value_c, effective.source.value
            sun = effective.sun_wm2
        state = tick.state
        previous_c, previous_at = state.house_target_c, state.house_target_at
        if state.house_target_pi is not None and state.house_target_pi != (
            tick.pi_room is not None
        ):
            previous_c = previous_at = None
        followed = ramp_target(previous_c, previous_at, target, tick.now, hc.target_rate_k_per_h)
        return house_curve_step(
            self.config,
            followed,
            outside,
            outside_source=source,
            sun_wm2=sun,
            live_flow_lpm=state.house_flow_lpm,
            room_target_c=target,
            forecast_issued_ts=tick.issued_ts,
            measured_c=tick.outside_f,
        )

    def _schedule(
        self,
        state: OvenbirdState,
        inputs: ControlInputs,
        outside: float | None,
        room: RoomInput | None,
    ) -> ScheduleStep | None:
        """Advance the time schedule (``None`` without one).

        See :mod:`~ovenbird_core.control.schedule`.

        Parameters
        ----------
        state
            Controller state after this tick's tracking (the latched condition verdicts).
        inputs
            Controller inputs of this tick (its instant).
        outside
            The outside temperature the curve uses this tick, °C.
        room
            The room value the feedback uses (trusted, or the fallback's), ``None``
            without one.
        """
        sc = self.config.schedule
        if sc is None:
            return None
        return schedule_mode.advance(
            sc,
            met=state.schedule_met,
            checked_at=state.schedule_checked_at,
            signature=state.schedule_sig,
            now=inputs.now,
            outside=outside,
            room=None if room is None else room.value,
        )

    def _scheduled_target(self, schedule: ScheduleStep | None) -> float | None:
        """Return the room target the schedule sets this tick (``None``: no room entry)."""
        sc = self.config.schedule
        entry = None if schedule is None else schedule.entry(ScheduleSlot.ROOM)
        if sc is None or entry is None:
            return None
        return entry.target_c(self.config.comfort_room_c, sc.setback_k)

    def _schedule_shift(
        self,
        schedule: ScheduleStep | None,
        target: float | None,
        wall: datetime,
        *,
        stove: bool,
        summer: bool,
        replaced: bool,
    ) -> ScheduleShift | None:
        """Return the scheduled room target of this tick and why it is paused, if it is.

        Parameters
        ----------
        schedule
            The schedule at this tick.
        target
            The room target it sets, ``None`` without a room entry in effect.
        wall
            Wall-clock time of the tick.
        stove, summer
            A wood-stove episode is active, the summer switch is on.
        replaced
            A manual room target or away is active (it wins over the schedule).
        """
        sc = self.config.schedule
        active = None if schedule is None else schedule.active.get(ScheduleSlot.ROOM)
        if sc is None or active is None or target is None:
            return None
        paused: PlanPause | None = None
        if stove:
            paused = PlanPause.STOVE
        elif summer:
            paused = PlanPause.SUMMER
        elif replaced:
            paused = PlanPause.ROOM_TARGET
        comfort = self.config.comfort_room_c
        return ScheduleShift(
            target, target - comfort, self._schedule_text(sc, active, wall), paused
        )

    def _schedule_text(
        self, sc: schedule_mode.ScheduleConfig, active: schedule_mode.Active, wall: datetime
    ) -> str:
        """Return how the note names an entry in effect (``setback 18.0 °C since 23:00 (...)``)."""
        entry = active.entry
        since = schedule_mode.local_text(active.since, wall, sc.zone)
        described = entry.describe(self.config.comfort_room_c, sc.setback_k)
        text = f"{described} since {since} ({entry.label()}"
        if not entry.conditions.empty:
            text += f", if {entry.conditions.text()}"
        return f"schedule: {text})"

    def _stove_config(self, schedule: ScheduleStep | None) -> OvenbirdConfig:
        """Return the configuration the wood-stove step uses: detection off when scheduled so."""
        cfg = self.config
        stove = cfg.stove
        if stove is None or not stove.auto or schedule is None:
            return cfg
        if schedule.allows(ScheduleSlot.STOVE):
            return cfg
        return replace(cfg, stove=replace(stove, auto=False))

    def _fallback(
        self,
        state: OvenbirdState,
        inputs: ControlInputs,
        room: RoomInput | None,
        check: _Check,
        now: float,
    ) -> _Fallback | None:
        """Return the room-sensor fallback of this tick (``None`` without it configured).

        The untrusted time starts when the room sensor's value stops being trusted (after
        a restart, at its last proof of life when that is known); once it reaches
        ``after_s`` the pump's thermostat is used while it is fresh, plausible and moving
        (see :class:`~ovenbird_core.control.config.RoomFallbackConfig`).

        Parameters
        ----------
        state
            Controller state after this tick's tracking.
        inputs
            Controller inputs of this tick (snapshot, room input).
        room
            The room sensor's trusted value, ``None`` when unusable.
        check
            Outcome of the plausibility cross-check (its learned offset).
        now
            Monotonic time of this tick, in s.
        """
        fc = self.config.room_fallback
        if fc is None:
            return None
        if room is not None:
            return _Fallback(None)
        since = state.room_untrusted_since
        if since is None:
            seen = inputs.room
            known = seen is not None and not seen.fresh and seen.age is not None
            since = now - (seen.age or 0.0) if known and seen is not None else now
        untrusted = now - since
        if untrusted < fc.after_s:
            return _Fallback(since, untrusted_s=untrusted)
        view = inputs.snapshot.get(fc.signal)
        held = None if view is None else view.held
        offset = check.offset if self.config.room.crosscheck == fc.signal else None
        value, why = _thermostat(fc, view)
        if value is None:
            return _Fallback(since, reason=why, held_s=held, untrusted_s=untrusted)
        fallback_room = RoomInput(
            value if offset is None else value - offset,
            None if view is None else view.age,
            True,
            fc.signal,
            quantum_k=fc.step_k,
            held_s=held,
        )
        return _Fallback(since, fallback_room, None, held, offset, untrusted)

    def _sum(self, state: OvenbirdState, tick: _Tick) -> _Sum:
        """Add the terms up to the continuous, safety-clamped ``pre_round`` (stages 3-4).

        Parameters
        ----------
        state
            Controller state after this tick's tracking.
        tick
            What this tick sees before any term is computed.
        """
        cfg = self.config
        raw = tick.outside if tick.curve.value is None else tick.curve.value
        shift = tick.plan
        applied = shift is not None and shift.paused is None and tick.pi_room is not None
        plan_room = shift.offset_k if applied and shift is not None else 0.0
        manual = tick.room_shift
        manual_room = (
            manual.offset_k
            if manual is not None and manual.applied and tick.pi_room is not None
            else 0.0
        )
        scheduled = tick.schedule_shift
        scheduled_room = (
            scheduled.offset_k
            if scheduled is not None and scheduled.applied and tick.pi_room is not None
            else 0.0
        )
        target = cfg.comfort_room_c + scheduled_room + plan_room + manual_room
        house = self._house(tick, target)
        curve_sp, curve = curve_term(cfg, tick.outside_f, raw, tick.curve.note, house)
        terms: list[Term] = [curve]
        feedback = room_feedback(
            cfg,
            state,
            target,
            stove=tick.stove.active,
            room=tick.control_room,
            fresh_room=tick.fresh_room,
            implausible=tick.implausible,
            deviation=tick.check.deviation,
            seen=tick.seen,
            fade=tick.fade,
            lost_for=tick.lost_for,
            summer=tick.summer,
            fallback=None if tick.fallback is None else tick.fallback.clause,
            trend=tick.trend,
        )
        terms.append(feedback.term)
        schedule_raw, schedule_w, schedule_t = schedule_term(
            cfg, scheduled, tick.outside_f, pi_room=tick.pi_room
        )
        if schedule_t is not None:
            terms.append(schedule_t)
        plan_raw, plan_w, plan_t = plan_term(cfg, shift, tick.outside_f, pi_room=tick.pi_room)
        terms.append(plan_t)
        room_raw, room_w, room_t = room_target_term(
            cfg, manual, tick.outside_f, pi_room=tick.pi_room
        )
        if room_t is not None:
            terms.append(room_t)
        boost_t = boost_term(tick.override, tick.boost)
        if boost_t is not None:
            terms.append(boost_t)
        bounds = cfg.safety.bounds(tick.outside)
        stove_value, stove_t = stove_mode.stove_term(
            tick.stove_config or cfg,
            tick.stove,
            tick.room,
            tick.reference_c,
            curve_sp,
            bounds,
            tick.now,
        )
        if stove_t is not None:
            terms.append(stove_t)
        pre_summer = curve_sp + feedback.u + schedule_w + plan_w + room_w + tick.boost + stove_value
        summer_value, summer_t = summer_term(
            cfg.summer, tick.summer, state.summer_mean_c, pre_summer, bounds
        )
        if summer_t is not None:
            terms.append(summer_t)
        base = pre_summer + summer_value
        ramp = start_ramp(
            cfg,
            state,
            running=tick.running,
            defrost=tick.defrost,
            dhw=tick.dhw,
            outlet=tick.outlet,
            curve_sp=curve_sp,
            base=base,
            dt=tick.dt,
        )
        terms.append(ramp.term)
        raw_sum = base + ramp.value
        if tick.manual_setpoint is not None:
            terms.append(override_term(tick.manual_setpoint, raw_sum))
            raw_sum = tick.manual_setpoint.value
        stove = tick.stove
        floor = cycling_floor(
            cfg,
            state,
            tick.now,
            manual=tick.manual_setpoint is not None,
            running=tick.running,
            defrost=tick.defrost,
            dhw=tick.dhw,
            outlet=tick.outlet,
            base=base,
            raw_sum=raw_sum,
            reference=state.setpoint,
            room_warm=feedback.e_int < 0.0,
            paused=stove.active or stove.blocked or stove.level_blocked or tick.summer,
            restored=tick.restored,
            lowest=bounds.low,
        )
        terms.append(floor.term)
        pre_clamp = raw_sum + floor.cycling
        pre_round, safety = safety_term(bounds, pre_clamp, tick.outside)
        terms.append(safety)
        return _Sum(
            terms=tuple(terms),
            curve_sp=curve_sp,
            target=target,
            feedback=feedback,
            plan_raw=plan_raw,
            plan_w=plan_w,
            room_raw=room_raw,
            room_w=room_w,
            schedule_raw=schedule_raw,
            schedule_w=schedule_w,
            stove_value=stove_value,
            summer_value=summer_value,
            bounds=bounds,
            ramp=ramp,
            floor=floor,
            pre_clamp=pre_clamp,
            pre_round=pre_round,
            house=house,
        )

    def _setpoint(
        self,
        previous: OvenbirdState,
        state: OvenbirdState,
        inputs: ControlInputs,
        tick: _Tick,
        total: _Sum,
    ) -> _Setpoint:
        """Turn ``pre_round`` into the issued integer setpoint (stages 5-6) and its binding.

        Parameters
        ----------
        previous
            State before this tick's tracking.
        state
            Controller state after this tick's tracking.
        inputs
            Controller inputs of this tick (snapshot, applied values, mode, plan).
        tick
            What this tick sees before any term is computed.
        total
            Summed terms of this tick.
        """
        cfg = self.config
        reference = previous.setpoint
        if reference is None and inputs.actual.water_target is not None:
            reference = _fresh_int(inputs.actual.water_target)
        stopped = previous.ramp_cap is not None and previous.running is True
        dwell = dwell_time(
            cfg,
            total.ramp.phase,
            total.ramp.cap,
            state.ramp_phase,
            state.ramp_cap,
            stopped=stopped and state.running is False,
        )
        if total.floor.release:
            dwell = min(dwell, cfg.stages.ramp_dwell_s)
        manual = tick.manual_setpoint is not None
        stages = soften(
            cfg.stages,
            total.pre_round,
            reference,
            previous.last_change_at,
            tick.now,
            dwell,
            tick.defrost,
            tick.dhw,
            manual,
            release=total.floor.release,
        )
        check = self._floor_check(state, tick, total, stages, reference, manual)
        held = None if check is None else check.apply(cfg.cycling.floor_stop)
        final, binding, integer_clamp = hard_constraints(
            cfg,
            held or stages,
            total.floor.floor,
            reference,
            total.bounds,
            headroom=not total.floor.release,
        )
        if check is not None and not self._floor_survives(check, total, reference):
            check = None
        if binding is None:
            feedback = total.feedback
            binding = soft_binding(
                manual,
                total.pre_clamp,
                total.bounds,
                total.floor.cycling,
                total.ramp.value,
                feedback.u,
                feedback.u_lim,
                feedback.u_raw,
                total.plan_w + total.room_w + total.schedule_w,
                total.plan_raw + total.room_raw + total.schedule_raw,
            )
        changed = reference is None or final != reference
        last_change_at = tick.now if changed else previous.last_change_at
        return _Setpoint(
            final, binding, integer_clamp, reference, dwell, last_change_at, floor=check
        )

    def _floor_check(
        self,
        state: OvenbirdState,
        tick: _Tick,
        total: _Sum,
        stages: Stages,
        reference: int | None,
        manual: bool,
    ) -> FloorStop | None:
        """Return the floor-stop check of this tick's stage-5 candidate, if any.

        Parameters
        ----------
        state
            Controller state after this tick's tracking (the frequency regime).
        tick
            What this tick sees before any term is computed.
        total
            Summed terms of this tick.
        stages
            The stage-5 candidate and its binding.
        reference
            Setpoint currently in force, in °C, if known.
        manual
            A manual setpoint is active.
        """
        feedback = total.feedback
        trend = feedback.trend
        slope = None if trend is None or trend.frozen is not None else trend.slope_k_per_h
        stove = tick.stove
        paused = stove.active or stove.blocked or stove.level_blocked or tick.summer
        pre_round = total.pre_round
        if total.floor.overdue:
            pre_round = total.bounds.clamp(total.pre_clamp - total.floor.cycling)
        return floor_stop(
            self.config.cycling,
            stages,
            regime=state.freq_regime,
            hz=tick.frequency,
            outlet=tick.outlet,
            pre_round=pre_round,
            reference=reference,
            manual=manual,
            room_k=None if feedback.error is None else -feedback.error,
            slope_k_per_h=slope,
            paused=paused,
        )

    @staticmethod
    def _release_step(floor: Floor, setpoint: _Setpoint, now: float) -> float | None:
        """Return when the late raise's stepped release last lowered the setpoint.

        Parameters
        ----------
        floor
            The cycling floor of this tick.
        setpoint
            The issued setpoint of this tick.
        now
            Monotonic time of this tick, in s.
        """
        lowered = setpoint.reference is not None and setpoint.final < setpoint.reference
        return now if floor.release and lowered else floor.step_at

    def _floor_survives(self, check: FloorStop, total: _Sum, reference: int | None) -> bool:
        """Whether the floor-stop verdict is still the outcome after the hard constraints.

        A verdict the cycling floor or the safety envelope overrides is not recorded; in
        ``shadow`` the constraints are applied to the verdict the rule would have given.
        """
        verdict = check.apply(FloorStopMode.ON)
        if verdict is None:
            return False
        floor = total.floor.floor
        _, binding, _ = hard_constraints(
            self.config,
            verdict,
            floor,
            reference,
            total.bounds,
            headroom=not total.floor.release,
        )
        return binding == verdict.binding

    def _integrator(
        self,
        state: OvenbirdState,
        tick: _Tick,
        total: _Sum,
        setpoint: _Setpoint,
        *,
        held: bool = False,
    ) -> tuple[float, list[str], float | None]:
        """Advance the integrator (stage 7).

        Parameters
        ----------
        state
            Controller state after this tick's tracking.
        tick
            What this tick sees before any term is computed.
        total
            Summed terms of this tick.
        setpoint
            Issued setpoint of this tick.
        held
            ovenbird does not control this tick: the integrator holds (``not_in_control``)
            and the rollback waits.

        Returns
        -------
        tuple[float, list[str], float | None]
            The new integrator, what froze it and its value at the last proof of life.
        """
        cfg = self.config
        frozen_by = freezes(
            defrost=tick.defrost,
            dhw=tick.dhw,
            implausible=tick.implausible and tick.control_room is None,
            room=tick.control_room,
            seen=tick.seen,
            stove=tick.stove.active,
            manual=tick.manual_setpoint is not None,
            summer=tick.summer,
            pump_off=tick.pump_off,
            not_in_control=held,
        )
        integral, frozen_by = integrate(
            cfg,
            state.integral_k,
            total.feedback,
            frozen_by,
            pre_clamp=total.pre_clamp,
            pre_round=total.pre_round,
            bounds=total.bounds,
            final=setpoint.final,
            binding=setpoint.binding,
            ramp=total.ramp.value,
            cycling=total.floor.cycling,
            dt=tick.dt,
        )
        lost = tick.room_lost_at is not None and not tick.on_fallback
        at_life = integral_at_life(cfg, state, tick.room, tick.dt, lost=lost)
        integral, frozen_by = rollback(
            cfg,
            integral,
            at_life,
            tick.pi_room,
            frozen_by,
            defrost=tick.defrost,
            dhw=tick.dhw,
            stove=tick.stove.active or tick.summer,
            lost=lost,
            held=held,
        )
        return integral, frozen_by, at_life

    def _explain(
        self,
        new_state: OvenbirdState,
        state: OvenbirdState,
        inputs: ControlInputs,
        observed: _Observed,
        tick: _Tick,
        total: _Sum,
        setpoint: _Setpoint,
        frozen_by: list[str],
        reason: ReasonCode,
        intents: list[CommandIntent],
        power: power_mode.PowerStep,
        *,
        gap: ControlGap | None = None,
        reset_from: float | None = None,
    ) -> DecisionRecord:
        """Build the decision record (flip distance, controller state, note) of the tick.

        A tick without control adds ``control_gap`` (why) and the go-live tick that reset
        the integrator ``integral_reset_k`` (what it was); both are absent otherwise.

        Parameters
        ----------
        new_state
            State after this tick.
        state
            Controller state after this tick's tracking.
        inputs
            Controller inputs of this tick (snapshot, applied values, mode, plan).
        observed
            What this tick read from the snapshot.
        tick
            What this tick sees before any term is computed.
        total
            Summed terms of this tick.
        setpoint
            Issued setpoint of this tick.
        frozen_by
            What froze the integrator.
        reason
            Reason code of the decision.
        intents
            Intents issued by the decision.
        power
            The tick's pump power decision.
        gap
            Why ovenbird does not control this tick, ``None`` when it does.
        reset_from
            The integrator this tick's go-live reset to 0, in K (``None``: none).
        """
        cfg = self.config
        feedback, bounds, ramp, floor = total.feedback, total.bounds, total.ramp, total.floor
        final, binding, last_change_at = setpoint.final, setpoint.binding, setpoint.last_change_at
        pi_room = tick.pi_room
        flip = flip_distance(
            cfg,
            final,
            total.pre_round,
            total.pre_clamp,
            bounds,
            pi_room,
            cfg.feedback.kp,
            feedback.u_raw,
            tick.outside_f,
            feedback.u != feedback.u_raw,
        )
        dwell_left = (
            0.0
            if last_change_at is None
            else max(0.0, setpoint.dwell - (tick.now - last_change_at))
        )
        extra: dict[str, StateValue] = {
            "frozen_by": ",".join(frozen_by) or None,
            "room_target_c": total.target if tick.control_room is not None else None,
            "room_error_k": feedback.error,
            "dwell_remaining_s": dwell_left,
            "safety_low_c": bounds.low,
            "safety_high_c": bounds.high,
        }
        if gap is not None:
            extra["control_gap"] = gap.value
        if reset_from is not None:
            extra["integral_reset_k"] = reset_from
        extra |= self._room_extra(
            inputs.room, feedback.authority, tick.check, tick.implausible, state.stove_active
        )
        extra |= stove_mode.stove_extra(
            tick.stove_config or cfg, tick.stove, tick.reference_c, total.stove_value, inputs.now
        )
        extra |= self._manual_extra(tick)
        extra |= self._schedule_extra(tick)
        extra |= self._summer_extra(tick)
        extra |= self._power_extra(state, inputs, observed, power)
        quiet_defrost = self._quiet_defrost(observed, new_state)
        if cfg.quiet_start is not None:
            extra["quiet_start"] = self._quiet_window(state, inputs, observed)
            extra["quiet_start_armed"] = self._quiet_armed(state, observed)
            if cfg.quiet_start.defrost is not QuietDefrost.KEEP:
                extra["quiet_start_defrost"] = cfg.quiet_start.defrost.value
        if cfg.ramp.restart:
            extra["ramp_relaxed_hz"] = cfg.ramp.threshold_hz(observed.outside)
        extra |= self._fallback_extra(tick)
        extra |= house_curve_entries(total.house)
        if feedback.trend is not None:
            extra |= feedback.trend.entries()
        if cfg.cycling.late:
            phase = total.floor.phase
            extra["cycling_phase"] = None if phase is None else phase.value
        if cfg.cycling.floor_stop_on:
            check = setpoint.floor
            extra["floor_stop"] = None if check is None else check.entry(cfg.cycling.floor_stop)
        if not cfg.weather_compensation:
            extra["base"] = "fixed"
        if cfg.outside is not None:
            extra["outside_source"] = str(tick.curve.source)
            extra["outside_fallback"] = tick.curve.fallback
            extra["outside_reason"] = None if tick.curve.reason is None else tick.curve.reason.value
        on_change = pi_room is not None and pi_room.profile is RoomProfile.ON_CHANGE
        stove = stove_mode.sentence(
            tick.stove,
            state.integral_k,
            total.curve_sp,
            tick.outside_f,
            total.stove_value,
            tick.now,
        )
        note = decision_note(
            NoteInputs(
                curve_sp=total.curve_sp,
                outside_f=tick.outside_f,
                final=final,
                reference=setpoint.reference,
                binding=binding,
                pre_clamp=total.pre_clamp,
                pre_round=total.pre_round,
                fixed=not cfg.weather_compensation,
                summer=self._summer_sentence(state, tick, total),
                stove=stove,
                room=pi_room,
                error=feedback.error,
                pi_k=feedback.u,
                status=feedback.status if on_change else None,
                implausible=tick.implausible,
                held_offset=feedback.held_offset,
                defrost=tick.defrost,
                dhw=tick.dhw,
                duty_skipped=tick.defrost and cfg.pump_duty is not None,
                schedule=schedule_clause(tick.schedule_shift, total.schedule_w),
                plan=plan_clause(tick.plan, total.plan_w),
                room_target=room_target_clause(tick.room_shift, total.room_w),
                boost=tick.boost,
                ramp_k=ramp.value,
                ramp_cap_c=ramp.cap,
                floor_c=floor.floor,
                cycling_lift_k=floor.cycling,
                integer_clamp=setpoint.integer_clamp,
                dwell_left_s=dwell_left,
                fallback=None if tick.fallback is None else tick.fallback.clause,
                quiet_defrost=quiet_defrost,
                not_in_control=gap is not None and pi_room is not None,
                reset_from_k=reset_from,
                house_outside_c=(
                    total.house.outside_c
                    if total.house is not None and total.house.applied
                    else None
                ),
                floor_stop=(
                    None
                    if setpoint.floor is None
                    else setpoint.floor.clause(cfg.cycling.floor_stop)
                ),
                floor_release=total.floor.release,
            )
        )
        others = self._schedule_sentence(tick, inputs)
        if others is not None:
            note = f"{note} {others}."
        if power.sentence is not None:
            note = f"{note} {power.sentence}."
        return self._record(
            new_state,
            inputs,
            observed,
            ladder=_ladder(None if tick.plan is None else tick.plan.applied, tick.control_room),
            reason=reason,
            note=note,
            intents=tuple(intents),
            extra=extra,
            terms=total.terms,
            pre_round=total.pre_round,
            setpoint=final,
            binding=binding,
            flip=flip,
            actor=tick.override.actor if tick.override is not None else None,
        )

    def _quiet_defrost(self, observed: _Observed, new_state: OvenbirdState) -> int | None:
        """Return the quiet level the ``default_level`` choice asks during a defrost, if any."""
        qs = self.config.quiet_start
        if qs is None or qs.defrost is not QuietDefrost.DEFAULT_LEVEL:
            return None
        return new_state.quiet_level if observed.defrost is True else None

    def _fallback_extra(self, tick: _Tick) -> dict[str, StateValue]:
        """Return the room-sensor fallback's entries of the controller state (none without it).

        ``room_fallback`` says whether the pump's thermostat drives the room feedback;
        ``room_fallback_reason`` why it does not although the fallback is due.
        """
        fc = self.config.room_fallback
        fallback = tick.fallback
        if fc is None or fallback is None:
            return {}
        used = fallback.room is not None
        return {
            "room_fallback": used,
            "room_fallback_signal": fc.signal,
            "room_untrusted_s": fallback.untrusted_s,
            "room_fallback_reason": fallback.reason,
            "room_fallback_held_s": fallback.held_s,
            "room_fallback_offset_k": fallback.offset_k,
            "room_fallback_c": None if fallback.room is None else fallback.room.value,
        }

    def _schedule_extra(self, tick: _Tick) -> dict[str, StateValue]:
        """Return the time schedule's entries of the controller state (none without it).

        Per slot with an entry in effect: ``schedule_<slot>_entry`` (its id) and
        ``schedule_<slot>`` (what it sets: the room target in °C, the quiet level, 0 or 1
        for a switch); ``schedule_room_paused`` says why a scheduled room target has no
        effect this tick.

        Parameters
        ----------
        tick
            What this tick sees (the schedule and the scheduled room target).
        """
        schedule = tick.schedule
        sc = self.config.schedule
        if schedule is None or sc is None:
            return {}
        extra: dict[str, StateValue] = {}
        for slot in ScheduleSlot:
            entry = schedule.entry(slot)
            if entry is None:
                continue
            key = f"schedule_{slot.value}"
            value = entry.value
            if slot is ScheduleSlot.ROOM:
                value = entry.target_c(self.config.comfort_room_c, sc.setback_k)
            extra[f"{key}_entry"] = entry.id
            extra[key] = value
        shift = tick.schedule_shift
        if shift is not None:
            extra["schedule_room_paused"] = None if shift.paused is None else shift.paused.value
        return extra

    def _schedule_sentence(self, tick: _Tick, inputs: ControlInputs) -> str | None:
        """Return the note's sentence on the schedule's entries other than the room target."""
        schedule = tick.schedule
        sc = self.config.schedule
        if schedule is None or sc is None:
            return None
        parts = [
            self._schedule_text(sc, active, inputs.now.wall).removeprefix("schedule: ")
            for slot, active in sorted(schedule.active.items(), key=lambda item: item[0].value)
            if slot is not ScheduleSlot.ROOM
        ]
        if not parts:
            return None
        return "Schedule: " + "; ".join(parts)

    @staticmethod
    def _manual_extra(tick: _Tick) -> dict[str, StateValue]:
        """Return the manual room target's entries of the controller state (none without one)."""
        shift = tick.room_shift
        if shift is None:
            return {}
        return {
            "room_override": shift.override.kind.value,
            "room_override_k": shift.offset_k,
            "room_override_paused": None if shift.paused is None else shift.paused.value,
        }

    def _power_extra(
        self,
        state: OvenbirdState,
        inputs: ControlInputs,
        observed: _Observed,
        power: power_mode.PowerStep,
    ) -> dict[str, StateValue]:
        """Return the pump power entries of the controller state.

        Present with the power-off rule, during ovenbird's own off episode and while the
        pump reports off; absent otherwise, so a configuration without the rule records
        what it did before. ``power_command`` (what became of ovenbird's switch-off
        command) is recorded with the rule or during an episode, so a replay sees it.

        Parameters
        ----------
        state
            Controller state after this tick's tracking.
        inputs
            Controller inputs of this tick (the switch-off command's state).
        observed
            What this tick read from the snapshot (the pump's power).
        power
            The tick's pump power decision (its thresholds).
        """
        cfg = self.config.power
        if cfg is None and not state.power_tracked and observed.pump is not False:
            return {}
        command = inputs.power_command
        extra: dict[str, StateValue] = {
            "pump_power": power_mode.pump_power(state, observed.pump, command).value,
        }
        if cfg is not None or state.power_owner is not None:
            extra["power_command"] = command.value
        if cfg is not None:
            extra |= {
                "power_mode": cfg.mode.value,
                "power_off_c": power.off_c,
                "power_on_c": power.on_c,
            }
        return extra

    def _summer_extra(self, tick: _Tick) -> dict[str, StateValue]:
        """Return the summer switch's entries of the controller state (none without it)."""
        sc = self.config.summer
        if sc is None:
            return {}
        return {
            "summer_state": "active" if tick.summer else "inactive",
            "summer_off_c": sc.off_c,
            "summer_on_c": sc.on_c,
            "summer_mean_tau_s": sc.mean_tau_s,
        }

    def _summer_sentence(self, state: OvenbirdState, tick: _Tick, total: _Sum) -> str | None:
        """Return the first sentence of the decision note while the summer switch is on."""
        sc = self.config.summer
        if sc is None or not tick.summer or state.summer_mean_c is None:
            return None
        return (
            f"Summer switch: slow outside mean {state.summer_mean_c:.1f} °C above "
            f"{sc.off_c:g} °C, so no space heating is requested: the curve's "
            f"{total.curve_sp:.1f} °C goes down to the safety minimum {total.bounds.low:.1f} °C, "
            f"room PI paused with the integrator held at {signed(state.integral_k)} K"
        )

    def _quiet_allowed(self, state: OvenbirdState, observed: _Observed) -> bool:
        """Whether quiet mode around a start may apply: warm enough and no hot-water run."""
        qs = self.config.quiet_start
        if qs is None or observed.dhw is True:
            return False
        outside = state.outside_filtered
        return outside is not None and outside >= qs.min_outside_c

    def _quiet_window(
        self, state: OvenbirdState, inputs: ControlInputs, observed: _Observed
    ) -> bool:
        """Whether the tick lies in the quiet window after a compressor start."""
        qs = self.config.quiet_start
        started = state.run_started_at
        if qs is None or state.running is not True or started is None:
            return False
        in_window = inputs.now.monotonic - started < qs.duration_s
        return in_window and self._quiet_allowed(state, observed)

    def _quiet_armed(self, state: OvenbirdState, observed: _Observed) -> bool:
        """Whether the start level is requested ahead of the next start (compressor off)."""
        qs = self.config.quiet_start
        if qs is None or not qs.arm_before_start or state.running is not False:
            return False
        return self._quiet_allowed(state, observed)

    def _quiet(
        self,
        state: OvenbirdState,
        inputs: ControlInputs,
        observed: _Observed,
        schedule: ScheduleStep | None = None,
    ) -> tuple[int | None, ReasonCode]:
        """Return the desired quiet level and its reason (``None``: no quiet intent).

        The scheduled level (the stricter, higher one of the quiet windows and a ``quiet``
        entry of the time schedule in effect), or within the window after a compressor
        start (and, when armed, while the compressor is off) the quieter of it and the
        start level; during a defrost the previous level is kept, or with ``defrost``
        ``default_level`` the scheduled level is asked for.

        Parameters
        ----------
        state
            Controller state after this tick's tracking.
        inputs
            Controller inputs of this tick (its wall-clock time).
        observed
            What this tick read from the snapshot (compressor, defrost, DHW).
        schedule
            The time schedule at this tick (``None``: none).
        """
        cfg = self.config
        scheduled = cfg.quiet.level_at(inputs.now.wall) if cfg.quiet is not None else None
        entry_level = None if schedule is None else schedule.quiet_level
        if entry_level is not None:
            scheduled = max(scheduled or 0, entry_level)
        qs = cfg.quiet_start
        if qs is None:
            return scheduled, ReasonCode.QUIET_SCHEDULE
        base = scheduled or 0
        around_start = self._quiet_window(state, inputs, observed) or self._quiet_armed(
            state, observed
        )
        level = max(base, qs.level) if around_start else base
        if observed.defrost is True and qs.defrost is QuietDefrost.DEFAULT_LEVEL:
            level = base
        elif observed.defrost is True and state.quiet_level is not None:
            level = state.quiet_level
        return level, ReasonCode.QUIET_START if level > base else ReasonCode.QUIET_SCHEDULE

    def crosscheck_threshold_k(self, stove: bool) -> float:
        """Disagreement at which the cross-check starts its timer (wider in stove mode)."""
        threshold = self.config.room.crosscheck_threshold_k
        sc = self.config.stove
        return threshold + sc.crosscheck_allow_k if stove and sc is not None else threshold

    def _crosscheck(
        self,
        state: OvenbirdState,
        room: RoomInput | None,
        snapshot: Snapshot,
        now: float,
        dt: float,
        *,
        stove: bool = False,
    ) -> _Check:
        """Advance the plausibility cross-check (see the module docstring).

        A latched verdict ends only when the room value has changed and agrees with
        the cross-check again (a sensor that fails high but keeps reporting stays
        flagged). In stove mode (``stove``: an episode was active at the previous
        tick) the threshold is widened by the stove's ``crosscheck_allow_k`` and the
        offset is not learned.

        Parameters
        ----------
        state
            Controller state after this tick's tracking.
        room
            Trusted room value, ``None`` when unusable.
        snapshot
            Current signal snapshot.
        now
            Monotonic time of this tick, in s.
        dt
            Time since the previous tick, in s.
        stove
            A wood-stove episode was active at the previous tick.
        """
        rc = self.config.room
        if rc.crosscheck is None:
            return _Check(state.crosscheck_offset_k, None, True)
        other = _fresh_number(snapshot.get(rc.crosscheck))
        offset, since = state.crosscheck_offset_k, state.crosscheck_since
        latched = state.crosscheck_latched
        agree = rc.crosscheck_threshold_k - CROSSCHECK_HYSTERESIS_K
        deviation: float | None = None
        if room is not None and other is not None and offset is not None:
            deviation = other - room.value - offset
        agreed = deviation is not None and abs(deviation) < agree
        if latched is not None and room is not None and room.value != latched and agreed:
            latched, since = None, None
        threshold = self.crosscheck_threshold_k(stove)
        if room is not None and other is not None:
            diff = other - room.value
            if offset is None:
                offset = diff
            deviation = diff - offset
            if latched is None and abs(deviation) > threshold:
                since = now if since is None else since
            elif latched is None and abs(deviation) < threshold - CROSSCHECK_HYSTERESIS_K:
                since = None
                held = room.held_s
                if not stove and held is not None and held < CROSSCHECK_LEARN_HELD_S:
                    offset += (diff - offset) * min(1.0, dt / rc.crosscheck_tau_s)
        sustained = since is not None and now - since >= rc.crosscheck_sustain_s
        if sustained and latched is None and room is not None:
            latched = room.value
        plausible = latched is None and not sustained
        return _Check(offset, since, plausible, deviation, latched)

    def _room_extra(
        self,
        room: RoomInput | None,
        authority: float,
        check: _Check,
        implausible: bool,
        stove: bool = False,
    ) -> dict[str, StateValue]:
        """Return the room-related flat controller-state entries of the record.

        Parameters
        ----------
        room
            Trusted room value, ``None`` when unusable.
        authority
            Feedback authority of the room value, 0 to 1.
        check
            Outcome of the plausibility cross-check.
        implausible
            The room value failed the plausibility cross-check.
        stove
            A wood-stove episode is active.
        """
        if room is None:
            return {}
        checked = self.config.room.crosscheck is not None
        return {
            "room_profile": room.profile.value,
            "room_quantum_k": room.quantum_k,
            "room_held_s": room.held_s,
            "room_alive_s": room.alive_s,
            "room_alive_by": room.alive_by,
            "room_authority": authority,
            "room_plausible": check.plausible if checked else None,
            "room_crosscheck_deviation_k": check.deviation,
            "room_crosscheck_threshold_k": self.crosscheck_threshold_k(stove) if checked else None,
        }

    def _pump_duty(
        self, state: OvenbirdState, inputs: ControlInputs, observed: _Observed
    ) -> tuple[int | None, ReasonCode | None]:
        """Return the desired max pump duty and its reason (no reason: no intent).

        During a defrost the pump drives its own duty and ignores the setting, so
        nothing is asked and the desired duty is kept for after the defrost. While
        the compressor runs or a DHW run is active the heat duty applies (a higher
        reported value is kept); the idle duty once the compressor has been stopped
        for ``idle_delay_s``.
        """
        pd = self.config.pump_duty
        if pd is None:
            return None, None
        if observed.defrost is True:
            return state.pump_duty, None
        if observed.running is True or observed.dhw is True:
            reported = _fresh_int(inputs.actual.max_pump_duty)
            kept = max(pd.heat, state.pump_duty or 0, reported or 0)
            return kept, ReasonCode.PUMP_DUTY_HEAT
        since_stop = None if state.stopped_at is None else inputs.now.monotonic - state.stopped_at
        if since_stop is None or since_stop >= pd.idle_delay_s:
            return pd.idle, ReasonCode.PUMP_DUTY_IDLE
        return (state.pump_duty if state.pump_duty is not None else pd.heat), (
            ReasonCode.PUMP_DUTY_HEAT
        )
