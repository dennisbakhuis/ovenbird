"""The ``daily`` table: one row per completed local day, kept forever.

The figures are those of ``GET api/v1/insight/daily``
(:func:`ovenbird.insight.daily.day_items`, the same SQL on the 1 min rollups), so a
row and the endpoint's entry for that day agree exactly. Days follow the
installation's time zone (``control_timezone``); a row keeps the zone it was
computed in.

:class:`DailyBook` runs from the history writer's thread between batches. It
fills every completed day from the first data on that has no row yet, a chunk of
days per step: once at start (a backfill after the migration that created the
table, or after a restored or quarantined database) and every night after a day
has settled (:data:`SETTLE_S` after local midnight, when the last held values of the
day have reached its rollups). A day whose 1 min rollups are no longer complete in
``history.db`` (retention reached into it) is read from its month in the monthly
archive (:mod:`ovenbird.history.archive`) when there is one; otherwise from what
``history.db`` still holds. ``source`` says which (``rollup`` or ``archive``).

Retention never touches the table. The grid, PV and degree-day columns are left
``NULL`` here; later features fill them.
"""

from __future__ import annotations

import contextlib
import logging
import shutil
import sqlite3
import tempfile
import zipfile
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Final
from zoneinfo import ZoneInfo

from ovenbird.history.archive import BUILD_PREFIX, ArchiveFolder, Month, read_only
from ovenbird.insight.daily import STEP, LocalDay, day_items, local_day

LOGGER = logging.getLogger("ovenbird.history")
SETTLE_S: Final = 3600.0
INTERVAL_S: Final = 900.0
CHUNK_DAYS: Final = 31
SOURCE_ROLLUP: Final = "rollup"
SOURCE_ARCHIVE: Final = "archive"
FIGURES: Final = {
    "coverage": "coverage",
    "electric_kwh": "electric_kwh",
    "heat_kwh": "heat_kwh",
    "dhw_electric_kwh": "dhw_electric_kwh",
    "dhw_heat_kwh": "dhw_heat_kwh",
    "outside_mean_c": "outside_mean_c",
    "starts": "compressor_starts",
    "defrosts": "defrosts",
    "defrost_s": "defrost_s",
    "compressor_run_s": "run_s",
    "max_compressor_hz": "max_compressor_hz",
}
COLUMNS: Final = (
    "day",
    "start_ts",
    "end_ts",
    "timezone",
    *FIGURES,
    "source",
    "computed_at",
)
UPSERT_DAY: Final = (
    f"INSERT OR REPLACE INTO daily ({', '.join(COLUMNS)}) "  # noqa: S608
    f"VALUES ({', '.join('?' for _ in COLUMNS)})"
)


@dataclass(frozen=True, slots=True)
class DayRow:
    """One row of the ``daily`` table.

    Parameters
    ----------
    day
        The local day.
    timezone
        Time zone of its bounds.
    figures
        Column values by column name (see :data:`FIGURES`).
    source
        ``rollup`` (``history.db``) or ``archive`` (a month of the archive).
    computed_at
        When it was computed, unix seconds.
    """

    day: LocalDay
    timezone: str
    figures: dict[str, Any]
    source: str
    computed_at: float

    def values(self) -> tuple[Any, ...]:
        """Return the row's values in :data:`COLUMNS` order."""
        return (
            self.day.date.isoformat(),
            self.day.start,
            self.day.end,
            self.timezone,
            *(self.figures[name] for name in FIGURES),
            self.source,
            self.computed_at,
        )


def compute_rows(
    conn: sqlite3.Connection,
    windows: Sequence[LocalDay],
    timezone: str,
    *,
    source: str,
    now: float,
) -> list[DayRow]:
    """Compute the rows of ``windows`` from a database with 1 min rollups.

    Parameters
    ----------
    conn
        ``history.db`` or an archived month.
    windows
        Local days to compute.
    timezone
        Their time zone.
    source
        Value of the ``source`` column.
    now
        Unix time of the computation.
    """
    items = day_items(conn, windows, now)
    return [
        DayRow(day, timezone, {name: item[key] for name, key in FIGURES.items()}, source, now)
        for day, item in zip(windows, items, strict=True)
    ]


def write_rows(conn: sqlite3.Connection, rows: Sequence[DayRow]) -> None:
    """Insert or replace ``rows`` in one transaction."""
    if not rows:
        return
    conn.execute("BEGIN")
    try:
        conn.executemany(UPSERT_DAY, [row.values() for row in rows])
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise


def _first_bucket(conn: sqlite3.Connection) -> float | None:
    """Return the first 1 min rollup bucket of a database, ``None`` without one."""
    row = conn.execute("SELECT min(bucket) FROM rollup WHERE step = ?", (STEP,)).fetchone()
    return None if row is None or row[0] is None else float(row[0])


def _days(first: date, last: date) -> Iterator[date]:
    """Yield the dates from ``first`` to ``last``, both included."""
    day = first
    while day <= last:
        yield day
        day += timedelta(days=1)


@contextlib.contextmanager
def _month_database(path: Path) -> Iterator[sqlite3.Connection]:
    """Open an archived month read-only: a working copy as is, a frozen zip unpacked."""
    if path.suffix != ".zip":
        conn = read_only(path)
        try:
            yield conn
        finally:
            conn.close()
        return
    folder = Path(tempfile.mkdtemp(prefix=BUILD_PREFIX, dir=path.parent.parent))
    try:
        with zipfile.ZipFile(path) as zf:
            zf.extract("history.db", folder)
        conn = read_only(folder / "history.db")
        try:
            yield conn
        finally:
            conn.close()
    finally:
        shutil.rmtree(folder, ignore_errors=True)


class DailyBook:
    """Keeps the ``daily`` table filled from the history writer's thread.

    Parameters
    ----------
    archive_dir
        The monthly archive folder; ``None`` reads ``history.db`` only.
    timezone
        IANA time zone of the days.
    chunk_days
        Most days computed per step.
    settle_s
        Seconds after a day's end before it is computed.
    """

    def __init__(
        self,
        archive_dir: Path | None,
        *,
        timezone: str = "UTC",
        chunk_days: int = CHUNK_DAYS,
        settle_s: float = SETTLE_S,
    ) -> None:
        self.archive = None if archive_dir is None else ArchiveFolder(archive_dir)
        self.timezone = timezone
        self.chunk_days = chunk_days
        self.settle_s = settle_s

    def configure(self, *, timezone: str) -> None:
        """Set the time zone of the days computed from now on."""
        self.timezone = timezone

    def _archived(self) -> dict[Month, Path]:
        """Return the archived months and their files (a frozen zip before a working copy)."""
        if self.archive is None:
            return {}
        return {**self.archive.open_months(), **self.archive.frozen()}

    def _archive_first(self, months: dict[Month, Path]) -> float | None:
        """Return the first 1 min bucket the archive holds, ``None`` without any.

        Parameters
        ----------
        months
            Archive files by month.
        """
        if self.archive is None:
            return None
        for month, path in months.items():
            if path.suffix == ".zip":
                manifest = self.archive.manifest(month) or {}
                first = manifest.get("coverage", {}).get(str(STEP), {}).get("first")
                if isinstance(first, str):
                    return datetime.fromisoformat(first).timestamp()
                continue
            conn = read_only(path)
            try:
                found = _first_bucket(conn)
            finally:
                conn.close()
            if found is not None:
                return found
        return None

    def missing(self, conn: sqlite3.Connection, now: float) -> list[date]:
        """Return the completed days from the first data on without a row, oldest first.

        Parameters
        ----------
        conn
            The writer's ``history.db`` connection.
        now
            Current unix time.
        """
        zone = ZoneInfo(self.timezone)
        firsts = [
            found
            for found in (_first_bucket(conn), self._archive_first(self._archived()))
            if found is not None
        ]
        if not firsts:
            return []
        first = datetime.fromtimestamp(min(firsts), zone).date()
        last = datetime.fromtimestamp(now - self.settle_s, zone).date() - timedelta(days=1)
        stored = {str(row[0]) for row in conn.execute("SELECT day FROM daily")}
        return [day for day in _days(first, last) if day.isoformat() not in stored]

    def step(self, conn: sqlite3.Connection, now: float) -> bool:
        """Compute and store the next chunk of missing days.

        Parameters
        ----------
        conn
            The writer's ``history.db`` connection.
        now
            Current unix time.

        Returns
        -------
        bool
            Whether more days are missing after this step.
        """
        missing = self.missing(conn, now)
        if not missing:
            return False
        chunk = [local_day(day, self.timezone) for day in missing[: self.chunk_days]]
        live_first = _first_bucket(conn)
        months = self._archived()
        live: list[LocalDay] = []
        archived: dict[Month, list[LocalDay]] = {}
        for window in chunk:
            month = Month(window.date.year, window.date.month)
            complete = live_first is not None and live_first <= window.start
            if not complete and month in months:
                archived.setdefault(month, []).append(window)
            else:
                live.append(window)
        rows = compute_rows(conn, live, self.timezone, source=SOURCE_ROLLUP, now=now)
        for month, windows in archived.items():
            with _month_database(months[month]) as month_conn:
                rows += compute_rows(
                    month_conn, windows, self.timezone, source=SOURCE_ARCHIVE, now=now
                )
        write_rows(conn, rows)
        LOGGER.info(
            "daily table: %d day(s) from %s to %s stored",
            len(rows),
            chunk[0].date.isoformat(),
            chunk[-1].date.isoformat(),
        )
        return len(missing) > len(chunk)
