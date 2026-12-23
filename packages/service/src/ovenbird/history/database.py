"""Write raw samples and incrementally maintained rollups; apply retention.

Text values (``main/Error``, a 1-wire alias) are kept apart as text samples, stored
when they change and subject to the raw retention; they have no rollups. HeishaMon's
``stats`` numbers are stored as ``heishamon/<field>`` signals
(:func:`heartbeat_samples`).

The record-only HeishaMon signals (:func:`ovenbird_core.recorded_only`) and the
``heishamon/*`` stats get no 1 min rollups, only 15 min and 1 h ones
(:func:`rollup_steps`): nothing reads them at that resolution, and a 1 min series of
them is rebuilt from their raw samples (:func:`ovenbird.history.query.raw_minutes`).

Raw samples are stored when a signal's value changes. Every live reading (also an
unchanged one) confirms the value held since the previous reading; that held
interval is integrated into the 1 min, 15 min and 1 h rollup buckets it overlaps,
so a rollup's mean is time-weighted. A value is held for at most ``max_hold``
seconds (the signal's staleness limit), so an outage is a gap, not a plateau; a
gap sample (``value`` ``None``, sent when a value became unavailable) ends the
held interval at once.

Retention never deletes a signal's most recent raw sample, so a raw query can
always report the value a signal has held since its last change. It removes the
signals left without raw samples, text samples and rollups.

The database keeps at most :data:`MAX_SIGNALS` signals; samples of further signals are
refused (:attr:`WriteResult.refused`).
"""

from __future__ import annotations

import logging
import math
import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Final

from ovenbird.history.snapshot import write_snapshot
from ovenbird_core import (
    CATALOGUE,
    HEARTBEAT_METRICS,
    Heartbeat,
    HeishaSignal,
    ParseError,
    Reading,
    Snapshot,
    StalenessPolicy,
    ValueKind,
    grid_surplus_w,
    heat_delivered_w,
    recorded_only,
)
from ovenbird_core.derived import GRID_SURPLUS_SIGNAL, GridPower

LOGGER = logging.getLogger("ovenbird.history")
ROLLUP_STEPS: Final = (60, 900, 3600)
MAX_SIGNALS: Final = 4096
MINUTE: Final = ROLLUP_STEPS[0]
COARSE_STEPS: Final = ROLLUP_STEPS[1:]
SECONDS_PER_DAY: Final = 86_400.0
FORECAST_KEEP_DAYS: Final = 400.0
INCREMENTAL_VACUUM: Final = 2
HEAT_SIGNAL: Final = "derived/heat_delivered_w"
HEAT_UNIT: Final = "W"
HEAT_DECIMALS: Final = 1
HEARTBEAT_PREFIX: Final = "heishamon/"
HEARTBEAT_HOLD_S: Final = 180.0
HEARTBEAT_SIGNALS: Final = tuple(HEARTBEAT_PREFIX + name for name in HEARTBEAT_METRICS)
HEAT_INPUTS: Final = frozenset(
    {
        HeishaSignal.COMPRESSOR_FREQ,
        HeishaSignal.THREEWAY_VALVE_STATE,
        HeishaSignal.PUMP_FLOW,
        HeishaSignal.INLET_TEMP,
        HeishaSignal.OUTLET_TEMP,
    }
)

DELETE_OLD_SAMPLES: Final = """
DELETE FROM sample
WHERE ts < ?
  AND ts < (SELECT max(newer.ts) FROM sample AS newer WHERE newer.signal_id = sample.signal_id)
"""

UNUSED_SIGNALS: Final = """
SELECT id FROM signal
WHERE NOT EXISTS (SELECT 1 FROM sample WHERE sample.signal_id = signal.id)
  AND NOT EXISTS (SELECT 1 FROM text_sample WHERE text_sample.signal_id = signal.id)
  AND NOT EXISTS (
    SELECT 1 FROM rollup WHERE rollup.step IN (60, 900, 3600) AND rollup.signal_id = signal.id
  )
"""

DELETE_OLD_TEXTS: Final = """
DELETE FROM text_sample
WHERE ts < ?
  AND ts < (
    SELECT max(newer.ts) FROM text_sample AS newer WHERE newer.signal_id = text_sample.signal_id
  )
"""

UPSERT_ROLLUP: Final = """
INSERT INTO rollup
    (step, signal_id, bucket, weighted_sum, duration, minimum, maximum, last, last_ts)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT (step, signal_id, bucket) DO UPDATE SET
    weighted_sum = weighted_sum + excluded.weighted_sum,
    duration = duration + excluded.duration,
    minimum = min(minimum, excluded.minimum),
    maximum = max(maximum, excluded.maximum),
    last = CASE WHEN excluded.last_ts >= last_ts THEN excluded.last ELSE last END,
    last_ts = max(last_ts, excluded.last_ts)
"""


def minute_rollups(signal: str) -> bool:
    """Whether ``signal`` gets 1 min rollups: all but record-only HeishaMon signals and stats.

    Parameters
    ----------
    signal
        Signal id.
    """
    return not (signal.startswith(HEARTBEAT_PREFIX) or recorded_only(signal))


def rollup_steps(signal: str) -> tuple[int, ...]:
    """Return the rollup steps kept for ``signal`` (see :func:`minute_rollups`)."""
    return ROLLUP_STEPS if minute_rollups(signal) else COARSE_STEPS


class SampleKind(StrEnum):
    """How a signal is aggregated: numbers are averaged, enums and flags take the last value.

    Text signals have no aggregate; they only have text samples.
    """

    NUMBER = "number"
    ENUM = "enum"
    BOOL = "bool"
    TEXT = "text"


@dataclass(frozen=True, slots=True)
class Sample:
    """One numeric observation handed to the history writer.

    Parameters
    ----------
    signal
        Signal id.
    unit
        Unit of the value.
    kind
        Aggregation kind.
    ts
        Wall-clock unix seconds of the observation.
    value
        Numeric value (flags as 0/1, enums as their code); ``None`` marks a gap:
        the previous value stopped being valid at ``ts``.
    max_hold
        Longest interval the value may be held until the next observation.
    """

    signal: str
    unit: str | None
    kind: SampleKind
    ts: float
    value: float | None
    max_hold: float


@dataclass(frozen=True, slots=True)
class TextSample:
    """One text observation handed to the history writer.

    Parameters
    ----------
    signal
        Signal id.
    ts
        Wall-clock unix seconds of the observation.
    value
        The text.
    """

    signal: str
    ts: float
    value: str


def text_from_reading(reading: Reading) -> TextSample | None:
    """Turn a live text reading into a text sample.

    Parameters
    ----------
    reading
        A reading from the state store's input.

    Returns
    -------
    TextSample or None
        ``None`` for retained deliveries (they carry no time information) and
        values that are not text.
    """
    if reading.retained or not isinstance(reading.value, str):
        return None
    return TextSample(reading.signal, reading.observed.wall.timestamp(), reading.value)


def heartbeat_samples(heartbeat: Heartbeat) -> list[Sample]:
    """Turn the numbers of a live HeishaMon heartbeat into ``heishamon/<field>`` samples.

    Parameters
    ----------
    heartbeat
        A parsed ``stats`` message.

    Returns
    -------
    list of Sample
        One sample per reported number, held for at most :data:`HEARTBEAT_HOLD_S`;
        empty for a retained heartbeat.
    """
    if heartbeat.retained:
        return []
    ts = heartbeat.observed.wall.timestamp()
    return [
        Sample(HEARTBEAT_PREFIX + name, unit, SampleKind.NUMBER, ts, value, HEARTBEAT_HOLD_S)
        for name, (value, unit) in heartbeat.metrics().items()
        if math.isfinite(value)
    ]


def gap_sample(error: ParseError) -> Sample | None:
    """Return the gap sample for a live error that invalidated a value.

    Parameters
    ----------
    error
        A parse error the state store applied as an invalidation.

    Returns
    -------
    Sample or None
        A sample with ``value`` ``None`` at the error's time; ``None`` for
        retained errors.
    """
    if error.retained:
        return None
    return Sample(error.signal, None, SampleKind.NUMBER, error.observed.wall.timestamp(), None, 0.0)


def sample_from_reading(reading: Reading, policy: StalenessPolicy) -> Sample | None:
    """Turn a live numeric reading into a history sample.

    Parameters
    ----------
    reading
        A reading from the state store's input.
    policy
        Staleness policy; its maximum age bounds how long a value is held.

    Returns
    -------
    Sample or None
        ``None`` for retained deliveries (they carry no time information), text
        values and non-finite numbers.
    """
    if reading.retained:
        return None
    value = reading.value
    if isinstance(value, bool):
        kind, number = SampleKind.BOOL, float(value)
    elif isinstance(value, int | float):
        spec = CATALOGUE.get(reading.signal)
        kind = (
            SampleKind.ENUM
            if spec is not None and spec.kind is ValueKind.ENUM
            else SampleKind.NUMBER
        )
        number = float(value)
    else:
        return None
    if not math.isfinite(number):
        return None
    return Sample(
        reading.signal,
        reading.unit,
        kind,
        reading.observed.wall.timestamp(),
        number,
        policy.max_age(reading.signal, reading.source),
    )


def heat_sample(snapshot: Snapshot, policy: StalenessPolicy) -> Sample:
    """Turn the loop heat of a snapshot into a history sample (:data:`HEAT_SIGNAL`).

    The value is :func:`ovenbird_core.heat_delivered_w` as the API reports it (no
    inlet/outlet offset; 0 while the compressor is stopped, negative in a defrost).
    When it has no value (DHW run, missing or stale input) the sample is a gap, so
    the rollups do not hold the last value across it.

    Parameters
    ----------
    snapshot
        State right after a heat input changed.
    policy
        Staleness policy; the flow's maximum age bounds how long the value is held.

    Returns
    -------
    Sample
        The heat sample at the snapshot's time.
    """
    derived = heat_delivered_w(snapshot)
    value = None if derived.value is None else round(derived.value, HEAT_DECIMALS)
    flow = snapshot.signals.get(HeishaSignal.PUMP_FLOW)
    max_hold = policy.max_age(HeishaSignal.PUMP_FLOW, flow.source) if flow is not None else 0.0
    return Sample(
        HEAT_SIGNAL,
        HEAT_UNIT,
        SampleKind.NUMBER,
        snapshot.now.wall.timestamp(),
        value,
        max_hold,
    )


def grid_surplus_sample(snapshot: Snapshot, grid: GridPower, policy: StalenessPolicy) -> Sample:
    """Turn the grid surplus of a snapshot into a history sample (:data:`GRID_SURPLUS_SIGNAL`).

    Without a usable input (missing, stale) the sample is a gap, so the rollups do not
    hold the last value across it.

    Parameters
    ----------
    snapshot
        State right after a grid power input changed.
    grid
        The configured grid power inputs.
    policy
        Staleness policy; the inputs' shortest maximum age bounds how long the value is held.

    Returns
    -------
    Sample
        The surplus sample at the snapshot's time.
    """
    derived = grid_surplus_w(snapshot, grid)
    value = None if derived.value is None else round(derived.value, HEAT_DECIMALS)
    holds = [
        policy.max_age(signal, view.source)
        for signal in derived.inputs
        if (view := snapshot.signals.get(signal)) is not None
    ]
    return Sample(
        GRID_SURPLUS_SIGNAL,
        HEAT_UNIT,
        SampleKind.NUMBER,
        snapshot.now.wall.timestamp(),
        value,
        min(holds) if holds else 0.0,
    )


@dataclass(frozen=True, slots=True)
class Retention:
    """Retention per resolution in days; ``None`` keeps data forever.

    Parameters
    ----------
    raw_days, minute_days, quarter_days, hour_days
        Raw samples, 1 min, 15 min and 1 h rollups.
    """

    raw_days: float | None = 14.0
    minute_days: float | None = 90.0
    quarter_days: float | None = None
    hour_days: float | None = None

    def rollup_days(self) -> dict[int, float | None]:
        """Retention per rollup step in seconds."""
        return {60: self.minute_days, 900: self.quarter_days, 3600: self.hour_days}


@dataclass(slots=True)
class _Aggregate:
    """Running time-weighted aggregate of one signal in one rollup bucket."""

    weighted_sum: float = 0.0
    duration: float = 0.0
    minimum: float = math.inf
    maximum: float = -math.inf
    last: float = 0.0
    last_ts: float = -math.inf

    def add(self, value: float, duration: float, at: float) -> None:
        """Add a value held for ``duration`` seconds, last seen at ``at``."""
        self.weighted_sum += value * duration
        self.duration += duration
        self.minimum = min(self.minimum, value)
        self.maximum = max(self.maximum, value)
        if at >= self.last_ts:
            self.last, self.last_ts = value, at


@dataclass(slots=True)
class _Held:
    """The last value of a signal, held until the next sample or a gap."""

    value: float
    ts: float


@dataclass
class WriteResult:
    """What one batch did.

    Parameters
    ----------
    samples
        Raw samples inserted (value changes).
    rollup_rows
        Rollup rows inserted or updated.
    skipped
        Samples older than the signal's previous one.
    texts
        Text samples inserted (text changes).
    refused
        Samples and text samples of new signals beyond :data:`MAX_SIGNALS`.
    """

    samples: int = 0
    rollup_rows: int = 0
    skipped: int = 0
    texts: int = 0
    refused: int = 0


@dataclass
class HistoryDatabase:
    """Owner of the writer connection; not thread-safe, used by one thread only.

    Parameters
    ----------
    conn
        Open, migrated writer connection (autocommit mode).
    """

    conn: sqlite3.Connection
    _signal_ids: dict[str, int] = field(default_factory=dict)
    _signal_meta: dict[str, tuple[str | None, str]] = field(default_factory=dict)
    _held: dict[int, _Held] = field(default_factory=dict)
    _max_holds: dict[int, float] = field(default_factory=dict)
    _steps: dict[int, tuple[int, ...]] = field(default_factory=dict)
    _texts: dict[int, tuple[float, str]] = field(default_factory=dict)
    _signal_count: int | None = None
    _full_reported: bool = False

    def write_snapshot(self, target: Path) -> None:
        """Write a consistent copy of the database to ``target`` (see :mod:`.snapshot`)."""
        write_snapshot(self.conn, target)

    def forget_held(self) -> None:
        """Drop the held values, so no interval is integrated across a write gap."""
        self._held.clear()
        self._texts.clear()

    def _known_signal_id(self, name: str) -> int | None:
        """Return the id of a signal already stored, or ``None``."""
        known = self._signal_ids.get(name)
        if known is not None:
            return known
        row = self.conn.execute("SELECT id FROM signal WHERE name = ?", (name,)).fetchone()
        return None if row is None else int(row[0])

    def _signal_id(self, sample: Sample | TextSample) -> int | None:
        """Return the id of the sample's signal, storing or updating it when needed.

        Parameters
        ----------
        sample
            Sample or text sample whose signal is looked up.

        Returns
        -------
        int or None
            The signal id; ``None`` when the signal is new and the database already
            holds :data:`MAX_SIGNALS` signals.
        """
        if isinstance(sample, TextSample):
            unit, kind = None, SampleKind.TEXT
        else:
            unit, kind = sample.unit, sample.kind
        meta = (unit, kind.value)
        known = self._signal_ids.get(sample.signal)
        if known is not None and self._signal_meta.get(sample.signal) == meta:
            return known
        if known is None and self._known_signal_id(sample.signal) is None:
            if self._signal_count is None:
                self._signal_count = int(
                    self.conn.execute("SELECT count(*) FROM signal").fetchone()[0]
                )
            if self._signal_count >= MAX_SIGNALS:
                if not self._full_reported:
                    LOGGER.warning("history holds %d signals; new signals are refused", MAX_SIGNALS)
                    self._full_reported = True
                return None
            self._signal_count += 1
        self.conn.execute(
            "INSERT INTO signal (name, unit, kind) VALUES (?, ?, ?) "
            "ON CONFLICT (name) DO UPDATE SET unit = excluded.unit, kind = excluded.kind",
            (sample.signal, unit, kind.value),
        )
        row = self.conn.execute("SELECT id FROM signal WHERE name = ?", (sample.signal,)).fetchone()
        signal_id = int(row[0])
        self._signal_ids[sample.signal] = signal_id
        self._signal_meta[sample.signal] = meta
        self._steps[signal_id] = rollup_steps(sample.signal)
        return signal_id

    def _text_rows(
        self, texts: Iterable[TextSample], result: WriteResult
    ) -> list[tuple[int, float, str]]:
        """Return the rows of the text samples that change their signal's text.

        Parameters
        ----------
        texts
            Text samples in arrival order.
        result
            Counters; older samples than the signal's previous one count as skipped.
        """
        rows: list[tuple[int, float, str]] = []
        for item in texts:
            signal_id = self._signal_id(item)
            if signal_id is None:
                result.refused += 1
                continue
            last = self._texts.get(signal_id)
            if last is not None and item.ts < last[0]:
                result.skipped += 1
                continue
            if last is None or last[1] != item.value:
                rows.append((signal_id, item.ts, item.value))
            self._texts[signal_id] = (item.ts, item.value)
        return rows

    def write_batch(
        self, samples: Iterable[Sample], texts: Iterable[TextSample] = ()
    ) -> WriteResult:
        """Store samples and text samples and update the rollups in one transaction.

        Parameters
        ----------
        samples
            Samples in arrival order.
        texts
            Text samples in arrival order.

        Returns
        -------
        WriteResult
            Counters for this batch.
        """
        result = WriteResult()
        aggregates: dict[tuple[int, int, int], _Aggregate] = {}
        raw_rows: list[tuple[int, float, float]] = []
        held_before = dict(self._held)
        texts_before = dict(self._texts)
        self.conn.execute("BEGIN")
        try:
            for sample in samples:
                if sample.value is None:
                    self._end_hold(sample, aggregates)
                    continue
                signal_id = self._signal_id(sample)
                if signal_id is None:
                    result.refused += 1
                    continue
                steps = self._steps[signal_id]
                held = self._held.get(signal_id)
                if held is not None and sample.ts < held.ts:
                    result.skipped += 1
                    continue
                if held is not None:
                    end = min(sample.ts, held.ts + sample.max_hold)
                    _integrate(aggregates, signal_id, held.value, held.ts, end, steps)
                if held is None or held.value != sample.value:
                    raw_rows.append((signal_id, sample.ts, sample.value))
                for step in steps:
                    bucket = _bucket(sample.ts, step)
                    aggregates.setdefault((step, signal_id, bucket), _Aggregate()).add(
                        sample.value, 0.0, sample.ts
                    )
                self._held[signal_id] = _Held(sample.value, sample.ts)
                self._max_holds[signal_id] = sample.max_hold
            self.conn.executemany(
                "INSERT OR REPLACE INTO sample (signal_id, ts, value) VALUES (?, ?, ?)", raw_rows
            )
            text_rows = self._text_rows(texts, result)
            self.conn.executemany(
                "INSERT OR REPLACE INTO text_sample (signal_id, ts, value) VALUES (?, ?, ?)",
                text_rows,
            )
            self.conn.executemany(
                UPSERT_ROLLUP,
                [
                    (
                        step,
                        signal_id,
                        bucket,
                        agg.weighted_sum,
                        agg.duration,
                        agg.minimum,
                        agg.maximum,
                        agg.last,
                        agg.last_ts,
                    )
                    for (step, signal_id, bucket), agg in aggregates.items()
                ],
            )
            self.conn.execute("COMMIT")
        except BaseException:
            if self.conn.in_transaction:
                self.conn.execute("ROLLBACK")
            self._held = held_before
            self._texts = texts_before
            self._signal_ids.clear()
            self._signal_meta.clear()
            self._signal_count = None
            raise
        result.samples = len(raw_rows)
        result.texts = len(text_rows)
        result.rollup_rows = len(aggregates)
        return result

    def _end_hold(self, gap: Sample, aggregates: dict[tuple[int, int, int], _Aggregate]) -> None:
        """End the held value of the gap's signal at the gap, adding it to the rollups."""
        signal_id = self._known_signal_id(gap.signal)
        if signal_id is None:
            return
        held = self._held.pop(signal_id, None)
        if held is None:
            return
        if gap.ts < held.ts:
            self._held[signal_id] = held
            return
        max_hold = self._max_holds.get(signal_id, 0.0)
        end = min(gap.ts, held.ts + max_hold)
        _integrate(aggregates, signal_id, held.value, held.ts, end, rollup_steps(gap.signal))

    def apply_retention(self, retention: Retention, now: float) -> int:
        """Delete data older than the retention limits; a signal's newest raw sample stays.

        Signals left without raw samples, text samples and rollups are removed too.

        Parameters
        ----------
        retention
            Limits per resolution.
        now
            Current wall-clock unix seconds.

        Returns
        -------
        int
            Rows deleted.
        """
        deleted = 0
        self.conn.execute("BEGIN")
        try:
            if retention.raw_days is not None:
                cutoff = now - retention.raw_days * SECONDS_PER_DAY
                deleted += self.conn.execute(DELETE_OLD_SAMPLES, (cutoff,)).rowcount
                deleted += self.conn.execute(DELETE_OLD_TEXTS, (cutoff,)).rowcount
            for step, days in retention.rollup_days().items():
                if days is None:
                    continue
                cutoff = now - days * SECONDS_PER_DAY
                deleted += self.conn.execute(
                    "DELETE FROM rollup WHERE step = ? AND bucket + ? <= ?", (step, step, cutoff)
                ).rowcount
            unused = [int(row[0]) for row in self.conn.execute(UNUSED_SIGNALS)]
            self.conn.executemany("DELETE FROM signal WHERE id = ?", [(item,) for item in unused])
            self.conn.execute("COMMIT")
        except BaseException:
            if self.conn.in_transaction:
                self.conn.execute("ROLLBACK")
            raise
        if unused:
            self._forget_signals(set(unused))
        return deleted + len(unused)

    def _forget_signals(self, ids: set[int]) -> None:
        """Drop the cached state of the removed signals ``ids``."""
        for name in [name for name, item in self._signal_ids.items() if item in ids]:
            self._signal_ids.pop(name, None)
            self._signal_meta.pop(name, None)
        for cache in (self._held, self._max_holds, self._steps, self._texts):
            for item in ids:
                cache.pop(item, None)
        self._signal_count = None

    def release_free_pages(self) -> None:
        """Give free pages back to the file system (in incremental auto-vacuum mode only)."""
        mode = int(self.conn.execute("PRAGMA auto_vacuum").fetchone()[0])
        if mode == INCREMENTAL_VACUUM:
            self.conn.execute("PRAGMA incremental_vacuum").fetchall()

    def close(self) -> None:
        """Optimise and close the connection."""
        try:
            self.conn.execute("PRAGMA optimize")
        finally:
            self.conn.close()


def _bucket(ts: float, step: int) -> int:
    """Return the start of the ``step`` second bucket holding ``ts``."""
    return math.floor(ts / step) * step


def _integrate(
    aggregates: dict[tuple[int, int, int], _Aggregate],
    signal_id: int,
    value: float,
    start: float,
    end: float,
    steps: tuple[int, ...] = ROLLUP_STEPS,
) -> None:
    """Add a value held from ``start`` to ``end`` to the aggregate of every rollup step it spans.

    Parameters
    ----------
    aggregates
        Aggregates by ``(signal id, step, bucket)`` to add to.
    signal_id
        Signal the value belongs to.
    value
        Held value.
    start
        Start of the hold, Unix time.
    end
        End of the hold, Unix time.
    steps
        Rollup steps of the signal (:func:`rollup_steps`).
    """
    for step in steps:
        cursor = start
        while cursor < end:
            bucket = _bucket(cursor, step)
            segment_end = min(end, bucket + step)
            aggregates.setdefault((step, signal_id, bucket), _Aggregate()).add(
                value, segment_end - cursor, cursor
            )
            cursor = segment_end
