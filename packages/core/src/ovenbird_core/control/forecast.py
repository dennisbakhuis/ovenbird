"""Forecast hours as the service stores them, and the forecast-effective outside temperature.

Pure and immutable: one row per whole hour with the air temperature at that hour and
the global horizontal irradiance over the hour before it.

**Forecast-effective outside temperature** (:func:`effective_outside`)
The water a floor needs depends on the weather of the next hours more than on the
weather now, because the floor answers slowly. The effective outside temperature blends
the measured (filtered) outside temperature with the time-weighted mean of the forecast
air temperature over the lead window ``(now, now + lead_h]``::

    T_eff = weight_now x measured + (1 - weight_now) x (mean forecast over the window + bias)

Bias correction: the house's own thermometer and the forecast differ by an offset
that drifts from week to week. The bias is the mean of ``measured - forecast`` over the
matched hours of the last ``bias_window_h`` hours (a measured hourly value and a
forecast value at the same whole hour); with fewer than half the window matched
(:func:`bias_min_hours`) no correction is made. A bias larger than ``max_bias_k`` (3 K by
default) is no sensor offset but a broken sensor or forecast: the result falls back. The
corrected forecast (forecast + bias) is what the blend and the disagreement check use.

The forecast air temperature is a point value at each whole hour; between two valid
points it is taken as linear, so the mean is the integral of that line over the window
divided by the covered time. Two valid points further than :data:`LEAD_MAX_GAP_S` apart
(two or more missing hours) leave the span between them uncovered.

Coverage rule: at least :data:`LEAD_MIN_COVERAGE` of the window must be covered,
otherwise (a window past the forecast's end, a run of missing hours) the result falls
back. The irradiance follows the same rule over the hour intervals ``(ts - 1 h, ts]``
of its rows.

Fallback to the measured value, in this order of checks (:class:`LeadFallback`): the
measured value is missing or not finite (the value is then ``None``); no forecast hour
has a temperature; the newest issue is unknown, not finite or older than ``max_age_s``;
the bias exceeds ``max_bias_k`` (``bias_large``); the forecast has no value at ``now``;
the corrected forecast at ``now`` differs from the measured value by more than
``max_disagreement_k``; the window is covered too little; the result is not finite.
Times are unix seconds, so a daylight-saving change does not alter the window:
``lead_h`` hours are always ``lead_h`` real hours.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from itertools import pairwise
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from ovenbird_core.control.config import ForecastLeadConfig

__all__ = [
    "DEFAULT_MAX_BIAS_K",
    "HISTORY_S",
    "HOUR_S",
    "LEAD_MAX_GAP_S",
    "LEAD_MIN_COVERAGE",
    "EffectiveOutside",
    "ForecastHour",
    "LeadFallback",
    "OutsideBasis",
    "StoredForecast",
    "bias_min_hours",
    "effective_entries",
    "effective_outside",
    "forecast_at",
    "forecast_bias",
    "lead_outside",
    "outside_effective_state",
]

HOUR_S: Final = 3600.0
HISTORY_S: Final = 24 * HOUR_S
LEAD_MAX_GAP_S: Final = 2 * HOUR_S
LEAD_MIN_COVERAGE: Final = 0.75
DEFAULT_MAX_BIAS_K: Final = 3.0
STATE_DIGITS: Final = 2


def _require_finite(name: str, value: float) -> None:
    """Raise ``ValueError`` when ``value`` is not finite."""
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite, got {value!r}")


@dataclass(frozen=True, slots=True)
class ForecastHour:
    """One forecast hour, as stored (the shortest lead available for that hour).

    Parameters
    ----------
    target_ts
        The hour it describes, unix seconds on a whole hour.
    outside_c
        Air temperature at ``target_ts`` (``None``: missing).
    ghi_w_m2
        Global horizontal irradiance, mean over the hour *before* ``target_ts``
        (``None``: missing).
    """

    target_ts: float
    outside_c: float | None
    ghi_w_m2: float | None

    def __post_init__(self) -> None:
        """Reject a time off the hour, non-finite values and negative irradiance."""
        _require_finite("target_ts", self.target_ts)
        if self.target_ts % HOUR_S != 0.0:
            raise ValueError("forecast hours must lie on whole hours")
        if self.outside_c is not None:
            _require_finite("outside_c", self.outside_c)
        if self.ghi_w_m2 is not None:
            _require_finite("ghi_w_m2", self.ghi_w_m2)
            if self.ghi_w_m2 < 0.0:
                raise ValueError("ghi_w_m2 must be non-negative")


@dataclass(frozen=True, slots=True)
class StoredForecast:
    """The stored forecast a tick sees.

    Parameters
    ----------
    hours
        One row per target hour (the shortest-lead stored row for that hour).
    issued_ts
        Issue time of the newest stored forecast, unix seconds (``None``: none).
    measured_hours
        ``(ts, value_c)`` of the measured outside temperature at past whole hours (the
        mean of the hour around ``ts``), for the bias correction.
    """

    hours: tuple[ForecastHour, ...] = ()
    issued_ts: float | None = None
    measured_hours: tuple[tuple[float, float], ...] = ()


class OutsideBasis(StrEnum):
    """What the effective outside temperature is based on."""

    FORECAST = "forecast"
    MEASURED = "measured"


class LeadFallback(StrEnum):
    """Why the effective outside temperature fell back to the measured value."""

    MEASURED_MISSING = "measured_missing"
    NO_FORECAST = "no_forecast"
    FORECAST_STALE = "forecast_stale"
    BIAS_LARGE = "bias_large"
    NO_FORECAST_NOW = "no_forecast_now"
    FORECAST_DISAGREES = "forecast_disagrees"
    FORECAST_SHORT = "forecast_short"
    NOT_FINITE = "not_finite"


@dataclass(frozen=True, slots=True)
class EffectiveOutside:
    """The forecast-effective outside temperature of one instant.

    Parameters
    ----------
    value_c
        The effective outside temperature (``None``: no measured value to fall back on).
    source
        ``forecast`` (the blend) or ``measured`` (a fallback).
    reason
        Why it fell back (``None`` with ``source`` ``forecast``).
    forecast_mean_c
        Time-weighted mean of the corrected forecast air temperature over the window
        (``None``: not computed).
    forecast_now_c
        The corrected forecast air temperature at ``now`` (``None``: not computed).
    hours_used
        Forecast points that entered the window mean.
    coverage
        Share of the window the forecast covers, 0 to 1.
    sun_wm2
        Time-weighted mean forecast irradiance over the window (``None``: missing, too
        little covered, or a fallback).
    bias_k
        The correction added to the forecast, ``measured - forecast`` (``None``: none
        made).
    bias_hours
        Matched hours the bias was computed from.
    """

    value_c: float | None
    source: OutsideBasis
    reason: LeadFallback | None = None
    forecast_mean_c: float | None = None
    forecast_now_c: float | None = None
    hours_used: int = 0
    coverage: float = 0.0
    sun_wm2: float | None = None
    bias_k: float | None = None
    bias_hours: int = 0


def _points(hours: Iterable[ForecastHour]) -> list[tuple[float, float]]:
    """Return the ``(ts, outside_c)`` points with a finite temperature, sorted, one per hour."""
    found: dict[float, float] = {}
    for hour in hours:
        value = hour.outside_c
        if value is not None and math.isfinite(value) and math.isfinite(hour.target_ts):
            found[hour.target_ts] = value
    return sorted(found.items())


def _segments(points: list[tuple[float, float]]) -> list[tuple[float, float, float, float]]:
    """Return the bridged segments ``(t0, v0, t1, v1)`` between consecutive points."""
    return [
        (t0, v0, t1, v1) for (t0, v0), (t1, v1) in pairwise(points) if t1 - t0 <= LEAD_MAX_GAP_S
    ]


def _line(t0: float, v0: float, t1: float, v1: float, at: float) -> float:
    """Return the value of the line through two points at ``at``.

    Parameters
    ----------
    t0, v0, t1, v1
        The two points (``t1 > t0``).
    at
        Where the line is evaluated.
    """
    return v0 + (v1 - v0) * (at - t0) / (t1 - t0)


def forecast_at(hours: Iterable[ForecastHour], ts: float) -> float | None:
    """Return the forecast air temperature at ``ts``, linear between bridged points.

    Parameters
    ----------
    hours
        Forecast hours.
    ts
        Unix seconds.

    Returns
    -------
    float or None
        The point's value on a whole hour, the line between the bridged neighbours in
        between, ``None`` outside the forecast or across a gap.
    """
    points = _points(hours)
    exact = dict(points).get(ts)
    if exact is not None:
        return exact
    for t0, v0, t1, v1 in _segments(points):
        if t0 < ts < t1:
            return _line(t0, v0, t1, v1, ts)
    return None


def bias_min_hours(bias_window_h: float) -> int:
    """Return the matched hours a bias needs: half the window, rounded up (at least 1)."""
    return max(1, math.ceil(bias_window_h / 2.0))


def forecast_bias(
    hours: Iterable[ForecastHour],
    measured_hours: Iterable[tuple[float, float]],
    now_ts: float,
    bias_window_h: float,
) -> tuple[float | None, int]:
    """Return the mean ``measured - forecast`` over the matched hours of the window.

    Parameters
    ----------
    hours
        Forecast hours, the past ones included.
    measured_hours
        ``(ts, value_c)`` measured outside temperatures at whole hours.
    now_ts
        Unix seconds; hours in ``(now_ts - bias_window_h, now_ts]`` count.
    bias_window_h
        Length of the window, hours; 0 makes no correction.

    Returns
    -------
    tuple
        The bias (``None`` with fewer than :func:`bias_min_hours` matched hours or a
        window of 0) and the number of matched hours.
    """
    if bias_window_h <= 0.0:
        return None, 0
    rows = tuple(hours)
    start = now_ts - bias_window_h * HOUR_S
    found: dict[float, float] = {}
    for ts, value in measured_hours:
        if not (math.isfinite(ts) and math.isfinite(value)) or not start < ts <= now_ts:
            continue
        forecast = forecast_at(rows, ts)
        if forecast is not None:
            found[ts] = value - forecast
    matched = len(found)
    if matched < bias_min_hours(bias_window_h):
        return None, matched
    bias = sum(found.values()) / matched
    return (bias if math.isfinite(bias) else None), matched


def _window_mean(
    points: list[tuple[float, float]], start: float, end: float
) -> tuple[float | None, float, int]:
    """Return the mean of the line over ``[start, end]``, the covered share and points used."""
    area = 0.0
    covered = 0.0
    used: set[float] = set()
    for t0, v0, t1, v1 in _segments(points):
        low, high = max(start, t0), min(end, t1)
        if high <= low:
            continue
        area += 0.5 * (_line(t0, v0, t1, v1, low) + _line(t0, v0, t1, v1, high)) * (high - low)
        covered += high - low
        used.update((t0, t1))
    share = covered / (end - start)
    return (area / covered if covered > 0.0 else None), share, len(used)


def _sun_mean(hours: Iterable[ForecastHour], start: float, end: float) -> float | None:
    """Return the irradiance mean over ``[start, end]`` from the hour intervals before each row."""
    weighted = 0.0
    covered = 0.0
    seen: set[float] = set()
    for hour in hours:
        value = hour.ghi_w_m2
        if value is None or not math.isfinite(value) or hour.target_ts in seen:
            continue
        seen.add(hour.target_ts)
        overlap = min(end, hour.target_ts) - max(start, hour.target_ts - HOUR_S)
        if overlap > 0.0:
            weighted += value * overlap
            covered += overlap
    if covered <= 0.0 or covered / (end - start) < LEAD_MIN_COVERAGE:
        return None
    return weighted / covered


def _check_params(
    lead_h: float,
    weight_now: float,
    max_disagreement_k: float,
    max_age_s: float,
    bias_window_h: float,
    max_bias_k: float,
) -> None:
    """Raise ``ValueError`` for a parameter outside its domain.

    Parameters
    ----------
    lead_h, weight_now, max_disagreement_k, max_age_s, bias_window_h, max_bias_k
        The parameters of :func:`effective_outside`.
    """
    for name, value in (
        ("lead_h", lead_h),
        ("weight_now", weight_now),
        ("max_disagreement_k", max_disagreement_k),
        ("max_age_s", max_age_s),
        ("bias_window_h", bias_window_h),
        ("max_bias_k", max_bias_k),
    ):
        _require_finite(name, value)
    if lead_h <= 0.0:
        raise ValueError("lead_h must be positive")
    if not 0.0 <= weight_now <= 1.0:
        raise ValueError("weight_now must lie in [0, 1]")
    if min(max_disagreement_k, max_age_s, bias_window_h, max_bias_k) < 0.0:
        raise ValueError(
            "max_disagreement_k, max_age_s, bias_window_h and max_bias_k must be non-negative"
        )


def _fallback(
    measured: float,
    reason: LeadFallback,
    mean: float | None = None,
    at_now: float | None = None,
    used: int = 0,
    share: float = 0.0,
    bias: tuple[float | None, int] = (None, 0),
) -> EffectiveOutside:
    """Return the measured value with the fallback ``reason`` and what was found so far.

    Parameters
    ----------
    measured
        The measured filtered outside temperature.
    reason
        Why the forecast is not used.
    mean, at_now
        The corrected forecast mean over the window and at now, when computed.
    used, share
        Forecast points in the window mean and the covered share of the window.
    bias
        The bias and its matched hours.
    """
    return EffectiveOutside(
        measured,
        OutsideBasis.MEASURED,
        reason,
        forecast_mean_c=mean,
        forecast_now_c=at_now,
        hours_used=used,
        coverage=share,
        bias_k=bias[0],
        bias_hours=bias[1],
    )


def effective_outside(
    hours: Iterable[ForecastHour],
    now: datetime,
    measured_filtered_c: float | None,
    *,
    issued_ts: float | None,
    lead_h: float,
    weight_now: float,
    max_disagreement_k: float,
    max_age_s: float,
    measured_hours: Iterable[tuple[float, float]] = (),
    bias_window_h: float = 0.0,
    max_bias_k: float = DEFAULT_MAX_BIAS_K,
) -> EffectiveOutside:
    """Return the forecast-effective outside temperature at ``now`` (see the module docstring).

    Parameters
    ----------
    hours
        Stored forecast hours (any order; a missing temperature is skipped).
    now
        The instant, timezone-aware.
    measured_filtered_c
        The controller's filtered outside temperature (``None``: unknown).
    issued_ts
        Issue time of the newest stored forecast, unix seconds (``None``: none).
    lead_h
        Length of the lead window, hours (positive).
    weight_now
        Weight of the measured value in the blend, 0 to 1.
    max_disagreement_k
        Largest accepted difference between the corrected forecast at ``now`` and the
        measured value.
    max_age_s
        Oldest accepted forecast issue.
    measured_hours
        ``(ts, value_c)`` measured outside temperatures at past whole hours.
    bias_window_h
        Hours back the bias is averaged over (0: no correction).
    max_bias_k
        Largest accepted bias; a larger one falls back (``bias_large``, the bias kept).

    Returns
    -------
    EffectiveOutside
        The blend with ``source`` ``forecast``, or the measured value with the reason.

    Raises
    ------
    ValueError
        When ``now`` is naive or a parameter is outside its domain.
    """
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    _check_params(lead_h, weight_now, max_disagreement_k, max_age_s, bias_window_h, max_bias_k)
    measured = measured_filtered_c
    if measured is None:
        return EffectiveOutside(None, OutsideBasis.MEASURED, LeadFallback.MEASURED_MISSING)
    if not math.isfinite(measured):
        return EffectiveOutside(None, OutsideBasis.MEASURED, LeadFallback.NOT_FINITE)
    rows = tuple(hours)
    points = _points(rows)
    if not points:
        return _fallback(measured, LeadFallback.NO_FORECAST)
    now_ts = now.timestamp()
    if issued_ts is not None and not math.isfinite(issued_ts):
        return _fallback(measured, LeadFallback.NOT_FINITE)
    if issued_ts is None or now_ts - issued_ts > max_age_s:
        return _fallback(measured, LeadFallback.FORECAST_STALE)
    bias = forecast_bias(rows, measured_hours, now_ts, bias_window_h)
    if bias[0] is not None and abs(bias[0]) > max_bias_k:
        return _fallback(measured, LeadFallback.BIAS_LARGE, bias=bias)
    shift = bias[0] or 0.0
    raw_now = forecast_at(rows, now_ts)
    if raw_now is None:
        return _fallback(measured, LeadFallback.NO_FORECAST_NOW, bias=bias)
    at_now = raw_now + shift
    if abs(at_now - measured) > max_disagreement_k:
        return _fallback(measured, LeadFallback.FORECAST_DISAGREES, at_now=at_now, bias=bias)
    end_ts = now_ts + lead_h * HOUR_S
    raw_mean, share, used = _window_mean(points, now_ts, end_ts)
    mean = None if raw_mean is None else raw_mean + shift
    if mean is None or share < LEAD_MIN_COVERAGE:
        return _fallback(measured, LeadFallback.FORECAST_SHORT, mean, at_now, used, share, bias)
    value = weight_now * measured + (1.0 - weight_now) * mean
    if not math.isfinite(value) or not math.isfinite(mean):
        return _fallback(measured, LeadFallback.NOT_FINITE, None, at_now, used, share, bias)
    return EffectiveOutside(
        value,
        OutsideBasis.FORECAST,
        None,
        forecast_mean_c=mean,
        forecast_now_c=at_now,
        hours_used=used,
        coverage=share,
        sun_wm2=_sun_mean(rows, now_ts, end_ts),
        bias_k=bias[0],
        bias_hours=bias[1],
    )


def _rounded(value: float | None) -> float | None:
    """Return ``value`` rounded to :data:`STATE_DIGITS` (``None`` stays ``None``)."""
    return None if value is None else round(value, STATE_DIGITS)


def lead_outside(
    config: ForecastLeadConfig,
    forecast: StoredForecast | None,
    now: datetime,
    measured_filtered_c: float | None,
) -> EffectiveOutside | None:
    """Return the forecast-effective outside temperature of a tick (``None`` while off).

    Parameters
    ----------
    config
        The forecast-lead settings.
    forecast
        The stored forecast of the tick (``None``: none given, a ``no_forecast`` fallback).
    now
        The tick's wall time.
    measured_filtered_c
        The controller's filtered outside temperature.
    """
    if not config.enabled:
        return None
    given = forecast or StoredForecast()
    return effective_outside(
        given.hours,
        now,
        measured_filtered_c,
        issued_ts=given.issued_ts,
        lead_h=config.lead_h,
        weight_now=config.weight_now,
        max_disagreement_k=config.max_disagreement_k,
        max_age_s=config.max_age_s,
        measured_hours=given.measured_hours,
        bias_window_h=config.bias_window_h,
        max_bias_k=config.max_bias_k,
    )


def effective_entries(result: EffectiveOutside | None) -> dict[str, float | int | str | None]:
    """Return the decision-record entries of an effective outside temperature.

    Parameters
    ----------
    result
        The tick's effective outside temperature (``None``: the forecast lead is off).

    Returns
    -------
    dict
        Empty for ``None``; otherwise ``outside_effective_c``, ``_source``, ``_reason``,
        ``_forecast_c`` (the corrected window mean), ``_hours``, ``_sun_wm2`` and
        ``_bias_k``.
    """
    if result is None:
        return {}
    return {
        "outside_effective_c": _rounded(result.value_c),
        "outside_effective_source": result.source.value,
        "outside_effective_reason": None if result.reason is None else result.reason.value,
        "outside_effective_forecast_c": _rounded(result.forecast_mean_c),
        "outside_effective_hours": result.hours_used,
        "outside_effective_sun_wm2": _rounded(result.sun_wm2),
        "outside_effective_bias_k": _rounded(result.bias_k),
    }


def outside_effective_state(
    config: ForecastLeadConfig,
    forecast: StoredForecast | None,
    now: datetime,
    measured_filtered_c: float | None,
) -> dict[str, float | int | str | None]:
    """Return the decision-record entries of the forecast-effective outside temperature.

    Parameters
    ----------
    config
        The forecast-lead settings.
    forecast
        The stored forecast of the tick (``None``: none given, a ``no_forecast`` fallback).
    now
        The tick's wall time.
    measured_filtered_c
        The controller's filtered outside temperature.

    Returns
    -------
    dict
        Empty while the feature is off; otherwise the entries of
        :func:`effective_entries`.
    """
    return effective_entries(lead_outside(config, forecast, now, measured_filtered_c))
