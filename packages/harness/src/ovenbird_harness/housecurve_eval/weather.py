"""Synthetic weather of the house-curve evaluation: scenarios, replicas and the warm-up.

All clocks are local time in :data:`ZONE`. A replica is drawn with the day shift
evaluation's :class:`~ovenbird_sim.evaluate.dayshift.Replica` (every draw depends only on
the seed, the replica, the quantity and the day), so a replica's weather is the same in
every arm and the arms are paired.

Per replica and scenario:

* outside temperature: the scenario's mean plus a constant offset uniform in
  ±``jitter_k``, a daily swing (minimum at 03:00, maximum at 15:00 local) uniform in the
  scenario's range per day, the day-to-day AR(1) drift of the replica and an optional
  front (a ramp of ``front_k`` over :data:`FRONT_RAMP_H` starting at ``front_h`` hours
  after the start, shifted uniform in ±:data:`FRONT_JITTER_H`), which the forecast knows,
  and optional cold snaps (``snap``, the nights after days 1, 3 and 5 fall by
  :data:`SNAP_K`), which it does not;
* sun: a half sine per day from ``sun_start_h`` for ``sun_hours`` (local), shifted by
  up to ±0.5 h; a clear day peaks at ``clear_peak`` times a clearness in 0.75-1, an
  overcast one at ``overcast_peak`` times 0.5-1.4, a mixed day is clear with
  probability 0.5; the forecast announces ``forecast_sky``.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Final
from zoneinfo import ZoneInfo

import numpy as np

from ovenbird_sim.data.series import FloatArray
from ovenbird_sim.evaluate.closedloop import Weather
from ovenbird_sim.evaluate.dayshift import Replica, local_hours

ZONE: Final = "Europe/Amsterdam"
TICK_S: Final = 60.0
DAY_S: Final = 86400.0
HOUR_S: Final = 3600.0
DAY_H: Final = 24.0
SWING_MIN_H: Final = 9.0
CLEARNESS_RANGE: Final = (0.75, 1.0)
OVERCAST_RANGE: Final = (0.5, 1.4)
MIXED_CLEAR_P: Final = 0.5
SUN_SHIFT_H: Final = 0.5
FRONT_RAMP_H: Final = 6.0
FRONT_JITTER_H: Final = 3.0
SNAP_K: Final = 7.0
SNAP_DAYS: Final = (1, 3, 5)
SNAP_FALL_H: Final = (21.0, 25.0)
SNAP_RISE_H: Final = (32.0, 36.0)
WINTER: Final = datetime(2026, 1, 12, tzinfo=ZoneInfo(ZONE))
SPRING: Final = datetime(2026, 3, 2, tzinfo=ZoneInfo(ZONE))
WARMUP_START: Final = datetime(2025, 12, 1, tzinfo=ZoneInfo(ZONE))

SALT_MEAN: Final = 1
SALT_SWING: Final = 2
SALT_CLEAR: Final = 4
SALT_SUN: Final = 5
SALT_SKY: Final = 6
SALT_FRONT: Final = 20

CLEAR: Final = "clear"
OVERCAST: Final = "overcast"
MIXED: Final = "mixed"


@dataclass(frozen=True, slots=True)
class Scenario:
    """A synthetic weather scenario (its character; the replicas vary it).

    Parameters
    ----------
    name
        Scenario name.
    description
        One plain sentence for the report.
    start
        Local midnight of the first day.
    mean_c
        Mean outside temperature.
    sky, forecast_sky
        Delivered and announced sky: ``clear``, ``overcast`` or ``mixed``.
    swing_k
        Range of the daily swing (sine amplitude).
    drift_sd_k
        Standard deviation of the day-to-day drift.
    jitter_k
        Half-width of the replica's constant offset.
    clear_peak, overcast_peak
        Peak irradiance of a clear and of an overcast day, W/m².
    sun_start_h, sun_hours
        Local sunrise and length of the sunny part of the day.
    front_h, front_k
        Start (hours after the start) and size of a front the forecast knows
        (``front_k`` 0: none).
    snap
        Cold snaps the forecast does not know.
    """

    name: str
    description: str
    start: datetime
    mean_c: float
    sky: str = MIXED
    forecast_sky: str = MIXED
    swing_k: tuple[float, float] = (1.5, 3.5)
    drift_sd_k: float = 1.0
    jitter_k: float = 1.5
    clear_peak: float = 260.0
    overcast_peak: float = 40.0
    sun_start_h: float = 8.75
    sun_hours: float = 7.75
    front_h: float = 0.0
    front_k: float = 0.0
    snap: bool = False


def _spring(name: str, description: str, mean_c: float, sky: str, told: str) -> Scenario:
    """Return a March scenario (longer days, stronger sun).

    Parameters
    ----------
    name, description
        The scenario's name and one-line description.
    mean_c
        Mean outside temperature, °C.
    sky
        The sky that is delivered.
    told
        The sky the forecast is told.
    """
    return Scenario(
        name,
        description,
        SPRING,
        mean_c,
        sky,
        told,
        swing_k=(2.0, 4.0),
        clear_peak=520.0,
        overcast_peak=70.0,
        sun_start_h=7.5,
        sun_hours=10.5,
    )


SCENARIOS: Final[Mapping[str, Scenario]] = {
    s.name: s
    for s in (
        Scenario("cold", "January, around -3 °C, mixed sky", WINTER, -3.0, swing_k=(1.0, 3.0)),
        Scenario("mild", "January, around 7 °C, mostly overcast", WINTER, 7.0, OVERCAST, OVERCAST),
        Scenario(
            "cold_front",
            "January, around 7 °C; on day 4 an 8 K drop over 6 h that the forecast knows",
            WINTER,
            7.0,
            front_h=3 * DAY_H + 18.0,
            front_k=-8.0,
        ),
        Scenario(
            "warm_front",
            "January, around -2 °C; on day 4 an 8 K rise over 6 h that the forecast knows",
            WINTER,
            -2.0,
            front_h=3 * DAY_H + 12.0,
            front_k=8.0,
        ),
        _spring("sunny_mild", "March, clear days around 8 °C", 8.0, CLEAR, CLEAR),
        Scenario(
            "unforecast_snap",
            "January, around 6 °C; three nights fall by 7 K that the forecast does not show",
            WINTER,
            6.0,
            snap=True,
        ),
        _spring(
            "false_sun_cold",
            "March, around 0 °C, clear days forecast, overcast days delivered",
            0.0,
            OVERCAST,
            CLEAR,
        ),
    )
}
CORE: Final = ("cold", "mild", "cold_front", "warm_front", "sunny_mild")
FORECAST_STRESS: Final = ("unforecast_snap", "false_sun_cold")


def _between(u: float, bounds: tuple[float, float]) -> float:
    """Return the point ``u`` of the way through ``bounds``."""
    return bounds[0] + u * (bounds[1] - bounds[0])


def _peaks(scenario: Scenario, sky: str, rep: Replica, days: int) -> FloatArray:
    """Return the peak irradiance of every day of a sky.

    Parameters
    ----------
    scenario
        The weather scenario (its clear and overcast peaks).
    sky
        Clear, overcast or mixed.
    rep
        The replica (its draws).
    days
        Number of days.
    """
    peaks = np.zeros(days)
    for day in range(days):
        u = rep.u(SALT_CLEAR, day)
        clear = sky == CLEAR or (sky == MIXED and rep.u(SALT_SKY, day) < MIXED_CLEAR_P)
        if clear:
            peaks[day] = scenario.clear_peak * _between(u, CLEARNESS_RANGE)
        else:
            peaks[day] = scenario.overcast_peak * _between(u, OVERCAST_RANGE)
    return peaks


def _sun(scenario: Scenario, hours: FloatArray, peaks: FloatArray, rep: Replica) -> FloatArray:
    """Return the irradiance per tick: a half sine per day with the replica's timing.

    Parameters
    ----------
    scenario
        The weather scenario (sunrise and day length).
    hours
        Local hour of every tick.
    peaks
        Peak irradiance of every day, W/m².
    rep
        The replica (its timing draws).
    """
    elapsed_day = np.floor(np.arange(hours.size) * TICK_S / DAY_S).astype(np.int64)
    shift = np.asarray([SUN_SHIFT_H * (2.0 * rep.u(SALT_SUN, d) - 1.0) for d in range(peaks.size)])
    start = scenario.sun_start_h + shift[elapsed_day]
    inside = (hours >= start) & (hours <= start + scenario.sun_hours)
    shape = np.sin(math.pi * (hours - start) / scenario.sun_hours)
    return np.asarray(np.where(inside, peaks[elapsed_day] * shape, 0.0), dtype=np.float64)


def _outside(scenario: Scenario, rep: Replica, hours: FloatArray, days: int) -> FloatArray:
    """Return the outside temperature per tick with the known front, without snaps.

    Parameters
    ----------
    scenario
        The weather scenario.
    rep
        The replica (its draws).
    hours
        Local hour of every tick.
    days
        Number of days.
    """
    elapsed_h = np.arange(hours.size) * TICK_S / HOUR_S
    centres = DAY_H * (np.arange(days) + 0.5)
    swings = [_between(rep.u(SALT_SWING, d), scenario.swing_k) for d in range(days)]
    swing = np.interp(elapsed_h, centres, swings)
    drift = np.interp(elapsed_h, centres, rep.drift(days, scenario.drift_sd_k))
    daily = swing * np.sin(2.0 * math.pi * (hours - SWING_MIN_H) / DAY_H)
    level = scenario.mean_c + scenario.jitter_k * (2.0 * rep.u(SALT_MEAN) - 1.0)
    out = level + daily + drift
    if scenario.front_k != 0.0:
        begin = scenario.front_h + FRONT_JITTER_H * (2.0 * rep.u(SALT_FRONT) - 1.0)
        out = out + scenario.front_k * np.clip((elapsed_h - begin) / FRONT_RAMP_H, 0.0, 1.0)
    return np.asarray(out, dtype=np.float64)


def _snaps(n: int) -> FloatArray:
    """Return the cold-snap drop per tick (0 outside the snap nights)."""
    elapsed_h = np.arange(n) * TICK_S / HOUR_S
    drop = np.zeros(n)
    for day in SNAP_DAYS:
        base = day * DAY_H
        xs = [base + SNAP_FALL_H[0], base + SNAP_FALL_H[1], base + SNAP_RISE_H[0]]
        xs.append(base + SNAP_RISE_H[1])
        drop += np.interp(elapsed_h, xs, [0.0, SNAP_K, SNAP_K, 0.0], left=0.0, right=0.0)
    return drop


@dataclass(frozen=True, slots=True)
class Case:
    """The delivered weather of a replica and the weather its forecast announces.

    Parameters
    ----------
    weather
        Per-tick truth.
    told
        Per-tick weather the forecast is made from (the truth without the snaps, with
        the announced sky).
    """

    weather: Weather
    told: Weather


def build_case(scenario: Scenario, rep: Replica, days: int) -> Case:
    """Return the weather and the announced weather of a replica in a scenario.

    Parameters
    ----------
    scenario
        The scenario.
    rep
        The replica.
    days
        Simulated days.

    Returns
    -------
    Case
        Truth and announced weather per tick.
    """
    t0 = scenario.start.timestamp()
    n = days * round(DAY_S / TICK_S)
    hours = local_hours(t0, n, TICK_S, ZONE)
    base = _outside(scenario, rep, hours, days)
    truth = base - _snaps(n) if scenario.snap else base
    sun = _sun(scenario, hours, _peaks(scenario, scenario.sky, rep, days), rep)
    announced = (
        sun
        if scenario.forecast_sky == scenario.sky
        else _sun(scenario, hours, _peaks(scenario, scenario.forecast_sky, rep, days), rep)
    )
    weather = Weather(t0, TICK_S, truth, sun, hours)
    return Case(weather, replace(weather, outside_c=base, ghi_w_m2=announced))


WARMUP: Final = Scenario(
    "warmup",
    "December to January, a wandering mean between about -4 and 13 °C, mixed sky",
    WARMUP_START,
    4.5,
    swing_k=(1.0, 4.0),
    drift_sd_k=4.0,
    jitter_k=0.0,
)
