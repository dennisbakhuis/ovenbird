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

A row is final once its coverage reaches :data:`SETTLED_COVERAGE`. A row below it
(an outage, a day before the first data, a day computed while its month was not
archived yet) is provisional: it keeps ``basis``, a fingerprint of the source it was
computed from (the number of 1 min rollup rows of the heating power signals in
``history.db``, or the name, size and time of the month's archive file). Once no day
is missing, each step recomputes the provisional rows whose source now has another
fingerprint, so a restored database, a late archive month or data written later
fill them, and a day without data is never frozen empty. A recomputation never
lowers the coverage: when the source holds less than before (retention reached into
the day and no archive has it), the row is kept and only its ``basis`` follows.

Retention never touches the table. The grid columns (``grid_import_kwh``,
``grid_export_kwh``, ``pv_kwh``, ``hp_pv_kwh``, ``grid_estimated``) come from
:mod:`ovenbird.grid.day` when grid or solar signals are configured; ``grid_signature``
fingerprints the configuration they were computed under, and rows with another
fingerprint get their grid columns recomputed (a chunk per step) once the table is
otherwise complete. Without configuration they stay ``NULL``. Degree days are not
stored: ``hdd`` stays ``NULL`` and :mod:`ovenbird.insight.periods` computes them from
``outside_mean_c`` when read, so a changed base applies to the whole history.
"""

from __future__ import annotations

import contextlib
import logging
import shutil
import sqlite3
import tempfile
import zipfile
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Final
from zoneinfo import ZoneInfo

from ovenbird.grid.day import GridConfig, GridDay, grid_day
from ovenbird.history.archive import BUILD_PREFIX, ArchiveFolder, Month, read_only
from ovenbird.insight.daily import ELECTRIC, HEAT, STEP, LocalDay, day_items, local_day
from ovenbird.sql import sql

LOGGER = logging.getLogger("ovenbird.history")
SETTLE_S: Final = 3600.0
INTERVAL_S: Final = 900.0
CHUNK_DAYS: Final = 31
SOURCE_ROLLUP: Final = "rollup"
SOURCE_ARCHIVE: Final = "archive"
SETTLED_COVERAGE: Final = 0.99
BASIS_SIGNALS: Final = (ELECTRIC, HEAT)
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
GRID_COLUMNS: Final = (
    "grid_import_kwh",
    "grid_export_kwh",
    "pv_kwh",
    "hp_pv_kwh",
    "grid_estimated",
    "grid_signature",
)
COLUMNS: Final = (
    "day",
    "start_ts",
    "end_ts",
    "timezone",
    *FIGURES,
    *GRID_COLUMNS,
    "source",
    "computed_at",
    "basis",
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
    basis
        Fingerprint of the source data (see the module notes); ``None`` when unknown.
    grid
        The grid and solar figures (empty without configured signals).
    """

    day: LocalDay
    timezone: str
    figures: dict[str, Any]
    source: str
    computed_at: float
    basis: str | None = None
    grid: GridDay = field(default_factory=GridDay)

    def values(self) -> tuple[Any, ...]:
        """Return the row's values in :data:`COLUMNS` order."""
        return (
            self.day.date.isoformat(),
            self.day.start,
            self.day.end,
            self.timezone,
            *(self.figures[name] for name in FIGURES),
            *grid_values(self.grid),
            self.source,
            self.computed_at,
            self.basis,
        )


def grid_values(grid: GridDay) -> tuple[Any, ...]:
    """Return a day's grid columns in :data:`GRID_COLUMNS` order."""
    estimated = None if grid.signature is None else int(grid.estimated)
    return (
        grid.import_kwh,
        grid.export_kwh,
        grid.pv_kwh,
        grid.hp_pv_kwh,
        estimated,
        grid.signature,
    )


def compute_rows(
    conn: sqlite3.Connection,
    windows: Sequence[LocalDay],
    timezone: str,
    *,
    source: str,
    now: float,
    grid: GridConfig | None = None,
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
    grid
        Grid and solar signals; ``None`` or an unconfigured one leaves the grid columns empty.
    """
    items = day_items(conn, windows, now)
    return [
        DayRow(
            day,
            timezone,
            {name: item[key] for name, key in FIGURES.items()},
            source,
            now,
            grid=grid_day(conn, grid, day) if grid is not None and grid.configured else GridDay(),
        )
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


def _live_basis(conn: sqlite3.Connection, window: LocalDay) -> str:
    """Return the fingerprint of a day in ``history.db``: its heating power rollup rows."""
    row = conn.execute(
        sql(
            "SELECT count(*) FROM rollup WHERE step = ? AND bucket >= ? AND bucket < ? "
            "AND signal_id IN (SELECT id FROM signal WHERE name IN ({marks}))",
            marks=len(BASIS_SIGNALS),
        ),
        (STEP, window.start, window.end, *BASIS_SIGNALS),
    ).fetchone()
    return f"{SOURCE_ROLLUP}:{int(row[0])}"


def _archive_basis(path: Path) -> str:
    """Return the fingerprint of an archived month: file name, size and modification time."""
    stat = path.stat()
    return f"{SOURCE_ARCHIVE}:{path.name}:{stat.st_size}:{stat.st_mtime_ns}"


def _coverage(value: Any) -> float:
    """Return a stored coverage for comparing, ``-1`` for none."""
    return -1.0 if value is None else float(value)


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
        self.grid = GridConfig()

    def configure(self, *, timezone: str, grid: GridConfig | None = None) -> None:
        """Set the time zone and the grid signals of the days computed from now on."""
        self.timezone = timezone
        if grid is not None:
            self.grid = grid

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

    def _source(
        self,
        conn: sqlite3.Connection,
        window: LocalDay,
        live_first: float | None,
        months: dict[Month, Path],
    ) -> tuple[Month | None, str]:
        """Return where a day is read from (its archived month, ``None`` for history.db).

        A day whose 1 min rollups ``history.db`` no longer holds completely is read from
        its archived month when there is one.

        Parameters
        ----------
        conn
            The writer's ``history.db`` connection.
        window
            The day.
        live_first
            First 1 min bucket of ``history.db``.
        months
            Archive files by month.

        Returns
        -------
        tuple
            The month (or ``None``) and the source's fingerprint.
        """
        month = Month(window.date.year, window.date.month)
        complete = live_first is not None and live_first <= window.start
        if not complete and month in months:
            with contextlib.suppress(OSError):
                return month, _archive_basis(months[month])
        return None, _live_basis(conn, window)

    def _compute(
        self, conn: sqlite3.Connection, windows: Sequence[LocalDay], now: float
    ) -> list[DayRow]:
        """Compute the rows of ``windows``, each from its source, with its fingerprint."""
        live_first = _first_bucket(conn)
        months = self._archived()
        live: list[LocalDay] = []
        archived: dict[Month, list[LocalDay]] = {}
        bases: dict[date, str] = {}
        for window in windows:
            month, bases[window.date] = self._source(conn, window, live_first, months)
            if month is None:
                live.append(window)
            else:
                archived.setdefault(month, []).append(window)
        rows = compute_rows(
            conn, live, self.timezone, source=SOURCE_ROLLUP, now=now, grid=self.grid
        )
        for month, chosen in archived.items():
            with _month_database(months[month]) as month_conn:
                rows += compute_rows(
                    month_conn,
                    chosen,
                    self.timezone,
                    source=SOURCE_ARCHIVE,
                    now=now,
                    grid=self.grid,
                )
        return [replace(row, basis=bases[row.day.date]) for row in rows]

    def stale(self, conn: sqlite3.Connection) -> list[tuple[date, float | None]]:
        """Return the provisional rows whose source changed, with their coverage, oldest first.

        Parameters
        ----------
        conn
            The writer's ``history.db`` connection.
        """
        rows = conn.execute(
            "SELECT day, coverage, basis FROM daily "
            "WHERE coverage IS NULL OR coverage < ? ORDER BY day",
            (SETTLED_COVERAGE,),
        ).fetchall()
        if not rows:
            return []
        live_first = _first_bucket(conn)
        months = self._archived()
        found = []
        for text, coverage, basis in rows:
            window = local_day(date.fromisoformat(str(text)), self.timezone)
            if self._source(conn, window, live_first, months)[1] != basis:
                found.append((window.date, coverage))
        return found

    def step(self, conn: sqlite3.Connection, now: float) -> bool:
        """Compute and store the next chunk of missing days, else of stale provisional rows.

        Parameters
        ----------
        conn
            The writer's ``history.db`` connection.
        now
            Current unix time.

        Returns
        -------
        bool
            Whether more days are missing (or, without missing days, more rows are
            stale) after this step.
        """
        missing = self.missing(conn, now)
        if missing:
            chunk = [local_day(day, self.timezone) for day in missing[: self.chunk_days]]
            write_rows(conn, self._compute(conn, chunk, now))
            LOGGER.info(
                "daily table: %d day(s) from %s to %s stored",
                len(chunk),
                chunk[0].date.isoformat(),
                chunk[-1].date.isoformat(),
            )
            return len(missing) > len(chunk)
        stale = self.stale(conn)
        if not stale:
            return self._refill_grid(conn)
        chosen = stale[: self.chunk_days]
        before = dict(chosen)
        rows = self._compute(conn, [local_day(day, self.timezone) for day, _ in chosen], now)
        better = [
            row
            for row in rows
            if _coverage(row.figures["coverage"]) >= _coverage(before[row.day.date])
        ]
        kept = [row for row in rows if row not in better]
        write_rows(conn, better)
        _rebase(conn, kept)
        LOGGER.info(
            "daily table: %d provisional day(s) recomputed, %d kept", len(better), len(kept)
        )
        return len(stale) > len(chosen) or self.grid.configured

    def _refill_grid(self, conn: sqlite3.Connection) -> bool:
        """Recompute the grid columns of rows computed under another configuration.

        A step stays bounded: it recomputes at most :attr:`chunk_days` days and opens at
        most one archived month (the days of the other months wait for a later step), so
        the writer thread is never held long. A stored figure is never replaced by
        ``None``: where the source of a day is gone (rollups dropped by retention and no
        archived month), the old figures are kept and only the signature moves on.

        Parameters
        ----------
        conn
            The writer's ``history.db`` connection.

        Returns
        -------
        bool
            Whether more rows are left for the next step.
        """
        if not self.grid.configured:
            return False
        rows = conn.execute(
            "SELECT day, grid_import_kwh, grid_export_kwh, pv_kwh, hp_pv_kwh, grid_estimated "
            "FROM daily WHERE grid_signature IS NOT ? ORDER BY day DESC LIMIT ?",
            (self.grid.signature, self.chunk_days + 1),
        ).fetchall()
        if not rows:
            return False
        live_first = _first_bucket(conn)
        months = self._archived()
        groups: dict[Month | None, list[tuple[LocalDay, tuple[Any, ...]]]] = {}
        for text, *old in rows[: self.chunk_days]:
            window = local_day(date.fromisoformat(str(text)), self.timezone)
            month, _ = self._source(conn, window, live_first, months)
            groups.setdefault(month, []).append((window, tuple(old)))
        updates = []
        for month, members in groups.items():
            if month is None:
                found = [(w, o, grid_day(conn, self.grid, w)) for w, o in members]
            else:
                with _month_database(months[month]) as month_conn:
                    found = [(w, o, grid_day(month_conn, self.grid, w)) for w, o in members]
            updates += [_grid_update_values(w.date, _keep_stored(g, o)) for w, o, g in found]
            if month is not None:
                break
        assignments = ", ".join(f"{name} = ?" for name in GRID_COLUMNS)
        conn.execute("BEGIN")
        try:
            conn.executemany(
                f"UPDATE daily SET {assignments} WHERE day = ?",  # noqa: S608
                updates,
            )
            conn.execute("COMMIT")
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        LOGGER.info("daily table: grid columns of %d day(s) recomputed", len(updates))
        return len(rows) > len(updates)


def _keep_stored(found: GridDay, old: tuple[Any, ...]) -> GridDay:
    """Return ``found`` with every figure it lacks taken from the stored ``old`` values.

    Parameters
    ----------
    found
        The recomputed figures.
    old
        The stored ``(import, export, pv, hp_pv, estimated)`` of the day.
    """
    stored_import, stored_export, stored_pv, stored_hp, stored_estimated = old
    if (
        found.import_kwh is None
        and found.export_kwh is None
        and found.pv_kwh is None
        and found.hp_pv_kwh is None
    ):
        return replace(
            found,
            import_kwh=stored_import,
            export_kwh=stored_export,
            pv_kwh=stored_pv,
            hp_pv_kwh=stored_hp,
            estimated=bool(stored_estimated),
        )
    return found


def _grid_update_values(day: date, grid: GridDay) -> tuple[Any, ...]:
    """Return the parameters of the statement that stores a day's grid columns."""
    return (*grid_values(grid), day.isoformat())


def _rebase(conn: sqlite3.Connection, rows: Sequence[DayRow]) -> None:
    """Store only the new fingerprint of rows whose recomputation is kept out."""
    if not rows:
        return
    conn.execute("BEGIN")
    try:
        conn.executemany(
            "UPDATE daily SET basis = ? WHERE day = ?",
            [(row.basis, row.day.date.isoformat()) for row in rows],
        )
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise
