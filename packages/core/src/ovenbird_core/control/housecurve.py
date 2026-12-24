"""The house curve: the water temperature the house needs, from its learned balance.

Pure and steady state. Learned figures describe the house and its floor: the heat loss
``H`` per kelvin between the room target and the outside, the free gains ``G`` (people,
appliances; optionally the sun as ``a`` per W/m² of irradiance) and the floor's emitter
``K`` (heat per kelvin of mean water above the room). The floor is fed through the
supply, not the mean water, so the emitter seen from the supply setpoint is lower by the
flow's own temperature drop: ``K_s = K / (1 + K / (2 W))`` with the flow's heat capacity
``W = flow x c_p``. ovenbird sets its own pump duty, so ``W`` comes from the live flow
(filtered over compressor runs, clamped to the calibrated flow range; the calibration's
reference flow until one was seen), not from the history. A cycling calibration adds
what the fitted emitter misses at low load, when the pump cycles: ``c_full`` at and above
``Q_full`` of heat, rising linearly to ``c_full + c_cycle`` at no load (the hinge)::

    Q     = max(0, H x (target - T_eff) - G - (use_sun ? a x sun : 0))
    water = target + Q / K_s + c_full + c_cycle x max(0, 1 - Q / Q_full)

The result is clamped to the configured curve ± ``max_deviation_k`` at both outside
temperatures it can be read at: ``T_eff`` and the filtered measured one the configured
curve (and the owner) uses. The band is the intersection of the two, so the house curve
never sits further than ``max_deviation_k`` from the configured curve shown next to it;
when the two bands do not overlap, the measured one holds (:class:`HouseCurveClamp`,
:class:`ClampBasis`). The safety limits stay with the safety stage. ``T_eff`` is the
forecast-effective outside temperature
(:func:`~ovenbird_core.control.forecast.effective_outside`) while the forecast lead is on,
otherwise the curve's filtered outside temperature.

**Target steps.** The house curve follows the room target the room PI works on, but a
step in it (a schedule set-back, a manual target) would move the water by about
``1 + H / K_s`` (≈ 1.6) times the step at once, on top of the PI's own proportional
answer. The target the house curve uses therefore moves towards the target in effect
by at most ``target_rate_k_per_h`` (1 K/h by default: about 1.6 K of water per hour,
0.4 K per 15 min dwell, below the deadband), so the house curve's share of a step
arrives over hours, as the floor needs anyway; the PI answers the step at once. When
the room PI loses or regains its room value, the room-target offsets move between the
target and the curve's slope (the schedule, the day shift and a manual target then
shift the curve), so the target is taken as it is on that tick, never ramped.

**Modes** (:class:`HouseCurveMode`): ``off`` computes nothing; ``advise`` computes and
records it next to every decision without any effect; ``on`` with valid approved
parameters replaces the ``curve`` term's value. Without approved parameters, with
invalid ones or with weather-dependent control off the configured curve stays, and the
record says why (:class:`HouseCurveFallback`).

**Room PI** (:func:`room_pi`): while the house curve drives the curve term, the room
PI's integrator is clamped to ``integral_limit_k`` (at most the feedback clamp) instead
of the feedback's own integral limit: the house curve carries the steady part, so the
integral only trims.

One implementation serves the controller (:func:`house_curve_step`) and every curve
over outside temperatures (:func:`house_curve_series`), so the API's tables and
forecasts cannot disagree with a decision.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from functools import lru_cache
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from ovenbird_core.control.config import OvenbirdConfig, RoomFeedbackConfig

__all__ = [
    "C_RANGE_K",
    "FALLBACK_TEXT",
    "FLOW_MAX_STEP_S",
    "FLOW_RANGE_LPM",
    "FLOW_TAU_S",
    "G_RANGE_W",
    "H_RANGE_W_PER_K",
    "K_RANGE_W_PER_K",
    "PARAMETER_RANGES",
    "Q_FULL_RANGE_W",
    "SUN_RANGE_W_PER_WM2",
    "WATER_J_PER_L_K",
    "ClampBasis",
    "FlowSource",
    "HouseCurveClamp",
    "HouseCurveFallback",
    "HouseCurveMode",
    "HouseCurveParams",
    "HouseCurveResult",
    "HouseCurveStep",
    "clamp_band",
    "config_fallback",
    "effective_emitter",
    "flow_capacity",
    "house_curve",
    "house_curve_active",
    "house_curve_entries",
    "house_curve_series",
    "house_curve_step",
    "params_issue",
    "ramp_target",
    "room_pi",
    "track_flow",
]

H_RANGE_W_PER_K: Final = (20.0, 2000.0)
G_RANGE_W: Final = (-2000.0, 5000.0)
K_RANGE_W_PER_K: Final = (50.0, 5000.0)
FLOW_RANGE_LPM: Final = (3.0, 60.0)
C_RANGE_K: Final = (-5.0, 10.0)
Q_FULL_RANGE_W: Final = (500.0, 20000.0)
SUN_RANGE_W_PER_WM2: Final = (0.0, 100.0)
PARAMETER_RANGES: Final[dict[str, tuple[float, float]]] = {
    "h_w_per_k": H_RANGE_W_PER_K,
    "g_w": G_RANGE_W,
    "k_w_per_k": K_RANGE_W_PER_K,
    "flow_lpm": FLOW_RANGE_LPM,
    "c_full_k": C_RANGE_K,
    "c_cycle_k": C_RANGE_K,
    "q_full_w": Q_FULL_RANGE_W,
    "sun_w_per_wm2": SUN_RANGE_W_PER_WM2,
}
"""The accepted range of each parameter (inclusive), the settings' bounds as well."""

WATER_J_PER_L_K: Final = 4186.0
"""Heat capacity of a litre of water, J/K (1 kg/l)."""
FLOW_TAU_S: Final = 3600.0
"""Time constant of the live flow filter, in seconds of compressor run."""
FLOW_MAX_STEP_S: Final = 300.0
"""Longest interval one flow sample is weighed for (the filter counts run time only)."""
SECONDS_PER_MINUTE: Final = 60.0
SECONDS_PER_HOUR: Final = 3600.0


class HouseCurveMode(StrEnum):
    """What the house curve does."""

    OFF = "off"
    ADVISE = "advise"
    ON = "on"


class HouseCurveFallback(StrEnum):
    """Why the configured curve stays (the house curve is not used)."""

    NO_PARAMETERS = "no_params"
    INVALID_PARAMETERS = "invalid_params"
    FIXED_WATER = "fixed_water"
    NO_TARGET = "no_target"
    NO_OUTSIDE = "no_outside"


FALLBACK_TEXT: Final = {
    HouseCurveFallback.NO_PARAMETERS: "no approved parameters",
    HouseCurveFallback.INVALID_PARAMETERS: "parameters out of range",
    HouseCurveFallback.FIXED_WATER: "weather-dependent control is off",
    HouseCurveFallback.NO_TARGET: "room target unknown",
    HouseCurveFallback.NO_OUTSIDE: "outside temperature unknown",
}


class HouseCurveClamp(StrEnum):
    """Which side of the configured curve ± ``max_deviation_k`` limited the house curve."""

    DEVIATION_LOW = "deviation_low"
    DEVIATION_HIGH = "deviation_high"


class ClampBasis(StrEnum):
    """Which outside temperature's configured curve gave the bound that limited the value."""

    EFFECTIVE = "effective"
    MEASURED = "measured"


def clamp_band(
    configured_c: float, measured_configured_c: float | None, max_deviation_k: float
) -> tuple[float, float, ClampBasis, ClampBasis]:
    """Return the deviation band and which configured curve gives each of its bounds.

    The band is the intersection of ``configured_c ± max_deviation_k`` (at ``T_eff``) and
    ``measured_configured_c ± max_deviation_k`` (at the filtered measured outside
    temperature). A bound both give is the measured one's; when the two bands do not
    overlap, the measured band holds.

    Parameters
    ----------
    configured_c
        The configured curve at ``T_eff``, °C.
    measured_configured_c
        The configured curve at the filtered measured outside temperature, °C (``None``:
        the same as ``configured_c``).
    max_deviation_k
        Largest distance from the configured curve, K.

    Returns
    -------
    tuple
        ``(low, high, low_basis, high_basis)``.
    """
    measured = configured_c if measured_configured_c is None else measured_configured_c
    low_m, high_m = measured - max_deviation_k, measured + max_deviation_k
    low_e, high_e = configured_c - max_deviation_k, configured_c + max_deviation_k
    low, high = max(low_e, low_m), min(high_e, high_m)
    if low > high:
        return low_m, high_m, ClampBasis.MEASURED, ClampBasis.MEASURED
    low_basis = ClampBasis.EFFECTIVE if low_e > low_m else ClampBasis.MEASURED
    high_basis = ClampBasis.EFFECTIVE if high_e < high_m else ClampBasis.MEASURED
    return low, high, low_basis, high_basis


class FlowSource(StrEnum):
    """Where the flow of the emitter's temperature drop came from."""

    LIVE = "live"
    REFERENCE = "reference"


def flow_capacity(flow_lpm: float) -> float:
    """Return the heat capacity of a water flow, W/K (``W = flow x c_p``)."""
    return flow_lpm / SECONDS_PER_MINUTE * WATER_J_PER_L_K


def effective_emitter(k_w_per_k: float, flow_lpm: float) -> float:
    """Return the emitter seen from the supply, ``K_s = K / (1 + K / (2 W))``, W/K.

    Parameters
    ----------
    k_w_per_k
        Emitter: heat per kelvin of mean water above the room, W/K.
    flow_lpm
        Water flow, l/min (positive).
    """
    return k_w_per_k / (1.0 + k_w_per_k / (2.0 * flow_capacity(flow_lpm)))


@dataclass(frozen=True, slots=True)
class HouseCurveParams:
    """The parameters of the house curve.

    Parameters
    ----------
    h_w_per_k
        Heat loss per kelvin between the room target and the outside, W/K.
    g_w
        Free gains, W (heat the house gets without the heating).
    k_w_per_k
        Emitter of the floor, W per K of mean water above the room.
    flow_lpm
        Water flow the emitter's temperature drop is computed at, l/min.
    c_full_k
        Cycling calibration at and above ``q_full_w``, K.
    c_cycle_k
        Extra calibration at no load (linear to 0 at ``q_full_w``), K.
    q_full_w
        Heat from which the pump no longer cycles, W.
    sun_w_per_wm2
        Gain per W/m² of irradiance, W (used with ``use_sun`` only).
    use_sun
        Take the sun's gain off the heat loss.
    """

    h_w_per_k: float
    g_w: float
    k_w_per_k: float
    flow_lpm: float
    c_full_k: float
    c_cycle_k: float
    q_full_w: float
    sun_w_per_wm2: float = 0.0
    use_sun: bool = False

    @property
    def w_per_k(self) -> float:
        """Heat capacity of the flow, W/K."""
        return flow_capacity(self.flow_lpm)

    @property
    def k_s_w_per_k(self) -> float:
        """The emitter seen from the supply at the flow, W/K."""
        return effective_emitter(self.k_w_per_k, self.flow_lpm)


def params_issue(params: HouseCurveParams) -> str | None:
    """Return why ``params`` cannot drive the house curve, ``None`` when they can.

    Every parameter must be a finite number inside :data:`PARAMETER_RANGES` (the sun
    coefficient too, used or not).

    Parameters
    ----------
    params
        The parameters to check.

    Returns
    -------
    str or None
        The first violated rule (``"h_w_per_k 3000 outside [20, 2000]"``), ``None`` when
        every rule holds.
    """
    for name, (low, high) in PARAMETER_RANGES.items():
        value = getattr(params, name)
        if isinstance(value, bool) or not isinstance(value, int | float):
            return f"{name} is not a number"
        if not math.isfinite(value):
            return f"{name} is not finite"
        if not low <= value <= high:
            return f"{name} {value:g} outside [{low:g}, {high:g}]"
    return None


@dataclass(frozen=True, slots=True)
class HouseCurveResult:
    """The house curve at one target and outside temperature.

    Parameters
    ----------
    target_c
        Room target, °C.
    outside_c
        The outside temperature it was computed at (``T_eff``), °C.
    sun_wm2
        Irradiance given (``None``: none), W/m².
    q_w
        Heat the house needs, W (``Q``, never negative).
    sun_w
        Gain of the sun taken off the loss, W (0 without ``use_sun`` or irradiance).
    flow_lpm
        Water flow of the emitter's temperature drop, l/min.
    w_per_k
        Heat capacity of that flow, W/K.
    k_s_w_per_k
        The emitter seen from the supply, W/K.
    floor_k
        Water above the target the floor needs to deliver ``Q``, K (``Q / K_s``).
    cycling_k
        The cycling calibration at ``Q``, K.
    water_c
        The house curve before the deviation clamp, °C.
    configured_c
        The configured curve at the same outside temperature, °C.
    clamp
        Which side of the configured curve ± ``max_deviation_k`` limited it, if any.
    value_c
        The house curve after the deviation clamp, °C (the safety stage follows).
    measured_configured_c
        The configured curve at the filtered measured outside temperature, °C (``None``:
        not given, the band is the one at ``outside_c`` alone).
    clamp_basis
        Which configured curve gave the bound that limited the value (``None``: no clamp).
    """

    target_c: float
    outside_c: float
    sun_wm2: float | None
    q_w: float
    sun_w: float
    flow_lpm: float
    w_per_k: float
    k_s_w_per_k: float
    floor_k: float
    cycling_k: float
    water_c: float
    configured_c: float
    clamp: HouseCurveClamp | None
    value_c: float
    measured_configured_c: float | None = None
    clamp_basis: ClampBasis | None = None


def _finite(name: str, value: float) -> None:
    """Raise ``ValueError`` unless ``value`` is a finite number."""
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite, got {value!r}")


def house_curve(
    params: HouseCurveParams,
    target_c: float,
    t_eff_c: float,
    sun_wm2: float | None,
    configured_c: float,
    *,
    max_deviation_k: float,
    measured_configured_c: float | None = None,
) -> HouseCurveResult:
    """Return the house curve at one room target and outside temperature.

    Parameters
    ----------
    params
        Valid parameters (see :func:`params_issue`); ``flow_lpm`` is the flow to use.
    target_c
        Room target, °C.
    t_eff_c
        Outside temperature (the forecast-effective one, or the filtered measured one), °C.
    sun_wm2
        Irradiance over the lead window, W/m² (``None``: none; only used with
        ``params.use_sun``).
    configured_c
        The configured curve at ``t_eff_c``, °C (the centre of the deviation clamp).
    max_deviation_k
        Largest distance from the configured curve, K (non-negative).
    measured_configured_c
        The configured curve at the filtered measured outside temperature, °C: the band
        is the intersection of both (:func:`clamp_band`); ``None``: ``configured_c`` alone.

    Returns
    -------
    HouseCurveResult
        The parts, the unclamped and the clamped value.

    Raises
    ------
    ValueError
        When the parameters are invalid, an input is not finite or ``max_deviation_k`` is
        negative.
    """
    issue = params_issue(params)
    if issue is not None:
        raise ValueError(f"invalid house-curve parameters: {issue}")
    for name, value in (
        ("target_c", target_c),
        ("t_eff_c", t_eff_c),
        ("configured_c", configured_c),
        ("max_deviation_k", max_deviation_k),
    ):
        _finite(name, value)
    if max_deviation_k < 0.0:
        raise ValueError("max_deviation_k must be non-negative")
    if sun_wm2 is not None:
        _finite("sun_wm2", sun_wm2)
    if measured_configured_c is not None:
        _finite("measured_configured_c", measured_configured_c)
    sun = sun_wm2 if params.use_sun and sun_wm2 is not None and sun_wm2 > 0.0 else 0.0
    sun_w = params.sun_w_per_wm2 * sun
    q_w = max(0.0, params.h_w_per_k * (target_c - t_eff_c) - params.g_w - sun_w)
    k_s = params.k_s_w_per_k
    floor_k = q_w / k_s
    cycling_k = params.c_full_k + params.c_cycle_k * max(0.0, 1.0 - q_w / params.q_full_w)
    water_c = target_c + floor_k + cycling_k
    low, high, low_basis, high_basis = clamp_band(
        configured_c, measured_configured_c, max_deviation_k
    )
    clamp: HouseCurveClamp | None = None
    basis: ClampBasis | None = None
    value_c = water_c
    if water_c < low:
        clamp, basis, value_c = HouseCurveClamp.DEVIATION_LOW, low_basis, low
    elif water_c > high:
        clamp, basis, value_c = HouseCurveClamp.DEVIATION_HIGH, high_basis, high
    return HouseCurveResult(
        target_c=target_c,
        outside_c=t_eff_c,
        sun_wm2=sun_wm2,
        q_w=q_w,
        sun_w=sun_w,
        flow_lpm=params.flow_lpm,
        w_per_k=params.w_per_k,
        k_s_w_per_k=k_s,
        floor_k=floor_k,
        cycling_k=cycling_k,
        water_c=water_c,
        configured_c=configured_c,
        clamp=clamp,
        value_c=value_c,
        measured_configured_c=measured_configured_c,
        clamp_basis=basis,
    )


def house_curve_series(
    params: HouseCurveParams,
    target_c: float,
    outside_c: Sequence[float],
    configured: Callable[[float], float],
    *,
    max_deviation_k: float,
    sun_wm2: float | Sequence[float | None] | None = None,
    measured_c: Sequence[float | None] | None = None,
) -> tuple[HouseCurveResult, ...]:
    """Return the house curve over a series of outside temperatures (a table, a forecast).

    The same :func:`house_curve` per point, so a curve drawn over outside temperatures
    and a forecast per hour give exactly what a decision would.

    Parameters
    ----------
    params
        Valid parameters (``flow_lpm``: the flow to draw it at, e.g. the last recorded
        ``house_curve_flow_lpm``).
    target_c
        Room target, °C.
    outside_c
        Outside temperatures, °C (e.g. ``range(-10, 21)``, or the effective outside
        temperature per forecast hour).
    configured
        The configured curve as a function of the outside temperature (e.g.
        ``OvenbirdConfig.base_water``).
    max_deviation_k
        Largest distance from the configured curve, K.
    sun_wm2
        One irradiance for every point, or one per point (``None``: none).
    measured_c
        The filtered measured outside temperature per point (``None``, or a ``None``
        item: the point's own outside temperature), the second centre of the band.

    Returns
    -------
    tuple of HouseCurveResult
        One result per outside temperature, in order.

    Raises
    ------
    ValueError
        When a per-point irradiance or measured sequence has another length than
        ``outside_c``, or as :func:`house_curve` does.
    """
    points = tuple(outside_c)
    if sun_wm2 is None or isinstance(sun_wm2, int | float):
        suns: tuple[float | None, ...] = (sun_wm2,) * len(points)
    else:
        suns = tuple(sun_wm2)
        if len(suns) != len(points):
            raise ValueError("sun_wm2 needs one value per outside temperature")
    measured: tuple[float | None, ...] = (
        (None,) * len(points) if measured_c is None else tuple(measured_c)
    )
    if len(measured) != len(points):
        raise ValueError("measured_c needs one value per outside temperature")
    return tuple(
        house_curve(
            params,
            target_c,
            outside,
            sun,
            configured(outside),
            max_deviation_k=max_deviation_k,
            measured_configured_c=None if seen is None else configured(seen),
        )
        for outside, sun, seen in zip(points, suns, measured, strict=True)
    )


def track_flow(
    previous: float | None,
    previous_at: float | None,
    sample: float | None,
    now: float,
    *,
    heating: bool,
) -> tuple[float | None, float | None]:
    """Advance the live flow filter (run time only) and return the value and its time.

    Only a positive sample while the compressor heats the loop (no defrost, no hot
    water) counts; otherwise the value is kept. Each sample is weighed for at most
    :data:`FLOW_MAX_STEP_S`, so the time between runs does not count.

    Parameters
    ----------
    previous, previous_at
        The filtered flow (l/min) and the monotonic time of its last sample.
    sample
        This tick's ``Pump_Flow``, l/min (``None``: unknown).
    now
        Monotonic time of this tick, s.
    heating
        The compressor runs for the heating loop.
    """
    if not heating or sample is None or not math.isfinite(sample) or sample <= 0.0:
        return previous, previous_at
    if previous is None or previous_at is None:
        return sample, now
    step = min(max(0.0, now - previous_at), FLOW_MAX_STEP_S)
    weight = 1.0 - math.exp(-step / FLOW_TAU_S)
    return previous + weight * (sample - previous), now


def ramp_target(
    previous: float | None,
    previous_at: float | None,
    target_c: float,
    now: float,
    rate_k_per_h: float,
) -> float:
    """Return the house curve's target: ``target_c``, reached at ``rate_k_per_h`` at most.

    Parameters
    ----------
    previous, previous_at
        The house curve's target at its last controlled tick and that tick's monotonic
        time (``None``: none yet, the target is taken as it is).
    target_c
        The room target in effect, °C.
    now
        Monotonic time of this tick, s.
    rate_k_per_h
        Largest change per hour, K/h.
    """
    if previous is None or previous_at is None:
        return target_c
    step = rate_k_per_h * max(0.0, now - previous_at) / SECONDS_PER_HOUR
    return min(max(target_c, previous - step), previous + step)


@dataclass(frozen=True, slots=True)
class HouseCurveStep:
    """The house curve of one controlled tick.

    Parameters
    ----------
    mode
        The configured mode (``advise`` or ``on``; nothing is computed while ``off``).
    result
        The house curve (``None`` on a fallback).
    reason
        Why the configured curve stays (``None`` when ``result`` is set).
    target_c
        The room target the house curve used (after its rate limit), °C (``None``:
        unknown).
    room_target_c
        The room target in effect, °C.
    outside_c
        The outside temperature it used, °C (``None``: unknown).
    outside_source
        ``forecast`` (the forecast-effective value) or ``measured`` (the filtered one).
    forecast_issued_ts
        Issue time of the newest stored forecast, unix seconds (``None``: none given).
    sun_wm2
        Irradiance over the lead window (``None``: none).
    flow_lpm
        The flow used (``None``: no flow, a fallback before any).
    flow_source
        ``live`` (the filtered ``Pump_Flow``, clamped) or ``reference`` (the
        calibration's flow, before any live flow was seen).
    candidate_id
        The approved candidate the parameters came from, if known.
    """

    mode: HouseCurveMode
    result: HouseCurveResult | None
    reason: HouseCurveFallback | None
    target_c: float | None
    room_target_c: float | None
    outside_c: float | None
    outside_source: str
    forecast_issued_ts: float | None
    sun_wm2: float | None
    flow_lpm: float | None
    flow_source: FlowSource | None
    candidate_id: str | None

    @property
    def applied(self) -> bool:
        """Whether the house curve replaces the curve term's value this tick."""
        return self.mode is HouseCurveMode.ON and self.result is not None


def _known(value: float | None) -> bool:
    """Whether ``value`` is a finite number."""
    return value is not None and math.isfinite(value)


def config_fallback(config: OvenbirdConfig) -> HouseCurveFallback | None:
    """Return why ``config`` cannot use the house curve at any tick, ``None`` when it can.

    Parameters
    ----------
    config
        Controller configuration.
    """
    if not config.weather_compensation:
        return HouseCurveFallback.FIXED_WATER
    hc = config.house_curve
    params = hc.params()
    if params is None:
        if hc.partial:
            return HouseCurveFallback.INVALID_PARAMETERS
        return HouseCurveFallback.NO_PARAMETERS
    if params_issue(params) is not None:
        return HouseCurveFallback.INVALID_PARAMETERS
    return None


def house_curve_step(
    config: OvenbirdConfig,
    target_c: float | None,
    outside_c: float | None,
    *,
    outside_source: str,
    sun_wm2: float | None = None,
    live_flow_lpm: float | None = None,
    room_target_c: float | None = None,
    forecast_issued_ts: float | None = None,
    measured_c: float | None = None,
) -> HouseCurveStep | None:
    """Return the house curve of a controlled tick (``None`` while the mode is ``off``).

    Parameters
    ----------
    config
        Controller configuration (its ``house_curve`` and configured curve).
    target_c
        The room target the house curve follows (after its rate limit), °C.
    outside_c
        ``T_eff``, °C.
    outside_source
        Where ``outside_c`` came from (``forecast`` or ``measured``).
    sun_wm2
        Irradiance over the lead window, W/m² (``None``: none).
    live_flow_lpm
        The filtered live flow, l/min (``None``: none seen; the reference flow is used).
    room_target_c
        The room target in effect, °C (recorded; ``target_c`` when not given).
    forecast_issued_ts
        Issue time of the newest stored forecast (recorded).
    measured_c
        The filtered measured outside temperature, °C (the configured curve the owner
        sees; ``None``: ``outside_c``), the second centre of the deviation band.

    Returns
    -------
    HouseCurveStep or None
        The result, or the fallback with its reason.
    """
    hc = config.house_curve
    if hc.mode is HouseCurveMode.OFF:
        return None
    flow, source = hc.flow_in_use(live_flow_lpm)
    reason = config_fallback(config)
    if reason is None and not _known(target_c):
        reason = HouseCurveFallback.NO_TARGET
    if reason is None and not _known(outside_c):
        reason = HouseCurveFallback.NO_OUTSIDE
    sun = sun_wm2 if _known(sun_wm2) else None
    seen = measured_c if _known(measured_c) else None
    params = hc.params(flow)
    result: HouseCurveResult | None = None
    if reason is None and params is not None and target_c is not None and outside_c is not None:
        result = house_curve(
            params,
            target_c,
            outside_c,
            sun,
            config.base_water(outside_c),
            max_deviation_k=hc.max_deviation_k,
            measured_configured_c=config.base_water(outside_c if seen is None else seen),
        )
    return HouseCurveStep(
        mode=hc.mode,
        result=result,
        reason=reason,
        target_c=target_c,
        room_target_c=target_c if room_target_c is None else room_target_c,
        outside_c=outside_c,
        outside_source=outside_source,
        forecast_issued_ts=forecast_issued_ts,
        sun_wm2=sun,
        flow_lpm=flow,
        flow_source=source,
        candidate_id=hc.candidate_id,
    )


def house_curve_active(config: OvenbirdConfig) -> bool:
    """Whether the house curve drives the curve term of every controlled tick.

    Mode ``on``, weather-dependent control on and valid approved parameters. A controlled
    tick always knows its room target and its filtered outside temperature, so the
    tick-level fallbacks (``no_target``, ``no_outside``) do not occur there.
    """
    return config.house_curve.mode is HouseCurveMode.ON and config_fallback(config) is None


@lru_cache(maxsize=32)
def _limited(feedback: RoomFeedbackConfig, limit_k: float) -> RoomFeedbackConfig:
    """Return ``feedback`` with its integral limit replaced by ``limit_k`` (at most its clamp)."""
    return replace(feedback, integral_limit_k=min(limit_k, feedback.output_limit_k))


def room_pi(config: OvenbirdConfig) -> RoomFeedbackConfig:
    """Return the room PI settings in effect: with the house curve's integral limit while active.

    Parameters
    ----------
    config
        Controller configuration.

    Returns
    -------
    RoomFeedbackConfig
        ``config.feedback``, or a copy whose ``integral_limit_k`` is the house curve's
        ``integral_limit_k`` (at most ``output_limit_k``) while :func:`house_curve_active`.
    """
    if not house_curve_active(config):
        return config.feedback
    return _limited(config.feedback, config.house_curve.integral_limit_k)


def house_curve_entries(step: HouseCurveStep | None) -> dict[str, float | int | str | bool | None]:
    """Return the decision-record entries of the house curve (none while it is ``off``).

    Every input is kept at full precision, so a replay reproduces the term exactly.

    Parameters
    ----------
    step
        The tick's house curve (``None``: mode ``off`` or no controlled tick).

    Returns
    -------
    dict
        ``house_curve_mode``, ``_applied``, ``_fallback``, ``_c`` (after the deviation clamp),
        ``_water_c`` (before it), ``_clamp``, ``_clamp_basis`` (``effective`` or
        ``measured``), ``_configured_c`` (at ``T_eff``), ``_configured_measured_c`` (at the
        filtered measured outside temperature), ``_target_c`` (after the
        rate limit), ``_room_target_c``, ``_outside_c`` (``T_eff``), ``_outside_source``,
        ``_forecast_issued_ts``, ``_sun_wm2``, ``_q_w``, ``_sun_w``, ``_flow_lpm``,
        ``_flow_source``, ``_flow_w_per_k``, ``_k_s_w_per_k``, ``_floor_k``, ``_cycling_k`` and
        ``_candidate_id``.
    """
    if step is None:
        return {}
    result = step.result
    return {
        "house_curve_mode": step.mode.value,
        "house_curve_applied": step.applied,
        "house_curve_fallback": None if step.reason is None else step.reason.value,
        "house_curve_c": None if result is None else result.value_c,
        "house_curve_water_c": None if result is None else result.water_c,
        "house_curve_clamp": None if result is None or result.clamp is None else result.clamp.value,
        "house_curve_clamp_basis": None
        if result is None or result.clamp_basis is None
        else result.clamp_basis.value,
        "house_curve_configured_c": None if result is None else result.configured_c,
        "house_curve_configured_measured_c": None
        if result is None
        else result.measured_configured_c,
        "house_curve_target_c": step.target_c,
        "house_curve_room_target_c": step.room_target_c,
        "house_curve_outside_c": step.outside_c,
        "house_curve_outside_source": step.outside_source,
        "house_curve_forecast_issued_ts": step.forecast_issued_ts,
        "house_curve_sun_wm2": step.sun_wm2,
        "house_curve_q_w": None if result is None else result.q_w,
        "house_curve_sun_w": None if result is None else result.sun_w,
        "house_curve_flow_lpm": step.flow_lpm,
        "house_curve_flow_source": None if step.flow_source is None else step.flow_source.value,
        "house_curve_flow_w_per_k": None if result is None else result.w_per_k,
        "house_curve_k_s_w_per_k": None if result is None else result.k_s_w_per_k,
        "house_curve_floor_k": None if result is None else result.floor_k,
        "house_curve_cycling_k": None if result is None else result.cycling_k,
        "house_curve_candidate_id": step.candidate_id,
    }
