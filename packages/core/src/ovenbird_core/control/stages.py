"""From the continuous ``pre_round`` to the issued integer setpoint (pipeline stages 5-6).

Stage 5 keeps the issued setpoint through rounding hysteresis, deadband, dwell and the
no-decrease rule of defrost and DHW. Stage 6 applies the hard constraints that bypass
it: the cycling floor inside the minimum-run window and the safety envelope on the
integer value, which always has the last word.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from ovenbird_core.control.config import OvenbirdConfig, SetpointStageConfig
from ovenbird_core.control.safety import EPSILON, SafetyBounds
from ovenbird_core.control.state import RampPhase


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
    """
    rounded = round_half_up(pre_round)
    if reference is None or manual:
        return Stages(rounded, None)
    distance = abs(pre_round - reference)
    if distance <= 0.5 + stages.rounding_hysteresis_k:
        return Stages(reference, "rounding" if rounded != reference else None)
    if distance < stages.deadband_k:
        return Stages(reference, "deadband")
    if rounded < reference and (defrost or dhw):
        return Stages(reference, "defrost_hold" if defrost else "dhw_hold")
    if last_change_at is not None and now - last_change_at < dwell:
        return Stages(reference, "dwell")
    return Stages(rounded, None)


def hard_constraints(
    cfg: OvenbirdConfig,
    stages: Stages,
    floor: float | None,
    reference: int | None,
    bounds: SafetyBounds,
) -> tuple[int, str | None, tuple[int, int] | None]:
    """Apply the cycling floor and the integer safety clamp to the stage-5 candidate.

    A decrease inside the minimum-run window must also keep ``decrease_headroom_k``
    above the floor, so outlet jitter cannot flip the setpoint.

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
        if reference is not None and final < reference and final < decrease_floor:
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
