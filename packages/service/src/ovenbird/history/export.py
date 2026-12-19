"""Read history for bulk export: the signal inventory, series by day and journal rows.

Every reader works in bounded pieces (one UTC day of series, a few hundred journal
rows), each read in its own short transaction, so an export of any length never
holds much memory nor the database. The range is first clamped to the data present,
so a request for years of nothing costs nothing.

Raw series hold the text samples too (``main/Error``, 1-wire aliases). The capture
export (:func:`capture_records`) rebuilds the stored changes as records of the
capture format (``capture/``): HeishaMon signals under ``<base>/<signal>`` with
string payloads as the board publishes them, the ``heishamon/*`` stats numbers as
``<base>/stats`` JSON, Home Assistant signals as ``ha/<entity_id>`` state objects (a
thermostat attribute as ``ha/<entity_id>#<attribute>``) and plain MQTT inputs under
their configured topic. HeishaMon publishes every value again every 300 s, which
history does not store; the capture export adds these repeats back, marked
synthetic, while the rollups show the value was held.
"""

from __future__ import annotations

import json
import math
import re
import sqlite3
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

from ovenbird.clock import iso_from_unix
from ovenbird.history.database import (
    HEARTBEAT_PREFIX,
    MINUTE,
    ROLLUP_STEPS,
    SECONDS_PER_DAY,
    SampleKind,
    minute_rollups,
)
from ovenbird.history.query import (
    DECIMALS,
    QUARTER,
    HistoryQueryError,
    hold_ends,
    hold_limit,
    raw_minutes,
    staleness_limit,
)
from ovenbird.history.schema import connect
from ovenbird.sql import sql
from ovenbird_core import CATALOGUE, HeishaSignal, StalenessPolicy, ValueKind

STEPS: Final = (0, *ROLLUP_STEPS)
CHUNK_S: Final = int(SECONDS_PER_DAY)
BATCH: Final = 500
COMMAND_COLUMNS: Final = ("ts", "kind", "value", "status", "attempt", "topic", "payload", "detail")
ALARM_COLUMNS: Final = ("ts", "code", "severity", "event", "message", "detail")
HEISHAMON_PREFIXES: Final = ("main/", "extra/", "optional/", "1wire/", "s0/", "opentherm/")
HA_PREFIX: Final = "ha/"
HA_KEY_RE: Final = re.compile(r"[a-z_]+\.[a-z0-9_]+(?:#[a-z_]+)?", re.ASCII)
REPEAT_S: Final = 300.0
LIVENESS_SIGNAL: Final = HeishaSignal.HEATPUMP_STATE.value
STATS_KEYS: Final = {
    "uptime_s": "uptime",
    "voltage_v": "voltage",
    "free_memory_pct": "free memory",
    "free_heap_bytes": "free heap",
    "wifi_pct": "wifi",
    "mqtt_reconnects": "mqtt reconnects",
    "total_reads": "total reads",
    "good_reads": "good reads",
    "bad_crc_reads": "bad crc reads",
    "bad_header_reads": "bad header reads",
    "too_short_reads": "too short reads",
    "too_long_reads": "too long reads",
    "timeout_reads": "timeout reads",
    "rules_active": "rules active",
}
FORECAST_COLUMNS: Final = (
    "issued_ts",
    "target_ts",
    "temp_c",
    "radiation_wm2",
    "cloud_pct",
    "wind_ms",
)


@dataclass(frozen=True, slots=True)
class SignalInfo:
    """One stored signal.

    Parameters
    ----------
    name
        Signal id.
    unit
        Unit, when known.
    kind
        ``number``, ``enum`` or ``bool``.
    db_id
        Row id in ``signal``.
    """

    name: str
    unit: str | None
    kind: str
    db_id: int


@dataclass(frozen=True, slots=True)
class Point:
    """One exported value.

    Parameters
    ----------
    ts
        Unix seconds (a rollup's bucket start).
    signal
        Index into the exported signals.
    value
        Raw value (text for a text signal), or the rollup's mean (numbers) or last
        value (enums, flags).
    minimum, maximum
        Rollup extremes; ``None`` for raw samples.
    """

    ts: float
    signal: int
    value: float | str
    minimum: float | None = None
    maximum: float | None = None


def _round(value: float) -> float:
    """Round ``value`` to the precision of the export."""
    return round(value, DECIMALS)


def _has_table(conn: sqlite3.Connection, table: str) -> bool:
    """Return whether the database has ``table``."""
    found = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)
    ).fetchone()
    return found is not None


def _open(path: Path, table: str) -> sqlite3.Connection | None:
    """Open the history read-only if it exists and has ``table``, else return ``None``."""
    if not path.exists():
        return None
    conn = connect(path, read_only=True)
    found = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)
    ).fetchone()
    if found is None:
        conn.close()
        return None
    return conn


def stored_signals(path: Path) -> list[SignalInfo]:
    """Return every stored signal, by id."""
    conn = _open(path, "signal")
    if conn is None:
        return []
    try:
        rows = conn.execute("SELECT name, unit, kind, id FROM signal ORDER BY name").fetchall()
    finally:
        conn.close()
    return [SignalInfo(str(name), unit, str(kind), int(db_id)) for name, unit, kind, db_id in rows]


def signal_inventory(path: Path) -> list[dict[str, Any]]:
    """Return the body items of ``GET api/v1/history/signals``: ranges per resolution.

    Parameters
    ----------
    path
        History database.
    """
    signals = stored_signals(path)
    if not signals:
        return []
    conn = connect(path, read_only=True)
    try:
        items = []
        for info in signals:
            resolutions = []
            raw_table = "text_sample" if info.kind == SampleKind.TEXT else "sample"
            count, first, last = conn.execute(
                sql(
                    "SELECT count(*), min(ts), max(ts) FROM {table} WHERE signal_id = ?",
                    table=raw_table,
                ),
                (info.db_id,),
            ).fetchone()
            if count:
                resolutions.append(_range(0, first, last, count))
            for step in ROLLUP_STEPS:
                count, first, last = conn.execute(
                    "SELECT count(*), min(bucket), max(bucket) FROM rollup "
                    "WHERE step = ? AND signal_id = ?",
                    (step, info.db_id),
                ).fetchone()
                if count:
                    resolutions.append(_range(step, first, last, count))
            items.append(
                {"id": info.name, "unit": info.unit, "kind": info.kind, "resolutions": resolutions}
            )
        return items
    finally:
        conn.close()


def _range(step: int, first: float, last: float, count: int) -> dict[str, Any]:
    """Return the API item of one resolution: step, first and last time, and number of points.

    Parameters
    ----------
    step
        Resolution in seconds (0 for raw samples).
    first, last
        Time of the first and last point, Unix seconds.
    count
        Number of points.
    """
    return {
        "step": step,
        "first": iso_from_unix(float(first)),
        "last": iso_from_unix(float(last)),
        "points": int(count),
    }


def resolve_signals(path: Path, requested: Sequence[str] | None) -> list[SignalInfo]:
    """Return the stored signals to export, in request order (all, by id, for ``None``).

    Raises
    ------
    HistoryQueryError
        When a requested id is not stored.
    """
    stored = stored_signals(path)
    if requested is None:
        return stored
    by_name = {info.name: info for info in stored}
    unknown = [name for name in requested if name not in by_name]
    if unknown:
        shown = ", ".join(unknown[:5])
        raise HistoryQueryError(f"no stored history for signal(s): {shown}")
    return [by_name[name] for name in requested]


def data_range(path: Path, signals: Sequence[SignalInfo], step: int) -> tuple[float, float] | None:
    """Return the first and the end of the data of ``signals`` at ``step``; ``None`` when empty.

    Parameters
    ----------
    path
        History database.
    signals
        Signals of the export.
    step
        Resolution in seconds (0 for raw samples).
    """
    if step not in STEPS:
        raise HistoryQueryError(f"step must be one of {', '.join(map(str, STEPS))}")
    if not signals or not path.exists():
        return None
    ids = [info.db_id for info in signals]
    conn = connect(path, read_only=True)
    try:
        if step == 0:
            ends = [
                conn.execute(
                    sql(
                        "SELECT min(ts), max(ts) FROM {table} WHERE signal_id IN ({marks})",
                        table=table,
                        marks=len(ids),
                    ),
                    ids,
                ).fetchone()
                for table in ("sample", "text_sample")
                if _has_table(conn, table)
            ]
            firsts = [end[0] for end in ends if end[0] is not None]
            lasts = [end[1] for end in ends if end[1] is not None]
            row = (min(firsts), max(lasts)) if firsts else None
            extra = 1e-6
        else:
            groups: dict[int, list[int]] = {}
            for info in signals:
                read = QUARTER if step == MINUTE and not minute_rollups(info.name) else step
                groups.setdefault(read, []).append(info.db_id)
            found = [
                conn.execute(
                    sql(
                        "SELECT min(bucket), max(bucket) + ? FROM rollup WHERE step = ? "
                        "AND signal_id IN ({marks})",
                        marks=len(members),
                    ),
                    (read, read, *members),
                ).fetchone()
                for read, members in groups.items()
            ]
            firsts = [item[0] for item in found if item[0] is not None]
            lasts = [item[1] for item in found if item[1] is not None]
            row = (min(firsts), max(lasts)) if firsts else None
            extra = 0.0
    finally:
        conn.close()
    if row is None or row[0] is None:
        return None
    return float(row[0]), float(row[1]) + extra


def series_chunks(
    path: Path,
    signals: Sequence[SignalInfo],
    start: float,
    end: float,
    step: int,
    staleness: StalenessPolicy | None = None,
    *,
    carry: bool = True,
) -> Iterator[list[Point]]:
    """Yield the points of ``signals`` in ``[start, end)``, one UTC day per list, oldest first.

    Raw points are the stored value changes, text changes included; unless ``carry``
    is false the first day starts with the value each signal held at ``start`` (as
    ``GET api/v1/history`` reports it). Rollup points are
    the stored buckets (``start`` rounded down to the step); empty buckets are left
    out. A signal without 1 min rollups (record-only HeishaMon signals and
    ``heishamon/*``) gets its step 60 points rebuilt from its raw samples
    (:func:`ovenbird.history.query.raw_minutes`). Points of one timestamp follow the
    order of ``signals``.

    Parameters
    ----------
    path
        History database.
    signals
        From :func:`resolve_signals`.
    start, end
        Requested window in unix seconds; clamped to the data present.
    step
        0 (raw) or a rollup step.
    staleness
        Bounds the raw seed, as for the history endpoint.
    carry
        Start a raw export with the values held at ``start``; ``False`` exports only
        the changes inside the window (for pulls of consecutive windows).
    """
    present = data_range(path, signals, step)
    if present is None:
        return
    if step == 0:
        low, high = start, min(end, max(present[1], start + 1e-6))
        first_data = max(start, present[0])
    else:
        low, high = max(math.floor(start / step) * step, present[0]), min(end, present[1])
        first_data = low
    if low >= high:
        return
    order = {info.db_id: index for index, info in enumerate(signals)}
    kinds = {info.db_id: SampleKind(info.kind) for info in signals}
    policy = staleness or StalenessPolicy()
    rebuilt = [info for info in signals if step == MINUTE and not minute_rollups(info.name)]
    ids = [info.db_id for info in signals if info not in rebuilt]
    seeded = not carry
    chunk_start = math.floor(min(first_data, high) / CHUNK_S) * CHUNK_S
    while chunk_start < high:
        lo = max(low, chunk_start)
        hi = min(high, chunk_start + CHUNK_S)
        conn = connect(path, read_only=True)
        try:
            if step == 0:
                points = []
                if not seeded:
                    points = _seed(conn, signals, start, policy)
                    seeded = True
                found = [
                    Point(float(ts), order[sid], _value(value))
                    for sid, ts, value in _raw_rows(conn, ids, lo, hi)
                ]
                points.extend(sorted(found, key=lambda p: (p.ts, p.signal)))
            else:
                rows = conn.execute(
                    sql(
                        "SELECT signal_id, bucket, weighted_sum, duration, minimum, maximum, last "
                        "FROM rollup WHERE step = ? AND bucket >= ? AND bucket < ? "
                        "AND signal_id IN ({marks}) ORDER BY bucket",
                        marks=len(ids),
                    ),
                    (step, lo, hi, *ids),
                ).fetchall()
                points = [_rollup_point(order[sid], kinds[sid], *rest) for sid, *rest in rows]
                for info in rebuilt:
                    minutes = raw_minutes(
                        conn,
                        info.db_id,
                        kinds[info.db_id],
                        lo,
                        hi,
                        hold_limit(info.name, policy),
                    )
                    points += [
                        Point(ts, order[info.db_id], *values) for ts, values in minutes.items()
                    ]
                points.sort(key=lambda p: (p.ts, p.signal))
        finally:
            conn.close()
        if points:
            yield points
        chunk_start += CHUNK_S


def _value(value: float | str) -> float | str:
    """Return a stored raw value as exported: numbers rounded, text unchanged."""
    return value if isinstance(value, str) else _round(float(value))


def _raw_rows(
    conn: sqlite3.Connection, ids: Sequence[int], lo: float, hi: float
) -> list[tuple[int, float, float | str]]:
    """Return the raw and text samples of ``ids`` in ``[lo, hi)``.

    Parameters
    ----------
    conn
        Open history connection.
    ids
        Signal row ids.
    lo, hi
        Window, Unix seconds.
    """
    rows: list[tuple[int, float, float | str]] = []
    for table in ("sample", "text_sample"):
        if not _has_table(conn, table):
            continue
        rows += conn.execute(
            sql(
                "SELECT signal_id, ts, value FROM {table} WHERE ts >= ? AND ts < ? "
                "AND signal_id IN ({marks}) ORDER BY ts",
                table=table,
                marks=len(ids),
            ),
            (lo, hi, *ids),
        ).fetchall()
    return rows


def _seed(
    conn: sqlite3.Connection,
    signals: Sequence[SignalInfo],
    start: float,
    policy: StalenessPolicy,
) -> list[Point]:
    """Return each signal's last value at or before ``start`` that is still fresh.

    These values start a series.

    Parameters
    ----------
    conn
        Open history connection.
    signals
        Signals of the export.
    start
        Start of the export, Unix seconds.
    policy
        How long a value of each signal stays fresh.
    """
    points = []
    texts = _has_table(conn, "text_sample")
    for index, info in enumerate(signals):
        max_age = staleness_limit(info.name, policy)
        table = "text_sample" if info.kind == SampleKind.TEXT else "sample"
        if table == "text_sample" and not texts:
            continue
        row = conn.execute(
            sql(
                "SELECT ts, value FROM {table} WHERE signal_id = ? AND ts <= ? AND ts >= ? "
                "ORDER BY ts DESC LIMIT 1",
                table=table,
            ),
            (info.db_id, start, start - max_age),
        ).fetchone()
        if row is not None and float(row[0]) < start:
            points.append(Point(start, index, _value(row[1])))
    return points


def _rollup_point(
    index: int,
    kind: SampleKind,
    bucket: float,
    weighted_sum: float,
    duration: float,
    minimum: float,
    maximum: float,
    last: float,
) -> Point:
    """Return the export point of a roll-up bucket: time-weighted mean, or last value.

    The mean applies to numbers; other kinds keep the last value.

    Parameters
    ----------
    index
        Position of the signal in the export.
    kind
        Sample kind of the signal.
    bucket
        Bucket start, Unix seconds.
    weighted_sum
        Sum of value times duration over the bucket.
    duration
        Seconds of data in the bucket.
    minimum, maximum
        Extremes in the bucket.
    last
        Last value in the bucket.
    """
    numeric = kind is SampleKind.NUMBER and duration > 0
    value = weighted_sum / duration if numeric else last
    return Point(float(bucket), index, _round(value), _round(minimum), _round(maximum))


def iter_rows(
    path: Path,
    table: str,
    columns: Sequence[str],
    keys: Sequence[str],
    start: float,
    end: float,
    batch: int = BATCH,
) -> Iterator[tuple[Any, ...]]:
    """Yield the rows of ``table`` whose first key is in ``[start, end)``, in key order.

    Parameters
    ----------
    path
        History database.
    table
        ``command``, ``alarm`` or ``forecast``.
    columns
        Columns to return.
    keys
        Two columns that order the rows uniquely (time first).
    start, end
        Window on the first key, unix seconds.
    batch
        Rows per read.
    """
    conn = _open(path, table)
    if conn is None:
        return
    first, second = keys
    select = ", ".join((*columns, first, second))
    try:
        after: tuple[Any, Any] | None = None
        while True:
            if after is None:
                rows = conn.execute(
                    sql(
                        "SELECT {columns} FROM {table} WHERE {first} >= ? AND {first} < ? "
                        "ORDER BY {first}, {second} LIMIT ?",
                        columns=select,
                        table=table,
                        first=first,
                        second=second,
                    ),
                    (start, end, batch),
                ).fetchall()
            else:
                rows = conn.execute(
                    sql(
                        "SELECT {columns} FROM {table} WHERE {first} >= ? AND {first} < ? "
                        "AND ({first} > ? OR ({first} = ? AND {second} > ?)) "
                        "ORDER BY {first}, {second} LIMIT ?",
                        columns=select,
                        table=table,
                        first=first,
                        second=second,
                    ),
                    (start, end, after[0], after[0], after[1], batch),
                ).fetchall()
            if not rows:
                return
            after = (rows[-1][-2], rows[-1][-1])
            for row in rows:
                yield tuple(row[: len(columns)])
            if len(rows) < batch:
                return
    finally:
        conn.close()


@dataclass(frozen=True, slots=True)
class CaptureLine:
    """One record of the capture format (``{"t", "k", "p", "r"}``).

    Parameters
    ----------
    t
        Unix seconds.
    key
        MQTT topic or ``ha/<entity_id>``.
    payload
        Payload text.
    retained
        Marks a value carried in from before the window (as a broker's retained
        store delivers it).
    repeat
        Marks a synthetic repeat of a held value (``"syn": true``), standing in for
        HeishaMon's 300 s republish that history does not store.
    """

    t: float
    key: str
    payload: str
    retained: bool = False
    repeat: bool = False

    def to_json(self) -> str:
        """Return the record as one JSON line without newline, as the recorder writes it."""
        body: dict[str, Any] = {"t": round(self.t, 3), "k": self.key, "p": self.payload}
        if self.retained:
            body["r"] = True
        if self.repeat:
            body["syn"] = True
        return json.dumps(body, separators=(",", ":"), ensure_ascii=False)


def capture_key(name: str, base: str, topics: Mapping[str, str]) -> str | None:
    """Return the capture key of a stored signal, ``None`` for one a capture never holds.

    Parameters
    ----------
    name
        Signal id.
    base
        HeishaMon topic base.
    topics
        MQTT topic of each plain MQTT input, by signal id.
    """
    if name.startswith(HEISHAMON_PREFIXES):
        return f"{base}/{name}"
    if name.startswith(HA_PREFIX) and HA_KEY_RE.fullmatch(name[len(HA_PREFIX) :]):
        return name
    return topics.get(name)


def number_text(value: float) -> str:
    """Return a number as a plain decimal string (no exponent, no trailing zeros)."""
    text = f"{value:.6f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def capture_payload(info: SignalInfo, value: float | str, ts: float) -> str:
    """Return the payload of one stored value as its source publishes it.

    Parameters
    ----------
    info
        The signal.
    value
        Stored value.
    ts
        Its time, Unix seconds (an HA state's ``last_updated``).
    """
    if isinstance(value, str):
        text = value
    elif info.kind == SampleKind.BOOL:
        text = "true" if value else "false"
    else:
        spec = CATALOGUE.get(info.name)
        whole = spec is not None and spec.kind in (ValueKind.INT, ValueKind.ENUM)
        text = str(round(value)) if whole else number_text(value)
    if not info.name.startswith(HA_PREFIX):
        return text
    stamp = iso_from_unix(ts)
    body = {"state": text, "unit": info.unit, "last_updated": stamp, "last_reported": stamp}
    return json.dumps(body, separators=(",", ":"), ensure_ascii=False)


def stats_payload(fields: Mapping[str, float]) -> str:
    """Return a HeishaMon ``stats`` JSON object from ``heishamon/*`` values by field name."""
    body: dict[str, Any] = {}
    for name, key in STATS_KEYS.items():
        value = fields.get(name)
        if value is None:
            continue
        if name == "uptime_s":
            body[key] = round(value * 1000.0)
        elif name == "voltage_v":
            body[key] = value
        else:
            body[key] = round(value)
    return json.dumps(body, separators=(",", ":"))


def capture_records(
    path: Path,
    start: float,
    end: float,
    *,
    base: str,
    topics: Mapping[str, str] | None = None,
    staleness: StalenessPolicy | None = None,
    carry: bool = False,
) -> Iterator[CaptureLine]:
    """Yield the stored changes in ``[start, end)`` as capture records, oldest first.

    Every value of a HeishaMon signal is also repeated every :data:`REPEAT_S` seconds
    after its change (also a change before ``start``), as the board republishes it,
    while its rollups show it held (:func:`ovenbird.history.query.hold_ends`); a gap
    or the next change ends the repeats. A text value repeats while
    ``main/Heatpump_State`` was held. Repeats are marked ``repeat``.

    Parameters
    ----------
    path
        History database.
    start, end
        Window in unix seconds.
    base
        HeishaMon topic base of the rebuilt topics.
    topics
        MQTT topic of each plain MQTT input, by signal id.
    staleness
        Bounds the carried-in values, as for the history endpoint.
    carry
        Start with the value each signal held at ``start``, as retained records.

    Yields
    ------
    CaptureLine
        Value records in time order; one ``<base>/stats`` record per time the stats
        numbers were stored, carrying every field known by then.
    """
    mapping = topics or {}
    chosen: list[SignalInfo] = []
    keys: list[str | None] = []
    stats_names: dict[int, str] = {}
    liveness: SignalInfo | None = None
    for info in stored_signals(path):
        if info.name == LIVENESS_SIGNAL:
            liveness = info
        if info.name.startswith(HEARTBEAT_PREFIX):
            stats_names[len(chosen)] = info.name[len(HEARTBEAT_PREFIX) :]
            chosen.append(info)
            keys.append(None)
            continue
        key = capture_key(info.name, base, mapping)
        if key is not None:
            chosen.append(info)
            keys.append(key)
    extent = _extent(path)
    if not chosen or extent is None:
        return
    policy = staleness or StalenessPolicy()
    stats = _stats_before(path, chosen, stats_names, start)
    repeating = {
        index: info
        for index, info in enumerate(chosen)
        if keys[index] is not None
        and info.name.startswith(HEISHAMON_PREFIXES)
        and (info.kind != SampleKind.TEXT or liveness is not None)
    }
    conn = connect(path, read_only=True)
    try:
        held = _held_before(conn, repeating, start)
        seeds = _seed(conn, chosen, start, policy) if carry else []
    finally:
        conn.close()
    for point in seeds:
        key = keys[point.signal]
        if key is not None:
            payload = capture_payload(chosen[point.signal], point.value, point.ts)
            yield CaptureLine(start, key, payload, retained=True)
    stats_key = f"{base}/stats"
    day = math.floor(max(start, extent[0]) / CHUNK_S) * CHUNK_S
    last = min(end, extent[1])
    while day < last:
        lo, hi = max(start, day), min(end, day + CHUNK_S)
        points = [
            point
            for chunk in series_chunks(path, chosen, lo, hi, 0, policy, carry=False)
            for point in chunk
        ]
        lines: list[CaptureLine] = []
        pending: float | None = None
        for point in points:
            if pending is not None and point.ts != pending:
                lines.append(CaptureLine(pending, stats_key, stats_payload(stats)))
                pending = None
            field = stats_names.get(point.signal)
            if field is not None:
                if isinstance(point.value, float):
                    stats[field] = point.value
                pending = point.ts
                continue
            key = keys[point.signal]
            if key is not None:
                payload = capture_payload(chosen[point.signal], point.value, point.ts)
                lines.append(CaptureLine(point.ts, key, payload))
        if pending is not None:
            lines.append(CaptureLine(pending, stats_key, stats_payload(stats)))
        conn = connect(path, read_only=True)
        try:
            lines += _repeats(conn, repeating, keys, held, points, lo, hi, policy, liveness)
        finally:
            conn.close()
        lines.sort(key=lambda line: (line.t, line.repeat))
        yield from lines
        day += CHUNK_S


def _extent(path: Path) -> tuple[float, float] | None:
    """Return the first and the end of the stored values and rollups, ``None`` when empty."""
    conn = _open(path, "sample")
    if conn is None:
        return None
    try:
        queries = [
            "SELECT min(ts), max(ts) FROM sample",
            *(
                f"SELECT min(bucket), max(bucket) + {step} FROM rollup WHERE step = {step}"  # noqa: S608
                for step in ROLLUP_STEPS
            ),
        ]
        if _has_table(conn, "text_sample"):
            queries.append("SELECT min(ts), max(ts) FROM text_sample")
        found = [conn.execute(query).fetchone() for query in queries]
    finally:
        conn.close()
    firsts = [float(row[0]) for row in found if row[0] is not None]
    lasts = [float(row[1]) for row in found if row[1] is not None]
    if not firsts:
        return None
    return min(firsts), max(lasts) + 1e-6


def _held_before(
    conn: sqlite3.Connection, signals: Mapping[int, SignalInfo], start: float
) -> dict[int, tuple[float, float | str]]:
    """Return the last change before ``start`` of each signal, whatever its age.

    Parameters
    ----------
    conn
        Open history connection.
    signals
        Signals by their index in the export.
    start
        Start of the export, Unix seconds.
    """
    texts = _has_table(conn, "text_sample")
    held: dict[int, tuple[float, float | str]] = {}
    for index, info in signals.items():
        table = "text_sample" if info.kind == SampleKind.TEXT else "sample"
        if table == "text_sample" and not texts:
            continue
        row = conn.execute(
            sql(
                "SELECT ts, value FROM {table} WHERE signal_id = ? AND ts < ? "
                "ORDER BY ts DESC LIMIT 1",
                table=table,
            ),
            (info.db_id, start),
        ).fetchone()
        if row is not None:
            held[index] = (float(row[0]), _value(row[1]))
    return held


def _repeats(
    conn: sqlite3.Connection,
    signals: Mapping[int, SignalInfo],
    keys: Sequence[str | None],
    held: dict[int, tuple[float, float | str]],
    points: Sequence[Point],
    lo: float,
    hi: float,
    policy: StalenessPolicy,
    liveness: SignalInfo | None,
) -> list[CaptureLine]:
    """Return the repeats of the held HeishaMon values in ``[lo, hi)`` and advance ``held``.

    Parameters
    ----------
    conn
        Open history connection.
    signals
        The repeated signals by their index in the export.
    keys
        Capture key of every exported signal.
    held
        Last change of each repeated signal before ``lo``; updated to the last one
        before ``hi``.
    points
        The changes in ``[lo, hi)``, in time order.
    lo, hi
        Window, Unix seconds.
    policy
        Staleness policy (how long a value is held after a reading).
    liveness
        ``main/Heatpump_State``, whose holds bound the repeats of text values.
    """
    changes: dict[int, list[tuple[float, float | str]]] = {}
    for point in points:
        if point.signal in signals:
            changes.setdefault(point.signal, []).append((point.ts, point.value))
    lines: list[CaptureLine] = []
    for index, info in signals.items():
        intervals = ([held[index]] if index in held else []) + changes.get(index, [])
        if not intervals:
            continue
        held[index] = intervals[-1]
        source = liveness if info.kind == SampleKind.TEXT and liveness is not None else info
        step = MINUTE if minute_rollups(source.name) else QUARTER
        ends = hold_ends(conn, source.db_id, step, lo, hi, hold_limit(source.name, policy))
        key = keys[index]
        if not ends or key is None:
            continue
        stops = [ts for ts, _ in intervals[1:]] + [hi]
        for (changed, value), stop in zip(intervals, stops, strict=True):
            due = changed + REPEAT_S * max(1, math.ceil((lo - changed) / REPEAT_S))
            while due < min(stop, hi):
                bucket = math.floor(due / step) * step
                if due < ends.get(bucket, -math.inf):
                    lines.append(
                        CaptureLine(due, key, capture_payload(info, value, due), repeat=True)
                    )
                due += REPEAT_S
    return lines


def _stats_before(
    path: Path, signals: Sequence[SignalInfo], names: Mapping[int, str], start: float
) -> dict[str, float]:
    """Return the last value of each ``heishamon/*`` field before ``start``.

    Parameters
    ----------
    path
        History database.
    signals
        Signals of the export.
    names
        Field name of each ``heishamon/*`` signal, by index into ``signals``.
    start
        Start of the export, Unix seconds.
    """
    if not names:
        return {}
    found: dict[str, float] = {}
    conn = connect(path, read_only=True)
    try:
        for index, name in names.items():
            row = conn.execute(
                "SELECT value FROM sample WHERE signal_id = ? AND ts < ? ORDER BY ts DESC LIMIT 1",
                (signals[index].db_id, start),
            ).fetchone()
            if row is not None:
                found[name] = float(row[0])
    finally:
        conn.close()
    return found
