"""Daily mean outside temperatures from the weather archive (table ``weather_day``).

Measured days live in the ``daily`` table (``outside_mean_c`` of the heat pump's own
sensor). This table holds the Open-Meteo archive's daily means (``source`` is
``archive``) for the days before ovenbird's first day and the climate reference
period 1991-2020, so degree days and their normals cover the whole history. Rows are
written by the history writer thread, one per local day (the location's own), and are
never deleted by retention; a measured day always wins over an archive day when both
exist (:mod:`ovenbird.insight.periods`).

Each row carries the coordinates it was fetched for (``NULL`` on rows from before schema
10, which count as matching any location). Writing rows for a location further than
:data:`SAME_PLACE_KM` from the stored one first deletes every stored archive day, so a
moved installation never mixes the climate of two places.
"""

from __future__ import annotations

import math
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Final

from ovenbird.history.schema import connect

SOURCE_ARCHIVE: Final = "archive"
SAME_PLACE_KM: Final = 10.0
EARTH_RADIUS_KM: Final = 6371.0


@dataclass(frozen=True, slots=True)
class WeatherDayRow:
    """One archived day.

    Parameters
    ----------
    day
        The local date at the weather location.
    mean_c
        Mean air temperature at 2 m.
    fetched_at
        When it was fetched, unix seconds.
    source
        Where the value comes from.
    latitude, longitude
        The location it was fetched for (``None``: unknown).
    """

    day: date
    mean_c: float
    fetched_at: float
    source: str = SOURCE_ARCHIVE
    latitude: float | None = None
    longitude: float | None = None


def same_place(first: tuple[float, float], second: tuple[float, float]) -> bool:
    """Return whether two ``(latitude, longitude)`` points are within :data:`SAME_PLACE_KM`."""
    lat1, lon1, lat2, lon2 = map(math.radians, (*first, *second))
    a = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(min(1.0, a))) <= SAME_PLACE_KM


def stored_location(conn: sqlite3.Connection) -> tuple[float, float] | None:
    """Return the location the stored archive days were fetched for, ``None`` when unknown."""
    try:
        row = conn.execute(
            "SELECT latitude, longitude FROM weather_day WHERE latitude IS NOT NULL LIMIT 1"
        ).fetchone()
    except sqlite3.OperationalError:
        return None
    return None if row is None else (float(row[0]), float(row[1]))


def write_weather_days(conn: sqlite3.Connection, rows: Sequence[WeatherDayRow]) -> int:
    """Insert or replace archive days in one transaction; returns the rows written."""
    if not rows:
        return 0
    conn.execute("BEGIN")
    try:
        incoming = next(
            (
                (r.latitude, r.longitude)
                for r in rows
                if r.latitude is not None and r.longitude is not None
            ),
            None,
        )
        known = stored_location(conn)
        if incoming is not None and known is not None and not same_place(known, incoming):
            conn.execute("DELETE FROM weather_day")
        conn.executemany(
            "INSERT OR REPLACE INTO weather_day "
            "(day, mean_c, source, fetched_at, latitude, longitude) VALUES (?, ?, ?, ?, ?, ?)",
            [
                (r.day.isoformat(), r.mean_c, r.source, r.fetched_at, r.latitude, r.longitude)
                for r in rows
            ],
        )
        conn.execute("COMMIT")
    except sqlite3.Error:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise
    return len(rows)


def _open(path: Path) -> sqlite3.Connection | None:
    """Open the history read-only if it has a ``weather_day`` table, else ``None``."""
    if not path.exists():
        return None
    conn = connect(path, read_only=True)
    found = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'weather_day'"
    ).fetchone()
    if found is None:
        conn.close()
        return None
    return conn


def archive_bounds(path: Path) -> tuple[date, date] | None:
    """Return the first and last stored archive day, ``None`` when there are none."""
    conn = _open(path)
    if conn is None:
        return None
    try:
        row = conn.execute("SELECT MIN(day), MAX(day) FROM weather_day").fetchone()
    finally:
        conn.close()
    if row is None or row[0] is None:
        return None
    return date.fromisoformat(row[0]), date.fromisoformat(row[1])


def read_weather_days(conn: sqlite3.Connection) -> dict[date, float]:
    """Return every stored archive day's mean temperature."""
    try:
        rows = conn.execute("SELECT day, mean_c FROM weather_day").fetchall()
    except sqlite3.OperationalError:
        return {}
    return {date.fromisoformat(day): float(mean) for day, mean in rows}


def archive_location(path: Path) -> tuple[float, float] | None:
    """Return the location the stored archive days were fetched for, ``None`` when unknown."""
    conn = _open(path)
    if conn is None:
        return None
    try:
        return stored_location(conn)
    finally:
        conn.close()
