from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from ovenbird.config import Settings
from ovenbird.control import ControlLoop, controller_config
from ovenbird.control.forecastread import (
    FEED_REFRESH_S,
    ForecastFeed,
    ForecastWindow,
    load_measured_hours,
)
from ovenbird.history import HistoryDatabase, Sample, SampleKind, open_history
from ovenbird.history.forecast import ForecastRow, write_forecast
from ovenbird.mqtt import MqttIngest
from ovenbird.runtime import Runtime
from ovenbird.service import build_control
from ovenbird.testing import FakeClock, pump_messages
from ovenbird_core.control.forecast import HOUR_S, ForecastHour, StoredForecast

T0 = 1_800_000_000.0
SIGNAL = "main/Outside_Temp"
KEYS = (
    "outside_effective_c",
    "outside_effective_source",
    "outside_effective_reason",
    "outside_effective_forecast_c",
    "outside_effective_hours",
    "outside_effective_sun_wm2",
    "outside_effective_bias_k",
)


async def no_sleep(_: float) -> None:
    """Replace the asyncio sleep so the adapter does not wait during tests."""
    return


def write_issue(path: Path, issued: float, temp_c: float = 1.0) -> None:
    """Write one forecast issue with hourly rows from 26 h back to 12 h ahead."""
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = open_history(path)
    try:
        rows = [
            ForecastRow(issued, T0 + HOUR_S * h, temp_c, 80.0, 40.0, 3.0) for h in range(-26, 13)
        ]
        write_forecast(conn, rows)
    finally:
        conn.close()


def write_outside(path: Path, value: Callable[[float], float], hours_back: float = 26.0) -> None:
    """Write pump outside-temperature samples every 5 min over the last ``hours_back`` hours."""
    path.parent.mkdir(parents=True, exist_ok=True)
    db = HistoryDatabase(open_history(path))
    start = T0 - hours_back * HOUR_S
    samples = [
        Sample("main/Outside_Temp", "°C", SampleKind.NUMBER, ts, value(ts), 330.0)
        for ts in (start + 300.0 * i for i in range(int(hours_back * 12)))
    ]
    db.write_batch(samples)
    db.close()


def control(settings: Settings, clock: FakeClock) -> ControlLoop:
    """Build the service's control loop and feed it the standard pump messages."""
    runtime = Runtime(clock=clock)
    loop, _ = build_control(settings, runtime, None, sleep=no_sleep)
    ingest = MqttIngest(settings, runtime)
    for message in pump_messages():
        ingest.ingest(message)
    return loop


def state_of(loop: ControlLoop) -> dict[str, Any]:
    """Run one tick and return the controller state of its decision record."""
    record = json.loads(loop.tick().record)
    state: dict[str, Any] = record["controller_state"]
    return state


def no_measured(path: Path, signal: str, now_ts: float, window_h: float) -> tuple[()]:
    """Return no measured hours."""
    return ()


class Loader:
    """A forecast reader that counts its calls and can fail."""

    def __init__(self) -> None:
        """Start with no calls and a working reader."""
        self.calls: list[tuple[float, float]] = []
        self.fail = False

    def __call__(self, path: Path, now_ts: float, horizon_h: float) -> ForecastWindow:
        """Return a one-hour window issued at ``now_ts`` or raise when failing."""
        self.calls.append((now_ts, horizon_h))
        if self.fail:
            raise OSError("disk gone")
        return ForecastWindow((ForecastHour(T0, 2.0, None),), now_ts)


def test_settings_default_off_and_reach_the_controller(
    make_settings: Callable[..., Settings],
) -> None:
    """The settings are off by default and become the controller's forecast-lead config."""
    assert controller_config(make_settings()).forecast_lead.enabled is False
    lead = controller_config(
        make_settings(
            control_forecast_lead_enabled=True,
            control_forecast_lead_h=4.0,
            control_forecast_lead_weight_now=0.5,
            control_forecast_lead_max_disagreement_k=2.0,
            control_forecast_lead_max_age_s=3 * HOUR_S,
        )
    ).forecast_lead
    assert (lead.enabled, lead.lead_h, lead.weight_now) == (True, 4.0, 0.5)
    assert (lead.max_disagreement_k, lead.max_age_s) == (2.0, 3 * HOUR_S)


def test_settings_reject_values_out_of_range(make_settings: Callable[..., Settings]) -> None:
    """A lead below an hour or a weight above 1 is refused."""
    with pytest.raises(ValueError, match="control_forecast_lead_h"):
        make_settings(control_forecast_lead_h=0.5)
    with pytest.raises(ValueError, match="control_forecast_lead_weight_now"):
        make_settings(control_forecast_lead_weight_now=1.5)


def test_feed_reuses_a_read_within_the_refresh(tmp_path: Path) -> None:
    """A read is reused until the refresh time passes or the lead changes."""
    loader = Loader()
    feed = ForecastFeed(tmp_path / "history.db", load=loader, load_measured=no_measured)
    first = feed.read(T0, 6.0, SIGNAL, 24.0)
    assert first == StoredForecast((ForecastHour(T0, 2.0, None),), T0)
    assert feed.read(T0 + FEED_REFRESH_S - 1.0, 6.0, SIGNAL, 24.0) is first
    assert len(loader.calls) == 1
    feed.read(T0 + FEED_REFRESH_S, 6.0, SIGNAL, 24.0)
    feed.read(T0 + FEED_REFRESH_S, 3.0, SIGNAL, 24.0)
    feed.read(T0, 3.0, SIGNAL, 24.0)
    assert loader.calls == [
        (T0, 6.0),
        (T0 + FEED_REFRESH_S, 6.0),
        (T0 + FEED_REFRESH_S, 3.0),
        (T0, 3.0),
    ]


def test_feed_never_raises(tmp_path: Path) -> None:
    """A failed read gives the previous read, or an empty forecast before the first."""
    loader = Loader()
    loader.fail = True
    feed = ForecastFeed(tmp_path / "history.db", load=loader, load_measured=no_measured)
    assert feed.read(T0, 6.0, SIGNAL, 24.0) == StoredForecast()
    loader.fail = False
    good = feed.read(T0 + FEED_REFRESH_S, 6.0, SIGNAL, 24.0)
    loader.fail = True
    assert feed.read(T0 + 2 * FEED_REFRESH_S, 6.0, SIGNAL, 24.0) is good


def test_the_stored_forecast_reaches_the_tick(make_settings: Callable[..., Settings]) -> None:
    """Enabled, the service reads history.db and the record carries the blend."""
    settings = make_settings(control_forecast_lead_enabled=True)
    write_issue(settings.history_path, T0 - HOUR_S, temp_c=1.0)
    loop = control(settings, FakeClock(T0))
    assert loop.forecast_feed is not None
    state = state_of(loop)
    assert state["outside_effective_source"] == "forecast"
    assert state["outside_effective_reason"] is None
    assert state["outside_effective_forecast_c"] == pytest.approx(1.0)
    assert state["outside_effective_c"] == pytest.approx(0.3 * 3.0 + 0.7 * 1.0)
    assert state["outside_effective_sun_wm2"] == pytest.approx(80.0)


def test_enabled_without_a_stored_forecast_records_the_fallback(
    make_settings: Callable[..., Settings],
) -> None:
    """Enabled with an empty history, the measured value is recorded with the reason."""
    loop = control(make_settings(control_forecast_lead_enabled=True), FakeClock(T0))
    state = state_of(loop)
    assert state["outside_effective_source"] == "measured"
    assert state["outside_effective_reason"] == "no_forecast"
    assert state["outside_effective_c"] == pytest.approx(3.0)


def test_disabled_reads_nothing_and_records_nothing(
    make_settings: Callable[..., Settings],
) -> None:
    """Off, the forecast is not read and the record equals one of a loop without a feed."""
    settings = make_settings()
    write_issue(settings.history_path, T0 - HOUR_S)
    with_feed = control(settings, FakeClock(T0))
    loader = Loader()
    assert with_feed.forecast_feed is not None
    with_feed.forecast_feed.load = loader
    without_feed = control(settings, FakeClock(T0))
    without_feed.forecast_feed = None
    a, b = with_feed.tick(), without_feed.tick()
    assert loader.calls == []
    assert a.record == b.record
    assert not set(KEYS) & set(json.loads(a.record)["controller_state"])


def test_measured_hours_are_the_hour_means_around_each_hour(tmp_path: Path) -> None:
    """Each past whole hour gets the mean of the 15 min rollups within 30 min of it."""
    path = tmp_path / "history.db"
    write_outside(path, lambda ts: 1.0 if (ts // 900) % 2 else 3.0)
    found = load_measured_hours(path, SIGNAL, T0, 24.0)
    assert [ts for ts, _ in found] == [T0 - h * HOUR_S for h in range(23, 0, -1)]
    assert all(value == pytest.approx(2.0) for _, value in found)
    assert load_measured_hours(path, SIGNAL, T0, 0.0) == ()
    assert load_measured_hours(tmp_path / "none.db", SIGNAL, T0, 24.0) == ()


def test_measured_hours_skip_hours_with_too_little_data(tmp_path: Path) -> None:
    """An hour with fewer than two 15 min rollups around it has no measured value."""
    path = tmp_path / "history.db"
    write_outside(path, lambda ts: 2.0, hours_back=3.2)
    found = load_measured_hours(path, SIGNAL, T0, 24.0)
    assert [ts for ts, _ in found] == [T0 - h * HOUR_S for h in (3, 2, 1)]


def test_the_bias_correction_reaches_the_tick(make_settings: Callable[..., Settings]) -> None:
    """A thermometer 1.4 K below the stored forecast corrects the forecast by -1.4 K."""
    settings = make_settings(control_forecast_lead_enabled=True)
    write_issue(settings.history_path, T0 - HOUR_S, temp_c=4.4)
    write_outside(settings.history_path, lambda ts: 3.0)
    state = state_of(control(settings, FakeClock(T0)))
    assert state["outside_effective_source"] == "forecast"
    assert state["outside_effective_bias_k"] == pytest.approx(-1.4)
    assert state["outside_effective_forecast_c"] == pytest.approx(3.0)
    assert state["outside_effective_c"] == pytest.approx(3.0)
