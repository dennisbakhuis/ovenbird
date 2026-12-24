"""A stored weather forecast for simulated runs, with a seeded error model.

The service hands the controller the forecast it stored (hourly Open-Meteo issues, the
newest issue's row per target hour) and the measured outside temperature of the past
hours (:class:`ovenbird.control.forecastread.ForecastFeed`). :class:`SimForecast` does
the same from the simulated weather, as a
:class:`~ovenbird_sim.evaluate.closedloop.ForecastFeed`: every tick the closed loop asks
it for a :class:`~ovenbird_core.control.forecast.StoredForecast`, so
``control_forecast_lead_enabled`` and the house curve's sun work in simulation exactly
as in the service.

**Issues.** A new issue arrives on every whole hour (``issued_ts`` is the last whole
hour). The rows run from 24 h back to ``lead_h`` plus 2 h ahead, as the service reads
them. A past hour carries its value at lead 0; a future hour the value at its lead
``target - issued``. The feed is read again at most every :data:`REFRESH_S`, as the
service's.

**Measured hours.** The pump's outside reading of every tick is averaged per whole hour
``ts`` over ``(ts - 30 min, ts + 30 min]``; an hour is given once it has passed, for the
last :attr:`SimForecast.bias_window_h` hours.

**Error model (:class:`ForecastErrorModel`).** Every draw depends only on the seed and
the hour or day it belongs to, so two arms with the same seed see the same forecast.
For a target hour ``t`` at lead ``L``::

    T(t, L) = truth(t) + b(t) + s(L) x (sd_day z_day(t) + sd_hour z_hour(t))
              + ahead_bias_k x min(1, L / AHEAD_RAMP_H)
    s(L)    = sqrt(min(L, 48 h) / 24 h)      (0 for the past)

- ``b(t)``: the drifting difference between the forecast grid and the house's
  thermometer, the same at every lead (a day-level AR(1) with stationary standard
  deviation ``drift_sd_k`` and coefficient ``drift_phi``, linear between day centres,
  plus a constant ``offset_k``); the controller's bias correction is meant to remove it;
- the forecast error proper grows with the lead (``sd_day`` a day-level draw,
  ``sd_hour`` an hourly AR(1) with coefficient :data:`HOUR_PHI`, so the error is smooth
  along the hours as real forecast errors are);
- ``ahead_bias_k``: a bias of the future hours only, ramped in over
  :data:`AHEAD_RAMP_H`, which the bias correction (fitted on the past) cannot see;
- the irradiance of a day is multiplied by ``1 + w (f - 1)`` with ``f`` lognormal of
  spread ``ghi_sigma`` (mean 1) and ``w = min(1, L / 6 h)``.

**Faults.** ``missing``: no forecast at all (``None``). ``outage``: from
``outage_from_s`` to ``outage_to_s`` (seconds after the start) no new issue arrives, so
the stored forecast ages and the controller falls back once it is older than its
``max_age_s``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Final

import numpy as np

from ovenbird_core.control.forecast import HISTORY_S, HOUR_S, ForecastHour, StoredForecast
from ovenbird_core.instant import Instant
from ovenbird_sim.data.series import FloatArray
from ovenbird_sim.evaluate.closedloop import Weather

DAY_S: Final = 86400.0
REFRESH_S: Final = 300.0
MARGIN_S: Final = 2 * HOUR_S
LEAD_REF_H: Final = 24.0
LEAD_CAP_H: Final = 48.0
GHI_RAMP_H: Final = 6.0
AHEAD_RAMP_H: Final = 3.0
HOUR_PHI: Final = 0.8
PAD_HOURS: Final = 72
SALT_DRIFT: Final = 1
SALT_DAY: Final = 2
SALT_HOUR: Final = 3
SALT_GHI: Final = 4


@dataclass(frozen=True, slots=True)
class ForecastErrorModel:
    """How the stored forecast differs from the simulated weather (module docstring).

    Parameters
    ----------
    offset_k
        Constant difference forecast minus truth, K.
    drift_sd_k
        Stationary standard deviation of the day-level drift of that difference, K.
    drift_phi
        Day-to-day coefficient of the drift.
    sd_day_k, sd_hour_k
        Day-level and hourly forecast error at 24 h lead, K.
    ghi_sigma
        Spread of the day-level irradiance factor (log scale).
    ahead_bias_k
        Bias of the future hours only, K.
    missing
        No forecast is ever stored.
    outage_from_s, outage_to_s
        Seconds after the start between which no new issue arrives (``None``: none).
    seed
        Seed of every draw.
    """

    offset_k: float = 0.0
    drift_sd_k: float = 0.0
    drift_phi: float = 0.8
    sd_day_k: float = 0.0
    sd_hour_k: float = 0.0
    ghi_sigma: float = 0.0
    ahead_bias_k: float = 0.0
    missing: bool = False
    outage_from_s: float | None = None
    outage_to_s: float | None = None
    seed: int = 0

    @classmethod
    def perfect(cls) -> ForecastErrorModel:
        """Return the perfect forecast: the simulated weather itself."""
        return cls()

    @classmethod
    def realistic(cls, seed: int) -> ForecastErrorModel:
        """Return the realistic error: a bias drifting by about ±1.5 K over days, lead noise, sun.

        Parameters
        ----------
        seed
            Seed of the draws.
        """
        return cls(
            drift_sd_k=0.75,
            drift_phi=0.8,
            sd_day_k=0.7,
            sd_hour_k=0.4,
            ghi_sigma=0.4,
            seed=seed,
        )

    def lead_scale(self, lead_s: float) -> float:
        """Return ``s(L)``: the share of the forecast error at a lead (0 for the past)."""
        if lead_s <= 0.0:
            return 0.0
        return math.sqrt(min(lead_s / HOUR_S, LEAD_CAP_H) / LEAD_REF_H)

    def in_outage(self, elapsed_s: float) -> bool:
        """Whether no new issue arrives ``elapsed_s`` after the start."""
        if self.outage_from_s is None or self.outage_to_s is None:
            return False
        return self.outage_from_s <= elapsed_s < self.outage_to_s


def _normals(seed: int, salt: int, count: int) -> FloatArray:
    """Return ``count`` standard-normal draws fixed by the seed and the salt."""
    return np.asarray(np.random.default_rng([seed, salt]).standard_normal(count), dtype=np.float64)


def _ar1(z: FloatArray, phi: float) -> FloatArray:
    """Return a stationary AR(1) with unit variance driven by ``z``."""
    out = np.empty_like(z)
    innovation = math.sqrt(max(0.0, 1.0 - phi * phi))
    for k, value in enumerate(z):
        out[k] = value if k == 0 else phi * out[k - 1] + innovation * value
    return out


@dataclass(frozen=True, slots=True)
class HourGrid:
    """The simulated weather and the error draws on whole hours.

    Parameters
    ----------
    first_ts
        Time of the first hour mark, unix seconds.
    outside_c
        True outside temperature at each hour mark.
    ghi_w_m2
        True irradiance, mean over the hour before each mark.
    drift_k
        ``offset_k + b(t)`` at each hour mark.
    error_k
        ``sd_day z_day + sd_hour z_hour`` at each hour mark (before the lead scale).
    ghi_factor
        The irradiance factor of the day of each hour mark.
    """

    first_ts: float
    outside_c: FloatArray
    ghi_w_m2: FloatArray
    drift_k: FloatArray
    error_k: FloatArray
    ghi_factor: FloatArray

    def index(self, ts: float) -> int:
        """Return the grid index of the hour mark ``ts``, clamped to the grid."""
        k = round((ts - self.first_ts) / HOUR_S)
        return min(max(k, 0), self.outside_c.size - 1)


def hour_grid(weather: Weather, error: ForecastErrorModel, told: Weather | None = None) -> HourGrid:
    """Return the hour grid of ``weather`` with the draws of ``error``.

    The grid starts :data:`PAD_HOURS` before the first tick and ends as long after the
    last, repeating the first and the last values, so the rows of the first and the last
    ticks are complete.

    Parameters
    ----------
    weather
        Per-tick truth (``t0`` on a whole hour, ``dt`` dividing an hour).
    error
        The error model.
    told
        The weather the forecast announces instead of the truth (the same ticks; a cold
        snap it does not know, a sky it gets wrong). ``None``: the truth.

    Returns
    -------
    HourGrid
        Values and draws per hour mark.
    """
    source = weather if told is None else told
    per_hour = round(HOUR_S / source.dt)
    hours = source.n // per_hour
    marks = np.asarray(source.outside_c[::per_hour][:hours], dtype=np.float64)
    blocks = np.asarray(source.ghi_w_m2[: hours * per_hour], dtype=np.float64)
    blocks = blocks.reshape(hours, per_hour)
    sun = np.concatenate([[blocks[0].mean()], blocks.mean(axis=1)])[:hours]
    pad = np.ones(PAD_HOURS)
    outside = np.concatenate([marks[0] * pad, marks, marks[-1] * pad])
    ghi = np.concatenate([0.0 * pad, sun, 0.0 * pad])
    first = source.t0 - PAD_HOURS * HOUR_S
    count = outside.size
    ts = first + HOUR_S * np.arange(count, dtype=np.float64)
    day = np.floor((ts - first) / DAY_S).astype(np.int64)
    days = int(day.max()) + 2
    drift_days = error.drift_sd_k * _ar1(_normals(error.seed, SALT_DRIFT, days), error.drift_phi)
    centres = first + DAY_S * (np.arange(days) + 0.5)
    drift = error.offset_k + np.interp(ts, centres, drift_days)
    z_day = _normals(error.seed, SALT_DAY, days)[day]
    z_hour = _ar1(_normals(error.seed, SALT_HOUR, count), HOUR_PHI)
    sigma = error.ghi_sigma
    factor_days = np.exp(sigma * _normals(error.seed, SALT_GHI, days) - 0.5 * sigma * sigma)
    return HourGrid(
        first_ts=first,
        outside_c=outside,
        ghi_w_m2=ghi,
        drift_k=np.asarray(drift, dtype=np.float64),
        error_k=np.asarray(error.sd_day_k * z_day + error.sd_hour_k * z_hour, dtype=np.float64),
        ghi_factor=np.asarray(factor_days[day], dtype=np.float64),
    )


@dataclass(slots=True)
class SimForecast:
    """The stored forecast of a simulated run (module docstring).

    Parameters
    ----------
    grid
        The weather and the draws on whole hours.
    error
        The error model.
    t0
        Start of the run, unix seconds (the outage is measured from it).
    lead_h
        Hours ahead the rows reach (plus :data:`MARGIN_S`), as the service reads them.
    bias_window_h
        Hours of measured values handed over for the bias correction.
    refresh_s
        Longest time a read is reused.
    reads
        Reads made so far.
    """

    grid: HourGrid
    error: ForecastErrorModel
    t0: float
    lead_h: float = 6.0
    bias_window_h: float = 24.0
    refresh_s: float = REFRESH_S
    reads: int = 0
    _sums: dict[int, tuple[float, int]] = field(default_factory=dict, repr=False)
    _cached: StoredForecast | None = field(default=None, repr=False)
    _read_at: float | None = field(default=None, repr=False)
    _issued: float | None = field(default=None, repr=False)

    @classmethod
    def of(
        cls,
        weather: Weather,
        error: ForecastErrorModel,
        told: Weather | None = None,
        lead_h: float = 6.0,
        bias_window_h: float = 24.0,
    ) -> SimForecast:
        """Return the feed of a run's weather with an error model.

        Parameters
        ----------
        weather
            Per-tick truth.
        error
            The error model.
        told
            The weather the forecast announces (``None``: the truth).
        lead_h
            Hours ahead the rows reach.
        bias_window_h
            Hours of measured values handed over.

        Returns
        -------
        SimForecast
            The feed, before its first read.
        """
        return cls(hour_grid(weather, error, told), error, weather.t0, lead_h, bias_window_h)

    def value(self, target_ts: float, issued_ts: float) -> ForecastHour:
        """Return the stored row of a target hour as issued at ``issued_ts``.

        Parameters
        ----------
        target_ts
            The hour mark the row describes.
        issued_ts
            The issue it comes from.

        Returns
        -------
        ForecastHour
            Air temperature at the mark, irradiance over the hour before it.
        """
        g = self.grid
        k = g.index(target_ts)
        lead = target_ts - issued_ts
        outside = float(g.outside_c[k] + g.drift_k[k])
        outside += self.error.lead_scale(lead) * float(g.error_k[k])
        outside += self.error.ahead_bias_k * min(1.0, max(0.0, lead / (AHEAD_RAMP_H * HOUR_S)))
        weight = min(1.0, max(0.0, lead / (GHI_RAMP_H * HOUR_S)))
        ghi = float(g.ghi_w_m2[k]) * (1.0 + weight * (float(g.ghi_factor[k]) - 1.0))
        return ForecastHour(target_ts, round(outside, 3), round(max(ghi, 0.0), 3))

    def observe(self, now_ts: float, reading: float | None) -> None:
        """Add the pump's outside reading of a tick to its hour (``ts`` - 30 min, ``ts`` + 30 min].

        Parameters
        ----------
        now_ts
            Tick time, unix seconds.
        reading
            The published outside reading (``None``: nothing to add).
        """
        if reading is None or not math.isfinite(reading):
            return
        hour = math.ceil((now_ts - HOUR_S / 2) / HOUR_S)
        total, count = self._sums.get(hour, (0.0, 0))
        self._sums[hour] = (total + reading, count + 1)

    def measured_hours(self, now_ts: float) -> tuple[tuple[float, float], ...]:
        """Return the measured hourly outside temperatures of the bias window at ``now_ts``."""
        if self.bias_window_h <= 0.0:
            return ()
        hour = math.floor((now_ts - self.bias_window_h * HOUR_S) / HOUR_S) + 1
        found: list[tuple[float, float]] = []
        while (hour + 0.5) * HOUR_S <= now_ts:
            total, count = self._sums.get(hour, (0.0, 0))
            if count:
                found.append((hour * HOUR_S, total / count))
            hour += 1
        return tuple(found)

    def issue_at(self, now_ts: float) -> float:
        """Return the newest issue at ``now_ts`` (the last whole hour, or frozen in an outage)."""
        latest = math.floor(now_ts / HOUR_S) * HOUR_S
        if self.error.in_outage(now_ts - self.t0):
            if self._issued is None:
                self._issued = latest
            return self._issued
        self._issued = latest
        return latest

    def rows(self, now_ts: float, issued_ts: float) -> tuple[ForecastHour, ...]:
        """Return the rows from 24 h back to ``lead_h`` + 2 h ahead of ``now_ts``.

        A target hour after the newest issue keeps its lead from that issue; one at or
        before it is a past hour, at lead 0. Rows past what the newest issue reached
        (:data:`LEAD_CAP_H`) are left out.

        Parameters
        ----------
        now_ts
            The read time.
        issued_ts
            The newest issue.

        Returns
        -------
        tuple of ForecastHour
            One row per whole hour, oldest first.
        """
        first = math.ceil((now_ts - HISTORY_S) / HOUR_S) * HOUR_S
        last = math.floor((now_ts + self.lead_h * HOUR_S + MARGIN_S) / HOUR_S) * HOUR_S
        last = min(last, issued_ts + LEAD_CAP_H * HOUR_S)
        out: list[ForecastHour] = []
        ts = first
        while ts <= last:
            out.append(self.value(ts, min(issued_ts, ts)))
            ts += HOUR_S
        return tuple(out)

    def stored(self, now: Instant, outside_reading: float | None) -> StoredForecast | None:
        """Return the stored forecast at ``now`` (the closed loop's feed).

        Parameters
        ----------
        now
            The tick's instant.
        outside_reading
            The pump's outside reading of the tick.

        Returns
        -------
        StoredForecast or None
            ``None`` for a missing forecast; else the rows, the newest issue and the
            measured hours, read again at most every ``refresh_s``.
        """
        now_ts = now.wall.timestamp()
        self.observe(now_ts, outside_reading)
        if self.error.missing:
            return None
        due = (
            self._cached is None
            or self._read_at is None
            or not 0.0 <= now_ts - self._read_at < self.refresh_s
        )
        if not due and self._cached is not None:
            return self._cached
        issued = self.issue_at(now_ts)
        self._cached = StoredForecast(
            self.rows(now_ts, issued), issued, self.measured_hours(now_ts)
        )
        self._read_at = now_ts
        self.reads += 1
        return self._cached
