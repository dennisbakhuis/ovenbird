"""Grid per day: counter glitches, plausibility, a changed setup, a moved weather location."""

from __future__ import annotations

import asyncio
import sqlite3
from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from ovenbird.config import Settings
from ovenbird.grid.day import GridConfig, counter_kwh
from ovenbird.history.days import DailyBook
from ovenbird.history.schema import open_history
from ovenbird.history.weatherdays import WeatherDayRow, write_weather_days
from ovenbird.insight.daily import local_day
from ovenbird.weather.providers import Forecast
from ovenbird.weather.service import WeatherService
from ovenbird_core import Instant

ZONE = "Europe/Amsterdam"
T1 = "ha/sensor.import_t1"
T2 = "ha/sensor.import_t2"
PV = "ha/sensor.pv_power"
ELECTRIC = "main/Heat_Power_Consumption"
HEAT = "main/Heat_Power_Production"


class Store:
    """Write rollups straight into a migrated history database."""

    def __init__(self, path: Path) -> None:
        """Open the history at ``path``."""
        self.conn = open_history(path)
        self.ids: dict[str, int] = {}

    def put(self, name: str, step: int, bucket: float, value: float) -> None:
        """Store one full bucket."""
        if name not in self.ids:
            self.conn.execute(
                "INSERT INTO signal (name, unit, kind) VALUES (?, NULL, 'number')", (name,)
            )
            self.ids[name] = int(
                self.conn.execute("SELECT id FROM signal WHERE name = ?", (name,)).fetchone()[0]
            )
        self.conn.execute(
            "INSERT OR REPLACE INTO rollup VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (step, self.ids[name], bucket, value * step, step, value, value, value, bucket + step),
        )


def midnight(day: date) -> float:
    """Return local midnight as unix seconds."""
    return datetime(day.year, day.month, day.day, tzinfo=ZoneInfo(ZONE)).timestamp()


def test_a_counter_glitch_to_zero_is_ignored(tmp_path: Path) -> None:
    """A dip to zero that recovers is not energy."""
    store = Store(tmp_path / "history.db")
    day = date(2027, 1, 10)
    start = midnight(day)
    store.put(T1, 60, start - 60, 12345.0)
    store.put(T1, 60, start + 600, 12346.0)
    store.put(T1, 60, start + 660, 0.0)
    store.put(T1, 60, start + 720, 12346.1)
    store.put(T1, 60, start + 80000, 12350.0)
    found = counter_kwh(store.conn, [T1], local_day(day, ZONE))
    assert found == pytest.approx(5.0)


def test_one_tariff_glitching_to_zero(tmp_path: Path) -> None:
    """A glitch of one tariff counter does not book the other tariff twice."""
    store = Store(tmp_path / "history.db")
    day = date(2027, 1, 10)
    start = midnight(day)
    store.put(T1, 60, start - 60, 8000.0)
    store.put(T2, 60, start - 60, 9000.0)
    store.put(T2, 60, start + 600, 0.0)
    store.put(T2, 60, start + 660, 9000.5)
    store.put(T1, 60, start + 80000, 8003.0)
    found = counter_kwh(store.conn, [T1, T2], local_day(day, ZONE))
    assert found == pytest.approx(3.5)


def test_changing_the_grid_config_keeps_days_without_source(tmp_path: Path) -> None:
    """A new signature never blanks days whose rollups are gone."""
    store = Store(tmp_path / "history.db")
    first = date(2027, 1, 10)
    start = midnight(first)
    for minute in range(2 * 1440):
        ts = start + minute * 60
        store.put(ELECTRIC, 60, ts, 500.0)
        store.put(HEAT, 60, ts, 2000.0)
    store.put(T1, 60, start - 60, 0.0)
    store.put(T1, 60, start + 86_400 - 60, 8.0)
    store.put(T1, 60, start + 2 * 86_400 - 60, 20.0)
    now = start + 3 * 86_400
    book = DailyBook(None, timezone=ZONE)
    book.configure(timezone=ZONE, grid=GridConfig(import_counters=(T1,)))
    while book.step(store.conn, now):
        pass
    query = "SELECT day, grid_import_kwh FROM daily ORDER BY day"
    before = store.conn.execute(query).fetchall()
    store.conn.execute("DELETE FROM rollup WHERE step = 60 AND bucket < ?", (start + 86_400,))
    book.configure(timezone=ZONE, grid=GridConfig(import_counters=(T1,), pv_power=PV))
    while book.step(store.conn, now):
        pass
    after = store.conn.execute(query).fetchall()
    assert after == before
    assert after[1][1] == pytest.approx(8.0)


class Sink:
    """Store archive days at once."""

    def __init__(self, path: Path) -> None:
        """Keep the history path."""
        self.path = path

    def offer_weather_days(self, rows: list[WeatherDayRow]) -> None:
        """Write the rows."""
        conn = open_history(self.path)
        try:
            write_weather_days(conn, rows)
        finally:
            conn.close()


class Archive:
    """Answer with the latitude as the mean."""

    def __init__(self) -> None:
        """Start without calls."""
        self.calls: list[tuple[float, date, date]] = []

    def fetch_daily(
        self, latitude: float, longitude: float, start: date, end: date
    ) -> dict[date, float]:
        """Return one day per date."""
        self.calls.append((latitude, start, end))
        return {start + timedelta(days=n): latitude for n in range((end - start).days + 1)}


class NoProvider:
    """A forecast provider that is never asked."""

    name = "none"

    def fetch(self, latitude: float, longitude: float, now: float) -> Forecast:
        """Refuse."""
        raise AssertionError("no forecast expected")


class Clock:
    """A settable clock."""

    def __init__(self, ts: float) -> None:
        """Start at ``ts`` unix seconds."""
        self.ts = ts

    def __call__(self) -> Instant:
        """Return the current instant."""
        return Instant(self.ts, datetime.fromtimestamp(self.ts, UTC))


def test_a_changed_location_discards_the_old_archive(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    """A location beyond the tolerance replaces the stored archive and normals."""
    path = tmp_path / "history.db"
    open_history(path).close()
    archive = Archive()
    settings = make_settings(weather_enabled=True, weather_latitude=52.1, weather_longitude=4.3)
    clock = Clock(datetime(2027, 2, 1, 12, tzinfo=UTC).timestamp())
    service = WeatherService(
        settings, clock, NoProvider(), history_path=path, archive=archive, day_sink=Sink(path)
    )
    while asyncio.run(service.poll_archive()):
        pass
    moved = make_settings(weather_enabled=True, weather_latitude=37.0, weather_longitude=-4.0)
    service.reconfigure(moved)
    clock.ts += 2 * 86_400
    asyncio.run(service.poll_archive())
    conn = sqlite3.connect(path)
    means = conn.execute(
        "SELECT DISTINCT mean_c FROM weather_day WHERE day < '2021-01-01'"
    ).fetchall()
    conn.close()
    assert means == [(37.0,)]


def test_a_genuine_reset_counts_from_the_new_value(tmp_path: Path) -> None:
    """A drop that stays low is a reset, counted from the new value."""
    store = Store(tmp_path / "history.db")
    day = date(2027, 1, 10)
    start = midnight(day)
    store.put(T1, 60, start - 60, 12345.0)
    store.put(T1, 60, start + 600, 12346.0)
    store.put(T1, 60, start + 660, 2.0)
    store.put(T1, 60, start + 720, 4.0)
    store.put(T1, 60, start + 80000, 6.0)
    assert counter_kwh(store.conn, [T1], local_day(day, ZONE)) == pytest.approx(5.0)


def test_a_glitch_across_midnight_is_ignored_on_both_days(tmp_path: Path) -> None:
    """A glitch spanning local midnight is ignored from either side."""
    store = Store(tmp_path / "history.db")
    day = date(2027, 1, 10)
    start = midnight(day)
    store.put(T1, 60, start - 3600, 100.0)
    store.put(T1, 60, start - 60, 0.0)
    store.put(T1, 60, start + 60, 100.5)
    store.put(T1, 60, start + 80000, 103.0)
    assert counter_kwh(store.conn, [T1], local_day(day, ZONE)) == pytest.approx(3.0)


def test_an_implausible_day_is_not_stored(tmp_path: Path) -> None:
    """A day above the plausibility cap has no figure."""
    store = Store(tmp_path / "history.db")
    day = date(2027, 1, 10)
    start = midnight(day)
    store.put(T1, 60, start - 60, 100.0)
    store.put(T1, 60, start + 80000, 900.0)
    assert counter_kwh(store.conn, [T1], local_day(day, ZONE)) is None


def test_migration_10_upgrades_a_schema_9_database(tmp_path: Path) -> None:
    """Schema 10 adds the weather location columns and keeps the rows."""
    from ovenbird.history.schema import bundled_migrations, connect, migrate, user_version

    target = tmp_path / "history.db"
    conn = connect(target)
    try:
        migrate(conn, bundled_migrations()[:9])
        conn.execute("INSERT INTO weather_day VALUES ('2020-01-01', 4.0, 'archive', 1.0)")
    finally:
        conn.close()
    conn = open_history(target)
    try:
        assert user_version(conn) == len(bundled_migrations()) >= 10
        assert conn.execute("SELECT mean_c, latitude, longitude FROM weather_day").fetchall() == [
            (4.0, None, None)
        ]
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        conn.close()


def test_a_refill_opens_each_archived_month_once_per_step(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each refill step opens an archived month at most once."""
    import json
    import shutil
    import zipfile

    from ovenbird.history import days

    live = tmp_path / "history.db"
    store = Store(live)
    first = date(2027, 1, 29)
    start = midnight(first)
    for day in range(6):
        store.put(T1, 60, start + day * 86_400 - 60, float(day))
        store.put(ELECTRIC, 60, start + day * 86_400 + 60, 500.0)
        store.put(HEAT, 60, start + day * 86_400 + 60, 2000.0)
    store.conn.close()
    archive = tmp_path / "archive"
    archive.mkdir()
    for name in ("2027-01", "2027-02"):
        with zipfile.ZipFile(archive / f"{name}.zip", "w") as zf:
            zf.write(live, "history.db")
            zf.writestr(
                "manifest.json", json.dumps({"coverage": {"60": {"first": "2027-01-28T23:00:00Z"}}})
            )
    conn = open_history(live)
    now = start + 8 * 86_400
    book = DailyBook(archive, timezone=ZONE)
    book.configure(timezone=ZONE)
    while book.step(conn, now):
        pass
    conn.execute("DELETE FROM rollup WHERE step = 60")
    openings: list[Path] = []
    original = days._month_database

    def counting(path: Path) -> AbstractContextManager[sqlite3.Connection]:
        """Record the opening."""
        openings.append(path)
        return original(path)

    monkeypatch.setattr(days, "_month_database", counting)
    book.configure(timezone=ZONE, grid=GridConfig(import_counters=(T1,)))
    more = True
    while more:
        openings.clear()
        more = book.step(conn, now)
        assert len(openings) == len(set(openings))
    signatures = {row[0] for row in conn.execute("SELECT grid_signature FROM daily")}
    assert signatures == {book.grid.signature}
    shutil.rmtree(archive)
