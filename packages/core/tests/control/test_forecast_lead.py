import math
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from ovenbird_core.control.forecast import (
    HOUR_S,
    LEAD_MIN_COVERAGE,
    EffectiveOutside,
    ForecastHour,
    LeadFallback,
    OutsideBasis,
    bias_min_hours,
    effective_outside,
    forecast_at,
    forecast_bias,
)

AMS = ZoneInfo("Europe/Amsterdam")
T0 = datetime(2026, 12, 24, 12, 0, tzinfo=UTC)
T0_TS = T0.timestamp()
PARAMS = {"lead_h": 6.0, "weight_now": 0.3, "max_disagreement_k": 3.0, "max_age_s": 6 * HOUR_S}


def hours(
    values: dict[int, float | None], sun: float | None = None, base: float = T0_TS
) -> tuple[ForecastHour, ...]:
    """Return forecast hours at ``base + h`` hours with the given temperatures."""
    return tuple(ForecastHour(base + h * HOUR_S, v, sun) for h, v in values.items())


def ramp(first: int, last: int, start_c: float, slope: float) -> dict[int, float | None]:
    """Return a linear temperature per hour offset from ``first`` to ``last``."""
    return {h: start_c + slope * h for h in range(first, last + 1)}


def run(
    rows: tuple[ForecastHour, ...],
    now: datetime = T0,
    measured: float | None = 5.0,
    issued: float | None = T0_TS - HOUR_S,
    measured_hours: tuple[tuple[float, float], ...] = (),
    **overrides: float,
) -> EffectiveOutside:
    """Return :func:`effective_outside` with the default parameters and ``overrides``."""
    params = {**PARAMS, **overrides}
    return effective_outside(
        rows, now, measured, issued_ts=issued, measured_hours=measured_hours, **params
    )


def test_flat_forecast_equals_the_blend() -> None:
    """A flat forecast gives weight x measured + (1 - weight) x forecast."""
    result = run(hours(dict.fromkeys(range(-3, 10), 4.0), sun=100.0), measured=5.0)
    assert result.source is OutsideBasis.FORECAST
    assert result.reason is None
    assert result.forecast_mean_c == pytest.approx(4.0)
    assert result.value_c == pytest.approx(0.3 * 5.0 + 0.7 * 4.0)
    assert result.forecast_now_c == pytest.approx(4.0)
    assert result.hours_used == 7
    assert result.coverage == pytest.approx(1.0)
    assert result.sun_wm2 == pytest.approx(100.0)


def test_linear_ramp_mean_is_the_window_midpoint() -> None:
    """A falling forecast's window mean is its value at the window's middle."""
    result = run(hours(ramp(-2, 12, 5.0, -0.5)), measured=5.0)
    assert result.forecast_mean_c == pytest.approx(5.0 - 0.5 * 3.0)


def test_off_hour_now_interpolates_the_ends() -> None:
    """A window starting between hours integrates the line from the partial hour."""
    now = T0 + timedelta(minutes=30)
    result = run(hours(ramp(-2, 12, 5.0, -1.0)), now=now, measured=4.5)
    assert result.forecast_now_c == pytest.approx(4.5)
    assert result.forecast_mean_c == pytest.approx(5.0 - 1.0 * 3.5)
    assert result.hours_used == 8


@pytest.mark.parametrize("weight", [0.0, 1.0])
def test_weight_now_edges(weight: float) -> None:
    """Weight 0 is the forecast mean alone, weight 1 the measured value alone."""
    result = run(hours(dict.fromkeys(range(-1, 8), 2.0)), measured=4.0, weight_now=weight)
    assert result.source is OutsideBasis.FORECAST
    assert result.value_c == pytest.approx(2.0 if weight == 0.0 else 4.0)


@pytest.mark.parametrize(("lead_h", "expected"), [(0.25, 4.875), (1.0, 4.5), (24.0, -7.0)])
def test_lead_h_edges(lead_h: float, expected: float) -> None:
    """Short leads stay inside one hour; a 24 h lead covers a whole day of forecast."""
    result = run(hours(ramp(-1, 30, 5.0, -1.0)), lead_h=lead_h, weight_now=0.0)
    assert result.value_c == pytest.approx(expected)


@pytest.mark.parametrize("lead_h", [0.0, -1.0, math.nan, math.inf])
def test_lead_h_must_be_positive_and_finite(lead_h: float) -> None:
    """A zero, negative or non-finite lead is a programming error."""
    with pytest.raises(ValueError, match="lead_h"):
        run(hours({0: 1.0, 1: 1.0}), lead_h=lead_h)


def test_parameters_are_checked() -> None:
    """A weight outside [0, 1], negative limits and a naive instant raise ValueError."""
    rows = hours({0: 1.0, 1: 1.0})
    with pytest.raises(ValueError, match="weight_now"):
        run(rows, weight_now=1.5)
    with pytest.raises(ValueError, match="non-negative"):
        run(rows, max_age_s=-1.0)
    with pytest.raises(ValueError, match="timezone"):
        run(rows, now=T0.replace(tzinfo=None))


def test_window_past_the_forecast_end_falls_back() -> None:
    """A forecast ending 3 h into a 6 h window covers half of it: the measured value."""
    result = run(hours(dict.fromkeys(range(-2, 4), 4.0)))
    assert result.source is OutsideBasis.MEASURED
    assert result.reason is LeadFallback.FORECAST_SHORT
    assert result.value_c == 5.0
    assert result.coverage == pytest.approx(0.5)
    assert result.forecast_mean_c == pytest.approx(4.0)
    assert result.sun_wm2 is None


def test_window_mostly_covered_uses_the_covered_part() -> None:
    """A forecast ending at 5 of 6 h covers 5/6 and averages over the covered part."""
    result = run(hours(ramp(-2, 5, 5.0, -1.0)), weight_now=0.0)
    assert result.coverage == pytest.approx(5.0 / 6.0)
    assert result.coverage >= LEAD_MIN_COVERAGE
    assert result.value_c == pytest.approx(2.5)


def test_one_missing_hour_is_bridged() -> None:
    """A single missing hour is the line between its neighbours."""
    values = ramp(-2, 10, 5.0, -1.0)
    values[3] = None
    result = run(hours(values), weight_now=0.0)
    assert result.source is OutsideBasis.FORECAST
    assert result.value_c == pytest.approx(2.0)
    assert result.hours_used == 6


def test_a_run_of_missing_hours_is_a_gap() -> None:
    """Three missing hours in a row leave 4 h of the 6 h window uncovered."""
    values = ramp(-2, 10, 5.0, -1.0)
    for h in (2, 3, 4):
        values[h] = None
    result = run(hours(values))
    assert result.reason is LeadFallback.FORECAST_SHORT
    assert result.coverage == pytest.approx(2.0 / 6.0)


def test_no_forecast_falls_back() -> None:
    """No hours, or hours without a temperature, give the measured value."""
    assert run(()).reason is LeadFallback.NO_FORECAST
    empty = run(hours(dict.fromkeys(range(8))))
    assert empty.reason is LeadFallback.NO_FORECAST
    assert empty.value_c == 5.0
    assert empty.source is OutsideBasis.MEASURED


def test_stale_forecast_falls_back() -> None:
    """An issue older than max_age_s, or none known, gives the measured value."""
    rows = hours(dict.fromkeys(range(-2, 10), 4.0))
    assert run(rows, issued=T0_TS - 6 * HOUR_S).source is OutsideBasis.FORECAST
    assert run(rows, issued=T0_TS - 6 * HOUR_S - 1.0).reason is LeadFallback.FORECAST_STALE
    assert run(rows, issued=None).reason is LeadFallback.FORECAST_STALE


def test_no_forecast_value_now_falls_back() -> None:
    """A forecast that starts after now has no value now."""
    result = run(hours(dict.fromkeys(range(1, 10), 4.0)))
    assert result.reason is LeadFallback.NO_FORECAST_NOW


def test_disagreement_falls_back() -> None:
    """A forecast now more than max_disagreement_k from the measured value is not used."""
    rows = hours(dict.fromkeys(range(-2, 10), 4.0))
    assert run(rows, measured=7.0).source is OutsideBasis.FORECAST
    result = run(rows, measured=7.01)
    assert result.reason is LeadFallback.FORECAST_DISAGREES
    assert result.value_c == 7.01
    assert result.forecast_now_c == pytest.approx(4.0)
    assert run(rows, measured=0.99).reason is LeadFallback.FORECAST_DISAGREES


def test_measured_missing_or_not_finite() -> None:
    """Without a finite measured value there is nothing to fall back on."""
    rows = hours(dict.fromkeys(range(-2, 10), 4.0))
    missing = run(rows, measured=None)
    assert missing.value_c is None
    assert missing.reason is LeadFallback.MEASURED_MISSING
    for bad in (math.nan, math.inf, -math.inf):
        result = run(rows, measured=bad)
        assert result.value_c is None
        assert result.reason is LeadFallback.NOT_FINITE


def test_non_finite_issue_and_overflow() -> None:
    """A non-finite issue time and a mean that overflows fall back as not finite."""
    rows = hours(dict.fromkeys(range(-2, 10), 4.0))
    assert run(rows, issued=math.nan).reason is LeadFallback.NOT_FINITE
    huge = hours(dict.fromkeys(range(-2, 10), 1e308))
    result = run(huge, measured=1e308, max_disagreement_k=1.0, weight_now=0.0)
    assert result.reason is LeadFallback.NOT_FINITE
    assert result.value_c == 1e308


def test_sun_mean_over_the_window() -> None:
    """The irradiance row at ts covers (ts - 1 h, ts]; a partial hour weighs by its overlap."""
    rows = tuple(
        ForecastHour(T0_TS + h * HOUR_S, 4.0, float(100 * h) if h > 0 else 0.0)
        for h in range(-2, 10)
    )
    assert run(rows).sun_wm2 == pytest.approx(350.0)
    half = run(rows, now=T0 + timedelta(minutes=30), lead_h=1.0)
    assert half.sun_wm2 == pytest.approx(150.0)


def test_sun_missing_is_none() -> None:
    """Hours without irradiance give no sun value, the temperature blend still holds."""
    result = run(hours(dict.fromkeys(range(-2, 10), 4.0), sun=None))
    assert result.source is OutsideBasis.FORECAST
    assert result.sun_wm2 is None


def test_order_and_duplicates_do_not_matter() -> None:
    """Hours in any order give the same result."""
    rows = hours(ramp(-2, 10, 5.0, -1.0))
    assert run(tuple(reversed(rows))) == run(rows)


@pytest.mark.parametrize(
    "local",
    [
        datetime(2026, 3, 29, 0, 30, tzinfo=AMS),
        datetime(2026, 10, 25, 0, 30, tzinfo=AMS),
        datetime(2026, 10, 25, 2, 30, fold=0, tzinfo=AMS),
        datetime(2026, 10, 25, 2, 30, fold=1, tzinfo=AMS),
    ],
)
def test_dst_transitions_keep_real_hours(local: datetime) -> None:
    """Across a daylight-saving change the window is lead_h real hours of the forecast."""
    now_ts = local.timestamp()
    base = math.floor(now_ts / HOUR_S) * HOUR_S
    rows = tuple(
        ForecastHour(base + h * HOUR_S, 10.0 - (base + h * HOUR_S - now_ts) / HOUR_S, None)
        for h in range(-3, 12)
    )
    result = run(rows, now=local, measured=10.0, issued=now_ts - HOUR_S, weight_now=0.0)
    assert result.source is OutsideBasis.FORECAST
    assert result.forecast_now_c == pytest.approx(10.0)
    assert result.value_c == pytest.approx(7.0)
    same = run(rows, now=local.astimezone(UTC), measured=10.0, issued=now_ts - HOUR_S)
    assert same == run(rows, now=local, measured=10.0, issued=now_ts - HOUR_S)


def test_dst_folds_are_different_instants() -> None:
    """The repeated autumn hour gives two instants an hour apart, each with its own window."""
    rows = hours(ramp(-30, 60, 0.0, 1.0), base=datetime(2026, 10, 25, tzinfo=UTC).timestamp())
    first = datetime(2026, 10, 25, 2, 30, fold=0, tzinfo=AMS)
    second = datetime(2026, 10, 25, 2, 30, fold=1, tzinfo=AMS)
    a = run(rows, now=first, measured=0.5, issued=first.timestamp(), weight_now=0.0)
    b = run(rows, now=second, measured=1.5, issued=second.timestamp(), weight_now=0.0)
    assert a.value_c is not None
    assert b.value_c == pytest.approx(a.value_c + 1.0)


def test_forecast_at() -> None:
    """The forecast at an instant is exact on the hour, linear between, None outside."""
    rows = hours({0: 2.0, 1: 4.0, 4: 0.0})
    assert forecast_at(rows, T0_TS) == 2.0
    assert forecast_at(rows, T0_TS + 0.25 * HOUR_S) == pytest.approx(2.5)
    assert forecast_at(rows, T0_TS + 2 * HOUR_S) is None
    assert forecast_at(rows, T0_TS - 1.0) is None
    assert forecast_at(rows, T0_TS + 4 * HOUR_S) == 0.0


def past(offset: Callable[[int], float], hours_back: int = 24) -> tuple[tuple[float, float], ...]:
    """Return measured hours over the last ``hours_back`` h: the flat 4 °C forecast + offset."""
    return tuple((T0_TS - h * HOUR_S, 4.0 + offset(h)) for h in range(hours_back))


FLAT = hours(dict.fromkeys(range(-26, 10), 4.0))


def test_bias_min_hours() -> None:
    """A bias needs half its window matched, rounded up."""
    assert bias_min_hours(24.0) == 12
    assert bias_min_hours(5.0) == 3
    assert bias_min_hours(0.5) == 1


def test_constant_offset_is_removed() -> None:
    """A thermometer 1.4 K below the forecast shifts the forecast by -1.4 K before the blend."""
    measured = past(lambda h: -1.4)
    result = run(FLAT, measured=2.6, measured_hours=measured, bias_window_h=24.0)
    assert result.bias_k == pytest.approx(-1.4)
    assert result.bias_hours == 24
    assert result.forecast_now_c == pytest.approx(2.6)
    assert result.forecast_mean_c == pytest.approx(2.6)
    assert result.value_c == pytest.approx(2.6)


def test_too_few_matched_hours_make_no_correction() -> None:
    """With 11 of 24 hours matched the forecast is used as it is."""
    measured = past(lambda h: -1.4, hours_back=11)
    result = run(FLAT, measured=3.0, measured_hours=measured, bias_window_h=24.0)
    assert result.bias_k is None
    assert result.bias_hours == 11
    assert result.forecast_mean_c == pytest.approx(4.0)
    assert forecast_bias(FLAT, measured, T0_TS, 24.0) == (None, 11)


def test_hours_outside_the_window_or_without_forecast_do_not_match() -> None:
    """Measured hours older than the window, in the future or without a forecast are skipped."""
    rows = hours(dict.fromkeys(range(-12, 10), 4.0))
    measured = (*past(lambda h: -1.0), (T0_TS + HOUR_S, 0.0), (T0_TS - 30 * HOUR_S, 9.0))
    bias, matched = forecast_bias(rows, measured, T0_TS, 24.0)
    assert matched == 13
    assert bias == pytest.approx(-1.0)
    assert forecast_bias(rows, measured, T0_TS, 0.0) == (None, 0)


def test_drifting_offset_is_the_window_mean() -> None:
    """An offset drifting from -2 K a day ago to -1 K now is corrected by its mean, -1.5 K."""
    measured = past(lambda h: -1.0 - h / 23.0)
    result = run(FLAT, measured=3.0, measured_hours=measured, bias_window_h=24.0)
    assert result.bias_k == pytest.approx(-1.5)
    assert result.value_c == pytest.approx(0.3 * 3.0 + 0.7 * 2.5)


def test_disagreement_is_checked_after_the_correction() -> None:
    """A 4 K gap the bias explains is accepted; without the bias it is a disagreement."""
    measured = past(lambda h: -4.0)
    corrected = run(FLAT, measured=0.0, measured_hours=measured, bias_window_h=24.0, max_bias_k=5.0)
    assert corrected.source is OutsideBasis.FORECAST
    assert corrected.value_c == pytest.approx(0.0)
    plain = run(FLAT, measured=0.0, measured_hours=measured, bias_window_h=0.0)
    assert plain.reason is LeadFallback.FORECAST_DISAGREES
    sudden = run(FLAT, measured=4.0, measured_hours=measured, bias_window_h=24.0, max_bias_k=5.0)
    assert sudden.reason is LeadFallback.FORECAST_DISAGREES
    assert sudden.bias_k == pytest.approx(-4.0)


@pytest.mark.parametrize("offset", [-3.5, 3.5, -8.0])
def test_a_large_bias_falls_back(offset: float) -> None:
    """A bias beyond ``max_bias_k`` (3 K by default) uses the measured value, bias kept."""
    measured = past(lambda h: offset)
    result = run(FLAT, measured=4.0 + offset, measured_hours=measured, bias_window_h=24.0)
    assert result.source is OutsideBasis.MEASURED
    assert result.reason is LeadFallback.BIAS_LARGE
    assert result.value_c == pytest.approx(4.0 + offset)
    assert result.bias_k == pytest.approx(offset)
    assert result.bias_hours == 24


def test_a_bias_at_the_limit_is_used() -> None:
    """A bias of exactly ``max_bias_k`` is still a correction."""
    measured = past(lambda h: -3.0)
    result = run(FLAT, measured=1.0, measured_hours=measured, bias_window_h=24.0)
    assert result.source is OutsideBasis.FORECAST
    assert result.bias_k == pytest.approx(-3.0)
    wider = run(FLAT, measured=1.0, measured_hours=measured, bias_window_h=24.0, max_bias_k=2.5)
    assert wider.reason is LeadFallback.BIAS_LARGE


def test_max_bias_k_is_checked() -> None:
    """A negative or non-finite ``max_bias_k`` is a programming error."""
    rows = hours({0: 1.0, 1: 1.0})
    with pytest.raises(ValueError, match="non-negative"):
        run(rows, max_bias_k=-1.0)
    with pytest.raises(ValueError, match="max_bias_k"):
        run(rows, max_bias_k=math.nan)


def test_non_finite_measured_hours_are_skipped() -> None:
    """A non-finite measured hour does not count."""
    measured = (*past(lambda h: -1.0, hours_back=12), (T0_TS - 13 * HOUR_S, math.nan))
    bias, matched = forecast_bias(FLAT, measured, T0_TS, 24.0)
    assert bias == pytest.approx(-1.0)
    assert matched == 12
