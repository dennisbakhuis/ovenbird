"""The house curve's settings: the core configuration they build, the on lock and the sun lock."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from ovenbird.config import Settings
from ovenbird.config.validation.housecurve import HOUSE_CURVE_ON_LOCKED, SUN_LOCKED
from ovenbird.config.validation.issues import control_issues
from ovenbird.config.values import ConfigError
from ovenbird_core.control import HouseCurveMode

APPROVED = {
    "control_house_curve_mode": "on",
    "control_house_curve_h_w_per_k": 362.0,
    "control_house_curve_g_w": 496.0,
    "control_house_curve_k_w_per_k": 735.0,
    "control_house_curve_flow_lpm": 24.3,
    "control_house_curve_c_full_k": 0.55,
    "control_house_curve_c_cycle_k": 2.6,
    "control_house_curve_candidate_id": "c-1",
}


@pytest.fixture
def unlocked(monkeypatch: pytest.MonkeyPatch) -> None:
    """Unlock mode ``on`` (the sun stays locked)."""
    monkeypatch.setattr("ovenbird.config.validation.housecurve.HOUSE_CURVE_ON_LOCKED", False)


def test_off_by_default(make_settings: Callable[..., Settings]) -> None:
    """Without house-curve settings the controller gets the core default."""
    hc = make_settings().controller_config().house_curve
    assert hc.mode is HouseCurveMode.OFF
    assert hc.params() is None


@pytest.mark.usefixtures("unlocked")
def test_approved_parameters_reach_the_controller(make_settings: Callable[..., Settings]) -> None:
    """The approved parameters and limits arrive in the core configuration unchanged."""
    settings = make_settings(
        **APPROVED,
        control_house_curve_max_deviation_k=2.0,
        control_house_curve_target_rate_k_per_h=0.5,
    )
    hc = settings.controller_config().house_curve
    assert hc.mode is HouseCurveMode.ON
    assert (hc.h_w_per_k, hc.g_w, hc.k_w_per_k, hc.flow_lpm) == (362.0, 496.0, 735.0, 24.3)
    assert (hc.c_full_k, hc.c_cycle_k, hc.candidate_id) == (0.55, 2.6, "c-1")
    assert (hc.max_deviation_k, hc.target_rate_k_per_h) == (2.0, 0.5)
    assert hc.params() is not None


def test_out_of_range_parameters_are_refused(make_settings: Callable[..., Settings]) -> None:
    """A parameter outside the core range is refused at load."""
    with pytest.raises(ConfigError):
        make_settings(control_house_curve_h_w_per_k=5000.0)
    with pytest.raises(ConfigError):
        make_settings(control_house_curve_flow_min_lpm=30.0, control_house_curve_flow_max_lpm=20.0)


def test_on_is_locked(make_settings: Callable[..., Settings]) -> None:
    """Mode on is refused while locked; a forced one reaches the controller as advise."""
    assert HOUSE_CURVE_ON_LOCKED
    with pytest.raises(ConfigError, match="did not pass its evaluation"):
        make_settings(**APPROVED)
    advise = APPROVED | {"control_house_curve_mode": "advise"}
    forced = make_settings(**advise).model_copy(update={"control_house_curve_mode": "on"})
    assert [(i.field, i.code) for i in control_issues(forced)] == [
        ("control_house_curve_mode", "house_curve_on_locked")
    ]
    assert forced.controller_config().house_curve.mode is HouseCurveMode.ADVISE
    assert make_settings(**advise).controller_config().house_curve.mode is HouseCurveMode.ADVISE


@pytest.mark.usefixtures("unlocked")
def test_the_sun_is_locked(make_settings: Callable[..., Settings]) -> None:
    """Switching the sun's gain on is refused while locked, and never reaches the controller."""
    assert SUN_LOCKED
    with pytest.raises(ConfigError, match="sun gain"):
        make_settings(**APPROVED, control_house_curve_use_sun=True)
    forced = make_settings(**APPROVED).model_copy(update={"control_house_curve_use_sun": True})
    assert [(i.field, i.code) for i in control_issues(forced)] == [
        ("control_house_curve_use_sun", "house_curve_sun_locked")
    ]
    assert forced.controller_config().house_curve.use_sun is False
