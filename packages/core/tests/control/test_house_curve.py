"""The house-curve formula, its clamps, validation, live flow and target rate limit."""

from __future__ import annotations

import math
from dataclasses import replace

import pytest

from ovenbird_core.control import HouseCurveConfig, HouseCurveMode, OvenbirdConfig
from ovenbird_core.control.housecurve import (
    FLOW_MAX_STEP_S,
    FLOW_TAU_S,
    ClampBasis,
    FlowSource,
    HouseCurveClamp,
    HouseCurveFallback,
    HouseCurveParams,
    HouseCurveResult,
    clamp_band,
    effective_emitter,
    flow_capacity,
    house_curve,
    house_curve_active,
    house_curve_series,
    house_curve_step,
    params_issue,
    ramp_target,
    room_pi,
    track_flow,
)

FLOW_480 = 1200.0 * 60.0 / 4186.0
PARAMS = HouseCurveParams(
    h_w_per_k=300.0,
    g_w=500.0,
    k_w_per_k=600.0,
    flow_lpm=FLOW_480,
    c_full_k=0.5,
    c_cycle_k=2.0,
    q_full_w=4000.0,
)
APPROVED = HouseCurveConfig(
    mode=HouseCurveMode.ON,
    h_w_per_k=300.0,
    g_w=500.0,
    k_w_per_k=600.0,
    flow_lpm=FLOW_480,
    c_full_k=0.5,
    c_cycle_k=2.0,
)
MIXED = OvenbirdConfig.preset("mixed")


def at(
    outside: float, configured: float = 30.0, dev: float = 10.0, sun: float | None = None
) -> HouseCurveResult:
    """Return the house curve of :data:`PARAMS` at target 21 °C."""
    return house_curve(PARAMS, 21.0, outside, sun, configured, max_deviation_k=dev)


def test_effective_emitter_takes_off_the_flow_drop() -> None:
    """K_s = K / (1 + K / 2W): the analysis' 735 W/K at 24.3 l/min is 604 W/K, 566 at 17.6."""
    assert flow_capacity(60.0) == pytest.approx(4186.0)
    assert effective_emitter(735.0, 24.3) == pytest.approx(604.06, abs=0.01)
    assert effective_emitter(735.0, 17.6) == pytest.approx(565.7, abs=0.1)
    assert PARAMS.k_s_w_per_k == pytest.approx(480.0)


@pytest.mark.parametrize(
    ("outside", "q", "floor", "cycling", "water"),
    [
        (1.0, 5500.0, 5500.0 / 480.0, 0.5, 21.0 + 5500.0 / 480.0 + 0.5),
        (6.0, 4000.0, 4000.0 / 480.0, 0.5, 21.0 + 4000.0 / 480.0 + 0.5),
        (11.0, 2500.0, 2500.0 / 480.0, 1.25, 21.0 + 2500.0 / 480.0 + 1.25),
        (25.0, 0.0, 0.0, 2.5, 23.5),
    ],
)
def test_formula_by_hand(
    outside: float, q: float, floor: float, cycling: float, water: float
) -> None:
    """Q, the floor part, the hinge of the cycling part and the water, computed by hand."""
    result = at(outside)
    assert result.q_w == pytest.approx(q)
    assert result.floor_k == pytest.approx(floor)
    assert result.cycling_k == pytest.approx(cycling)
    assert result.water_c == pytest.approx(water)
    assert result.value_c == result.water_c
    assert result.clamp is None
    assert result.k_s_w_per_k == pytest.approx(480.0)
    assert result.w_per_k == pytest.approx(1200.0)


def test_the_hinge_is_flat_at_and_above_full_load() -> None:
    """Above Q_full only c_full is added; below, the extra part grows linearly to c_cycle."""
    assert at(-5.0).cycling_k == pytest.approx(0.5)
    assert at(6.0).cycling_k == pytest.approx(0.5)
    assert at(6.0 + 4000.0 / 300.0 / 2.0).cycling_k == pytest.approx(1.5)


def test_sun_only_with_use_sun() -> None:
    """Irradiance changes nothing without ``use_sun``; with it a x sun comes off the loss."""
    assert at(11.0, sun=100.0).water_c == pytest.approx(at(11.0).water_c)
    sunny = house_curve(
        replace(PARAMS, use_sun=True, sun_w_per_wm2=10.0),
        21.0,
        11.0,
        100.0,
        30.0,
        max_deviation_k=10.0,
    )
    assert sunny.sun_w == pytest.approx(1000.0)
    assert sunny.q_w == pytest.approx(1500.0)
    assert sunny.cycling_k == pytest.approx(0.5 + 2.0 * (1.0 - 1500.0 / 4000.0))
    assert sunny.water_c == pytest.approx(21.0 + 1500.0 / 480.0 + 1.75)


def test_deviation_clamp_both_sides() -> None:
    """The result stays within the configured curve ± max_deviation_k and says which side."""
    high = at(1.0, configured=29.0, dev=3.0)
    assert high.clamp is HouseCurveClamp.DEVIATION_HIGH
    assert high.value_c == pytest.approx(32.0)
    assert high.water_c > 32.0
    low = at(25.0, configured=32.0, dev=3.0)
    assert low.clamp is HouseCurveClamp.DEVIATION_LOW
    assert low.value_c == pytest.approx(29.0)
    assert at(11.0, configured=27.0, dev=3.0).clamp is None
    assert at(11.0, configured=27.4, dev=0.0).value_c == pytest.approx(27.4)


def test_the_band_is_the_intersection_of_both_outside_temperatures() -> None:
    """The value stays within max_deviation_k of the configured curve at T_eff and measured."""
    high = house_curve(
        PARAMS, 21.0, 1.0, None, 29.0, max_deviation_k=3.0, measured_configured_c=28.0
    )
    assert high.clamp is HouseCurveClamp.DEVIATION_HIGH
    assert high.clamp_basis is ClampBasis.MEASURED
    assert high.value_c == pytest.approx(31.0)
    low = house_curve(
        PARAMS, 21.0, 25.0, None, 32.0, max_deviation_k=3.0, measured_configured_c=31.0
    )
    assert low.clamp is HouseCurveClamp.DEVIATION_LOW
    assert low.clamp_basis is ClampBasis.EFFECTIVE
    assert low.value_c == pytest.approx(29.0)
    assert low.measured_configured_c == pytest.approx(31.0)
    same = house_curve(
        PARAMS, 21.0, 1.0, None, 29.0, max_deviation_k=3.0, measured_configured_c=29.0
    )
    assert same.clamp_basis is ClampBasis.MEASURED
    assert same.value_c == pytest.approx(at(1.0, configured=29.0, dev=3.0).value_c)
    assert at(11.0, configured=27.0, dev=3.0).clamp_basis is None


@pytest.mark.parametrize(
    ("effective", "measured", "dev", "expected"),
    [
        (30.0, 30.0, 3.0, (27.0, 33.0, ClampBasis.MEASURED, ClampBasis.MEASURED)),
        (31.0, 30.0, 3.0, (28.0, 33.0, ClampBasis.EFFECTIVE, ClampBasis.MEASURED)),
        (29.0, 30.0, 3.0, (27.0, 32.0, ClampBasis.MEASURED, ClampBasis.EFFECTIVE)),
        (40.0, 30.0, 3.0, (27.0, 33.0, ClampBasis.MEASURED, ClampBasis.MEASURED)),
        (30.0, None, 2.0, (28.0, 32.0, ClampBasis.MEASURED, ClampBasis.MEASURED)),
    ],
)
def test_clamp_band(
    effective: float,
    measured: float | None,
    dev: float,
    expected: tuple[float, float, ClampBasis, ClampBasis],
) -> None:
    """The intersection of both bands; the measured band when they do not overlap."""
    assert clamp_band(effective, measured, dev) == pytest.approx(expected)


def test_the_series_takes_a_measured_outside_per_point() -> None:
    """A measured outside temperature per point narrows each point's band."""
    plain = house_curve_series(PARAMS, 21.0, [-5.0], MIXED.base_water, max_deviation_k=0.5)
    narrowed = house_curve_series(
        PARAMS, 21.0, [-5.0], MIXED.base_water, max_deviation_k=0.5, measured_c=[0.0]
    )
    assert narrowed[0].value_c <= MIXED.base_water(0.0) + 0.5 + 1e-9
    assert narrowed[0].value_c < plain[0].value_c
    with pytest.raises(ValueError, match="measured_c"):
        house_curve_series(
            PARAMS, 21.0, [-5.0], MIXED.base_water, max_deviation_k=0.5, measured_c=[]
        )


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("h_w_per_k", 19.0),
        ("h_w_per_k", 2001.0),
        ("g_w", -2001.0),
        ("g_w", 5001.0),
        ("k_w_per_k", 49.0),
        ("k_w_per_k", 5001.0),
        ("flow_lpm", 2.0),
        ("flow_lpm", 61.0),
        ("c_full_k", -5.1),
        ("c_cycle_k", 10.1),
        ("q_full_w", 499.0),
        ("q_full_w", 20001.0),
        ("sun_w_per_wm2", -0.1),
        ("sun_w_per_wm2", 101.0),
        ("h_w_per_k", math.nan),
        ("g_w", math.inf),
    ],
)
def test_invalid_parameters_are_named(name: str, value: float) -> None:
    """Every parameter outside its range or not finite is refused with its name."""
    bad = replace(PARAMS, **{name: value})  # type: ignore[arg-type]
    issue = params_issue(bad)
    assert issue is not None
    assert name in issue
    with pytest.raises(ValueError, match="invalid house-curve parameters"):
        house_curve(bad, 21.0, 5.0, None, 30.0, max_deviation_k=3.0)


def test_inputs_must_be_finite() -> None:
    """A non-finite target, outside temperature or a negative deviation is refused."""
    assert params_issue(PARAMS) is None
    for target, outside in ((math.nan, 5.0), (21.0, math.inf)):
        with pytest.raises(ValueError, match="finite"):
            house_curve(PARAMS, target, outside, None, 30.0, max_deviation_k=3.0)
    with pytest.raises(ValueError, match="non-negative"):
        house_curve(PARAMS, 21.0, 5.0, None, 30.0, max_deviation_k=-1.0)


def test_series_is_the_same_formula() -> None:
    """The series over outside temperatures is the point formula at each one."""
    outside = [-10.0, 0.0, 6.0, 11.0, 20.0]
    series = house_curve_series(PARAMS, 21.0, outside, MIXED.base_water, max_deviation_k=3.0)
    assert [r.value_c for r in series] == [
        house_curve(PARAMS, 21.0, o, None, MIXED.base_water(o), max_deviation_k=3.0).value_c
        for o in outside
    ]
    sun = house_curve_series(
        replace(PARAMS, use_sun=True, sun_w_per_wm2=10.0),
        21.0,
        outside,
        MIXED.base_water,
        max_deviation_k=3.0,
        sun_wm2=[0.0, 50.0, None, 100.0, 0.0],
    )
    assert sun[3].sun_w == pytest.approx(1000.0)
    assert sun[2].sun_w == 0.0
    with pytest.raises(ValueError, match="one value per"):
        house_curve_series(
            PARAMS, 21.0, outside, MIXED.base_water, max_deviation_k=3.0, sun_wm2=[1.0]
        )


def test_config_defaults_match_the_contract() -> None:
    """Off by default, Q_full 4 kW, ±3 K, integral 1.5 K, sun locked off, no parameters."""
    hc = HouseCurveConfig()
    assert hc.mode is HouseCurveMode.OFF
    assert (hc.q_full_w, hc.max_deviation_k, hc.integral_limit_k) == (4000.0, 3.0, 1.5)
    assert hc.use_sun is False
    assert hc.params() is None
    assert hc.candidate_id is None
    for emitter in ("mixed", "screed_floor", "radiators"):
        assert OvenbirdConfig.preset(emitter).house_curve == hc
    with pytest.raises(ValueError, match="h_w_per_k"):
        HouseCurveConfig(h_w_per_k=5000.0)
    with pytest.raises(ValueError, match="lowest flow"):
        HouseCurveConfig(flow_min_lpm=30.0, flow_max_lpm=20.0)
    assert HouseCurveConfig(mode="advise").mode is HouseCurveMode.ADVISE  # type: ignore[arg-type]


def test_flow_in_use_live_clamped_else_reference() -> None:
    """The live flow is clamped to the calibrated range; before one, the reference flow."""
    hc = replace(APPROVED, flow_min_lpm=12.0, flow_max_lpm=30.0)
    assert hc.flow_in_use(17.6) == (17.6, FlowSource.LIVE)
    assert hc.flow_in_use(5.0) == (12.0, FlowSource.LIVE)
    assert hc.flow_in_use(50.0) == (30.0, FlowSource.LIVE)
    assert hc.flow_in_use(None) == (FLOW_480, FlowSource.REFERENCE)
    assert HouseCurveConfig().flow_in_use(None) == (None, None)


def config(**changes: object) -> OvenbirdConfig:
    """Return the mixed preset with the approved house curve changed by ``changes``."""
    return replace(MIXED, house_curve=replace(APPROVED, **changes))  # type: ignore[arg-type]


def test_step_fallbacks() -> None:
    """Off computes nothing; missing, partial or invalid parameters and fixed water fall back."""
    assert (
        house_curve_step(config(mode=HouseCurveMode.OFF), 21.0, 5.0, outside_source="measured")
        is None
    )
    none = replace(MIXED, house_curve=HouseCurveConfig(mode=HouseCurveMode.ON))
    cases = {
        HouseCurveFallback.NO_PARAMETERS: none,
        HouseCurveFallback.INVALID_PARAMETERS: config(g_w=None),
        HouseCurveFallback.FIXED_WATER: replace(config(), weather_compensation=False),
    }
    for reason, cfg in cases.items():
        step = house_curve_step(cfg, 21.0, 5.0, outside_source="measured")
        assert step is not None
        assert step.reason is reason
        assert step.result is None
        assert not step.applied
        assert not house_curve_active(cfg)
    sunless = config(use_sun=True)
    assert house_curve_step(sunless, 21.0, 5.0, outside_source="measured").reason is (  # type: ignore[union-attr]
        HouseCurveFallback.INVALID_PARAMETERS
    )
    for target, outside, reason in (
        (math.nan, 5.0, HouseCurveFallback.NO_TARGET),
        (21.0, None, HouseCurveFallback.NO_OUTSIDE),
    ):
        step = house_curve_step(config(), target, outside, outside_source="measured")
        assert step is not None
        assert step.reason is reason


def test_step_applies_in_on_and_records_in_advise() -> None:
    """On with valid parameters the step applies; advise computes the same value."""
    on = house_curve_step(config(), 21.0, 6.0, outside_source="forecast", live_flow_lpm=None)
    advise = house_curve_step(
        config(mode=HouseCurveMode.ADVISE), 21.0, 6.0, outside_source="forecast"
    )
    assert on is not None
    assert advise is not None
    assert on.applied
    assert not advise.applied
    assert on.result is not None
    assert advise.result is not None
    assert on.result.value_c == advise.result.value_c
    assert on.result.configured_c == pytest.approx(MIXED.base_water(6.0))
    assert on.flow_source is FlowSource.REFERENCE
    live = house_curve_step(config(), 21.0, 6.0, outside_source="measured", live_flow_lpm=17.6)
    assert live is not None
    assert live.result is not None
    assert live.result.k_s_w_per_k == pytest.approx(effective_emitter(600.0, 17.6))


def test_room_pi_uses_the_house_limit_only_while_active() -> None:
    """The integral limit is the house curve's while active, at most the feedback clamp."""
    assert room_pi(MIXED) is MIXED.feedback
    assert room_pi(config()).integral_limit_k == pytest.approx(1.5)
    assert room_pi(config(mode=HouseCurveMode.ADVISE)).integral_limit_k == pytest.approx(3.0)
    assert room_pi(config(g_w=None)).integral_limit_k == pytest.approx(3.0)
    tight = replace(
        config(integral_limit_k=4.0),
        feedback=replace(MIXED.feedback, output_limit_k=2.0, integral_limit_k=2.0),
    )
    assert room_pi(tight).integral_limit_k == pytest.approx(2.0)


def test_track_flow_counts_run_time_only() -> None:
    """Samples count only while heating, each for at most the max step; the gap does not."""
    assert track_flow(None, None, 20.0, 100.0, heating=True) == (20.0, 100.0)
    assert track_flow(20.0, 100.0, 10.0, 160.0, heating=False) == (20.0, 100.0)
    assert track_flow(20.0, 100.0, None, 160.0, heating=True) == (20.0, 100.0)
    assert track_flow(20.0, 100.0, 0.0, 160.0, heating=True) == (20.0, 100.0)
    value, when = track_flow(20.0, 100.0, 10.0, 160.0, heating=True)
    assert when == 160.0
    assert value == pytest.approx(20.0 - 10.0 * (1.0 - math.exp(-60.0 / FLOW_TAU_S)))
    after_gap, _ = track_flow(20.0, 100.0, 10.0, 100.0 + 86_400.0, heating=True)
    assert after_gap == pytest.approx(20.0 - 10.0 * (1.0 - math.exp(-FLOW_MAX_STEP_S / FLOW_TAU_S)))


def test_ramp_target_limits_steps() -> None:
    """A target step reaches the house curve at the rate; the first tick takes it at once."""
    assert ramp_target(None, None, 21.0, 0.0, 1.0) == 21.0
    assert ramp_target(21.0, 0.0, 19.0, 1800.0, 1.0) == pytest.approx(20.5)
    assert ramp_target(21.0, 0.0, 23.0, 3600.0, 1.0) == pytest.approx(22.0)
    assert ramp_target(21.0, 0.0, 21.2, 3600.0, 1.0) == pytest.approx(21.2)
    assert ramp_target(21.0, 100.0, 19.0, 50.0, 1.0) == pytest.approx(21.0)
