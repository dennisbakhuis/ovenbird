"""Insight per month, year and heating season: COP, degree days, grid and solar.

Everything comes from the ``daily`` table (:mod:`ovenbird.history.days`, completed local
days kept forever) and the archive's daily means (:mod:`ovenbird.history.weatherdays`).
A day's outside temperature is the measured mean of the heat pump's sensor; a day before
ovenbird's first day, or one without a measurement, takes the archive's mean (the
``archive_days`` figure of a period counts them). Degree days are computed here from
that mean with the base and weighting of the settings (:mod:`ovenbird.insight.degreedays`),
so a changed setting applies to the whole history at once.

Leading periods without any figure are left out. A period covers the days elapsed so far
(today is not complete and stays out). Its figures:

- ``cop`` is the period's heating heat over its heating electricity, summed over the
  days that have both (hot water is not part of it); for a season it is the
  seasonal COP, ``scop``.
- ``hdd`` sums the degree days of the days with a temperature, ``hdd_normal`` the
  1991-2020 normal of those same days (each takes its month's normal share).
- ``kwh_per_hdd`` is the heat per degree day over the days that have both figures.
- ``grid_import_kwh``, ``grid_export_kwh``, ``pv_kwh`` and ``hp_pv_kwh`` sum the days
  that have them; ``hp_pv_share`` is the heat pump's solar electricity over its
  electricity on those days; ``grid_estimated`` says a day was integrated from power.
- ``self_consumed_kwh`` sums, over the days with both solar energy and grid export, the
  solar energy the house used itself (solar minus export, not below zero);
  ``self_consumption_share`` is that over the solar energy of the same days.

A heating season runs from August to July (:func:`ovenbird.history.archive.season_id`).
The periods reach back up to :data:`PRE_HISTORY_MONTHS` months before the first day of
the table, as far as the archive has days, so the first season shows a comparison year.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Final, Literal
from zoneinfo import ZoneInfo

from ovenbird.history.archive import SEASON_START_MONTH, Month, season_id, season_label
from ovenbird.history.schema import connect
from ovenbird.history.weatherdays import read_weather_days
from ovenbird.insight.degreedays import degree_days, monthly_normals, normal_for_days

type Grouping = Literal["month", "year", "season"]

PRE_HISTORY_MONTHS: Final = 24
MIN_HDD_FOR_RATIO: Final = 1.0
CURVE_SEASONS: Final = 2
ROUND: Final = 3

DAILY_SQL: Final = (
    "SELECT day, coverage, electric_kwh, heat_kwh, dhw_electric_kwh, outside_mean_c, "
    "starts, defrosts, grid_import_kwh, grid_export_kwh, pv_kwh, hp_pv_kwh, grid_estimated "
    "FROM daily ORDER BY day"
)


@dataclass(frozen=True, slots=True)
class DayRecord:
    """One completed day of the ``daily`` table (the columns this module reads)."""

    day: date
    coverage: float | None
    electric_kwh: float | None
    heat_kwh: float | None
    dhw_electric_kwh: float | None
    outside_mean_c: float | None
    starts: int | None
    defrosts: int | None
    grid_import_kwh: float | None
    grid_export_kwh: float | None
    pv_kwh: float | None
    hp_pv_kwh: float | None
    grid_estimated: bool


def period_id(day: date, by: Grouping) -> str:
    """Return the id of the period of ``day`` (``2026-12``, ``2026`` or ``2026-27``)."""
    if by == "month":
        return f"{day.year:04d}-{day.month:02d}"
    if by == "year":
        return f"{day.year:04d}"
    return season_id(Month(day.year, day.month).season)


def period_label(pid: str, by: Grouping) -> str:
    """Return the label of a period id (``2026-12``, ``2026`` or ``2026/27``)."""
    return season_label(int(pid[:4])) if by == "season" else pid


def period_bounds(day: date, by: Grouping) -> tuple[date, date]:
    """Return the first and the last day of the period that holds ``day``."""
    if by == "month":
        month = Month(day.year, day.month)
        return month.first_day(), month.next().first_day() - timedelta(days=1)
    if by == "year":
        return date(day.year, 1, 1), date(day.year, 12, 31)
    start = Month(day.year, day.month).season
    return date(start, SEASON_START_MONTH, 1), date(start + 1, SEASON_START_MONTH, 1) - timedelta(
        days=1
    )


def read_days(conn: sqlite3.Connection) -> list[DayRecord]:
    """Return the rows of the ``daily`` table, oldest first (none without the table)."""
    try:
        rows = conn.execute(DAILY_SQL).fetchall()
    except sqlite3.OperationalError:
        return []
    found = []
    for day, cov, elec, heat, dhw, out, starts, defrosts, imp, exp, pv, hp, est in rows:
        found.append(
            DayRecord(
                date.fromisoformat(day),
                cov,
                elec,
                heat,
                dhw,
                out,
                starts,
                defrosts,
                imp,
                exp,
                pv,
                hp,
                bool(est),
            )
        )
    return found


def _sum(values: list[float]) -> float | None:
    """Return the sum, ``None`` for no values."""
    return sum(values) if values else None


def _total(rows: list[DayRecord], name: str) -> float | None:
    """Return the sum of a column over the rows that have it, ``None`` when none does."""
    return _sum([value for row in rows if (value := getattr(row, name)) is not None])


def _mean(values: list[float]) -> float | None:
    """Return the mean, ``None`` for no values."""
    return sum(values) / len(values) if values else None


def _rounded(value: float | None, digits: int = ROUND) -> float | None:
    """Round a figure for the response."""
    return None if value is None else round(value, digits)


def _ratio(top: float | None, bottom: float | None) -> float | None:
    """Return ``top / bottom``, ``None`` when either is missing or the bottom is not positive."""
    if top is None or bottom is None or bottom <= 0:
        return None
    return top / bottom


class _Context:
    """The settings and lookups the period figures share."""

    def __init__(
        self,
        records: dict[date, DayRecord],
        archive: dict[date, float],
        normals: dict[int, float],
        base_c: float,
        weighted: bool,
    ) -> None:
        """Keep the lookups and the degree day settings.

        Parameters
        ----------
        records
            Completed days by date.
        archive
            Archive daily means by date.
        normals
            Monthly degree day normals.
        base_c
            Base temperature.
        weighted
            Whether the Dutch weighting applies.
        """
        self.records = records
        self.archive = archive
        self.normals = normals
        self.base_c = base_c
        self.weighted = weighted

    def outside(self, day: date) -> tuple[float | None, bool]:
        """Return the day's mean outside temperature and whether it is measured."""
        record = self.records.get(day)
        if record is not None and record.outside_mean_c is not None:
            return record.outside_mean_c, True
        return self.archive.get(day), False

    def hdd(self, day: date) -> float | None:
        """Return the day's degree days."""
        return degree_days(self.outside(day)[0], day, self.base_c, self.weighted)


def _period_json(
    ctx: _Context, pid: str, by: Grouping, bounds: tuple[date, date], last: date
) -> dict[str, Any]:
    """Return one period's figures for the days up to ``last``.

    Parameters
    ----------
    ctx
        Day records, archive days, normals and the degree day settings.
    pid
        The period's id.
    by
        The grouping.
    bounds
        First and last day of the period.
    last
        Last completed day.
    """
    first, end = bounds
    elapsed = [first + timedelta(days=n) for n in range(((min(end, last)) - first).days + 1)]
    rows = [ctx.records[d] for d in elapsed if d in ctx.records]
    with_temp = [d for d in elapsed if ctx.outside(d)[0] is not None]
    temperatures = [m for d in with_temp if (m := ctx.outside(d)[0]) is not None]
    hdd = _sum([h for d in with_temp if (h := ctx.hdd(d)) is not None])
    heat_days = [r for r in rows if r.heat_kwh is not None and r.electric_kwh is not None]
    heat = _sum([r.heat_kwh for r in heat_days if r.heat_kwh is not None])
    electric = _sum([r.electric_kwh for r in heat_days if r.electric_kwh is not None])
    ratio_days = [r for r in heat_days if ctx.hdd(r.day) is not None]
    ratio_hdd = _sum([h for r in ratio_days if (h := ctx.hdd(r.day)) is not None])
    ratio_heat = _sum([r.heat_kwh for r in ratio_days if r.heat_kwh is not None])
    solar_days = [r for r in rows if r.hp_pv_kwh is not None]
    solar_pump = _sum([(r.electric_kwh or 0.0) + (r.dhw_electric_kwh or 0.0) for r in solar_days])
    both = [r for r in rows if r.pv_kwh is not None and r.grid_export_kwh is not None]
    self_consumed = _sum([max(0.0, (r.pv_kwh or 0.0) - (r.grid_export_kwh or 0.0)) for r in both])
    cop = _ratio(heat, electric)
    starts = [r.starts for r in rows if r.starts is not None]
    defrosts = [r.defrosts for r in rows if r.defrosts is not None]
    return {
        "id": pid,
        "label": period_label(pid, by),
        "from": first.isoformat(),
        "to": end.isoformat(),
        "days": len(elapsed),
        "data_days": len(heat_days),
        "coverage": round(len(heat_days) / len(elapsed), 3) if elapsed else 0.0,
        "partial": end > last,
        "heat_kwh": _rounded(heat),
        "electric_kwh": _rounded(electric),
        "cop": _rounded(cop),
        "scop": _rounded(cop) if by == "season" else None,
        "outside_mean_c": _rounded(_mean(temperatures), 2),
        "hdd": _rounded(hdd, 1),
        "hdd_days": len(with_temp),
        "archive_days": sum(1 for d in with_temp if not ctx.outside(d)[1]),
        "hdd_normal": _rounded(normal_for_days(ctx.normals, with_temp) if with_temp else None, 1),
        "kwh_per_hdd": _rounded(
            _ratio(ratio_heat, ratio_hdd) if (ratio_hdd or 0.0) >= MIN_HDD_FOR_RATIO else None
        ),
        "starts": sum(starts) if starts else None,
        "defrosts": sum(defrosts) if defrosts else None,
        "grid_import_kwh": _rounded(
            _sum([r.grid_import_kwh for r in rows if r.grid_import_kwh is not None])
        ),
        "grid_export_kwh": _rounded(
            _sum([r.grid_export_kwh for r in rows if r.grid_export_kwh is not None])
        ),
        "pv_kwh": _rounded(_total(rows, "pv_kwh")),
        "hp_pv_kwh": _rounded(_total(solar_days, "hp_pv_kwh")),
        "self_consumed_kwh": _rounded(self_consumed),
        "self_consumption_share": _rounded(_ratio(self_consumed, _total(both, "pv_kwh"))),
        "hp_pv_share": _rounded(_ratio(_total(solar_days, "hp_pv_kwh"), solar_pump)),
        "grid_estimated": any(r.grid_estimated for r in rows),
    }


def _curves(ctx: _Context, last: date) -> list[dict[str, Any]]:
    """Return the cumulative degree days and heat of the current and the previous season.

    Parameters
    ----------
    ctx
        Day records, archive days and the degree day settings.
    last
        Last completed day.
    """
    current = Month(last.year, last.month).season
    curves = []
    for start in range(current - CURVE_SEASONS + 1, current + 1):
        first = date(start, SEASON_START_MONTH, 1)
        end = min(date(start + 1, SEASON_START_MONTH, 1) - timedelta(days=1), last)
        total_hdd = 0.0
        total_heat = 0.0
        points = []
        for n in range((end - first).days + 1):
            day = first + timedelta(days=n)
            total_hdd += ctx.hdd(day) or 0.0
            record = ctx.records.get(day)
            total_heat += (record.heat_kwh or 0.0) if record is not None else 0.0
            points.append([n, round(total_hdd, 1), round(total_heat, 1)])
        has_heat = any(day >= first and day <= end for day in ctx.records)
        curves.append(
            {
                "id": season_id(start),
                "label": season_label(start),
                "has_heat": has_heat,
                "points": points,
            }
        )
    return curves


def periods_payload(
    path: Path,
    *,
    now: datetime,
    by: Grouping,
    timezone: str,
    base_c: float,
    weighted: bool,
    archive_enabled: bool,
) -> dict[str, Any]:
    """Return the ``GET api/v1/insight/periods`` body.

    Parameters
    ----------
    path
        History database; a missing file yields no periods with data.
    now
        Current service-clock time (timezone-aware); today is not part of any period.
    by
        ``month``, ``year`` or ``season``.
    timezone
        IANA time zone of the days.
    base_c
        Degree day base temperature.
    weighted
        Whether the Dutch weighting applies.
    archive_enabled
        Whether the weather archive is switched on (for the status in the body).
    """
    today = now.astimezone(ZoneInfo(timezone)).date()
    last = today - timedelta(days=1)
    records: list[DayRecord] = []
    archive: dict[date, float] = {}
    if path.exists():
        conn = connect(path, read_only=True)
        try:
            records = read_days(conn)
            archive = read_weather_days(conn)
        finally:
            conn.close()
    by_day = {r.day: r for r in records}
    ctx = _Context(by_day, archive, monthly_normals(archive, base_c, weighted), base_c, weighted)
    first_day = records[0].day if records else last
    reach = Month(first_day.year, first_day.month)
    for _ in range(PRE_HISTORY_MONTHS):
        reach = (
            Month(reach.year - 1, 12) if reach.month == 1 else Month(reach.year, reach.month - 1)
        )
    earliest = reach.first_day()
    if archive:
        earliest = max(earliest, min(archive))
    starts: dict[str, tuple[date, date]] = {}
    day = earliest
    while day <= last:
        bounds = period_bounds(day, by)
        starts[period_id(day, by)] = bounds
        day = bounds[1] + timedelta(days=1)
    periods = [_period_json(ctx, pid, by, bounds, last) for pid, bounds in starts.items()]
    while len(periods) > 1 and not (periods[0]["data_days"] or periods[0]["hdd_days"]):
        periods.pop(0)
    points = [
        {
            "date": r.day.isoformat(),
            "season": period_id(r.day, "season"),
            "hdd": round(h, 2),
            "heat_kwh": round(r.heat_kwh, 2),
            "electric_kwh": _rounded(r.electric_kwh, 2),
            "outside_mean_c": round(m, 2),
        }
        for r in records
        if r.heat_kwh is not None
        and (m := ctx.outside(r.day)[0]) is not None
        and (h := ctx.hdd(r.day)) is not None
    ]
    return {
        "by": by,
        "timezone": timezone,
        "hdd_base_c": base_c,
        "hdd_weighted": weighted,
        "periods": periods,
        "points": points,
        "curves": _curves(ctx, last),
        "archive": {
            "enabled": archive_enabled,
            "days": len(archive),
            "first": min(archive).isoformat() if archive else None,
            "last": max(archive).isoformat() if archive else None,
            "normals": bool(ctx.normals),
        },
    }
