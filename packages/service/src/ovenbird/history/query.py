"""Read history series for the API from a read-only connection."""

from __future__ import annotations

import math
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from ovenbird.history.database import (
    HEARTBEAT_HOLD_S,
    HEARTBEAT_PREFIX,
    MINUTE,
    ROLLUP_STEPS,
    SampleKind,
    minute_rollups,
)
from ovenbird.history.schema import connect
from ovenbird_core import CATALOGUE, SourceKind, StalenessPolicy

STEPS: Final = (0, *ROLLUP_STEPS)
TARGET_POINTS: Final = 1500
MAX_GRID_POINTS: Final = 100_000
MAX_RAW_POINTS: Final = 100_000
MAX_TOTAL_POINTS: Final = 200_000
DECIMALS: Final = 4

QUARTER: Final = 900

type Point = tuple[float, float | None]
type Minute = tuple[float, float, float]


class HistoryQueryError(ValueError):
    """The request cannot be answered (window too long for the step)."""


@dataclass(frozen=True, slots=True)
class Series:
    """One signal's points.

    Parameters
    ----------
    unit
        Unit of the values; ``None`` when unknown.
    points
        ``(unix_seconds, value)`` pairs; ``value`` is ``None`` for empty buckets.
    """

    unit: str | None
    points: tuple[Point, ...]


def default_step(start: float, end: float) -> int:
    """Return the finest rollup step that keeps a series at about 1,500 points or fewer."""
    span = max(0.0, end - start)
    for step in ROLLUP_STEPS:
        if span / step <= TARGET_POINTS:
            return step
    return ROLLUP_STEPS[-1]


def staleness_limit(signal: str, policy: StalenessPolicy) -> float:
    """Return the maximum age in seconds of ``signal``'s value, inferred from its id."""
    if signal.startswith("ha/"):
        source = SourceKind.HA
    elif signal in CATALOGUE:
        source = SourceKind.HEISHAMON
    else:
        source = SourceKind.MQTT
    return policy.max_age(signal, source)


def hold_limit(signal: str, policy: StalenessPolicy) -> float:
    """Return how long the history writer holds a value of ``signal`` after its last reading."""
    if signal.startswith(HEARTBEAT_PREFIX):
        return HEARTBEAT_HOLD_S
    return staleness_limit(signal, policy)


def _round(value: float) -> float:
    """Round a value to the stored decimals."""
    return round(value, DECIMALS)


def query_series(
    path: Path,
    signals: Sequence[str],
    start: float,
    end: float,
    step: int,
    staleness: StalenessPolicy | None = None,
) -> dict[str, Series]:
    """Read aligned series for ``signals`` over ``[start, end)``.

    Parameters
    ----------
    path
        Database file; a missing file yields empty series.
    signals
        Signal ids.
    start, end
        Window in unix seconds.
    step
        0 for raw samples (value changes, at their own timestamps), otherwise a rollup
        step; every rollup series (also of unknown signals) covers the same grid of
        bucket starts, with ``None`` for buckets without data. Numbers are
        time-weighted means, enums and flags the last value. A signal without 1 min
        rollups (record-only HeishaMon signals and ``heishamon/*``) gets its step 60
        series rebuilt from its raw samples (:func:`raw_minutes`). A raw series starts
        with the value held at ``start`` (the last change before it, reported at
        ``start``), so a signal unchanged inside the window still has a point; the
        seed is omitted when that last change is older than the signal's staleness
        limit before ``start``.
    staleness
        Staleness policy bounding the seed; the defaults when omitted.

    Returns
    -------
    dict
        Series per requested signal id.

    Raises
    ------
    HistoryQueryError
        When the step is unknown or the grid would be too large, for one signal or for
        all signals together (at most :data:`MAX_TOTAL_POINTS` points; raw series share
        that budget and the later ones are cut short).
    """
    if step not in STEPS:
        raise HistoryQueryError(f"step must be one of {', '.join(map(str, STEPS))}")
    first_bucket = math.floor(start / step) * step if step else 0
    if step and (end - first_bucket) / step > MAX_GRID_POINTS:
        raise HistoryQueryError("window too long for this step")
    if step and signals and len(signals) * ((end - first_bucket) / step) > MAX_TOTAL_POINTS:
        raise HistoryQueryError(
            f"too many points: {len(signals)} signals over this window at this step "
            f"exceed {MAX_TOTAL_POINTS}"
        )
    blank = _grid({}, first_bucket, end, step) if step else ()
    empty = {signal: Series(None, blank) for signal in signals}
    if not path.exists():
        return empty
    conn = connect(path, read_only=True)
    try:
        if not conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'signal'"
        ).fetchone():
            return empty
        policy = staleness or StalenessPolicy()
        result: dict[str, Series] = {}
        budget = MAX_TOTAL_POINTS
        for signal in signals:
            row = conn.execute(
                "SELECT id, unit, kind FROM signal WHERE name = ?", (signal,)
            ).fetchone()
            if row is None:
                result[signal] = Series(None, ())
                continue
            signal_id, unit, kind = int(row[0]), row[1], SampleKind(row[2])
            if step == 0:
                points = _raw(
                    conn,
                    signal_id,
                    start,
                    end,
                    staleness_limit(signal, policy),
                    min(MAX_RAW_POINTS, budget),
                )
                budget -= len(points)
            elif step == MINUTE and not minute_rollups(signal):
                minutes = raw_minutes(
                    conn,
                    signal_id,
                    kind,
                    first_bucket,
                    end,
                    hold_limit(signal, policy),
                    max_rows=MAX_TOTAL_POINTS,
                )
                values = {int(bucket): item[0] for bucket, item in minutes.items()}
                points = _grid(values, first_bucket, end, step)
            else:
                points = _rollup(conn, signal_id, kind, first_bucket, end, step)
            result[signal] = Series(unit, points)
        return result
    finally:
        conn.close()


def _raw(
    conn: sqlite3.Connection,
    signal_id: int,
    start: float,
    end: float,
    max_age: float,
    limit: int = MAX_RAW_POINTS,
) -> tuple[Point, ...]:
    """Return the raw samples of a signal in the window, with a carried value at the start.

    Parameters
    ----------
    conn
        Open history database connection.
    signal_id
        Signal to read.
    start
        Start of the window, Unix time.
    end
        End of the window, Unix time.
    max_age
        Longest age, in seconds, a value before the window may be carried in.
    limit
        Most points to return.
    """
    if limit <= 0:
        return ()
    rows = conn.execute(
        "SELECT ts, value FROM sample WHERE signal_id = ? AND ts >= ? AND ts < ? "
        "ORDER BY ts LIMIT ?",
        (signal_id, start, end, limit),
    ).fetchall()
    points = [(float(ts), _round(float(value))) for ts, value in rows]
    if not points or points[0][0] > start:
        seed = conn.execute(
            "SELECT value FROM sample WHERE signal_id = ? AND ts < ? AND ts >= ? "
            "ORDER BY ts DESC LIMIT 1",
            (signal_id, start, start - max_age),
        ).fetchone()
        if seed is not None:
            points.insert(0, (start, _round(float(seed[0]))))
    return tuple(points[:limit])


def _rollup(
    conn: sqlite3.Connection,
    signal_id: int,
    kind: SampleKind,
    first_bucket: int,
    end: float,
    step: int,
) -> tuple[Point, ...]:
    """Return the rollup points of a signal in the window on the step grid.

    Parameters
    ----------
    conn
        Open history database connection.
    signal_id
        Signal to read.
    kind
        Sample kind, which decides how a bucket becomes a value.
    first_bucket
        First bucket of the grid, Unix time.
    end
        End of the window, Unix time.
    step
        Grid resolution, in seconds.
    """
    rows = conn.execute(
        "SELECT bucket, weighted_sum, duration, last FROM rollup "
        "WHERE step = ? AND signal_id = ? AND bucket >= ? AND bucket < ? ORDER BY bucket",
        (step, signal_id, first_bucket, end),
    ).fetchall()
    values: dict[int, float] = {}
    for bucket, weighted_sum, duration, last in rows:
        if kind is SampleKind.NUMBER and duration > 0:
            values[int(bucket)] = _round(weighted_sum / duration)
        else:
            values[int(bucket)] = _round(float(last))
    return _grid(values, first_bucket, end, step)


def hold_ends(
    conn: sqlite3.Connection,
    signal_id: int,
    step: int,
    start: float,
    end: float,
    max_hold: float,
) -> dict[int, float]:
    """Return until when a signal's value was held in each of its rollup buckets.

    A bucket with a reading holds the value until ``max_hold`` after its last reading
    (cut at the bucket's end); one without a reading holds the value carried in from
    its start for the bucket's duration. A reading is known by a last value after the
    bucket's start, or by a row without duration (the newest reading, not yet followed
    by another). Buckets without a rollup row are left out.

    Parameters
    ----------
    conn
        Open history connection.
    signal_id
        Signal to read.
    step
        Rollup step of the buckets.
    start, end
        Window in unix seconds; buckets from ``start`` rounded down to the step.
    max_hold
        Longest time a value is held after a reading.
    """
    rows = conn.execute(
        "SELECT bucket, duration, last_ts FROM rollup "
        "WHERE step = ? AND signal_id = ? AND bucket >= ? AND bucket < ? ORDER BY bucket",
        (step, signal_id, math.floor(start / step) * step, end),
    ).fetchall()
    return {
        int(bucket): min(
            float(bucket + step),
            last_ts + max_hold if last_ts > bucket or duration <= 0 else float(bucket) + duration,
        )
        for bucket, duration, last_ts in rows
    }


def raw_minutes(
    conn: sqlite3.Connection,
    signal_id: int,
    kind: SampleKind,
    start: float,
    end: float,
    max_hold: float,
    max_rows: int | None = None,
) -> dict[float, Minute]:
    """Rebuild the 1 min buckets of a signal without 1 min rollups from its raw samples.

    The raw samples are the value changes, so the value of a minute is the one held
    since the last change before it (no age bound); its 15 min rollups say when it
    was held. A minute counts when its quarter has a rollup and it starts before the
    end of the hold there: ``max_hold`` after the quarter's last reading, or, in a
    quarter without a reading, the held duration from the quarter's start. At the edge
    of an outage a minute can therefore show a value the 1 min rollups would not have.

    Parameters
    ----------
    conn
        Open history connection.
    signal_id
        Signal to read.
    kind
        Sample kind: numbers get the time-weighted mean, other kinds the last value.
    start, end
        Window in unix seconds; minutes from ``start`` rounded down to the minute.
    max_hold
        Longest time a value is held after a reading.
    max_rows
        Most raw samples to read from the window; ``None`` reads them all.

    Returns
    -------
    dict
        ``(value, minimum, maximum)`` by bucket start, for the minutes that count.

    Raises
    ------
    HistoryQueryError
        When the window holds more than ``max_rows`` raw samples.
    """
    first = math.floor(start / MINUTE) * MINUTE
    if first >= end:
        return {}
    quarters = hold_ends(conn, signal_id, QUARTER, first, end, max_hold)
    if not quarters:
        return {}
    seed = conn.execute(
        "SELECT ts, value FROM sample WHERE signal_id = ? AND ts < ? ORDER BY ts DESC LIMIT 1",
        (signal_id, first),
    ).fetchone()
    fetched = conn.execute(
        "SELECT ts, value FROM sample WHERE signal_id = ? AND ts >= ? AND ts < ? "
        "ORDER BY ts LIMIT ?",
        (signal_id, first, end, -1 if max_rows is None else max_rows + 1),
    ).fetchall()
    if max_rows is not None and len(fetched) > max_rows:
        raise HistoryQueryError(
            f"too many raw samples in this window for a 1 min series (more than {max_rows})"
        )
    changes = [(float(ts), float(value)) for ts, value in fetched]
    index = 0
    held = None if seed is None else float(seed[1])
    minutes: dict[float, Minute] = {}
    for quarter, held_until in quarters.items():
        minute = max(first, float(quarter))
        stop = min(end, held_until)
        while minute < stop:
            minute_end = minute + MINUTE
            cursor, weighted, covered = minute, 0.0, 0.0
            low, high = math.inf, -math.inf
            while index < len(changes) and changes[index][0] < minute:
                held = changes[index][1]
                index += 1
            while True:
                change_at = changes[index][0] if index < len(changes) else math.inf
                segment_end = min(change_at, minute_end)
                if held is not None and segment_end > cursor:
                    weighted += held * (segment_end - cursor)
                    covered += segment_end - cursor
                    low, high = min(low, held), max(high, held)
                if change_at >= minute_end:
                    break
                cursor, held = change_at, changes[index][1]
                index += 1
            if held is not None and covered > 0:
                mean = weighted / covered if kind is SampleKind.NUMBER else held
                minutes[minute] = (_round(mean), _round(low), _round(high))
            minute = minute_end
    return minutes


def _grid(values: dict[int, float], first_bucket: int, end: float, step: int) -> tuple[Point, ...]:
    """Return the values on the step grid, ``None`` where a bucket has none.

    Parameters
    ----------
    values
        Value per bucket start.
    first_bucket
        First bucket of the grid, Unix time.
    end
        End of the window, Unix time.
    step
        Grid resolution, in seconds.
    """
    return tuple(
        (float(bucket), values.get(bucket)) for bucket in range(first_bucket, math.ceil(end), step)
    )
