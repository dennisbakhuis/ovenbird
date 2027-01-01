"""From the continuous ``pre_round`` to the issued integer setpoint (pipeline stages 5-6).

Stage 5 keeps the issued setpoint through rounding hysteresis, deadband, dwell and the
no-decrease rule of defrost and DHW, and (with the floor-stop rule, :func:`floor_stop`)
holds a decrease at a compressor frequency floor that would stop the compressor unless
it is a deliberate stop. Stage 6 applies the hard constraints that bypass it: the
cycling floor inside the minimum-run window and the safety envelope on the integer
value, which always has the last word.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from ovenbird_core.control.config import (
    CyclingConfig,
    FloorStopMode,
    OvenbirdConfig,
    SetpointStageConfig,
)
from ovenbird_core.control.safety import EPSILON, SafetyBounds
from ovenbird_core.control.state import RampPhase
from ovenbird_core.pumpmodel import FrequencyRegime

FLOOR_NAMES = {FrequencyRegime.MILD_FLOOR: "mild", FrequencyRegime.COLD_FLOOR: "cold"}


@dataclass(frozen=True, slots=True)
class Stages:
    """The integer candidate after stage 5 and what kept it (``None``: nothing)."""

    candidate: int
    binding: str | None


def round_half_up(value: float) -> int:
    """Round to the nearest integer, halves upwards (independent of parity)."""
    return math.floor(value + 0.5)


def dwell_time(
    cfg: OvenbirdConfig,
    phase: RampPhase,
    cap: float | None,
    before: RampPhase,
    before_cap: float | None,
    *,
    stopped: bool = False,
) -> float:
    """Return the dwell time before a change: shorter while a start ramp caps.

    The ramp's first cap and a compressor stop under the cap (which undoes the ramp)
    have no dwell; settling before the first cap has the normal one.

    Parameters
    ----------
    cfg
        Controller configuration.
    phase
        Ramp phase after this tick.
    cap
        Ramp cap after this tick, in °C, or ``None``.
    before
        Ramp phase at the start of this tick.
    before_cap
        Ramp cap at the start of this tick, in °C, or ``None``.
    stopped
        The compressor stopped this tick while the ramp capped the setpoint.
    """
    if stopped:
        return 0.0
    capping = phase is not RampPhase.IDLE and cap is not None
    ramping = capping or (before is not RampPhase.IDLE and before_cap is not None)
    if capping and before_cap is None:
        return 0.0
    return cfg.stages.ramp_dwell_s if ramping else cfg.stages.dwell_s


def soften(
    stages: SetpointStageConfig,
    pre_round: float,
    reference: int | None,
    last_change_at: float | None,
    now: float,
    dwell: float,
    defrost: bool,
    dhw: bool,
    manual: bool,
    *,
    release: bool = False,
) -> Stages:
    """Return the integer candidate after rounding hysteresis, deadband and dwell.

    Parameters
    ----------
    stages
        Rounding, deadband and dwell settings.
    pre_round
        Continuous safety-clamped setpoint, in °C.
    reference
        Setpoint currently in force, in °C, if known.
    last_change_at
        Monotonic time of the last setpoint change, in s.
    now
        Monotonic time of this tick, in s.
    dwell
        Minimum time between changes, in s.
    defrost
        The heat pump is defrosting.
    dhw
        The heat pump is making domestic hot water.
    manual
        A manual setpoint is active, so nothing is softened.
    release
        The late raise's stepped release binds: its 1 K step has no deadband (a deadband
        above 1 K would hold every step and drop all at once at the end).
    """
    rounded = round_half_up(pre_round)
    if reference is None or manual:
        return Stages(rounded, None)
    distance = abs(pre_round - reference)
    if distance <= 0.5 + stages.rounding_hysteresis_k:
        return Stages(reference, "rounding" if rounded != reference else None)
    if distance < stages.deadband_k and not release:
        return Stages(reference, "deadband")
    if rounded < reference and (defrost or dhw):
        return Stages(reference, "defrost_hold" if defrost else "dhw_hold")
    if last_change_at is not None and now - last_change_at < dwell:
        return Stages(reference, "dwell")
    return Stages(rounded, None)


@dataclass(frozen=True, slots=True)
class FloorStop:
    """A decrease at a frequency floor that meets the pump's stop rule, and its verdict.

    Parameters
    ----------
    regime
        The floor the compressor runs at.
    hz
        Compressor frequency, in Hz.
    outlet
        Water outlet temperature, in °C.
    reference
        Setpoint currently in force, in °C.
    candidate
        The lower setpoint stage 5 would issue, in °C.
    pre_round
        Continuous safety-clamped setpoint, in °C.
    room_k
        Room minus its target, in K (``None`` without a room value the feedback uses).
    slope_k_per_h
        Room slope of the trend term, in K/h (``None`` while the term is off or frozen).
    drop
        The continuous setpoint lies at least ``floor_stop_k`` below ``reference``.
    allowed
        The stop is deliberate: ``drop``, or the room above its target and not falling.
    """

    regime: FrequencyRegime
    hz: float
    outlet: float
    reference: int
    candidate: int
    pre_round: float
    room_k: float | None
    slope_k_per_h: float | None
    drop: bool
    allowed: bool

    def apply(self, mode: FloorStopMode) -> Stages | None:
        """Return the stage-5 result under ``mode`` (``None``: unchanged, as in ``shadow``)."""
        if mode is not FloorStopMode.ON:
            return None
        if self.allowed:
            return Stages(self.candidate, "deliberate_stop")
        return Stages(self.reference, "floor_hold")

    def entry(self, mode: FloorStopMode) -> str:
        """Return the record's ``floor_stop`` entry: ``stop``, ``hold`` or ``would_*`` in shadow."""
        verdict = "stop" if self.allowed else "hold"
        return verdict if mode is FloorStopMode.ON else f"would_{verdict}"

    def _room_text(self) -> str:
        """Return the room part of the clause, e.g. ``room +0.25 K, rising``."""
        if self.room_k is None:
            return "no room value"
        text = f"room {self.room_k + 0.0:+.2f} K"
        if self.slope_k_per_h is None:
            return f"{text}, no room trend"
        if self.slope_k_per_h > 0.0:
            return f"{text}, rising"
        return f"{text}, falling" if self.slope_k_per_h < 0.0 else f"{text}, steady"

    def clause(self, mode: FloorStopMode) -> str:
        """Return the note's clause, e.g. ``lowering to 30 stops the compressor (...): ...``."""
        floor = f"{self.hz:g} Hz {FLOOR_NAMES[self.regime]} floor, outlet {self.outlet:g} °C"
        if self.allowed and self.drop:
            why = f"{self.reference - self.pre_round:.1f} K below {self.reference} °C"
        else:
            why = self._room_text()
        verb = "stops" if self.allowed else "would stop"
        text = f"lowering to {self.candidate} °C {verb} the compressor ({floor}): {why}"
        if mode is FloorStopMode.SHADOW:
            return f"floor stop (shadow) would {'allow' if self.allowed else 'hold'}: {text}"
        return text if self.allowed else f"{text}; held"


def floor_stop(
    cc: CyclingConfig,
    stages: Stages,
    *,
    regime: FrequencyRegime | None,
    hz: float | None,
    outlet: float,
    pre_round: float,
    reference: int | None,
    manual: bool,
    room_k: float | None,
    slope_k_per_h: float | None,
    paused: bool = False,
) -> FloorStop | None:
    """Return the floor-stop check of a decrease that would stop the compressor, if any.

    At a frequency floor the pump cannot modulate down, so the outlet does not follow a
    lower setpoint: one the outlet already exceeds by ``stop_delta_k - margin_k`` (the
    cycling floor's margin for the outlet's jitter, its 0.25 K steps and its drift over
    the rule's three minutes) stops the compressor. Holding costs nothing when the
    current setpoint meets the rule as well (the pump stops on its own then), so that
    case is held too. That stop is deliberate when the continuous setpoint lies
    at least ``floor_stop_k`` below the current setpoint (a real decrease, not one by
    rounding), or when the room is above its target and the trend term sees it rising
    or steady; without a working trend term only the first case counts.

    Parameters
    ----------
    cc
        Cycling settings (mode, stop rule, ``floor_stop_k``).
    stages
        The stage-5 candidate and its binding.
    regime
        The compressor's frequency regime this tick.
    hz
        Fresh compressor frequency, in Hz.
    outlet
        Water outlet temperature, in °C.
    pre_round
        Continuous safety-clamped setpoint, in °C.
    reference
        Setpoint currently in force, in °C, if known.
    manual
        A manual setpoint is active (never checked).
    room_k
        Room minus its target, in K, ``None`` without a room value.
    slope_k_per_h
        Room slope of the trend term, in K/h, ``None`` while it is off or frozen.
    paused
        A wood-stove episode or its tail, or the summer switch, acts this tick (never
        checked: their setpoint steps are their own, not a floor stop).

    Returns
    -------
    FloorStop | None
        ``None`` while the rule is off or paused, nothing decreases, the compressor is
        not at a floor, or the decrease would not meet the stop rule.
    """
    if not cc.floor_stop_on or manual or paused or reference is None:
        return None
    if stages.binding is not None:
        return None
    if regime is None or not regime.at_floor or hz is None:
        return None
    candidate = stages.candidate
    if candidate >= reference:
        return None
    if outlet < candidate + cc.stop_delta_k - cc.margin_k - EPSILON:
        return None
    drop = pre_round <= reference - cc.floor_stop_k + EPSILON
    warm = room_k is not None and room_k > 0.0
    rising = slope_k_per_h is not None and slope_k_per_h >= 0.0
    allowed = drop or (warm and rising)
    return FloorStop(
        regime, hz, outlet, reference, candidate, pre_round, room_k, slope_k_per_h, drop, allowed
    )


def hard_constraints(
    cfg: OvenbirdConfig,
    stages: Stages,
    floor: float | None,
    reference: int | None,
    bounds: SafetyBounds,
    *,
    headroom: bool = True,
) -> tuple[int, str | None, tuple[int, int] | None]:
    """Apply the cycling floor and the integer safety clamp to the stage-5 candidate.

    A decrease inside the minimum-run window must also keep ``decrease_headroom_k``
    above the floor, so outlet jitter cannot flip the setpoint; the late raise's
    stepped release (``headroom`` false) is a floor for its 1 K steps and has none.

    Parameters
    ----------
    cfg
        Controller configuration.
    stages
        Softened candidate setpoint and its binding.
    floor
        Cycling floor in °C, ``None`` outside the minimum-run window.
    reference
        Setpoint currently in force, in °C, if known.
    bounds
        Safety envelope at the current outside temperature.
    headroom
        A decrease keeps ``decrease_headroom_k`` above the floor (not in the release).

    Returns
    -------
    tuple[int, str | None, tuple[int, int] | None]
        The final setpoint, its binding and, when the safety envelope clamped the
        integer value, the value before and after that clamp.
    """
    final, binding = stages.candidate, stages.binding
    if floor is not None:
        cc = cfg.cycling
        floor_int = math.ceil(floor - EPSILON)
        decrease_floor = math.ceil(floor + cc.decrease_headroom_k - EPSILON)
        decrease = reference is not None and final < reference and final < decrease_floor
        if headroom and decrease and reference is not None:
            final, binding = min(reference, decrease_floor), "cycling_floor"
        if final < floor_int:
            final, binding = floor_int, "cycling_floor"
    clamped = bounds.clamp_int(final)
    integer_clamp: tuple[int, int] | None = None
    if clamped != final:
        binding = (bounds.high_source if clamped < final else bounds.low_source).value
        integer_clamp = (final, clamped)
        final = clamped
    return final, binding, integer_clamp
