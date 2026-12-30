import math
from dataclasses import replace

import numpy as np
import pytest

from ovenbird_sim.heishamon.reference import REFERENCE_PARAMS
from ovenbird_sim.identify.calibrate import (
    cycling,
    fit_capacity,
    hourly_profile,
    outside_truth,
    residual_heat,
    run_age,
    steady_running,
    steady_start_gaps,
)
from ovenbird_sim.model.building import discretise


def _square(on: int, off: int, cycles: int) -> np.ndarray:
    """Return ``cycles`` of ``on`` running then ``off`` stopped ticks."""
    return np.tile(np.concatenate([np.ones(on), np.zeros(off)]), cycles)


def test_outside_truth_removes_the_running_bias() -> None:
    """While running the reading is raised by the bias; window 1 leaves it unsmoothed."""
    reading = np.array([5.0, 4.0, 4.0, 5.0])
    running = np.array([0.0, 1.0, 1.0, 0.0])
    truth = outside_truth(reading, running, -1.0, window=1)
    assert truth.tolist() == [5.0, 5.0, 5.0, 5.0]
    smooth = outside_truth(np.arange(10.0), np.zeros(10), -1.0, window=3)
    assert smooth[5] == pytest.approx(5.0)
    assert smooth[0] == pytest.approx(1.0 / 3.0)


def test_run_age_and_steady_running() -> None:
    """Run age counts from each start; steady running skips the start and defrosts."""
    running = _square(40, 10, 2)
    age = run_age(running)
    assert age[:3].tolist() == [0.0, 1.0, 2.0]
    assert age[50] == 0.0
    assert age[89] == 39.0
    defrost = np.zeros(running.size)
    defrost[85] = 1.0
    steady = steady_running(running, defrost, min_age=30, guard=3)
    assert steady[30]
    assert steady[39]
    assert not steady[29]
    assert steady[80]
    assert not steady[82]
    assert not steady[85]


def test_fit_capacity_recovers_the_map() -> None:
    """A noiseless capacity map is recovered with the inlet term held."""
    rng = np.random.default_rng(1)
    hz = rng.uniform(18.0, 60.0, 500)
    outside = rng.uniform(-5.0, 12.0, 500)
    inlet = rng.uniform(24.0, 32.0, 500)
    heat = (210.0 + 3.0 * outside - 1.5 * inlet) * hz + 1800.0
    heat[0] = math.nan
    fit = fit_capacity(hz, heat, outside, inlet, k_in=-1.5)
    assert (fit.k0, fit.k_o, fit.q0_w) == pytest.approx((210.0, 3.0, 1800.0))
    assert fit.rmse_w == pytest.approx(0.0, abs=1e-6)
    assert fit.n == 499
    with pytest.raises(ValueError, match="3 finite"):
        fit_capacity(hz[:2], heat[1:3], outside[:2], inlet[:2])


def test_cycling_splits_starts_and_lengths_by_regime() -> None:
    """Starts, run and off lengths and duty fall in the regime of each start."""
    mild = np.tile(np.concatenate([np.zeros(60), np.ones(60)]), 12)
    cold = np.tile(np.concatenate([np.zeros(30), np.ones(30)]), 24)
    running = np.concatenate([mild, cold])
    regime = np.concatenate([np.zeros(mild.size, bool), np.ones(cold.size, bool)])
    c = cycling(running, regime)
    assert c.mild.days == pytest.approx(1.0)
    assert c.mild.starts_per_day == pytest.approx(12.0)
    assert c.mild.run_median_min == 60.0
    assert c.mild.off_median_min == 60.0
    assert c.cold.starts_per_day == pytest.approx(24.0)
    assert c.cold.run_median_min == 30.0
    assert c.cold.off_median_min == 30.0
    assert c.duty == pytest.approx(0.5)
    assert c.starts_per_day == pytest.approx(18.0)


def test_cycling_does_not_count_a_run_already_going_at_the_start() -> None:
    """A run in progress at the first tick is no start and no completed run."""
    running = np.concatenate([np.ones(30), np.zeros(30), _square(60, 60, 11), np.zeros(60)])
    c = cycling(running, np.zeros(running.size, bool))
    assert c.starts_per_day == pytest.approx(11.0)
    assert c.mild.run_median_min == 60.0
    empty = cycling(running, np.zeros(running.size, bool)).cold
    assert empty.days == 0.0
    assert math.isnan(empty.starts_per_day)


def test_steady_start_gaps_skip_starts_after_a_setpoint_change() -> None:
    """The gap and the inlet's fall at steady starts, per regime; trigger starts left out."""
    n = 400
    running = np.zeros(n)
    running[100:150] = 1.0
    running[250:300] = 1.0
    running[350:380] = 1.0
    setpoint = np.full(n, 30.0)
    setpoint[345:] = 31.0
    inlet = np.full(n, 26.0)
    inlet[90:100] = np.linspace(25.5, 25.05, 10)
    inlet[240:250] = np.linspace(24.0, 23.55, 10)
    cold = np.zeros(n, bool)
    cold[200:] = True
    cold_gap, mild_gap = steady_start_gaps(running, inlet, setpoint, cold, quiet=15, lead=5)
    assert mild_gap.n == 1
    assert cold_gap.n == 1
    assert mild_gap.gap_k == pytest.approx(4.95)
    assert cold_gap.gap_k == pytest.approx(6.45)
    assert mild_gap.fall_k_per_min == pytest.approx(0.05)
    assert mild_gap.margin_k(300.0) == pytest.approx(4.7)


def test_residual_heat_recovers_a_hidden_gain() -> None:
    """Heat the model was not given comes back as the residual once water and mass settle."""
    params = replace(
        REFERENCE_PARAMS,
        building=REFERENCE_PARAMS.building.replace(q_int_modulation=0.0),
    )
    b = params.building
    dt = 60.0
    n = 3 * 1440
    hours = (np.arange(n) / 60.0) % 24.0
    hidden = np.where((hours >= 17.0) & (hours < 21.0), 1500.0, -200.0)
    heat = np.where((np.arange(n) // 90) % 2 == 0, 2500.0, 0.0)
    outside = np.full(n, 5.0)
    ad, bd = discretise(b, dt)
    x = np.array([30.0, 24.0, 21.0])
    room = np.empty(n)
    for k in range(n):
        room[k] = x[2]
        gains = b.internal_gain(hours[k]) + hidden[k]
        x = ad @ x + bd @ np.array([heat[k], outside[k], 0.0, gains])
    residual = residual_heat(params, room, heat, outside, np.zeros(n), hours, dt, smooth=1)
    settled = slice(1440, n - 1)
    assert np.allclose(residual[settled], hidden[settled], atol=60.0)
    profile = hourly_profile(residual, hours, np.arange(n) >= 1440)
    assert profile[18] == pytest.approx(1500.0, abs=60.0)
    assert profile[3] == pytest.approx(-200.0, abs=60.0)


def test_hourly_profile_means_per_hour_and_fills_empty_hours() -> None:
    """The profile is the mean per local hour; an hour without kept ticks is 0."""
    hours = np.repeat(np.arange(24.0), 2) + 0.25
    values = np.repeat(np.arange(24.0), 2) * 10.0
    profile = hourly_profile(values, hours)
    assert profile[0] == 0.0
    assert profile[23] == 230.0
    keep = hours >= 1.0
    assert hourly_profile(values, hours, keep)[0] == 0.0
    assert len(profile) == 24
