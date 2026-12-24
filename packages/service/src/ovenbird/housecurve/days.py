"""The local days the house-curve learner reads from ``history.db``.

Per day, on top of the house basics' figures (:func:`ovenbird.insight.daily.day_figures`):
the mean water setpoint (``Z1_Water_Target_Temp``), the share of the day on hot water,
the room's first and last hour (its trend), the mean irradiance of the stored forecast
(the shortest-lead row of each hour, the hour before it) and who controlled the pump
(:data:`DaySource`, from the decision journal). Why a day is left out of the heat-loss fit
is the first of the basics' reasons (``low_coverage``, ``stove``, ``away``,
``no_heating``), then ``hot_water`` (more than :data:`HOT_WATER_MAX_SHARE` of the day on
hot water: its loop heat is too low), ``no_data`` and ``today``.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Final, Literal

from ovenbird.history.forecast import newest_rows
from ovenbird.history.schema import connect
from ovenbird.insight.basics import Span, _qualify
from ovenbird.insight.daily import (
    SECONDS_PER_HOUR,
    SETPOINT,
    VALVE,
    DayFigures,
    LocalDay,
    signal_totals,
)

type DaySource = Literal["shadow", "ovenbird", "other"]
type Exclusion = Literal[
    "low_coverage", "stove", "away", "no_heating", "hot_water", "no_data", "today"
]

HOT_WATER_MAX_SHARE: Final = 0.25
SUN_MIN_SHARE: Final = 0.8
QUARTER_S: Final = 900
SENT_STATUSES: Final = ("sent", "verified")


@dataclass(frozen=True, slots=True)
class HouseDay:
    """One local day as the learner reads it.

    Parameters
    ----------
    figures
        The house basics' figures of the day.
    setpoint_c
        Mean water setpoint (``None``: no data).
    ghi_wm2
        Mean irradiance from the stored forecast (``None``: under 80 % of the hours).
    hot_water_share
        Share of the day on hot water.
    room_first_c, room_last_c
        Mean room temperature of the first and the last hour (``None``: no data).
    source
        Who controlled the pump: ``ovenbird`` (auto mode and commands sent), ``shadow``
        or ``other`` (another controller, or no journal).
    excluded
        Why the day is left out of the heat-loss fit (``None``: it qualifies).
    """

    figures: DayFigures
    setpoint_c: float | None
    ghi_wm2: float | None
    hot_water_share: float
    room_first_c: float | None
    room_last_c: float | None
    source: DaySource
    excluded: Exclusion | None

    @property
    def date(self) -> date:
        """The local date."""
        return self.figures.day.date

    @property
    def trend_k_per_day(self) -> float | None:
        """Room change from the first to the last hour, scaled to a day (``None``: unknown)."""
        if self.room_first_c is None or self.room_last_c is None:
            return None
        hours = self.figures.day.hours - 1.0
        return (self.room_last_c - self.room_first_c) * 24.0 / hours if hours > 0 else None


def exclusion_of(
    item: DayFigures, stove: Sequence[Span], away: Sequence[Span], now: float, hot_water: float
) -> Exclusion | None:
    """Return why a day is left out of the heat-loss fit (``None``: it qualifies).

    Parameters
    ----------
    item
        The day's figures.
    stove, away
        Wood-stove episodes and away periods.
    now
        Unix seconds; a day not yet ended is ``today``.
    hot_water
        Share of the day on hot water.
    """
    if item.day.end > now:
        return "today"
    qualified, counts = _qualify([item], stove, now, away)
    if qualified[0] is not None:
        return "hot_water" if hot_water > HOT_WATER_MAX_SHARE else None
    if counts.stove:
        return "stove"
    if counts.away:
        return "away"
    if counts.no_heating:
        return "no_heating"
    if counts.low_coverage:
        return "low_coverage"
    return "no_data"


def daily_sun(path: Path, windows: Sequence[LocalDay], now: float) -> list[float | None]:
    """Return per day the mean stored irradiance (``None`` under 80 % of its hours).

    Parameters
    ----------
    path
        History database.
    windows
        Local days, oldest first.
    now
        Only issues made by then count.
    """
    if not windows:
        return []
    rows = newest_rows(path, windows[0].start, windows[-1].end, now)
    values = {
        row.target_ts: row.radiation_wm2
        for row in rows
        if row.radiation_wm2 is not None
        and math.isfinite(row.radiation_wm2)
        and row.radiation_wm2 >= 0.0
        and row.target_ts % SECONDS_PER_HOUR == 0.0
    }
    found: list[float | None] = []
    for day in windows:
        hours = [value for ts, value in values.items() if day.start < ts <= day.end]
        enough = len(hours) >= SUN_MIN_SHARE * day.hours
        found.append(sum(hours) / len(hours) if enough and hours else None)
    return found


def _has_table(path: Path, table: str) -> bool:
    """Return whether the history database has ``table``."""
    if not path.exists():
        return False
    conn = connect(path, read_only=True)
    try:
        row = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)
        ).fetchone()
    finally:
        conn.close()
    return row is not None


def day_sources(path: Path, windows: Sequence[LocalDay]) -> list[DaySource]:
    """Return per day who controlled the pump, from the decision and command journals.

    A day is ``ovenbird`` when most of its decisions are in ``auto`` and at least one
    command was sent, ``shadow`` when most are in ``shadow``, else ``other`` (another
    controller, or the journal no longer holds the day).

    Parameters
    ----------
    path
        History database.
    windows
        Local days, oldest first.
    """
    found: list[DaySource] = ["other" for _ in windows]
    if not windows or not _has_table(path, "decision"):
        return found
    start, end = windows[0].start, windows[-1].end
    conn = connect(path, read_only=True)
    try:
        modes = conn.execute(
            "SELECT CAST((ts - ?) / ? AS INTEGER), mode, COUNT(*) FROM decision "
            "WHERE ts >= ? AND ts < ? GROUP BY 1, 2",
            (start, QUARTER_S, start, end),
        ).fetchall()
        sent = (
            conn.execute(
                "SELECT ts FROM command WHERE ts >= ? AND ts < ? AND status IN (?, ?)",
                (start, end, *SENT_STATUSES),
            ).fetchall()
            if _has_table(path, "command")
            else []
        )
    finally:
        conn.close()
    counts: list[dict[str, int]] = [{} for _ in windows]
    for quarter, mode, count in modes:
        at = start + int(quarter) * QUARTER_S
        for idx, day in enumerate(windows):
            if day.start <= at < day.end:
                counts[idx][str(mode)] = counts[idx].get(str(mode), 0) + int(count)
                break
    published = [any(day.start <= float(ts) < day.end for (ts,) in sent) for day in windows]
    for idx, tally in enumerate(counts):
        if not tally:
            continue
        top = max(tally, key=lambda mode: tally[mode])
        if top == "auto" and published[idx]:
            found[idx] = "ovenbird"
        elif top == "shadow":
            found[idx] = "shadow"
    return found


def _edge_hours(windows: Sequence[LocalDay], first: bool) -> list[LocalDay]:
    """Return the first (or last) hour of each day as a window."""
    return [
        LocalDay(day.date, day.start, day.start + SECONDS_PER_HOUR)
        if first
        else LocalDay(day.date, day.end - SECONDS_PER_HOUR, day.end)
        for day in windows
    ]


def read_days(
    path: Path,
    figures: Sequence[DayFigures],
    room_signal: str | None,
    stove: Sequence[Span],
    away: Sequence[Span],
    now: float,
) -> list[HouseDay]:
    """Return the learner's view of every day of ``figures``.

    Parameters
    ----------
    path
        History database.
    figures
        The house basics' figures, one per consecutive local day, oldest first.
    room_signal
        Room temperature signal id (``None``: no room trend).
    stove, away
        Wood-stove episodes and away periods.
    now
        Unix seconds of the run.

    Returns
    -------
    list of HouseDay
        One per day, oldest first.
    """
    windows = [item.day for item in figures]
    totals = signal_totals(path, windows, [SETPOINT, VALVE])
    rooms_first: list[float | None] = [None for _ in windows]
    rooms_last: list[float | None] = [None for _ in windows]
    if room_signal is not None:
        first = signal_totals(path, _edge_hours(windows, True), [room_signal])[room_signal]
        last = signal_totals(path, _edge_hours(windows, False), [room_signal])[room_signal]
        rooms_first = [item.mean for item in first]
        rooms_last = [item.mean for item in last]
    sun = daily_sun(path, windows, now)
    sources = day_sources(path, windows)
    days = []
    for idx, item in enumerate(figures):
        elapsed = max(0.0, min(item.day.end, now) - item.day.start)
        share = totals[VALVE][idx].on_s / elapsed if elapsed > 0 else 0.0
        days.append(
            HouseDay(
                figures=item,
                setpoint_c=totals[SETPOINT][idx].mean,
                ghi_wm2=sun[idx],
                hot_water_share=share,
                room_first_c=rooms_first[idx],
                room_last_c=rooms_last[idx],
                source=sources[idx],
                excluded=exclusion_of(item, stove, away, now, share),
            )
        )
    return days
