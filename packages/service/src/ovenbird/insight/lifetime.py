"""Lifetime counters of the heat pump from the ``daily`` table.

The table keeps one row per completed local day forever, so the sums here do not depend on
the rollup retention. Today is not in it until the day has settled, so the figures lag by
at most a day.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from ovenbird.history.archive import read_only

TOTALS = (
    "SELECT count(*), min(day), max(day), "
    "coalesce(sum(starts), 0), coalesce(sum(defrosts), 0), coalesce(sum(compressor_run_s), 0), "
    "max(max_compressor_hz) FROM daily"
)
HZ_DAY = "SELECT day FROM daily WHERE max_compressor_hz = ? ORDER BY day LIMIT 1"


def empty_totals() -> dict[str, Any]:
    """Return the body for a database without daily rows."""
    return {
        "days": 0,
        "first_day": None,
        "last_day": None,
        "starts": 0,
        "defrosts": 0,
        "run_hours": 0.0,
        "max_compressor_hz": None,
        "max_compressor_hz_day": None,
    }


def lifetime_totals(path: Path) -> dict[str, Any]:
    """Return the compressor starts, defrosts, run hours and top frequency of all days.

    Parameters
    ----------
    path
        ``history.db``; a missing file or a database without the table gives zeros.
    """
    if not path.exists():
        return empty_totals()
    conn = read_only(path)
    try:
        days, first, last, starts, defrosts, run_s, top = conn.execute(TOTALS).fetchone()
        top_day = None
        if top is not None:
            found = conn.execute(HZ_DAY, (top,)).fetchone()
            top_day = found[0] if found else None
    except sqlite3.OperationalError:
        return empty_totals()
    finally:
        conn.close()
    return {
        "days": int(days),
        "first_day": first,
        "last_day": last,
        "starts": int(starts),
        "defrosts": int(defrosts),
        "run_hours": round(float(run_s) / 3600.0, 1),
        "max_compressor_hz": None if top is None else float(top),
        "max_compressor_hz_day": top_day,
    }
