"""The warm-up: the service's house-curve learner fitted on a simulated history.

:func:`warmup` runs the baseline (configured curve and room PI) on the reference plant
for :data:`WARMUP_DAYS` days of the wandering :data:`~.weather.WARMUP` weather and turns
the run into what the learner reads from ``history.db``: per local day the house basics'
figures (mean loop heat, electricity, the pump's published outside reading, the room)
with the mean setpoint and irradiance, and the run hours (the compressor ran through the
hour and the hour before, without a defrost). The days are qualified with the service's
own :func:`ovenbird.housecurve.days.exclusion_of` and fitted with
:func:`ovenbird.housecurve.learner.learn`: the parameters the owner would be offered.

Differences from the service, all small: the heat is the plant's own (not flow times a
0.25 K quantised spread), the room is the true air temperature (not the sensor's 0.1 K
reports), the mean water is the outlet minus half the spread.

:func:`oracle` returns the reference plant's own steady-state figures: ``H`` the
envelope's conductance, ``G0`` the mean internal gains, ``a`` the solar aperture, ``K``
the water-to-room conductance (the floor in series with the screed, plus the
radiators) and the running flow; the cycling lifts are fitted on the warm-up days
against those true figures (least squares of the hinge).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Final
from zoneinfo import ZoneInfo

import numpy as np

from ovenbird.housecurve.days import HouseDay, exclusion_of
from ovenbird.housecurve.learner import CurveContext, Learned, learn
from ovenbird.insight.daily import DayFigures, HeatingHour, LocalDay
from ovenbird_core.control import OvenbirdController
from ovenbird_core.control.forecast import StoredForecast
from ovenbird_core.control.housecurve import effective_emitter, flow_capacity
from ovenbird_core.instant import Instant
from ovenbird_harness.housecurve_eval import runs
from ovenbird_harness.housecurve_eval import weather as wx
from ovenbird_sim.data.series import FloatArray
from ovenbird_sim.evaluate.closedloop import LoopOptions, Trace, simulate
from ovenbird_sim.evaluate.dayshift import Replica, derived_seed
from ovenbird_sim.evaluate.sensors import SensorModel, example_room_sensor
from ovenbird_sim.heishamon.reference import REFERENCE_PARAMS
from ovenbird_sim.model.heatpump import mass_flow_cp
from ovenbird_sim.model.plant import PlantParams, initial_state

WARMUP_DAYS: Final = 60
Q_FULL_W: Final = 4000.0
PARAM_NAMES: Final = ("h_w_per_k", "g_w", "k_w_per_k", "flow_lpm", "c_full_k", "c_cycle_k")


@dataclass(slots=True)
class ReadingLog:
    """A forecast feed that stores no forecast and keeps the pump's outside readings.

    Parameters
    ----------
    values
        The published outside reading per tick (``nan``: none).
    """

    values: list[float]

    def stored(self, now: Instant, outside_reading: float | None) -> StoredForecast | None:
        """Keep the tick's reading; return no forecast."""
        del now
        self.values.append(math.nan if outside_reading is None else outside_reading)
        return None


@dataclass(frozen=True, slots=True)
class Warmup:
    """A warm-up run and what the learner made of it.

    Parameters
    ----------
    learned
        The learner's run.
    learned_sun
        The same with the sun fed forward (its ``g_w`` is ``G0``).
    days
        The days handed to the learner.
    hours
        The run hours handed to the learner.
    oracle
        The reference plant's own figures (:func:`oracle`).
    """

    learned: Learned
    learned_sun: Learned
    days: tuple[HouseDay, ...]
    hours: tuple[HeatingHour, ...]
    oracle: dict[str, float]

    def params(self, sun: bool = False) -> runs.Params:
        """Return the learned parameters as house-curve settings.

        Parameters
        ----------
        sun
            The set for the sun feed-forward (``G0`` and the sun coefficient).

        Returns
        -------
        Params
            ``(name, value)`` of :class:`~ovenbird_core.control.config.HouseCurveConfig`.

        Raises
        ------
        ValueError
            When the learner made no parameters.
        """
        found = (self.learned_sun if sun else self.learned).params
        if found is None:
            raise ValueError(f"the learner made no parameters: {self.learned.reasons}")
        values = {name: float(getattr(found, name)) for name in PARAM_NAMES}
        values["sun_w_per_wm2"] = float(found.sun_w_per_wm2)
        values["q_full_w"] = float(found.q_full_w)
        return tuple(sorted(values.items()))

    def oracle_params(self, sun: bool = False) -> runs.Params:
        """Return the oracle figures as house-curve settings (``G`` with or without the sun)."""
        o = self.oracle
        values = {
            "h_w_per_k": o["h_w_per_k"],
            "g_w": o["g0_w"] if sun else o["g_w"],
            "k_w_per_k": o["k_w_per_k"],
            "flow_lpm": o["flow_lpm"],
            "c_full_k": o["c_full_k"],
            "c_cycle_k": o["c_cycle_k"],
            "sun_w_per_wm2": o["sun_w_per_wm2"],
            "q_full_w": Q_FULL_W,
        }
        return tuple(sorted(values.items()))


def context(sun: bool = False) -> CurveContext:
    """Return the learner's curve context of the evaluation's configuration."""
    config = runs.base_config()

    def bounds(outside_c: float) -> tuple[float, float]:
        """Return the safety bounds at ``outside_c``."""
        found = config.safety.bounds(outside_c)
        return found.low, found.high

    return CurveContext(config.base_water, bounds, config.house_curve.max_deviation_k, sun)


def simulate_warmup(seed: int, days: int = WARMUP_DAYS) -> tuple[Trace, FloatArray, FloatArray]:
    """Run the baseline over the warm-up weather.

    Parameters
    ----------
    seed
        Seed of the weather and the sensor noise.
    days
        Simulated days.

    Returns
    -------
    tuple
        The trace, the published outside reading per tick and the irradiance per tick.
    """
    rep = Replica(seed, 0)
    case = wx.build_case(wx.WARMUP, rep, days)
    config = runs.base_config()
    log = ReadingLog([])
    sensors = SensorModel(
        outside_noise_k=runs.OUTSIDE_NOISE_K,
        seed=derived_seed(seed, 0, runs.SALT_SENSOR),
        room=example_room_sensor(config.room),
    )
    options = LoopOptions(
        initial_setpoint=runs.INITIAL_SETPOINT, sensors=sensors, forecast_feed=log
    )
    start = initial_state(REFERENCE_PARAMS, runs.COMFORT_C, t_mass=24.0, t_water=28.0)
    trace = simulate(OvenbirdController(config), REFERENCE_PARAMS, case.weather, start, options)
    return trace, np.asarray(log.values, dtype=np.float64), case.weather.ghi_w_m2


def history(
    trace: Trace, outside: FloatArray, ghi: FloatArray, params: PlantParams = REFERENCE_PARAMS
) -> tuple[list[HouseDay], list[HeatingHour], float]:
    """Return the learner's days and run hours of a warm-up run, and the time it ends.

    Parameters
    ----------
    trace
        The warm-up run (it starts on a local midnight).
    outside
        The pump's published outside reading per tick.
    ghi
        The irradiance per tick.
    params
        The plant (the running flow).

    Returns
    -------
    tuple
        The local days (oldest first; the last one not ended, as the learner expects
        today), the run hours and the end of the run in unix seconds.
    """
    dt = float(trace.t[1] - trace.t[0])
    per_hour = round(wx.HOUR_S / dt)
    per_day = round(wx.DAY_S / dt)
    t0 = float(trace.t[0])
    end = t0 + trace.t.size * dt
    flow = params.heat_pump.flow_running_lpm
    water = trace.outlet_c - trace.heat_w / (2.0 * mass_flow_cp(flow))
    start_day = datetime.fromtimestamp(t0, ZoneInfo(wx.ZONE)).date()
    count = trace.t.size // per_day
    days: list[HouseDay] = []
    for d in range(count):
        span = slice(d * per_day, (d + 1) * per_day)
        local = LocalDay(start_day + timedelta(days=d), t0 + d * wx.DAY_S, t0 + (d + 1) * wx.DAY_S)
        room = trace.room_c[span]
        figures = DayFigures(
            local,
            1.0,
            1.0,
            float(trace.heat_w[span].mean()),
            float(trace.elec_w[span].mean()),
            float(np.nanmean(outside[span])),
            float(room.mean()),
        )
        now = end if d < count - 1 else local.end - 1.0
        excluded = exclusion_of(figures, (), (), now, 0.0) if d < count - 1 else "today"
        days.append(
            HouseDay(
                figures,
                float(trace.setpoint[span].mean()),
                float(ghi[span].mean()),
                0.0,
                float(room[:per_hour].mean()),
                float(room[-per_hour:].mean()),
                "ovenbird",
                excluded,
            )
        )
    hours: list[HeatingHour] = []
    for h in range(1, trace.t.size // per_hour):
        span = slice(h * per_hour, (h + 1) * per_hour)
        before = slice((h - 1) * per_hour, h * per_hour)
        heating = trace.running[before].all() and trace.running[span].all()
        if not heating or trace.defrost[before].any() or trace.defrost[span].any():
            continue
        hours.append(
            HeatingHour(
                float(trace.t[span][0]),
                float(trace.heat_w[span].mean()),
                float(water[span].mean()),
                float(trace.room_c[span].mean()),
                flow,
                float(np.nanmean(outside[span])),
            )
        )
    return days, hours, end - 1.0


def oracle(days: list[HouseDay], params: PlantParams = REFERENCE_PARAMS) -> dict[str, float]:
    """Return the plant's own steady-state figures and the lifts fitted against them.

    Parameters
    ----------
    days
        The warm-up days (the qualifying ones with a setpoint calibrate the lifts).
    params
        The plant.

    Returns
    -------
    dict
        ``h_w_per_k``, ``g0_w``, ``g_w`` (with the mean irradiance of the days),
        ``sun_w_per_wm2``, ``k_w_per_k``, ``flow_lpm``, ``k_s_w_per_k``, ``c_full_k`` and
        ``c_cycle_k``.
    """
    b = params.building
    h = b.h_air_out
    k = b.h_water_air + 1.0 / (1.0 / b.h_water_mass + 1.0 / b.h_mass_air)
    flow = params.heat_pump.flow_running_lpm
    k_s = effective_emitter(k, flow)
    used = [d for d in days if d.excluded is None and d.setpoint_c is not None]
    sun = [d.ghi_wm2 or 0.0 for d in days if d.ghi_wm2 is not None]
    mean_sun = float(np.mean(sun[-14:])) if sun else 0.0
    xs: list[list[float]] = []
    ys: list[float] = []
    for d in used:
        room = d.figures.room_c or runs.COMFORT_C
        outside = d.figures.outside_c or 0.0
        q = max(0.0, h * (room - outside) - b.q_int_w - b.solar_aperture_m2 * (d.ghi_wm2 or 0.0))
        xs.append([1.0, max(0.0, 1.0 - q / Q_FULL_W)])
        ys.append((d.setpoint_c or 0.0) - room - q / k_s)
    fit = np.linalg.lstsq(np.asarray(xs), np.asarray(ys), rcond=None)[0] if xs else [0.5, 2.0]
    return {
        "h_w_per_k": h,
        "g0_w": b.q_int_w,
        "g_w": b.q_int_w + b.solar_aperture_m2 * mean_sun,
        "sun_w_per_wm2": b.solar_aperture_m2,
        "k_w_per_k": k,
        "flow_lpm": flow,
        "k_s_w_per_k": k_s,
        "w_per_k": flow_capacity(flow),
        "c_full_k": float(fit[0]),
        "c_cycle_k": float(fit[1]),
    }


def warmup(seed: int = 0, days: int = WARMUP_DAYS) -> Warmup:
    """Run the warm-up and the learner (module docstring).

    Parameters
    ----------
    seed
        Seed of the warm-up weather.
    days
        Simulated days.

    Returns
    -------
    Warmup
        The learner's runs (without and with the sun), the inputs and the oracle.
    """
    trace, outside, ghi = simulate_warmup(seed, days)
    found, hours, now = history(trace, outside, ghi)
    common: dict[str, Any] = {
        "timezone": wx.ZONE,
        "comfort_c": runs.COMFORT_C,
        "now": now,
        "q_full_w": Q_FULL_W,
    }
    learned = learn(found, hours, context=context(False), **common)
    learned_sun = learn(found, hours, context=context(True), **common)
    return Warmup(learned, learned_sun, tuple(found), tuple(hours), oracle(found))
