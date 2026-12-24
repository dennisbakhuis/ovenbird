"""Body of ``GET api/v1/insight/house-curve/forecast``: the house curve hour by hour.

The hours run on whole hours from :data:`PAST_H` hours before now to ``hours`` ahead.
Every value comes from the core functions the controller uses: the forecast bias and the
forecast-effective outside temperature (:func:`ovenbird_core.control.forecast.forecast_bias`,
:func:`~ovenbird_core.control.forecast.effective_outside`) and the house curve
(:func:`ovenbird_core.control.housecurve.house_curve`, through
:meth:`ovenbird.housecurve.learner.CurveContext.evaluate`).

- Past hours use the measured hourly outside temperature.
- For a coming hour the measured value is not known yet; the bias-corrected forecast of
  that hour stands in for it (what the thermometer is expected to read), also in the bias
  window, and the forecast keeps the age it has now (it is fresh at that hour when it is
  fresh now).
- With the forecast lead off (``control_forecast_lead_enabled``) the effective outside
  temperature is that expected measured value.
- With the forecast stale or missing (``source``) a coming hour keeps the controller's
  filtered outside temperature of now.

``expected_setpoint_c`` is the house curve plus the room PI's correction of now, within the
safety bounds; without approved or candidate parameters it is the configured curve plus
the correction.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final, Literal

from ovenbird.clock import iso_from_unix
from ovenbird.control.forecastread import (
    ForecastWindow,
    forecast_stale,
    load_forecast,
    load_measured_hours,
)
from ovenbird.history.query import query_series
from ovenbird.housecurve.learner import CurveContext
from ovenbird.housecurve.payload import at_flow, num
from ovenbird.insight.daily import SETPOINT
from ovenbird_core.control.config import ForecastLeadConfig
from ovenbird_core.control.forecast import (
    HOUR_S,
    effective_outside,
    forecast_at,
    forecast_bias,
)
from ovenbird_core.control.housecurve import HouseCurveParams

type ForecastSource = Literal["forecast", "stale", "missing"]

PAST_H: Final = 24
MAX_HOURS: Final = 72


@dataclass(frozen=True, slots=True)
class ForecastInputs:
    """What the forecast body needs besides the history.

    Parameters
    ----------
    params
        Approved parameters, else the candidate's (``None``: neither).
    params_source
        ``active``, ``candidate`` or ``None``.
    context
        Configured curve, clamps and the sun switch.
    lead
        The forecast-lead settings.
    outside_signal
        The thermometer the curve uses.
    target_c
        The room target.
    room_pi_k
        The room PI's correction now.
    outside_now_c
        The controller's filtered outside temperature now.
    flow_lpm
        The flow the controller uses now, l/min (``None``: the calibration flow).
    """

    params: HouseCurveParams | None
    params_source: str | None
    context: CurveContext
    lead: ForecastLeadConfig
    outside_signal: str
    target_c: float
    room_pi_k: float
    outside_now_c: float | None
    flow_lpm: float | None


def _source(window: ForecastWindow, now_ts: float) -> ForecastSource:
    """Return ``forecast``, ``stale`` or ``missing``."""
    if window.newest_issue is None or not any(h.outside_c is not None for h in window.hours):
        return "missing"
    return "stale" if forecast_stale(window, now_ts) else "forecast"


def _actual_setpoints(path: Path, start: float, end: float) -> dict[float, float]:
    """Return the mean water setpoint of each past hour, by the hour's start."""
    series = query_series(path, [SETPOINT], start, end, int(HOUR_S))[SETPOINT]
    return {ts: value for ts, value in series.points if value is not None}


def forecast_payload(
    path: Path, now: datetime, hours: int, inputs: ForecastInputs
) -> dict[str, Any]:
    """Return the forecast body (see the module docstring).

    Parameters
    ----------
    path
        History database.
    now
        Service-clock time (timezone-aware).
    hours
        Hours ahead, 1 to :data:`MAX_HOURS`.
    inputs
        Parameters, settings and the live values.

    Returns
    -------
    dict
        ``{source, bias_k, parameters, hours: [...]}``.
    """
    now_ts = now.timestamp()
    lead = inputs.lead
    window = load_forecast(path, now_ts, hours + lead.lead_h)
    source = _source(window, now_ts)
    window_h = max(lead.bias_window_h, float(PAST_H))
    measured = dict(load_measured_hours(path, inputs.outside_signal, now_ts, window_h))
    bias, _ = forecast_bias(window.hours, measured.items(), now_ts, lead.bias_window_h)
    shift = bias or 0.0
    first = (math.floor(now_ts / HOUR_S) - PAST_H + 1) * HOUR_S
    stamps = [first + step * HOUR_S for step in range(PAST_H + hours)]
    expected = dict(measured)
    if source == "forecast":
        for ts in stamps:
            value = forecast_at(window.hours, ts)
            if ts > now_ts and value is not None:
                expected[ts] = value + shift
    actual = _actual_setpoints(path, first, now_ts)
    sun = {hour.target_ts: hour.ghi_w_m2 for hour in window.hours}
    rows = [
        _hour(ts, now_ts, window, source, expected, measured, actual, sun.get(ts), inputs)
        for ts in stamps
    ]
    return {
        "source": source,
        "bias_k": num(bias, 2),
        "parameters": inputs.params_source,
        "hours": rows,
    }


def _effective(
    ts: float,
    now_ts: float,
    window: ForecastWindow,
    measured_c: float | None,
    expected: dict[float, float],
    lead: ForecastLeadConfig,
) -> float | None:
    """Return the effective outside temperature at ``ts`` with the controller's function.

    Parameters
    ----------
    ts, now_ts
        The hour and now, unix seconds.
    window
        The stored forecast.
    measured_c
        The measured (or expected) outside temperature at ``ts``.
    expected
        Measured past and expected coming hourly values (the bias window).
    lead
        The forecast-lead settings.
    """
    if not lead.enabled:
        return measured_c
    issued = window.newest_issue
    age_shift = max(0.0, ts - now_ts)
    result = effective_outside(
        window.hours,
        datetime.fromtimestamp(ts, UTC),
        measured_c,
        issued_ts=None if issued is None else issued + age_shift,
        lead_h=lead.lead_h,
        weight_now=lead.weight_now,
        max_disagreement_k=lead.max_disagreement_k,
        max_age_s=lead.max_age_s,
        measured_hours=tuple(expected.items()),
        bias_window_h=lead.bias_window_h,
        max_bias_k=lead.max_bias_k,
    )
    return result.value_c


def _hour(
    ts: float,
    now_ts: float,
    window: ForecastWindow,
    source: ForecastSource,
    expected: dict[float, float],
    measured: dict[float, float],
    actual: dict[float, float],
    sun_wm2: float | None,
    inputs: ForecastInputs,
) -> dict[str, Any]:
    """Return one hour of the body.

    Parameters
    ----------
    ts, now_ts
        The hour and now, unix seconds.
    window
        The stored forecast.
    source
        ``forecast``, ``stale`` or ``missing``.
    expected
        Measured past and expected coming hourly outside values.
    measured
        The measured hourly outside values.
    actual
        The mean water setpoint per past hour start.
    sun_wm2
        The forecast irradiance of the hour.
    inputs
        Parameters, settings and the live values.
    """
    past = ts <= now_ts
    stand_in = expected.get(ts)
    if stand_in is None and ts > now_ts - HOUR_S:
        stand_in = inputs.outside_now_c
    if past and stand_in is None:
        stand_in = measured.get(ts)
    if source == "forecast" or past:
        outside = _effective(ts, now_ts, window, stand_in, expected, inputs.lead)
    else:
        outside = stand_in
    context = inputs.context
    body: dict[str, Any] = {
        "at": iso_from_unix(ts),
        "outside_forecast_c": num(forecast_at(window.hours, ts), 2),
        "outside_measured_c": num(measured.get(ts), 2) if past else None,
        "outside_effective_c": num(outside, 2),
        "sun_wm2": num(sun_wm2, 1),
        "q_w": None,
        "house_curve_c": None,
        "configured_curve_c": None,
        "correction_k": None,
        "expected_setpoint_c": None,
        "actual_setpoint_c": num(actual.get(ts), 1) if past else None,
    }
    if outside is None:
        return body
    low, high = context.safety(outside)
    configured = context.configured(outside)
    water = configured
    params = at_flow(inputs.params, inputs.flow_lpm)
    if params is not None:
        value = context.evaluate(params, inputs.target_c, outside, sun_wm2, stand_in)
        water = value.water_c
        body["q_w"] = num(value.q_w, 0)
        body["house_curve_c"] = num(water, 2)
        body["correction_k"] = num(water - configured, 2)
    expected_setpoint = min(max(water + inputs.room_pi_k, low), high)
    body["configured_curve_c"] = num(configured, 2)
    body["expected_setpoint_c"] = num(expected_setpoint, 2)
    return body
