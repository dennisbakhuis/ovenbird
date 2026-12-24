"""The house curve's settings: the core configuration they build, the on lock and the sun lock."""

from __future__ import annotations

import logging
from collections.abc import Callable

import pytest

from ovenbird.config import Settings
from ovenbird.config.validation.housecurve import HOUSE_CURVE_ON_LOCKED, SUN_LOCKED
from ovenbird.config.values import ConfigError
from ovenbird.configstore import (
    Actor,
    ConfigManager,
    ConfigRefusedError,
    Origin,
    StoreLoss,
    provided_sources,
)
from ovenbird.testing import FakeClock
from ovenbird_core.control import HouseCurveMode

APPROVED = {
    "control_house_curve_mode": "on",
    "control_house_curve_h_w_per_k": 350.0,
    "control_house_curve_g_w": 500.0,
    "control_house_curve_k_w_per_k": 700.0,
    "control_house_curve_flow_lpm": 24.0,
    "control_house_curve_c_full_k": 0.5,
    "control_house_curve_c_cycle_k": 2.5,
    "control_house_curve_candidate_id": "c-1",
}
ADVISE = APPROVED | {"control_house_curve_mode": "advise"}
ADMIN = Actor("admin from 127.0.0.1", "127.0.0.1")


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
    assert (hc.h_w_per_k, hc.g_w, hc.k_w_per_k, hc.flow_lpm) == (350.0, 500.0, 700.0, 24.0)
    assert (hc.c_full_k, hc.c_cycle_k, hc.candidate_id) == (0.5, 2.5, "c-1")
    assert (hc.max_deviation_k, hc.target_rate_k_per_h) == (2.0, 0.5)
    assert hc.params() is not None


def test_out_of_range_parameters_are_refused(make_settings: Callable[..., Settings]) -> None:
    """A parameter outside the core range is refused at load."""
    with pytest.raises(ConfigError):
        make_settings(control_house_curve_h_w_per_k=5000.0)
    with pytest.raises(ConfigError):
        make_settings(control_house_curve_flow_min_lpm=30.0, control_house_curve_flow_max_lpm=20.0)


def test_a_loaded_on_runs_as_advise(make_settings: Callable[..., Settings]) -> None:
    """Mode on loads (it is refused as a change only) and reaches the controller as advise."""
    assert HOUSE_CURVE_ON_LOCKED
    settings = make_settings(**APPROVED)
    assert settings.control_house_curve_mode == "on"
    assert settings.controller_config().house_curve.mode is HouseCurveMode.ADVISE
    assert make_settings(**ADVISE).controller_config().house_curve.mode is HouseCurveMode.ADVISE


def test_a_loaded_sun_runs_without_the_sun(make_settings: Callable[..., Settings]) -> None:
    """A loaded sun switch is kept but never reaches the controller while locked."""
    assert SUN_LOCKED
    settings = make_settings(**ADVISE, control_house_curve_use_sun=True)
    assert settings.control_house_curve_use_sun
    assert settings.controller_config().house_curve.use_sun is False


def test_a_stored_on_opens_as_advise_without_a_reset(
    make_settings: Callable[..., Settings], caplog: pytest.LogCaptureFixture
) -> None:
    """A stored on and sun keep the stored configuration: no reset, advise, one warning each."""
    base = make_settings()
    clock = FakeClock()
    manager = ConfigManager.open(base, clock, locked={})
    manager.store.append(
        {**APPROVED, "control_house_curve_use_sun": True, "control_comfort_c": 21.5},
        actor="admin",
        origin=Origin.UI,
        now_ts=clock().wall.timestamp(),
    )
    manager.close()
    with caplog.at_level(logging.WARNING, logger="ovenbird.configstore"):
        reopened = ConfigManager.open(base, clock, locked={})
    try:
        assert reopened.loss is not StoreLoss.INVALID
        assert not reopened.hold.reset_pending
        latest = reopened.store.latest()
        assert latest is not None
        assert latest.origin is Origin.UI
        assert reopened.settings.control_comfort_c == 21.5
        assert reopened.settings.control_house_curve_h_w_per_k == 350.0
        house_curve = reopened.settings.controller_config().house_curve
        assert house_curve.mode is HouseCurveMode.ADVISE
        assert house_curve.use_sun is False
        messages = [r.getMessage() for r in caplog.records]
        assert sum("runs as advise" in m for m in messages) == 1
        assert sum("without the sun" in m for m in messages) == 1
        assert not any("NO LONGER VALIDATES" in m for m in messages)
    finally:
        reopened.close()


def test_an_environment_on_starts_as_advise(
    make_settings: Callable[..., Settings],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """``OVENBIRD_CONTROL_HOUSE_CURVE_MODE=on`` starts the service, as advise, with a warning."""
    monkeypatch.setenv("OVENBIRD_CONTROL_HOUSE_CURVE_MODE", "on")
    base = make_settings()
    assert base.control_house_curve_mode == "on"
    with caplog.at_level(logging.WARNING, logger="ovenbird.configstore"):
        manager = ConfigManager.open(base, FakeClock(), locked=provided_sources())
    try:
        assert not manager.hold.reset_pending
        mode = manager.settings.controller_config().house_curve.mode
        assert mode is HouseCurveMode.ADVISE
        assert sum("runs as advise" in r.getMessage() for r in caplog.records) == 1
    finally:
        manager.close()


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"control_house_curve_mode": "on"}, "house_curve_on_locked"),
        ({"control_house_curve_use_sun": True}, "house_curve_sun_locked"),
    ],
)
def test_a_change_to_a_locked_value_is_refused(
    make_settings: Callable[..., Settings], change: dict[str, object], code: str
) -> None:
    """Validating or applying on (or the sun) is refused with its code and a 422."""
    manager = ConfigManager.open(make_settings(), FakeClock(), locked={})
    try:
        validation = manager.validate(change)
        assert [(i.field, i.code) for i in validation.errors] == [(next(iter(change)), code)]
        with pytest.raises(ConfigRefusedError) as refused:
            manager.apply(0, change, ADMIN)
        assert refused.value.status == 422
        assert code in str(refused.value.body)
        assert manager.version is None
    finally:
        manager.close()


def test_a_stored_on_does_not_block_other_changes(make_settings: Callable[..., Settings]) -> None:
    """With an on stored before the lock, another change still applies; switching it is free."""
    clock = FakeClock()
    manager = ConfigManager.open(make_settings(), clock, locked={})
    try:
        stored = manager.store.append(
            APPROVED, actor="admin", origin=Origin.UI, now_ts=clock().wall.timestamp()
        )
        manager.version = stored.version
        assert manager.validate({"control_comfort_c": 21.5}).valid
        assert manager.validate({"control_house_curve_mode": "advise"}).valid
        refused = manager.validate({"control_house_curve_mode": "on"})
        assert [i.code for i in refused.errors] == ["house_curve_on_locked"]
    finally:
        manager.close()


@pytest.mark.usefixtures("unlocked")
def test_an_unlocked_on_is_accepted(make_settings: Callable[..., Settings]) -> None:
    """Once unlocked, a change to on validates and reaches the controller as on."""
    manager = ConfigManager.open(make_settings(), FakeClock(), locked={})
    try:
        validation = manager.validate(APPROVED)
        assert validation.valid, validation.errors
        assert validation.settings is not None
        house_curve = validation.settings.controller_config().house_curve
        assert house_curve.mode is HouseCurveMode.ON
    finally:
        manager.close()
