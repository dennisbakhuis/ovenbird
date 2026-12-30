"""Calibrate a fitted plant against the live pump's recorded behaviour.

The functions are generic: they take per-tick arrays on a regular grid (the service's
1 min history rollups, ``GET /api/v1/history?step=60``) and return parameter values or
figures, never house data. A calibration, run locally on the private recording, goes:

1. **True outside temperature.** :func:`outside_truth` removes the pump sensor's bias
   while running and smooths its integer reading.
2. **Capacity at both floors.** :func:`fit_capacity` refits ``k0``, ``k_o`` and
   ``q0_w`` of :class:`~ovenbird_sim.model.heatpump.HeatPumpParams` on the steady
   running minutes (:func:`steady_running`), holding the inlet term; the minimum
   frequencies (``hz_min``, ``hz_min_cold``) and the cold-floor switch
   (``cold_floor_outside_c``, on the pump's running reading) are read off the
   frequency histogram per outside reading.
3. **Start rule.** :func:`steady_start_gaps` gives, per floor regime, the median gap
   between setpoint and inlet at the steady starts and how fast the inlet fell just
   before them; ``gap - rate * delay`` estimates ``start_steady_margin_k`` (mild) and
   ``start_steady_cold_extra_k`` (the cold-floor difference), refined by replaying
   the recorded setpoints
   (:class:`~ovenbird_sim.evaluate.closedloop.RecordedSetpoints`) and comparing
   :func:`cycling` per regime with the recording.
4. **What the network misses.** :func:`residual_heat` is the heat the air node needs,
   minute by minute, to follow the measured room with the measured heat;
   :func:`hourly_profile` of it is the building's ``q_int_hourly_w`` (the mean gains
   by time of day), and the rest, cut into days with
   :func:`~ovenbird_sim.evaluate.closedloop.day_blocks`, is replayed with
   :func:`~ovenbird_sim.evaluate.closedloop.day_block_bootstrap` as the closed loop's
   ``residual_heat_w``.

The fitted parameters stay in the private ``plant_params.json`` next to the captures.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ovenbird_sim.data.series import BoolArray, FloatArray
from ovenbird_sim.model.building import HOURS_PER_DAY, discretise
from ovenbird_sim.model.plant import PlantParams

SECONDS_PER_DAY = 86400.0
WARM_START_K = (5.0, 2.0)


@dataclass(frozen=True, slots=True)
class CapacityFit:
    """Least-squares fit of the capacity map ``Q = (k0 + k_o T_o + k_in T_in) Hz + q0``.

    Parameters
    ----------
    k0, k_o, q0_w
        Fitted coefficients (W/Hz, W/Hz/K, W).
    k_in
        The inlet coefficient held during the fit (W/Hz/K).
    rmse_w
        Root-mean-square residual of the fit in W.
    n
        Samples used.
    """

    k0: float
    k_o: float
    q0_w: float
    k_in: float
    rmse_w: float
    n: int


@dataclass(frozen=True, slots=True)
class RegimeCycling:
    """Compressor cycling within one floor regime.

    Parameters
    ----------
    days
        Time spent in the regime in days.
    starts_per_day
        Starts in the regime per day spent in it (``NaN`` without time in it).
    run_median_min, off_median_min
        Median length of the completed runs that started in the regime, and of the off
        periods that ended in it, in minutes (``NaN`` when there are none).
    duty
        Share of the regime's time the compressor ran.
    """

    days: float
    starts_per_day: float
    run_median_min: float
    off_median_min: float
    duty: float


@dataclass(frozen=True, slots=True)
class Cycling:
    """Cycling figures split by the pump's floor regime.

    Parameters
    ----------
    cold, mild
        Figures while the pump would run on its raised cold floor, and otherwise.
    starts_per_day
        All starts per day.
    duty
        Share of all time the compressor ran.
    """

    cold: RegimeCycling
    mild: RegimeCycling
    starts_per_day: float
    duty: float


@dataclass(frozen=True, slots=True)
class StartGap:
    """Conditions at the steady starts of one regime.

    Parameters
    ----------
    gap_k
        Median ``setpoint - inlet`` just before the start.
    fall_k_per_min
        Median fall of the inlet over the ticks before the start, per minute.
    n
        Starts used.
    """

    gap_k: float
    fall_k_per_min: float
    n: int

    def margin_k(self, delay_s: float) -> float:
        """Return the start margin that, held for ``delay_s``, ends at this gap."""
        return self.gap_k - self.fall_k_per_min * delay_s / 60.0


def outside_truth(
    reading_c: FloatArray, running: FloatArray, bias_running_k: float, window: int = 60
) -> FloatArray:
    """Return the true outside temperature from the pump's integer reading.

    Parameters
    ----------
    reading_c
        The pump's outdoor reading per tick.
    running
        Compressor running per tick (0/1).
    bias_running_k
        Reading minus true temperature while running (negative: reads low).
    window
        Centred moving-average width in ticks (1: no smoothing).

    Returns
    -------
    FloatArray
        Bias-corrected, smoothed outside temperature per tick.
    """
    truth = np.asarray(reading_c, dtype=np.float64) - bias_running_k * (np.asarray(running) > 0)
    return _smooth(truth, window)


def _smooth(values: FloatArray, window: int) -> FloatArray:
    """Return the centred moving average of ``values`` with edge padding."""
    if window <= 1:
        return np.asarray(values, dtype=np.float64)
    left = window // 2
    padded = np.pad(np.asarray(values, dtype=np.float64), (left, window - 1 - left), mode="edge")
    return np.convolve(padded, np.ones(window) / window, mode="valid")


def run_age(running: FloatArray) -> FloatArray:
    """Return the ticks since the current run started (0 while stopped)."""
    on = np.asarray(running) > 0
    starts = np.flatnonzero(on & ~np.concatenate(([False], on[:-1])))
    age = np.zeros(on.size)
    index = np.arange(on.size)
    last = np.searchsorted(starts, index, side="right") - 1
    valid = on & (last >= 0)
    age[valid] = index[valid] - starts[last[valid]]
    return age


def steady_running(
    running: FloatArray, defrost: FloatArray, min_age: int = 30, guard: int = 15
) -> BoolArray:
    """Return the ticks of steady heating: running for ``min_age`` ticks, no defrost near.

    Parameters
    ----------
    running, defrost
        Compressor running and defrosting per tick (0/1).
    min_age
        Ticks since the start before a tick counts.
    guard
        Ticks around a defrost that are left out.
    """
    near = np.convolve(np.asarray(defrost) > 0, np.ones(2 * guard + 1), mode="same") > 0
    return (run_age(running) >= min_age) & ~near


def fit_capacity(
    hz: FloatArray,
    heat_w: FloatArray,
    outside_c: FloatArray,
    inlet_c: FloatArray,
    k_in: float = 0.0,
) -> CapacityFit:
    """Fit ``k0``, ``k_o`` and ``q0`` of the capacity map with the inlet term held.

    Parameters
    ----------
    hz, heat_w, outside_c, inlet_c
        Steady running samples: frequency, measured heat, true outside temperature and
        inlet reading.
    k_in
        Inlet coefficient kept fixed (an inlet term fitted freely feeds back on the
        heat, see :mod:`ovenbird_sim.model.heatpump`).

    Returns
    -------
    CapacityFit
        The fitted coefficients.

    Raises
    ------
    ValueError
        With fewer than 3 finite samples.
    """
    x = np.column_stack([hz, outside_c, inlet_c, heat_w]).astype(np.float64)
    x = x[np.all(np.isfinite(x), axis=1)]
    if x.shape[0] < 3:
        raise ValueError("need at least 3 finite samples")
    f, to, ti, q = x.T
    design = np.column_stack([f, f * to, np.ones(f.size)])
    target = q - k_in * f * ti
    (k0, k_o, q0), *_ = np.linalg.lstsq(design, target, rcond=None)
    rmse = float(np.sqrt(np.mean((design @ np.array([k0, k_o, q0]) - target) ** 2)))
    return CapacityFit(float(k0), float(k_o), float(q0), k_in, rmse, int(f.size))


def _runs(running: FloatArray) -> list[tuple[int, int]]:
    """Return (start, stop) indices of the completed runs."""
    on = (np.asarray(running) > 0).astype(np.int8)
    edges = np.diff(on)
    starts = np.flatnonzero(edges == 1) + 1
    stops = np.flatnonzero(edges == -1) + 1
    out = []
    for a in starts:
        later = stops[stops > a]
        if later.size:
            out.append((int(a), int(later[0])))
    return out


def _median(values: list[float]) -> float:
    """Return the median, ``NaN`` for no values."""
    return float(np.median(values)) if values else float("nan")


def cycling(running: FloatArray, cold: BoolArray, dt: float = 60.0) -> Cycling:
    """Return the cycling figures of a run, split by floor regime.

    A run belongs to the regime of its first tick; an off period to the regime of the
    start that ends it.

    Parameters
    ----------
    running
        Compressor running per tick (0/1).
    cold
        Whether the pump would run on its cold floor at each tick.
    dt
        Tick length in seconds.
    """
    on = np.asarray(running) > 0
    cold = np.asarray(cold, dtype=bool)
    runs = _runs(on.astype(np.float64))
    per_day = SECONDS_PER_DAY / dt

    def regime(mask: BoolArray) -> RegimeCycling:
        """Return the figures of the ticks in ``mask``."""
        days = float(mask.sum()) / per_day
        starts = np.flatnonzero(on & ~np.concatenate(([True], on[:-1])) & mask)
        lengths = [(b - a) * dt / 60.0 for a, b in runs if mask[a]]
        offs = [
            (runs[j][0] - runs[j - 1][1]) * dt / 60.0
            for j in range(1, len(runs))
            if mask[runs[j][0]]
        ]
        return RegimeCycling(
            days=days,
            starts_per_day=starts.size / days if days > 0 else float("nan"),
            run_median_min=_median(lengths),
            off_median_min=_median(offs),
            duty=float(on[mask].mean()) if mask.any() else float("nan"),
        )

    all_starts = int((on & ~np.concatenate(([True], on[:-1]))).sum())
    total_days = on.size / per_day
    return Cycling(
        cold=regime(cold),
        mild=regime(~cold),
        starts_per_day=all_starts / total_days if total_days > 0 else float("nan"),
        duty=float(on.mean()) if on.size else float("nan"),
    )


def steady_start_gaps(
    running: FloatArray,
    inlet_c: FloatArray,
    setpoint: FloatArray,
    cold: BoolArray,
    quiet: int = 15,
    lead: int = 5,
) -> tuple[StartGap, StartGap]:
    """Return the conditions at the steady starts, cold regime first.

    A start is steady when the setpoint did not change in the ``quiet`` ticks before it
    (a setpoint change starts the pump by the trigger rule instead).

    Parameters
    ----------
    running, inlet_c, setpoint
        Compressor running, inlet reading and applied setpoint per tick.
    cold
        Whether the pump would run on its cold floor at each tick.
    quiet
        Ticks without a setpoint change before a steady start.
    lead
        Ticks before the start over which the inlet's fall is measured.
    """
    on = np.asarray(running) > 0
    starts = np.flatnonzero(on & ~np.concatenate(([True], on[:-1])))
    sp = np.asarray(setpoint, dtype=np.float64)
    inlet = np.asarray(inlet_c, dtype=np.float64)
    rows: dict[bool, list[tuple[float, float]]] = {True: [], False: []}
    for k in starts:
        a = k - max(quiet, lead + 1)
        if a < 0 or np.any(np.diff(sp[k - quiet : k + 1]) != 0):
            continue
        gap = sp[k] - inlet[k - 1]
        fall = (inlet[k - 1 - lead] - inlet[k - 1]) / lead
        if np.isfinite(gap) and np.isfinite(fall):
            rows[bool(cold[k])].append((gap, fall))

    def gaps(values: list[tuple[float, float]]) -> StartGap:
        """Return the medians of the rows."""
        gap = _median([g for g, _ in values])
        return StartGap(gap, _median([f for _, f in values]), len(values))

    return gaps(rows[True]), gaps(rows[False])


def residual_heat(
    params: PlantParams,
    room_c: FloatArray,
    heat_w: FloatArray,
    outside_c: FloatArray,
    ghi_w_m2: FloatArray,
    local_hour: FloatArray,
    dt: float = 60.0,
    smooth: int = 121,
) -> FloatArray:
    """Return the heat the air node misses to follow the measured room, per tick (W).

    The building network runs on the measured loop heat, the outside temperature, the
    irradiance and its own internal gains. After every step the air node is put back on
    the (smoothed) measured room by a heat input over the step, released the way an
    internal gain is; that input is the residual. Water and mass are not measured and
    run free from a warm start. The residual of the last tick is 0.

    Parameters
    ----------
    params
        Plant parameters (the building network and its internal gains are used).
    room_c
        Measured room temperature per tick.
    heat_w
        Measured heat into the loop per tick (the defrost draw while defrosting).
    outside_c, ghi_w_m2, local_hour
        Weather and local clock hour per tick.
    dt
        Tick length in seconds.
    smooth
        Centred moving-average width of the room in ticks (the sensor's steps would
        otherwise turn into large spikes).

    Returns
    -------
    FloatArray
        Residual heat per tick in W.
    """
    b = params.building
    ad, bd = discretise(b, dt)
    gain = bd[:, 3]
    room = _smooth(np.asarray(room_c, dtype=np.float64), smooth)
    x = np.array([room[0] + WARM_START_K[0], room[0] + WARM_START_K[1], room[0]])
    out = np.zeros(room.size)
    for k in range(room.size - 1):
        u = np.array(
            [
                heat_w[k],
                outside_c[k],
                max(float(ghi_w_m2[k]), 0.0),
                b.internal_gain(float(local_hour[k])),
            ]
        )
        x = ad @ x + bd @ u
        out[k] = (room[k + 1] - x[2]) / gain[2]
        x = x + gain * out[k]
    return out


def hourly_profile(
    values: FloatArray, local_hour: FloatArray, keep: BoolArray | None = None
) -> tuple[float, ...]:
    """Return the mean of ``values`` per local clock hour (24 values).

    Parameters
    ----------
    values
        Per-tick series (a residual heat).
    local_hour
        Local clock hour per tick.
    keep
        Ticks to use (all by default); an hour without kept ticks gets 0.
    """
    use = np.ones(np.asarray(values).size, dtype=bool) if keep is None else np.asarray(keep)
    hours = np.floor(np.asarray(local_hour)).astype(int) % HOURS_PER_DAY
    out = []
    for h in range(HOURS_PER_DAY):
        m = use & (hours == h) & np.isfinite(values)
        out.append(float(np.mean(np.asarray(values)[m])) if m.any() else 0.0)
    return tuple(out)
