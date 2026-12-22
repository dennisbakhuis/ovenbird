"""The ``daily`` table: same figures as ``insight/daily``, nightly rows and the backfill."""

from __future__ import annotations

import json
import shutil
import sqlite3
import zipfile
from collections.abc import Iterator
from datetime import UTC, date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from ovenbird.history import HistoryDatabase, HistoryWriter, Retention, open_history
from ovenbird.history.database import Sample, SampleKind
from ovenbird.history.days import FIGURES, SOURCE_ARCHIVE, SOURCE_ROLLUP, DailyBook
from ovenbird.insight.daily import daily_payload
from ovenbird_core import HeishaSignal

ZONE = "Europe/Amsterdam"
START = datetime(2027, 1, 30, tzinfo=ZoneInfo(ZONE)).timestamp()
DAY = 86_400.0
DAYS = 4


def sample(signal: str, ts: float, value: float, kind: SampleKind = SampleKind.NUMBER) -> Sample:
    """Build a sample held for at most ten minutes."""
    return Sample(signal, None, kind, ts, value, 600.0)


def day_samples(start: float, days: int) -> Iterator[Sample]:
    """Yield a minute-by-minute pump history with cycles, defrosts and varying weather."""
    for minute in range(int(days * DAY / 60)):
        ts = start + minute * 60.0
        cycle = minute % 90
        running = cycle < 50
        hz = 0.0 if not running else 30.0 + (minute % 37)
        yield sample(HeishaSignal.COMPRESSOR_FREQ, ts, hz)
        yield sample(HeishaSignal.HEAT_POWER_CONSUMPTION, ts, 1200.0 if running else 0.0)
        yield sample(HeishaSignal.HEAT_POWER_PRODUCTION, ts, 4200.0 + 10 * (minute % 7) * running)
        yield sample(HeishaSignal.DHW_POWER_CONSUMPTION, ts, 0.0)
        yield sample(HeishaSignal.DHW_POWER_PRODUCTION, ts, 0.0)
        yield sample(HeishaSignal.OUTSIDE_TEMP, ts, float(-2 + (minute // 120) % 8))
        defrost = 1.0 if running and 20 <= cycle < 24 and minute % 270 < 90 else 0.0
        yield sample(HeishaSignal.DEFROSTING_STATE, ts, defrost, SampleKind.ENUM)
        yield sample(HeishaSignal.THREEWAY_VALVE_STATE, ts, 0.0, SampleKind.ENUM)


@pytest.fixture
def history(tmp_path: Path) -> Path:
    """Return a history database holding :data:`DAYS` days of pump data from :data:`START`."""
    path = tmp_path / "history.db"
    db = HistoryDatabase(open_history(path))
    try:
        batch: list[Sample] = []
        for item in day_samples(START, DAYS):
            batch.append(item)
            if len(batch) >= 5000:
                db.write_batch(batch)
                batch = []
        db.write_batch(batch)
    finally:
        db.close()
    return path


def stored(path: Path) -> dict[str, dict[str, object]]:
    """Return the ``daily`` rows by day."""
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute("SELECT * FROM daily ORDER BY day").fetchall()
    finally:
        conn.close()
    return {str(row["day"]): dict(row) for row in rows}


def fill(path: Path, book: DailyBook, now: float) -> None:
    """Run the book's steps until no day is missing."""
    conn = open_history(path)
    try:
        while book.step(conn, now):
            pass
    finally:
        conn.close()


def test_rows_equal_the_insight_daily_endpoint(history: Path) -> None:
    """Every stored figure equals the ``GET api/v1/insight/daily`` value of that day."""
    now = START + DAYS * DAY + 2 * 3600.0
    fill(history, DailyBook(None, timezone=ZONE), now)
    rows = stored(history)
    payload = daily_payload(
        history,
        now=datetime.fromtimestamp(now, UTC),
        days=DAYS + 1,
        timezone=ZONE,
    )
    entries = {entry["date"]: entry for entry in payload["days"] if not entry["partial"]}
    assert (
        set(rows)
        == set(entries)
        == {
            "2027-01-30",
            "2027-01-31",
            "2027-02-01",
            "2027-02-02",
        }
    )
    for day, row in rows.items():
        entry = entries[day]
        for column, key in FIGURES.items():
            if key == "max_compressor_hz":
                continue
            assert row[column] == entry[key], (day, column)
        assert row["source"] == SOURCE_ROLLUP
        assert row["timezone"] == ZONE
        assert row["max_compressor_hz"] == 66.0
        assert row["grid_import_kwh"] is None
        assert row["hdd"] is None
    assert rows["2027-01-31"]["electric_kwh"] is not None
    assert rows["2027-01-31"]["starts"] == 16


def test_a_day_is_stored_once_it_has_settled(history: Path) -> None:
    """Yesterday gets its row only an hour after local midnight; today never does."""
    book = DailyBook(None, timezone=ZONE)
    midnight = START + 2 * DAY
    fill(history, book, midnight + 1800.0)
    assert sorted(stored(history)) == ["2027-01-30"]
    fill(history, book, midnight + 3700.0)
    assert sorted(stored(history)) == ["2027-01-30", "2027-01-31"]


def test_the_backfill_works_in_chunks(history: Path) -> None:
    """A step stores at most a chunk of days and says whether more are missing."""
    book = DailyBook(None, timezone=ZONE, chunk_days=3)
    conn = open_history(history)
    try:
        now = START + DAYS * DAY + 7200.0
        assert book.step(conn, now) is True
        assert len(stored(history)) == 3
        assert book.step(conn, now) is False
        assert book.step(conn, now) is False
    finally:
        conn.close()
    assert len(stored(history)) == DAYS


def archive_month(history: Path, folder: Path, *, frozen: bool) -> Path:
    """Put a copy of ``history`` into the archive folder as the month 2027-01."""
    folder.mkdir(exist_ok=True)
    if not frozen:
        target = folder / "2027-01.db"
        shutil.copyfile(history, target)
        return target
    target = folder / "2027-01.zip"
    manifest = {"coverage": {"60": {"first": "2027-01-29T23:00:00Z"}}}
    with zipfile.ZipFile(target, "w") as zf:
        zf.write(history, "history.db")
        zf.writestr("manifest.json", json.dumps(manifest))
    return target


def drop_rollups_before(path: Path, cutoff: float) -> None:
    """Delete the rollups older than ``cutoff``, as retention does."""
    conn = sqlite3.connect(path)
    try:
        conn.execute("DELETE FROM rollup WHERE bucket < ?", (cutoff,))
        conn.commit()
    finally:
        conn.close()


@pytest.mark.parametrize("frozen", [False, True])
def test_days_retention_removed_come_from_the_archive(
    history: Path, tmp_path: Path, frozen: bool
) -> None:
    """Days no longer complete in history.db are read from their archived month."""
    now = START + DAYS * DAY + 7200.0
    reference = tmp_path / "reference.db"
    shutil.copyfile(history, reference)
    fill(reference, DailyBook(None, timezone=ZONE), now)
    expected = stored(reference)
    folder = tmp_path / "archive"
    archive_month(history, folder, frozen=frozen)
    drop_rollups_before(history, START + DAY + 3600.0)
    fill(history, DailyBook(folder, timezone=ZONE), now)
    rows = stored(history)
    assert rows["2027-01-30"]["source"] == SOURCE_ARCHIVE
    assert rows["2027-01-31"]["source"] == SOURCE_ARCHIVE
    assert rows["2027-02-01"]["source"] == SOURCE_ROLLUP
    for day in ("2027-01-30", "2027-01-31", "2027-02-01"):
        for column in FIGURES:
            assert rows[day][column] == expected[day][column], (day, column)
    assert not [item for item in tmp_path.iterdir() if item.name.startswith(".archive-")]


def test_retention_never_touches_the_daily_table(history: Path) -> None:
    """Rows stay after retention removed every rollup and sample of their days."""
    now = START + DAYS * DAY + 7200.0
    fill(history, DailyBook(None, timezone=ZONE), now)
    db = HistoryDatabase(open_history(history))
    try:
        db.apply_retention(Retention(raw_days=1.0, minute_days=1.0, hour_days=1.0), now + 30 * DAY)
    finally:
        db.close()
    assert len(stored(history)) == DAYS


def test_the_writer_keeps_the_table_filled(history: Path) -> None:
    """The history writer computes missing days between its batches."""
    now = START + DAYS * DAY + 7200.0
    writer = HistoryWriter(
        history,
        Retention(raw_days=None, minute_days=None),
        wall=lambda: now,
        daily=DailyBook(None, timezone=ZONE),
        disk_free=lambda _path: 10**12,
    )
    writer.run_once([])
    writer.run_once([])
    writer.stop()
    assert sorted(stored(history)) == [
        date(2027, 1, 30).isoformat(),
        "2027-01-31",
        "2027-02-01",
        "2027-02-02",
    ]


def drop_day(path: Path, start: float, end: float) -> None:
    """Delete the samples and rollups of ``[start, end)``, as if nothing was recorded then."""
    conn = sqlite3.connect(path)
    try:
        conn.execute("DELETE FROM rollup WHERE bucket >= ? AND bucket < ?", (start, end))
        conn.execute("DELETE FROM sample WHERE ts >= ? AND ts < ?", (start, end))
        conn.commit()
    finally:
        conn.close()


def figure(row: dict[str, object], column: str) -> float:
    """Return a numeric column of a stored row."""
    value = row[column]
    assert isinstance(value, int | float)
    return float(value)


def computed_at(path: Path) -> dict[str, float]:
    """Return when each row was computed, by day."""
    return {day: figure(row, "computed_at") for day, row in stored(path).items()}


def test_an_empty_day_is_filled_once_its_archive_arrives(history: Path, tmp_path: Path) -> None:
    """A day without data is not frozen: its archived month later fills it."""
    now = START + DAYS * DAY + 7200.0
    reference = tmp_path / "reference.db"
    shutil.copyfile(history, reference)
    drop_rollups_before(history, START + 2 * DAY)
    folder = tmp_path / "archive"
    archive_month(reference, folder, frozen=True).rename(folder / "2027-02.zip")
    book = DailyBook(folder, timezone=ZONE)
    fill(history, book, now)
    before = stored(history)
    assert before["2027-01-30"]["electric_kwh"] is None
    assert not before["2027-01-30"]["coverage"]
    archive_month(reference, folder, frozen=True)
    fill(history, book, now + 900.0)
    after = stored(history)
    assert after["2027-01-30"]["source"] == SOURCE_ARCHIVE
    assert figure(after["2027-01-30"], "coverage") > 0.99
    assert after["2027-01-30"]["electric_kwh"] is not None
    assert after["2027-02-01"]["computed_at"] == before["2027-02-01"]["computed_at"]


def test_a_partial_day_is_recomputed_when_its_data_grows(history: Path) -> None:
    """A row with low coverage is recomputed once more of its day reached history.db."""
    now = START + DAYS * DAY + 7200.0
    missing_from, missing_to = START + DAY + 12 * 3600.0, START + 2 * DAY
    restored = history.with_name("restored.db")
    shutil.copyfile(history, restored)
    drop_day(history, missing_from, missing_to)
    book = DailyBook(None, timezone=ZONE)
    fill(history, book, now)
    assert figure(stored(history)["2027-01-31"], "coverage") < 0.6
    db = HistoryDatabase(open_history(history))
    try:
        db.write_batch(
            item for item in day_samples(START, DAYS) if missing_from <= item.ts <= missing_to
        )
    finally:
        db.close()
    fill(history, book, now + 900.0)
    fill(restored, DailyBook(None, timezone=ZONE), now)
    assert figure(stored(history)["2027-01-31"], "coverage") > 0.99
    for column in FIGURES:
        assert stored(history)["2027-01-31"][column] == pytest.approx(
            stored(restored)["2027-01-31"][column]
        ), column


def test_settled_and_unchanged_rows_are_not_recomputed(history: Path) -> None:
    """A step without new data does nothing; neither does one after the data is gone."""
    now = START + DAYS * DAY + 7200.0
    drop_day(history, START + DAY + 12 * 3600.0, START + 2 * DAY)
    book = DailyBook(None, timezone=ZONE)
    fill(history, book, now)
    first = stored(history)
    conn = open_history(history)
    try:
        assert book.step(conn, now + 900.0) is False
    finally:
        conn.close()
    assert computed_at(history) == {day: figure(row, "computed_at") for day, row in first.items()}
    db = HistoryDatabase(open_history(history))
    try:
        db.apply_retention(Retention(raw_days=1.0, minute_days=1.0, hour_days=1.0), now + 30 * DAY)
    finally:
        db.close()
    fill(history, book, now + 30 * DAY)
    after = stored(history)
    for day, row in first.items():
        for column in FIGURES:
            assert after[day][column] == row[column], (day, column)
