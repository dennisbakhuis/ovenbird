"""The house-curve learner on synthetic days: recovery, priors, rules and calibration."""

from __future__ import annotations

import math
import random
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

import pytest

from ovenbird.housecurve.days import DaySource, Exclusion, HouseDay
from ovenbird.housecurve.learner import (
    PRIOR_C_CYCLE_K,
    PRIOR_C_FULL_K,
    PRIOR_SUN_W_PER_WM2,
    CurveContext,
    Learned,
    calibration_days,
    learn,
)
from ovenbird.insight.daily import DayFigures, HeatingHour, LocalDay
from ovenbird_core.control.housecurve import HouseCurveParams, effective_emitter, flow_capacity

H, G0, SUN, K, C_FULL, C_CYCLE, Q_FULL = 350.0, 500.0, 8.0, 700.0, 0.7, 2.0, 4000.0
FLOW_LPM = 24.0
FLOW = flow_capacity(FLOW_LPM)
K_S = effective_emitter(K, FLOW_LPM)
COMFORT = 21.5
START = datetime(2026, 10, 1, tzinfo=UTC)
CONTEXT = CurveContext(lambda outside: 34.0 - 0.6 * outside, lambda _outside: (20.0, 55.0))


def synthetic(
    n: int = 61,
    *,
    seed: int = 3,
    swing_k: float = 7.0,
    source: DaySource = "shadow",
    sun: bool = True,
    c_full: float = C_FULL,
    c_cycle: float = C_CYCLE,
    hours_per_day: int = 6,
) -> tuple[list[HouseDay], list[HeatingHour], float]:
    """Return ``n`` days (the last one today) and heating hours of a known house, and now."""
    rng = random.Random(seed)
    days: list[HouseDay] = []
    hours: list[HeatingHour] = []
    t0 = START.timestamp()
    for i in range(n):
        start = t0 + i * 86400
        outside = 6 + swing_k * math.sin(i / 6) + rng.gauss(0, 1)
        ghi = max(0.0, 60 + 50 * math.sin(i / 3.3) + rng.gauss(0, 10)) if sun else None
        room = COMFORT + rng.gauss(0, 0.1)
        need = max(0.0, H * (room - outside) - G0 - SUN * (ghi or 0.0))
        heat = need + rng.gauss(0, 80)
        setpoint = (
            room + need / K_S + c_full + c_cycle * max(0.0, 1 - need / Q_FULL) + rng.gauss(0, 0.2)
        )
        local = LocalDay(date(2026, 10, 1) + timedelta(days=i), start, start + 86400)
        figures = DayFigures(local, 1.0, 1.0, heat, 1000.0, outside, room)
        excluded: Exclusion | None = None if i < n - 1 else "today"
        days.append(HouseDay(figures, setpoint, ghi, 0.0, room, room, source, excluded))
        for h in range(hours_per_day):
            water = room + 3 + h * 1.5 + rng.gauss(0, 0.2)
            hours.append(
                HeatingHour(
                    start + h * 3600,
                    K * (water - room) + rng.gauss(0, 50),
                    water,
                    room,
                    FLOW_LPM,
                    outside,
                )
            )
    return days, hours, t0 + (n - 1) * 86400 + 43200


def run(days: list[HouseDay], hours: list[HeatingHour], now: float) -> Learned:
    """Learn with the test context."""
    return learn(days, hours, timezone="UTC", comfort_c=COMFORT, context=CONTEXT, now=now)


def test_the_learner_recovers_the_house() -> None:
    """Sixty days of a known house give H, G, the sun, K and the lifts back."""
    days, hours, now = synthetic()
    learned = run(days, hours, now)
    params = learned.params
    assert params is not None
    assert learned.credible
    assert learned.reasons == ()
    assert params.h_w_per_k == pytest.approx(H, rel=0.05)
    assert params.k_w_per_k == pytest.approx(K, rel=0.05)
    assert learned.loss.g0_w == pytest.approx(G0, abs=150)
    assert params.sun_w_per_wm2 == pytest.approx(SUN, abs=2.0)
    assert params.c_cycle_k == pytest.approx(C_CYCLE, abs=0.5)
    assert params.c_full_k == pytest.approx(C_FULL, abs=0.3)
    assert learned.priors == ("q_full",)
    assert learned.sources["h"] == "fit_other_controller"
    assert learned.sources["c_cycle"] == "fit_other_controller"
    assert learned.sources["q_full"] == "prior"
    assert learned.flow_lpm == pytest.approx(FLOW_LPM, rel=0.02)
    assert params.flow_lpm == learned.flow_lpm
    assert params.k_s_w_per_k == pytest.approx(K_S, rel=0.05)
    assert learned.band_at_minus10_k is not None
    assert learned.band_at_minus10_k < 3.0
    assert learned.measured_range is not None
    low, high = learned.measured_range
    assert low < 0.0 < 10.0 < high


def test_the_backtest_covers_the_last_week() -> None:
    """The backtest has the last 7 ended days with asked, held and their difference."""
    days, hours, now = synthetic()
    learned = run(days, hours, now)
    assert len(learned.backtest) == 7
    last = learned.backtest[-1]
    assert last["date"] == days[-2].date.isoformat()
    assert last["error_k"] == pytest.approx(last["asked_c"] - last["held_c"], abs=0.06)
    assert all(abs(row["error_k"]) < 1.5 for row in learned.backtest)


def test_g_without_sun_holds_the_mean_sun() -> None:
    """With the sun off, ``G`` carries the 14-day mean sun so the curve is not biased."""
    days, hours, now = synthetic()
    learned = run(days, hours, now)
    assert learned.params is not None
    assert learned.loss.g0_w is not None
    recent = [day.ghi_wm2 for day in days[-14:] if day.ghi_wm2 is not None]
    mean = sum(recent) / len(recent)
    assert learned.params.g_w == pytest.approx(
        learned.loss.g0_w + learned.params.sun_w_per_wm2 * mean, abs=1.0
    )


def test_without_sun_the_sun_gain_is_a_prior() -> None:
    """Days without irradiance fit H and G alone and flag the sun as a prior."""
    days, hours, now = synthetic(sun=False)
    learned = run(days, hours, now)
    assert learned.params is not None
    assert "sun" in learned.priors
    assert learned.sources["sun"] == "prior"
    assert learned.params.sun_w_per_wm2 == pytest.approx(PRIOR_SUN_W_PER_WM2)


def test_few_days_keep_collecting() -> None:
    """Fewer than 20 qualifying days give no credible candidate, with the reason."""
    days, hours, now = synthetic(n=15)
    learned = run(days, hours, now)
    assert not learned.credible
    assert "few_days" in learned.reasons


def test_a_narrow_span_keeps_collecting() -> None:
    """Outside temperatures within 6 K give no credible candidate."""
    days, hours, now = synthetic(swing_k=1.0)
    learned = run(days, hours, now)
    assert not learned.credible
    assert "narrow_span" in learned.reasons


def test_without_run_hours_the_emitter_is_not_credible() -> None:
    """No heating hours: no K, so no parameters."""
    days, _, now = synthetic()
    learned = run(days, [], now)
    assert learned.params is None
    assert "emitter_too_few_hours" in learned.reasons


def test_few_calibration_days_fall_back_to_the_priors() -> None:
    """With the room never held the lifts are the generic priors, flagged."""
    days, hours, now = synthetic()
    cold = [replace(day, figures=replace(day.figures, room_c=COMFORT - 2.0)) for day in days]
    learned = run(cold, hours, now)
    assert learned.params is not None
    assert not learned.credible
    assert "few_calibration_days" in learned.reasons
    assert learned.params.c_full_k == pytest.approx(PRIOR_C_FULL_K)
    assert learned.params.c_cycle_k == pytest.approx(PRIOR_C_CYCLE_K)
    assert {"c_full", "c_cycle"} <= set(learned.priors)
    assert learned.sources["c_cycle"] == "prior"


def test_calibration_skips_days_the_room_was_not_held() -> None:
    """Days off comfort by more than 0.5 K, with a trend over 0.5 K/day or at go-live drop out."""
    days, _, _ = synthetic(n=6)
    off = replace(days[0], figures=replace(days[0].figures, room_c=COMFORT + 0.8))
    trend = replace(days[1], room_first_c=COMFORT - 0.4, room_last_c=COMFORT + 0.4)
    live = replace(days[3], source="ovenbird")
    after = replace(days[4], source="ovenbird")
    chosen = calibration_days([off, trend, days[2], live, after], COMFORT)
    assert [day.date for day in chosen] == [days[2].date, days[4].date]


def test_ovenbird_days_calibrate_alone_once_there_are_enough() -> None:
    """With 14 or more ovenbird-controlled days the lifts come from those days only."""
    other, hours, now = synthetic(c_full=0.0, c_cycle=0.5)
    own, _, _ = synthetic(seed=4)
    days = [*other[:30], *[replace(day, source="ovenbird") for day in own[30:]]]
    learned = run(days, hours, now)
    assert learned.calibration is not None
    assert learned.calibration.c_cycle_source == "fit_ovenbird"
    assert learned.sources["c_full"] == "fit_ovenbird"
    assert learned.sources["h"] == "fit_other_controller"
    assert learned.params is not None
    assert learned.params.c_cycle_k == pytest.approx(C_CYCLE, abs=0.6)


def test_the_lifts_calibrate_on_the_modelled_heat() -> None:
    """Noise on the measured heat does not move the lifts: they use H, G and the sun."""
    days, hours, now = synthetic()
    noisy = [
        replace(
            day, figures=replace(day.figures, loop_heat_w=(day.figures.loop_heat_w or 0.0) * 1.3)
        )
        for day in days
    ]
    plain = run(days, hours, now)
    scaled = run(noisy, hours, now)
    assert plain.calibration is not None
    assert scaled.calibration is not None
    assert plain.params is not None
    assert scaled.params is not None
    assert scaled.params.h_w_per_k == pytest.approx(1.3 * plain.params.h_w_per_k, rel=0.05)
    assert scaled.calibration.days == plain.calibration.days


PARAMS = HouseCurveParams(
    h_w_per_k=H,
    g_w=G0,
    k_w_per_k=K,
    flow_lpm=FLOW_LPM,
    c_full_k=C_FULL,
    c_cycle_k=C_CYCLE,
    q_full_w=Q_FULL,
    sun_w_per_wm2=SUN,
)


def test_the_curve_is_clamped_to_the_configured_curve() -> None:
    """The house curve stays within ``max_deviation_k`` of the configured curve."""
    context = CurveContext(lambda _outside: 25.0, lambda _outside: (20.0, 55.0), 3.0)
    value = context.evaluate(PARAMS, 21.0, -10.0, None)
    assert value.water_c == pytest.approx(28.0)
    assert value.clamp == "deviation_high"
    assert value.k_s_w_per_k == pytest.approx(K_S)


def test_the_curve_is_the_controllers_curve_within_the_safety_bounds() -> None:
    """The service's curve is the core house curve, then the safety bounds."""
    context = CurveContext(lambda _outside: 40.0, lambda _outside: (20.0, 38.0), 3.0)
    value = context.evaluate(PARAMS, 21.0, -10.0, None)
    assert value.result.value_c == pytest.approx(min(value.result.water_c, 43.0))
    assert value.water_c == pytest.approx(38.0)
    assert value.clamp == "safety_high"


def test_without_the_sun_feed_forward_the_mean_sun_is_in_g() -> None:
    """With the sun off ``g_w`` holds the mean sun; with it on ``g_w`` is ``G0``."""
    days, hours, now = synthetic()
    off = run(days, hours, now)
    sunny = replace(CONTEXT, use_sun=True)
    on = learn(days, hours, timezone="UTC", comfort_c=COMFORT, context=sunny, now=now)
    assert off.params is not None
    assert on.params is not None
    assert off.g0_w is not None
    assert off.g_mean_sun_w is not None
    assert off.loss.mean_sun_wm2 is not None
    assert off.params.g_w == pytest.approx(off.g_mean_sun_w)
    assert off.g_mean_sun_w == pytest.approx(
        off.g0_w + off.params.sun_w_per_wm2 * off.loss.mean_sun_wm2
    )
    assert on.params.g_w == pytest.approx(off.g0_w)
    assert on.params.use_sun
    assert not off.params.use_sun


def test_the_sun_is_never_counted_twice() -> None:
    """At the mean sun the curve with the sun on equals the curve with it off."""
    days, hours, now = synthetic()
    off = run(days, hours, now)
    sunny = replace(CONTEXT, use_sun=True)
    on = learn(days, hours, timezone="UTC", comfort_c=COMFORT, context=sunny, now=now)
    assert off.params is not None
    assert on.params is not None
    mean_sun = off.loss.mean_sun_wm2
    assert mean_sun is not None
    without = CONTEXT.evaluate(off.params, 21.0, 0.0, mean_sun)
    with_sun = sunny.evaluate(on.params, 21.0, 0.0, mean_sun)
    assert with_sun.q_w == pytest.approx(without.q_w)
    assert with_sun.result.sun_w == pytest.approx(on.params.sun_w_per_wm2 * mean_sun)
    assert without.result.sun_w == 0.0


def test_without_a_flow_no_candidate_is_made() -> None:
    """Run hours without a flow give no parameters (the controller needs the flow)."""
    days, hours, now = synthetic()
    dry = [replace(hour, flow_l_min=None) for hour in hours]
    learned = run(days, dry, now)
    assert learned.params is None
    assert "emitter_no_flow" in learned.reasons
