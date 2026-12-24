"""The simulated stored forecast: rows, leads, the error model, measured hours and faults."""

from __future__ import annotations

import math
from dataclasses import replace
from datetime import UTC, datetime

import numpy as np
import pytest

from ovenbird_core.control.forecast import effective_outside
from ovenbird_core.instant import Instant
from ovenbird_harness.simforecast import (
    LEAD_REF_H,
    ForecastErrorModel,
    SimForecast,
    hour_grid,
)
from ovenbird_sim.evaluate.closedloop import Weather

T0 = 1_768_176_000.0
HOUR = 3600.0
DAYS = 4


def weather() -> Weather:
    """Return four days of a linear warming outside and a daily sun."""
    n = DAYS * 1440
    t = np.arange(n) * 60.0
    hours = (t / HOUR) % 24.0
    sun = np.clip(300.0 * np.sin(np.pi * (hours - 8.0) / 8.0), 0.0, None)
    return Weather(
        T0,
        60.0,
        np.asarray(2.0 + t / 86400.0, dtype=np.float64),
        np.asarray(sun, dtype=np.float64),
        np.asarray(hours, dtype=np.float64),
    )


def at(ts: float) -> Instant:
    """Return the instant of a unix time."""
    return Instant.from_unix(ts)


def test_a_perfect_forecast_is_the_weather() -> None:
    """Every row equals the truth at its hour mark; the newest issue is the last whole hour."""
    w = weather()
    feed = SimForecast.of(w, ForecastErrorModel.perfect())
    now = T0 + 30 * HOUR + 1200.0
    stored = feed.stored(at(now), 3.0)
    assert stored is not None
    assert stored.issued_ts == T0 + 30 * HOUR
    first, last = stored.hours[0].target_ts, stored.hours[-1].target_ts
    assert first == T0 + 7 * HOUR
    assert last == T0 + 38 * HOUR
    for row in stored.hours:
        k = round((row.target_ts - T0) / 60.0)
        assert row.outside_c == pytest.approx(float(w.outside_c[k]), abs=1e-3)


def test_the_realistic_error_grows_with_the_lead_and_keeps_the_past() -> None:
    """Past rows carry the drift only; ahead, the error is scaled by sqrt(lead / 24 h)."""
    w = weather()
    error = ForecastErrorModel.realistic(seed=7)
    feed = SimForecast.of(w, error)
    grid = hour_grid(w, error)
    issued = T0 + 40 * HOUR
    past = feed.value(T0 + 30 * HOUR, T0 + 30 * HOUR)
    k = grid.index(T0 + 30 * HOUR)
    assert past.outside_c == pytest.approx(grid.outside_c[k] + grid.drift_k[k], abs=1e-3)
    ahead = T0 + 46 * HOUR
    row = feed.value(ahead, issued)
    j = grid.index(ahead)
    expected = grid.outside_c[j] + grid.drift_k[j] + math.sqrt(6.0 / LEAD_REF_H) * grid.error_k[j]
    assert row.outside_c == pytest.approx(expected, abs=1e-3)
    assert error.lead_scale(0.0) == 0.0
    assert error.lead_scale(48 * HOUR) == error.lead_scale(96 * HOUR)


def test_the_drift_stays_within_about_one_and_a_half_kelvin() -> None:
    """Over many seeds the realistic drift has a standard deviation of about 0.75 K."""
    w = weather()
    values = np.concatenate(
        [hour_grid(w, ForecastErrorModel.realistic(seed)).drift_k for seed in range(200)]
    )
    assert float(np.std(values)) == pytest.approx(0.75, abs=0.15)


def test_draws_depend_on_the_seed_only() -> None:
    """Two feeds with the same seed give the same rows; another seed differs."""
    w = weather()
    a = SimForecast.of(w, ForecastErrorModel.realistic(3)).value(T0 + 50 * HOUR, T0 + 44 * HOUR)
    b = SimForecast.of(w, ForecastErrorModel.realistic(3)).value(T0 + 50 * HOUR, T0 + 44 * HOUR)
    c = SimForecast.of(w, ForecastErrorModel.realistic(4)).value(T0 + 50 * HOUR, T0 + 44 * HOUR)
    assert a == b
    assert a != c


def test_the_ahead_bias_ramps_in_with_the_lead() -> None:
    """A future-only bias is 0 at lead 0 and full from three hours on."""
    w = weather()
    plain = SimForecast.of(w, ForecastErrorModel.perfect())
    biased = SimForecast.of(w, replace(ForecastErrorModel.perfect(), ahead_bias_k=3.0))
    issued = T0 + 40 * HOUR
    for lead, share in ((0, 0.0), (1, 1 / 3), (3, 1.0), (6, 1.0)):
        ts = issued + lead * HOUR
        high, low = biased.value(ts, issued).outside_c, plain.value(ts, issued).outside_c
        assert high is not None
        assert low is not None
        delta = high - low
        assert delta == pytest.approx(3.0 * share, abs=1e-3)


def test_measured_hours_are_the_readings_around_each_passed_hour() -> None:
    """The mean of the readings in (ts - 30 min, ts + 30 min], once that hour has passed."""
    w = weather()
    feed = SimForecast.of(w, ForecastErrorModel.perfect(), bias_window_h=3.0)
    for k in range(5 * 60):
        ts = T0 + k * 60.0
        feed.observe(ts, 1.0 if ts <= T0 + 2.5 * HOUR else 3.0)
    measured = dict(feed.measured_hours(T0 + 5 * HOUR - 60.0))
    assert set(measured) == {T0 + 2 * HOUR, T0 + 3 * HOUR, T0 + 4 * HOUR}
    assert measured[T0 + 2 * HOUR] == pytest.approx(1.0)
    assert measured[T0 + 3 * HOUR] == pytest.approx(3.0)


def test_reads_are_cached_for_five_minutes() -> None:
    """A read is reused within the refresh time, as the service's feed does."""
    feed = SimForecast.of(weather(), ForecastErrorModel.perfect())
    first = feed.stored(at(T0 + 30 * HOUR), 2.0)
    assert feed.stored(at(T0 + 30 * HOUR + 240.0), 2.0) is first
    assert feed.stored(at(T0 + 30 * HOUR + 300.0), 2.0) is not first
    assert feed.reads == 2


def test_a_missing_forecast_is_none_and_an_outage_ages_it() -> None:
    """Missing: no forecast. Outage: the issue freezes and the lead falls back as stale."""
    w = weather()
    assert (
        SimForecast.of(w, replace(ForecastErrorModel.perfect(), missing=True)).stored(
            at(T0 + 30 * HOUR), 2.0
        )
        is None
    )
    error = replace(ForecastErrorModel.perfect(), outage_from_s=20 * HOUR, outage_to_s=40 * HOUR)
    feed = SimForecast.of(w, error)
    issues = []
    for hour in (19.5, 20.5, 30.5, 41.5):
        stored = feed.stored(at(T0 + hour * HOUR), 2.0)
        assert stored is not None
        issues.append(stored.issued_ts)
        now = datetime.fromtimestamp(T0 + hour * HOUR, UTC)
        result = effective_outside(
            stored.hours,
            now,
            float(w.outside_c[round(hour * 60)]),
            issued_ts=stored.issued_ts,
            lead_h=6.0,
            weight_now=0.3,
            max_disagreement_k=3.0,
            max_age_s=6 * HOUR,
        )
        if hour == 30.5:
            assert result.reason is not None
            assert result.reason.value == "forecast_stale"
        else:
            assert result.source.value == "forecast"
    assert issues == [T0 + 19 * HOUR, T0 + 19 * HOUR, T0 + 19 * HOUR, T0 + 41 * HOUR]
