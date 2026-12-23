"""Degree days, the archive backfill, grid per day and the periods endpoint."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable, Iterator
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from ovenbird.api.app import create_app
from ovenbird.config import Settings
from ovenbird.grid.day import GridConfig, counter_kwh, grid_day, power_kwh
from ovenbird.history.days import DailyBook
from ovenbird.history.schema import open_history
from ovenbird.history.weatherdays import (
    WeatherDayRow,
    archive_bounds,
    read_weather_days,
    write_weather_days,
)
from ovenbird.insight.daily import DHW_ELECTRIC, ELECTRIC, local_day
from ovenbird.insight.degreedays import degree_days, monthly_normals, normal_for_days
from ovenbird.insight.periods import period_bounds, period_id, periods_payload
from ovenbird.runtime import Runtime
from ovenbird.testing import FakeClock
from ovenbird.weather.providers import (
    ARCHIVE_URL,
    OpenMeteoArchive,
    WeatherError,
    archive_chunks,
    archive_url,
    parse_archive,
)
from ovenbird.weather.service import WeatherService

ZONE = "Europe/Amsterdam"
GRID_IMPORT = "ha/sensor.import_t1"
GRID_IMPORT_2 = "ha/sensor.import_t2"
GRID_EXPORT = "ha/sensor.export"
GRID_ROWS = (
    "SELECT day, grid_import_kwh, grid_signature FROM daily WHERE day >= '2027-01-10' ORDER BY day"
)
PV_POWER = "ha/sensor.pv_w"
IMPORT_W = "ha/sensor.import_w"
EXPORT_W = "ha/sensor.export_w"


class Rollups:
    """Writes 1 min and 15 min rollup rows into a history database."""

    def __init__(self, path: Path) -> None:
        """Open the database (created with the schema)."""
        self.conn = open_history(path)
        self.ids: dict[str, int] = {}

    def signal(self, name: str) -> int:
        """Return the id of a signal, adding it when new."""
        if name not in self.ids:
            self.conn.execute(
                "INSERT INTO signal (name, unit, kind) VALUES (?, NULL, 'number')", (name,)
            )
            self.ids[name] = int(
                self.conn.execute("SELECT id FROM signal WHERE name = ?", (name,)).fetchone()[0]
            )
        return self.ids[name]

    def put(self, name: str, step: int, bucket: float, value: float) -> None:
        """Store one full bucket whose mean and last value are ``value``."""
        self.conn.execute(
            "INSERT OR REPLACE INTO rollup VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                step,
                self.signal(name),
                bucket,
                value * step,
                step,
                value,
                value,
                value,
                bucket + step,
            ),
        )

    def series(self, name: str, step: int, start: float, values: list[float]) -> None:
        """Store consecutive buckets from ``start``."""
        for n, value in enumerate(values):
            self.put(name, step, start + n * step, value)


def window(day: date) -> Any:
    """Return the local day window in Amsterdam."""
    return local_day(day, ZONE)


@pytest.fixture
def rollups(tmp_path: Path) -> Iterator[Rollups]:
    """Yield a history database writer."""
    store = Rollups(tmp_path / "history.db")
    yield store
    store.conn.close()


def test_degree_days_and_dutch_weighting() -> None:
    """Degree days are the shortfall under the base; the weighting follows the month."""
    assert degree_days(5.0, date(2027, 1, 10), 18.0, False) == 13.0
    assert degree_days(20.0, date(2027, 1, 10), 18.0, False) == 0.0
    assert degree_days(None, date(2027, 1, 10), 18.0, False) is None
    assert degree_days(8.0, date(2027, 1, 10), 18.0, True) == pytest.approx(11.0)
    assert degree_days(8.0, date(2027, 3, 10), 18.0, True) == pytest.approx(10.0)
    assert degree_days(8.0, date(2027, 7, 10), 18.0, True) == pytest.approx(8.0)
    assert degree_days(8.0, date(2027, 7, 10), 15.0, False) == 7.0


def test_normals_average_the_reference_years() -> None:
    """A month's normal is the mean over the reference years of its total."""
    means = {}
    for year, temp in ((1991, 8.0), (1992, 6.0), (2021, -20.0)):
        for n in range(31):
            means[date(year, 1, 1) + timedelta(days=n)] = temp
    normals = monthly_normals(means, 18.0, False)
    assert normals == {1: pytest.approx(31 * 11.0)}
    assert normal_for_days(normals, [date(2027, 1, 1), date(2027, 1, 2)]) == pytest.approx(22.0)
    assert normal_for_days(normals, [date(2027, 2, 1)]) is None


def test_periods_group_days() -> None:
    """Months, years and seasons (August to July) hold their days."""
    day = date(2027, 2, 14)
    assert period_id(day, "month") == "2027-02"
    assert period_id(day, "year") == "2027"
    assert period_id(day, "season") == "2026-27"
    assert period_id(date(2027, 8, 1), "season") == "2027-28"
    assert period_bounds(day, "season") == (date(2026, 8, 1), date(2027, 7, 31))
    assert period_bounds(day, "month") == (date(2027, 2, 1), date(2027, 2, 28))


def test_counters_are_summed_before_the_increments_and_resets_are_skipped(
    rollups: Rollups,
) -> None:
    """Two tariffs add up, a reset adds nothing, and a day without data is not zero."""
    day = window(date(2027, 1, 10))
    rollups.put(GRID_IMPORT, 60, day.start - 60, 100.0)
    rollups.put(GRID_IMPORT_2, 60, day.start - 60, 50.0)
    rollups.put(GRID_IMPORT, 60, day.start + 600, 101.0)
    rollups.put(GRID_IMPORT_2, 60, day.start + 600, 50.0)
    rollups.put(GRID_IMPORT, 60, day.start + 1200, 101.0)
    rollups.put(GRID_IMPORT_2, 60, day.start + 1200, 52.0)
    rollups.put(GRID_IMPORT, 60, day.start + 1800, 0.5)
    rollups.put(GRID_IMPORT_2, 60, day.start + 1800, 0.0)
    rollups.put(GRID_IMPORT, 60, day.start + 2400, 1.5)
    rollups.put(GRID_IMPORT_2, 60, day.start + 2400, 0.0)
    assert counter_kwh(rollups.conn, [GRID_IMPORT, GRID_IMPORT_2], day) == pytest.approx(3.0 + 1.0)
    assert counter_kwh(rollups.conn, [GRID_IMPORT], window(date(2027, 1, 12))) is None
    assert counter_kwh(rollups.conn, [], day) is None


def test_a_counter_gap_lands_on_the_day_the_data_resumes(rollups: Rollups) -> None:
    """Energy of a silent day is not lost, and the silent day is empty, not zero."""
    first = window(date(2027, 1, 10))
    third = window(date(2027, 1, 12))
    rollups.put(GRID_EXPORT, 60, first.end - 60, 10.0)
    rollups.put(GRID_EXPORT, 60, third.start + 60, 14.0)
    rollups.put(GRID_EXPORT, 60, third.start + 120, 15.0)
    assert counter_kwh(rollups.conn, [GRID_EXPORT], window(date(2027, 1, 11))) is None
    assert counter_kwh(rollups.conn, [GRID_EXPORT], third) == pytest.approx(5.0)


def test_power_integration_and_net_power(rollups: Rollups) -> None:
    """Power integrates to kWh; net power splits by sign."""
    day = window(date(2027, 1, 10))
    rollups.series("ha/sensor.net", 60, day.start, [1000.0] * 30 + [-2000.0] * 30)
    assert power_kwh(rollups.conn, "ha/sensor.net", day, positive=True) == pytest.approx(0.5)
    assert power_kwh(rollups.conn, "ha/sensor.net", day, positive=False) == pytest.approx(1.0)
    assert power_kwh(rollups.conn, "ha/sensor.other", day) is None


def test_grid_day_prefers_counters_and_flags_estimates(rollups: Rollups) -> None:
    """A counter gives a firm figure; power only gives an estimate."""
    day = window(date(2027, 1, 10))
    rollups.put(GRID_IMPORT, 60, day.start - 60, 10.0)
    rollups.put(GRID_IMPORT, 60, day.start + 3600, 12.5)
    rollups.series(PV_POWER, 60, day.start, [600.0] * 60)
    firm = grid_day(rollups.conn, GridConfig(import_counters=(GRID_IMPORT,)), day)
    assert firm.import_kwh == pytest.approx(2.5)
    assert firm.export_kwh is None
    assert not firm.estimated
    mixed = grid_day(
        rollups.conn, GridConfig(import_counters=(GRID_IMPORT,), pv_power=PV_POWER), day
    )
    assert mixed.pv_kwh == pytest.approx(0.6)
    assert mixed.estimated
    assert (
        mixed.signature == GridConfig(import_counters=(GRID_IMPORT,), pv_power=PV_POWER).signature
    )


def test_heat_pump_solar_share_follows_the_load(rollups: Rollups) -> None:
    """The pump's electricity takes the solar share of the whole load of each quarter."""
    day = window(date(2027, 1, 10))
    for name, value in (
        (PV_POWER, 1000.0),
        (IMPORT_W, 500.0),
        (EXPORT_W, 0.0),
        (ELECTRIC, 800.0),
        (DHW_ELECTRIC, 0.0),
    ):
        rollups.series(name, 900, day.start, [value] * 4)
    config = GridConfig(import_power=IMPORT_W, export_power=EXPORT_W, pv_power=PV_POWER)
    found = grid_day(rollups.conn, config, day)
    assert found.hp_pv_kwh == pytest.approx(0.8 * (1000 / 1500))
    assert grid_day(rollups.conn, GridConfig(pv_power=PV_POWER), day).hp_pv_kwh is None


def test_daily_book_fills_and_refills_grid_columns(rollups: Rollups) -> None:
    """Rows get grid figures, and a changed configuration recomputes them."""
    zone = ZoneInfo(ZONE)
    first = date(2027, 1, 10)
    start = datetime(first.year, first.month, first.day, tzinfo=zone).timestamp()
    for minute in range(2 * 1440):
        ts = start + minute * 60
        rollups.put(ELECTRIC, 60, ts, 500.0)
        rollups.put("main/Heat_Power_Production", 60, ts, 2000.0)
    rollups.put(GRID_IMPORT, 60, start - 60, 0.0)
    rollups.put(GRID_IMPORT, 60, start + 86_400 - 60, 8.0)
    rollups.put(GRID_IMPORT, 60, start + 2 * 86_400 - 60, 20.0)
    now = start + 3 * 86_400
    book = DailyBook(None, timezone=ZONE)
    while book.step(rollups.conn, now):
        pass
    rows = rollups.conn.execute(GRID_ROWS).fetchall()
    assert [tuple(r) for r in rows] == [("2027-01-10", None, None), ("2027-01-11", None, None)]
    book.configure(timezone=ZONE, grid=GridConfig(import_counters=(GRID_IMPORT,)))
    while book.step(rollups.conn, now):
        pass
    rows = rollups.conn.execute(GRID_ROWS).fetchall()
    assert [r[1] for r in rows] == [pytest.approx(8.0), pytest.approx(12.0)]
    assert {r[2] for r in rows} == {book.grid.signature}
    assert not book.step(rollups.conn, now)


def archive_body(first: date, days: int, mean: float = 5.0) -> bytes:
    """Return an Open-Meteo archive response."""
    times = [(first + timedelta(days=n)).isoformat() for n in range(days)]
    return json.dumps({"daily": {"time": times, "temperature_2m_mean": [mean] * days}}).encode()


def test_archive_request_and_parsing() -> None:
    """The archive URL names the daily mean and the range; the parser skips holes."""
    url = archive_url(52.371, 4.904, date(2020, 1, 1), date(2020, 1, 3))
    assert url.startswith(ARCHIVE_URL)
    for part in ("temperature_2m_mean", "latitude=52.37", "start_date=2020-01-01"):
        assert part in url
    body = {"daily": {"time": ["2020-01-01", "2020-01-02"], "temperature_2m_mean": [3.5, None]}}
    first, last = date(2020, 1, 1), date(2020, 1, 3)
    assert parse_archive(body, first, last) == {date(2020, 1, 1): 3.5}
    with pytest.raises(WeatherError):
        parse_archive({}, first, last)
    assert archive_chunks(date(1991, 1, 1), date(1991, 1, 5)) == [
        (date(1991, 1, 1), date(1991, 1, 5))
    ]
    assert len(archive_chunks(date(1991, 1, 1), date(2026, 1, 1))) == 7


def test_archive_provider_uses_the_opener_and_refuses_long_ranges() -> None:
    """The provider only talks through its opener and bounds each request."""
    seen: list[str] = []

    def opener(url: str) -> bytes:
        """Record the URL and answer three days."""
        seen.append(url)
        return archive_body(date(2020, 1, 1), 3)

    days = OpenMeteoArchive(opener).fetch_daily(52.0, 4.0, date(2020, 1, 1), date(2020, 1, 3))
    assert sorted(days) == [date(2020, 1, 1), date(2020, 1, 2), date(2020, 1, 3)]
    assert len(seen) == 1
    with pytest.raises(WeatherError):
        OpenMeteoArchive(opener).fetch_daily(52.0, 4.0, date(1990, 1, 1), date(2020, 1, 3))

    def failing(url: str) -> bytes:
        """Fail like a network."""
        raise OSError("down")

    with pytest.raises(WeatherError):
        OpenMeteoArchive(failing).fetch_daily(52.0, 4.0, date(2020, 1, 1), date(2020, 1, 2))


class DaySink:
    """Keeps offered archive days and writes them to a history database."""

    def __init__(self, path: Path) -> None:
        """Remember the database."""
        self.path = path
        self.rows: list[WeatherDayRow] = []

    def offer_weather_days(self, rows: list[WeatherDayRow]) -> None:
        """Store the rows."""
        self.rows += rows
        conn = open_history(self.path)
        try:
            write_weather_days(conn, rows)
        finally:
            conn.close()


class FakeArchive:
    """An archive provider that answers every range with a constant mean."""

    def __init__(self) -> None:
        """Start without calls."""
        self.calls: list[tuple[date, date]] = []

    def fetch_daily(self, latitude: float, longitude: float, start: date, end: date) -> Any:
        """Return one day per date of the range."""
        self.calls.append((start, end))
        return {start + timedelta(days=n): 4.0 for n in range((end - start).days + 1)}


def weather_service(
    make_settings: Callable[..., Settings], path: Path, archive: FakeArchive | None, **extra: Any
) -> tuple[WeatherService, DaySink]:
    """Build a weather service with a fake clock, an archive and a day sink."""
    options = {"weather_enabled": True, "weather_latitude": 52.1, "weather_longitude": 4.3}
    settings = make_settings(**{**options, **extra})
    sink = DaySink(path)
    clock = FakeClock(datetime(2027, 2, 1, 12, tzinfo=UTC).timestamp())
    service = WeatherService(
        settings,
        clock,
        None,  # type: ignore[arg-type]
        history_path=path,
        archive=archive,
        day_sink=sink,
    )
    return service, sink


def test_archive_backfill_is_bounded_and_then_idle(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    """Two requests per poll from 1991 on, oldest first; caught up it asks once a day."""
    path = tmp_path / "history.db"
    open_history(path).close()
    archive = FakeArchive()
    service, _ = weather_service(make_settings, path, archive)
    assert asyncio.run(service.poll_archive())
    assert len(archive.calls) == 2
    assert archive.calls[0][0] == date(1991, 1, 1)
    while asyncio.run(service.poll_archive()):
        pass
    bounds = archive_bounds(path)
    assert bounds == (date(1991, 1, 1), date(2027, 1, 26))
    calls = len(archive.calls)
    assert not asyncio.run(service.poll_archive())
    assert len(archive.calls) == calls


def test_archive_stays_off_without_the_switch_a_provider_or_a_location(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    """No request without the weather switch, an archive provider or a location."""
    path = tmp_path / "history.db"
    open_history(path).close()
    archive = FakeArchive()
    service, _ = weather_service(make_settings, path, archive, weather_enabled=False)
    assert not asyncio.run(service.poll_archive())
    service, _ = weather_service(make_settings, path, None)
    assert not asyncio.run(service.poll_archive())
    service, _ = weather_service(
        make_settings, path, archive, weather_latitude=None, weather_longitude=None
    )
    assert not asyncio.run(service.poll_archive())
    assert archive.calls == []


def build_history(path: Path) -> None:
    """Write a history with three daily rows (Jan 2027), 30-year archive means and a prior year."""
    conn = open_history(path)
    try:
        rows = []
        for n in range(3):
            day = date(2027, 1, 10) + timedelta(days=n)
            rows.append((day.isoformat(), 0.0, 1.0, "UTC", 1.0, 10.0, 40.0, 0.0, 0.0, 3.0))
        conn.executemany(
            "INSERT INTO daily (day, start_ts, end_ts, timezone, coverage, electric_kwh, heat_kwh, "
            "dhw_electric_kwh, dhw_heat_kwh, outside_mean_c, source, computed_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'rollup', 0.0)",
            rows,
        )
        archive = []
        day = date(1991, 1, 1)
        while day <= date(2027, 1, 7):
            archive.append(WeatherDayRow(day, 8.0 if day.month in (1, 2, 12) else 14.0, 0.0))
            day += timedelta(days=1)
        write_weather_days(conn, archive)
        assert read_weather_days(conn)
    finally:
        conn.close()


def test_periods_payload_combines_measured_and_archive_days(tmp_path: Path) -> None:
    """Measured days win, archive days fill the earlier history, normals come from 1991-2020."""
    path = tmp_path / "history.db"
    build_history(path)
    now = datetime(2027, 1, 14, 9, tzinfo=UTC)
    body = periods_payload(
        path, now=now, by="month", timezone="UTC", base_c=18.0, weighted=False, archive_enabled=True
    )
    months = {p["id"]: p for p in body["periods"]}
    january = months["2027-01"]
    assert january["heat_kwh"] == pytest.approx(120.0)
    assert january["electric_kwh"] == pytest.approx(30.0)
    assert january["cop"] == pytest.approx(4.0)
    assert january["data_days"] == 3
    assert january["hdd"] == pytest.approx(7 * 10.0 + 3 * 15.0)
    assert january["archive_days"] == 7
    assert january["partial"] is True
    assert january["hdd_normal"] is not None
    assert january["kwh_per_hdd"] == pytest.approx(40.0 / 15.0, abs=0.01)
    assert months["2026-12"]["heat_kwh"] is None
    assert months["2026-12"]["hdd"] == pytest.approx(31 * 10.0)
    assert months["2026-12"]["archive_days"] == 31
    assert "2024-12" not in months or months["2024-12"]["cop"] is None
    assert body["archive"]["normals"] is True
    assert len(body["points"]) == 3
    assert body["points"][0]["hdd"] == pytest.approx(15.0)


def test_self_consumption_is_solar_minus_export_per_day(tmp_path: Path) -> None:
    """Days with solar energy and export give the energy used in the house and its share."""
    path = tmp_path / "history.db"
    build_history(path)
    conn = open_history(path)
    try:
        for day, pv, export in (
            ("2027-01-10", 10.0, 4.0),
            ("2027-01-11", 5.0, 6.0),
            ("2027-01-12", 8.0, None),
        ):
            conn.execute(
                "UPDATE daily SET pv_kwh = ?, grid_export_kwh = ? WHERE day = ?", (pv, export, day)
            )
    finally:
        conn.close()
    body = periods_payload(
        path,
        now=datetime(2027, 1, 14, 9, tzinfo=UTC),
        by="month",
        timezone="UTC",
        base_c=18.0,
        weighted=False,
        archive_enabled=True,
    )
    january = next(p for p in body["periods"] if p["id"] == "2027-01")
    assert january["self_consumed_kwh"] == pytest.approx(6.0)
    assert january["self_consumption_share"] == pytest.approx(6.0 / 15.0, abs=0.001)
    december = next(p for p in body["periods"] if p["id"] == "2026-12")
    assert december["self_consumed_kwh"] is None
    assert december["self_consumption_share"] is None


def test_season_view_has_scop_and_curves(tmp_path: Path) -> None:
    """A season's COP is its SCOP; the curves hold cumulative degree days and heat."""
    path = tmp_path / "history.db"
    build_history(path)
    body = periods_payload(
        path,
        now=datetime(2027, 1, 14, 9, tzinfo=UTC),
        by="season",
        timezone="UTC",
        base_c=18.0,
        weighted=True,
        archive_enabled=True,
    )
    current = next(p for p in body["periods"] if p["id"] == "2026-27")
    assert current["scop"] == current["cop"] == pytest.approx(4.0)
    assert body["hdd_weighted"] is True
    assert [c["id"] for c in body["curves"]] == ["2025-26", "2026-27"]
    points = body["curves"][1]["points"]
    assert points[0][0] == 0
    assert points[-1][2] == pytest.approx(120.0)


def test_periods_without_history_are_empty(tmp_path: Path) -> None:
    """A missing database yields only the current period, without figures."""
    body = periods_payload(
        tmp_path / "none.db",
        now=datetime(2027, 1, 14, tzinfo=UTC),
        by="year",
        timezone="UTC",
        base_c=18.0,
        weighted=False,
        archive_enabled=False,
    )
    assert [p["cop"] for p in body["periods"]] == [None] * len(body["periods"])
    assert body["archive"] == {
        "enabled": False,
        "days": 0,
        "first": None,
        "last": None,
        "normals": False,
    }


@pytest.fixture
def client(make_settings: Callable[..., Settings]) -> Iterator[TestClient]:
    """Yield a test client over a history with periods data."""
    settings = make_settings(control_timezone="UTC", insight_hdd_base_c=17.0)
    build_history(settings.history_path)
    clock = FakeClock(datetime(2027, 1, 14, 9, tzinfo=UTC).timestamp())
    with TestClient(create_app(Runtime(clock=clock), settings)) as test_client:
        yield test_client


def test_endpoint_answers_for_every_grouping_and_refuses_others(client: TestClient) -> None:
    """The endpoint serves month, year and season with the configured base, 422 otherwise."""
    for by in ("month", "year", "season"):
        response = client.get("/api/v1/insight/periods", params={"by": by})
        assert response.status_code == 200
        body = response.json()
        assert body["by"] == by
        assert body["hdd_base_c"] == 17.0
        assert body["periods"]
    assert client.get("/api/v1/insight/periods").json()["by"] == "month"
    assert client.get("/api/v1/insight/periods", params={"by": "week"}).status_code == 422


def test_archive_parser_keeps_only_the_requested_days() -> None:
    """Days outside the requested range, far-future ones included, are dropped."""
    body = {
        "daily": {
            "time": ["2019-12-31", "2020-01-02", "2020-01-04", "9999-12-31"],
            "temperature_2m_mean": [1.0, 2.0, 3.0, 4.0],
        }
    }
    assert parse_archive(body, date(2020, 1, 1), date(2020, 1, 3)) == {date(2020, 1, 2): 2.0}


def test_archive_gap_caps_a_stored_far_future_day(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    """A stored 9999-12-31 neither crashes the gap nor stops the backfill."""
    path = tmp_path / "history.db"
    conn = open_history(path)
    write_weather_days(
        conn,
        [WeatherDayRow(date(9999, 12, 31), 1.0, 0.0, latitude=52.1, longitude=4.3)],
    )
    conn.close()
    service, _ = weather_service(make_settings, path, FakeArchive())
    now = datetime(2027, 2, 1, 12, tzinfo=UTC).timestamp()
    assert service.archive_gap(now) is None


def test_archive_fetch_drops_far_future_days_from_a_hostile_reply() -> None:
    """A reply with a far-future day stores nothing outside the range asked for."""
    body = json.dumps(
        {"daily": {"time": ["2020-01-01", "9999-12-31"], "temperature_2m_mean": [1.0, 2.0]}}
    ).encode()
    days = OpenMeteoArchive(lambda _: body).fetch_daily(
        52.0, 4.0, date(2020, 1, 1), date(2020, 1, 3)
    )
    assert days == {date(2020, 1, 1): 1.0}
