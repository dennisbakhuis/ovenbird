"""Grid import and export, solar production and the heat pump's solar share per local day.

The figures come from the rollups of the grid and solar signals (settings
``grid_*`` and ``pv_*``, :mod:`ovenbird.grid.settings`), already read as kWh and W:

- **Counters first.** Cumulative energy counters give the day's energy as the sum of
  their increments on the 1 min rollups. The counters of several tariffs are added
  before the increments are taken. A drop of a counter that recovers to at or above the
  value before the drop within :data:`GLITCH_MAX_S` is a glitch (a reading of zero, a
  hiccup of the meter) and is ignored; a drop that stays low is a genuine reset and counts
  as no energy, the series going on from the new value. The series starts at the last
  value before local midnight (the first value of the day when a counter has nothing
  within a week before). A day without a rollup of the counter is ``None``, never zero; a
  day above :data:`MAX_DAY_KWH` (more than a household connection can carry in 24 h) is
  implausible and also ``None``, never stored as energy. Energy a gap hides lands on the
  day the data resumes, so nothing is lost or counted twice.
- **Power as fallback.** Without a counter the day's energy is the integral of the power
  signal (net power split into its import and export part by sign). Such a figure is
  flagged ``estimated``.
- **The heat pump's solar share** reads the 15 min rollups: per quarter the house load is
  solar plus import minus export, the share of the load that solar covers is
  ``min(solar, load) / load``, and the heat pump's electricity (heating and hot water) is
  taken to use solar in that same proportion. It needs the solar power and the grid power
  (import and export, or net); with only counters it is ``None``.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from ovenbird.insight.daily import DHW_ELECTRIC, ELECTRIC, QUARTER, STEP, LocalDay

if TYPE_CHECKING:
    from ovenbird.config import Settings

JOULES_PER_KWH: Final = 3_600_000.0
LOOKBACK_S: Final = 7 * 86_400.0
GLITCH_MAX_S: Final = 6 * 3_600.0
MAX_DAY_KWH: Final = 25.0 * 24.0
FULL_QUARTER: Final = 0.9
SIGNATURE_VERSION: Final = "g1"


@dataclass(frozen=True, slots=True)
class GridConfig:
    """Which signals feed the grid figures.

    Parameters
    ----------
    import_counters, export_counters
        Cumulative energy counters (kWh) added together.
    import_power, export_power, net_power
        Momentary power signals (W).
    net_positive
        Direction a positive net power stands for (``import`` or ``export``).
    pv_power, pv_energy
        Solar power (W) and counter (kWh).
    """

    import_counters: tuple[str, ...] = ()
    export_counters: tuple[str, ...] = ()
    import_power: str | None = None
    export_power: str | None = None
    net_power: str | None = None
    net_positive: str = "import"
    pv_power: str | None = None
    pv_energy: str | None = None

    @classmethod
    def from_settings(cls, settings: Settings) -> GridConfig:
        """Read the grid configuration of the effective settings."""
        return cls(
            tuple(settings.grid_import_energy_signals),
            tuple(settings.grid_export_energy_signals),
            settings.grid_import_power_signal,
            settings.grid_export_power_signal,
            settings.grid_net_power_signal,
            settings.grid_net_positive,
            settings.pv_power_signal,
            settings.pv_energy_signal,
        )

    @property
    def configured(self) -> bool:
        """Whether any grid or solar signal is set."""
        return any(
            (
                self.import_counters,
                self.export_counters,
                self.import_power,
                self.export_power,
                self.net_power,
                self.pv_power,
                self.pv_energy,
            )
        )

    @property
    def signature(self) -> str:
        """A short fingerprint of the configuration; rows computed under another one are redone."""
        text = json.dumps(
            [
                self.import_counters,
                self.export_counters,
                self.import_power,
                self.export_power,
                self.net_power,
                self.net_positive,
                self.pv_power,
                self.pv_energy,
            ]
        )
        digest = hashlib.sha1(text.encode(), usedforsecurity=False).hexdigest()
        return f"{SIGNATURE_VERSION}:{digest[:12]}"


@dataclass(frozen=True, slots=True)
class GridDay:
    """The grid and solar figures of one day (``None``: no data).

    Parameters
    ----------
    import_kwh, export_kwh, pv_kwh
        Energy drawn from the grid, fed into it, and produced by the solar panels.
    hp_pv_kwh
        Electricity of the heat pump estimated to come from solar.
    estimated
        Whether a figure was integrated from power instead of read from a counter.
    signature
        Fingerprint of the configuration the figures were computed under.
    """

    import_kwh: float | None = None
    export_kwh: float | None = None
    pv_kwh: float | None = None
    hp_pv_kwh: float | None = None
    estimated: bool = False
    signature: str | None = None


def _buckets(
    conn: sqlite3.Connection, name: str, step: int, start: float, stop: float
) -> list[tuple[float, float, float, float]]:
    """Return ``(bucket, last, weighted_sum, duration)`` of a signal's rollups in a window.

    Parameters
    ----------
    conn
        A database with rollups.
    name
        Signal name.
    step
        Rollup step in seconds.
    start, stop
        Window in unix seconds, ``stop`` excluded.
    """
    rows = conn.execute(
        "SELECT r.bucket, r.last, r.weighted_sum, r.duration FROM rollup AS r "
        "JOIN signal AS s ON s.id = r.signal_id "
        "WHERE s.name = ? AND r.step = ? AND r.bucket >= ? AND r.bucket < ? ORDER BY r.bucket",
        (name, step, start, stop),
    )
    return [(float(a), float(b), float(c), float(d)) for a, b, c, d in rows]


def _value_before(conn: sqlite3.Connection, name: str, start: float) -> float | None:
    """Return a counter's last value before ``start`` (at most :data:`LOOKBACK_S` back)."""
    row = conn.execute(
        "SELECT r.last FROM rollup AS r JOIN signal AS s ON s.id = r.signal_id "
        "WHERE s.name = ? AND r.step = ? AND r.bucket < ? AND r.bucket >= ? "
        "ORDER BY r.bucket DESC LIMIT 1",
        (name, STEP, start, start - LOOKBACK_S),
    ).fetchone()
    return None if row is None else float(row[0])


def drop_glitches(series: Sequence[tuple[float, float]]) -> list[tuple[float, float]]:
    """Return a counter's readings without the dips that recover to the value before them.

    Parameters
    ----------
    series
        ``(time, value)`` pairs in time order.
    """
    kept: list[tuple[float, float]] = []
    reference: float | None = None
    index = 0
    while index < len(series):
        t, value = series[index]
        if reference is not None and value < reference:
            recovery = next(
                (
                    j
                    for j in range(index + 1, len(series))
                    if series[j][0] - t <= GLITCH_MAX_S and series[j][1] >= reference
                ),
                None,
            )
            if recovery is not None:
                index = recovery
                continue
        kept.append((t, value))
        reference = value
        index += 1
    return kept


def counter_kwh(conn: sqlite3.Connection, names: Sequence[str], window: LocalDay) -> float | None:
    """Return a day's energy from cumulative counters, ``None`` without data or implausible.

    Parameters
    ----------
    conn
        A database with 1 min rollups.
    names
        Counter signals (kWh); their values are added before the increments.
    window
        The local day.
    """
    series: list[list[tuple[float, float]]] = []
    before: list[float | None] = []
    for name in names:
        value_before = _value_before(conn, name, window.start - GLITCH_MAX_S)
        raw = [
            (b, last)
            for b, last, _, _ in _buckets(
                conn, name, STEP, window.start - GLITCH_MAX_S, window.end + GLITCH_MAX_S
            )
        ]
        if value_before is not None:
            raw.insert(0, (window.start - GLITCH_MAX_S - 1.0, value_before))
        cleaned = drop_glitches(raw)
        before.append(
            next((v for t, v in reversed(cleaned) if t < window.start), None),
        )
        series.append([(t, v) for t, v in cleaned if window.start <= t < window.end])
    if not any(series):
        return None
    events = sorted({(t, i) for i, rows in enumerate(series) for t, _ in rows})
    values = {i: dict(rows) for i, rows in enumerate(series)}
    current = list(before)
    previous = (
        sum(v for v in current if v is not None) if all(v is not None for v in current) else None
    )
    total = 0.0
    points = 0 if previous is None else 1
    for t, i in events:
        current[i] = values[i][t]
        if any(v is None for v in current):
            continue
        now = sum(v for v in current if v is not None)
        points += 1
        if previous is not None and now >= previous:
            total += now - previous
        previous = now
    if points < 2 or total > MAX_DAY_KWH:
        return None
    return total


def power_kwh(
    conn: sqlite3.Connection, name: str, window: LocalDay, *, positive: bool | None = True
) -> float | None:
    """Return a day's energy integrated from a power signal, ``None`` without data.

    Parameters
    ----------
    conn
        A database with 1 min rollups.
    name
        Power signal (W).
    window
        The local day.
    positive
        ``True`` counts the positive part of every minute, ``False`` the negative part
        (as energy), ``None`` the signal as it is.
    """
    rows = _buckets(conn, name, STEP, window.start, window.end)
    if not rows:
        return None
    joules = 0.0
    for _, _, weighted, duration in rows:
        if duration <= 0:
            continue
        mean = weighted / duration
        if positive is None:
            joules += weighted
        elif positive:
            joules += max(0.0, mean) * duration
        else:
            joules += max(0.0, -mean) * duration
    kwh = joules / JOULES_PER_KWH
    return None if kwh > MAX_DAY_KWH else kwh


def _quarter_means(conn: sqlite3.Connection, name: str, window: LocalDay) -> dict[float, float]:
    """Return the mean of each (nearly) full 15 min bucket of a signal."""
    return {
        bucket: weighted / duration
        for bucket, _, weighted, duration in _buckets(conn, name, QUARTER, window.start, window.end)
        if duration >= FULL_QUARTER * QUARTER
    }


def heat_pump_solar_kwh(
    conn: sqlite3.Connection, config: GridConfig, window: LocalDay
) -> float | None:
    """Return the heat pump's electricity attributed to solar in a day (see the module notes).

    Parameters
    ----------
    conn
        A database with 15 min rollups.
    config
        The grid configuration.
    window
        The local day.
    """
    grid = (config.import_power and config.export_power) or config.net_power
    if config.pv_power is None or not grid:
        return None
    pv = _quarter_means(conn, config.pv_power, window)
    if config.net_power and not (config.import_power and config.export_power):
        net = _quarter_means(conn, config.net_power, window)
        sign = 1.0 if config.net_positive == "import" else -1.0
        imports = {t: max(0.0, sign * v) for t, v in net.items()}
        exports = {t: max(0.0, -sign * v) for t, v in net.items()}
    else:
        imports = _quarter_means(conn, config.import_power or "", window)
        exports = _quarter_means(conn, config.export_power or "", window)
    electric = _quarter_means(conn, ELECTRIC, window)
    hot_water = _quarter_means(conn, DHW_ELECTRIC, window)
    joules = 0.0
    seen = False
    for bucket, solar in pv.items():
        if bucket not in imports or bucket not in exports or bucket not in electric:
            continue
        load = solar + imports[bucket] - exports[bucket]
        if load <= 0:
            continue
        covered = min(max(solar, 0.0), load) / load
        pump = max(0.0, electric[bucket]) + max(0.0, hot_water.get(bucket, 0.0))
        joules += pump * covered * QUARTER
        seen = True
    return joules / JOULES_PER_KWH if seen else None


def grid_day(conn: sqlite3.Connection, config: GridConfig, window: LocalDay) -> GridDay:
    """Return the grid and solar figures of one local day.

    Parameters
    ----------
    conn
        A database with 1 min and 15 min rollups (``history.db`` or an archived month).
    config
        Which signals to read.
    window
        The local day.
    """
    estimated = False

    def energy(counters: Sequence[str], power: str | None, split: bool | None) -> float | None:
        """Return counter energy, else integrated power (flagging the estimate)."""
        nonlocal estimated
        found = counter_kwh(conn, counters, window) if counters else None
        if found is not None:
            return found
        if power is None:
            return None
        found = power_kwh(conn, power, window, positive=split)
        estimated = estimated or found is not None
        return found

    net_import = config.net_positive == "import"
    import_power = config.import_power or config.net_power
    export_power = config.export_power or config.net_power
    imported = energy(
        config.import_counters, import_power, True if config.import_power else net_import
    )
    exported = energy(
        config.export_counters, export_power, True if config.export_power else not net_import
    )
    solar = energy((config.pv_energy,) if config.pv_energy else (), config.pv_power, True)
    return GridDay(
        imported,
        exported,
        solar,
        heat_pump_solar_kwh(conn, config, window),
        estimated,
        config.signature,
    )
