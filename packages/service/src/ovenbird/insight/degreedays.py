"""Heating degree days: the daily figure, the Dutch weighting and the 30-year normals.

A day's degree days are ``max(0, base - mean outside temperature)``. The Dutch
weighted variant multiplies them by a factor that follows the season (0.8 from April
to September, 1.0 in March and October, 1.1 from November to February), because the
sun and the house's own heat make a degree day in autumn worth less heating than one
in midwinter.

Degree days are never stored: they are computed from the daily mean outside
temperature when read, so a changed base or weighting applies to the whole history
at once. The monthly normals are the means over the climate reference period
:data:`NORMAL_FIRST_YEAR` to :data:`NORMAL_LAST_YEAR` of the archive's daily means
(:mod:`ovenbird.weather.providers`).
"""

from __future__ import annotations

import calendar
from collections import defaultdict
from collections.abc import Iterable, Mapping
from datetime import date
from typing import Final

DEFAULT_BASE_C: Final = 18.0
NORMAL_FIRST_YEAR: Final = 1991
NORMAL_LAST_YEAR: Final = 2020
MIN_NORMAL_DAYS: Final = 20
WEIGHTS: Final = {
    1: 1.1,
    2: 1.1,
    3: 1.0,
    4: 0.8,
    5: 0.8,
    6: 0.8,
    7: 0.8,
    8: 0.8,
    9: 0.8,
    10: 1.0,
    11: 1.1,
    12: 1.1,
}


def weight(month: int, weighted: bool) -> float:
    """Return the Dutch weighting factor of a month (1.0 when not weighted).

    Parameters
    ----------
    month
        Calendar month, 1-12.
    weighted
        Whether the weighting applies.
    """
    return WEIGHTS[month] if weighted else 1.0


def degree_days(mean_c: float | None, day: date, base_c: float, weighted: bool) -> float | None:
    """Return the degree days of one day, ``None`` without a mean temperature.

    Parameters
    ----------
    mean_c
        Mean outside temperature of the day.
    day
        The day (its month picks the weighting).
    base_c
        Base temperature.
    weighted
        Whether to apply the Dutch weighting.
    """
    if mean_c is None:
        return None
    return max(0.0, base_c - mean_c) * weight(day.month, weighted)


def monthly_normals(means: Mapping[date, float], base_c: float, weighted: bool) -> dict[int, float]:
    """Return the normal degree days per calendar month (1-12) over the reference period.

    Each year counts with its month's total, scaled up when the archive misses a few
    days; a year-month with fewer than :data:`MIN_NORMAL_DAYS` days is left out, and a
    month without any such year has no normal.

    Parameters
    ----------
    means
        Daily mean temperatures from the archive.
    base_c
        Base temperature.
    weighted
        Whether to apply the Dutch weighting.
    """
    totals: dict[tuple[int, int], list[float]] = defaultdict(list)
    for day, mean in means.items():
        if NORMAL_FIRST_YEAR <= day.year <= NORMAL_LAST_YEAR:
            value = degree_days(mean, day, base_c, weighted)
            if value is not None:
                totals[(day.year, day.month)].append(value)
    per_month: dict[int, list[float]] = defaultdict(list)
    for (year, month), values in totals.items():
        length = calendar.monthrange(year, month)[1]
        if len(values) >= min(MIN_NORMAL_DAYS, length):
            per_month[month].append(sum(values) / len(values) * length)
    return {month: sum(found) / len(found) for month, found in per_month.items()}


def normal_for_days(normals: Mapping[int, float], days: Iterable[date]) -> float | None:
    """Return the normal degree days of ``days``: each day takes its month's normal share.

    ``None`` when a month of the days has no normal.

    Parameters
    ----------
    normals
        Output of :func:`monthly_normals`.
    days
        The days to sum, usually those elapsed in a period.
    """
    total = 0.0
    for day in days:
        value = normals.get(day.month)
        if value is None:
            return None
        total += value / calendar.monthrange(day.year, day.month)[1]
    return total
