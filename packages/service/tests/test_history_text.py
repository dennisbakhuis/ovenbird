"""Text samples, HeishaMon stats samples and the schema 7 migration of history."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from ovenbird.history import HistoryDatabase, Retention, Sample, SampleKind, open_history
from ovenbird.history.database import TextSample, heartbeat_samples, text_from_reading
from ovenbird.history.schema import bundled_migrations, connect, migrate, user_version
from ovenbird.runtime import Runtime
from ovenbird.testing import FakeClock
from ovenbird_core import Heartbeat, Instant, Reading, SourceKind

T0 = 1_800_000_000.0
DAY = 86_400.0
ERROR = "main/Error"
OUTLET = "main/Main_Outlet_Temp"


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    """Return the path of the history database inside the temporary folder."""
    return tmp_path / "history.db"


@pytest.fixture
def db(db_path: Path) -> Iterator[HistoryDatabase]:
    """Open a history database for the test and close it afterwards."""
    database = HistoryDatabase(open_history(db_path))
    yield database
    database.close()


def text(ts: float, value: str, signal: str = ERROR) -> TextSample:
    """Build a text sample of ``signal`` at ``ts``."""
    return TextSample(signal, ts, value)


def texts(path: Path, signal: str = ERROR) -> list[tuple[float, str]]:
    """Return the stored ``(ts, value)`` text samples of ``signal``."""
    with sqlite3.connect(path) as conn:
        rows = conn.execute(
            "SELECT ts, value FROM text_sample JOIN signal ON signal.id = signal_id "
            "WHERE name = ? ORDER BY ts",
            (signal,),
        ).fetchall()
    return [(float(ts), str(value)) for ts, value in rows]


def schema_6_database(path: Path) -> None:
    """Create a history database at schema 6 with one numeric signal and samples."""
    conn = connect(path)
    try:
        migrate(conn, bundled_migrations()[:6])
        conn.execute("INSERT INTO signal (name, unit, kind) VALUES (?, '°C', 'number')", (OUTLET,))
        conn.execute("INSERT INTO sample (signal_id, ts, value) VALUES (1, ?, 30.5)", (T0,))
        conn.execute(
            "INSERT INTO rollup VALUES (60, 1, ?, 1830.0, 60.0, 30.5, 30.5, 30.5, ?)", (T0, T0)
        )
    finally:
        conn.close()


def test_migration_7_upgrades_a_schema_6_database(db_path: Path) -> None:
    """A schema 6 database keeps its signals, samples and rollups and gains the new tables."""
    schema_6_database(db_path)
    conn = open_history(db_path)
    try:
        assert user_version(conn) == len(bundled_migrations()) >= 7
        assert conn.execute("SELECT id, name, unit, kind FROM signal").fetchall() == [
            (1, OUTLET, "°C", "number")
        ]
        assert conn.execute("SELECT signal_id, ts, value FROM sample").fetchall() == [(1, T0, 30.5)]
        assert conn.execute("SELECT count(*) FROM rollup").fetchone()[0] == 1
        conn.execute("INSERT INTO signal (name, unit, kind) VALUES ('t', NULL, 'text')")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO signal (name, unit, kind) VALUES ('u', NULL, 'blob')")
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master")}
        assert {"text_sample", "text_sample_ts", "daily"} <= tables
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        conn.close()


def test_text_samples_are_stored_on_change(db: HistoryDatabase, db_path: Path) -> None:
    """Text values are stored when they change, never out of order, as a ``text`` signal."""
    result = db.write_batch(
        [], [text(T0, "No error"), text(T0 + 10, "No error"), text(T0 + 20, "H62")]
    )
    assert result.texts == 2
    db.write_batch([], [text(T0 + 5, "F12"), text(T0 + 30, "H62")])
    assert texts(db_path) == [(T0, "No error"), (T0 + 20, "H62")]
    with sqlite3.connect(db_path) as conn:
        kind = conn.execute("SELECT kind FROM signal WHERE name = ?", (ERROR,)).fetchone()[0]
    assert kind == "text"


def test_text_retention_keeps_the_newest_value(db: HistoryDatabase, db_path: Path) -> None:
    """Text samples follow the raw retention but each signal keeps its newest value."""
    now = T0 + 30 * DAY
    db.write_batch(
        [],
        [
            text(T0, "No error"),
            text(T0 + DAY, "H62"),
            text(T0, "NOT SET", "1wire/x/alias"),
            text(now - DAY, "No error"),
        ],
    )
    assert db.apply_retention(Retention(raw_days=14.0), now) == 2
    assert texts(db_path) == [(now - DAY, "No error")]
    assert texts(db_path, "1wire/x/alias") == [(T0, "NOT SET")]


def test_text_from_reading_skips_numbers_and_retained() -> None:
    """Only live text readings become text samples."""
    clock = FakeClock(T0)
    live = Reading(ERROR, "H62", None, clock(), SourceKind.HEISHAMON)
    assert text_from_reading(live) == TextSample(ERROR, T0, "H62")
    retained = Reading(ERROR, "H62", None, clock(), SourceKind.HEISHAMON, retained=True)
    assert text_from_reading(retained) is None
    assert text_from_reading(Reading(OUTLET, 30.0, "°C", clock(), SourceKind.HEISHAMON)) is None
    assert text_from_reading(Reading("x", True, None, clock(), SourceKind.MQTT)) is None


def heartbeat(ts: float, uptime_s: float, *, retained: bool = False) -> Heartbeat:
    """Build a heartbeat at ``ts`` with a few of the stats fields."""
    return Heartbeat(
        Instant.from_unix(ts),
        retained,
        uptime_s=uptime_s,
        total_reads=100,
        voltage_v=3.3,
        wifi_pct=-1,
        board="ESP32",
    )


def test_heartbeat_samples_are_the_stats_numbers() -> None:
    """A live heartbeat becomes one ``heishamon/<field>`` sample per number it reports."""
    samples = heartbeat_samples(heartbeat(T0, 5.0))
    assert {sample.signal: (sample.value, sample.unit) for sample in samples} == {
        "heishamon/uptime_s": (5.0, "s"),
        "heishamon/total_reads": (100.0, None),
        "heishamon/voltage_v": (3.3, "V"),
        "heishamon/wifi_pct": (-1.0, "%"),
    }
    assert {(sample.kind, sample.ts) for sample in samples} == {(SampleKind.NUMBER, T0)}
    assert heartbeat_samples(heartbeat(T0, 5.0, retained=True)) == []


class Sink:
    """History sink that keeps what it is offered."""

    def __init__(self) -> None:
        """Start empty."""
        self.items: list[Sample | TextSample] = []

    def offer(self, sample: Sample | TextSample) -> None:
        """Keep the item."""
        self.items.append(sample)

    def healthy(self) -> bool:
        """Always healthy."""
        return True

    def starting(self) -> bool:
        """Never starting."""
        return False


def uptimes(sink: Sink) -> list[float]:
    """Return the times of the offered uptime samples."""
    return [
        item.ts
        for item in sink.items
        if isinstance(item, Sample) and item.signal == "heishamon/uptime_s"
    ]


def test_runtime_records_stats_once_a_minute_and_at_a_reboot() -> None:
    """Stats arrive every few seconds; history gets them once a minute and after a reboot."""
    sink = Sink()
    runtime = Runtime(history=sink)
    for offset in range(0, 125, 5):
        runtime.apply(heartbeat(T0 + offset, 1000.0 + offset))
    runtime.apply(heartbeat(T0 + 126, 2.0))
    assert uptimes(sink) == [T0, T0 + 60, T0 + 120, T0 + 126]
    assert runtime.store.heishamon_status(Instant.from_unix(T0 + 126)).alive


def test_runtime_records_text_readings() -> None:
    """Live text readings reach history as text samples."""
    sink = Sink()
    runtime = Runtime(history=sink)
    runtime.apply(Reading(ERROR, "H62", None, Instant.from_unix(T0), SourceKind.HEISHAMON))
    assert sink.items == [TextSample(ERROR, T0, "H62")]
