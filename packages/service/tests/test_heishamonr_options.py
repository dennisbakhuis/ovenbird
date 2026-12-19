"""The HeishaMoNR control options as service settings: defaults, controller config, schema."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from pydantic import ValidationError

from ovenbird.config import Settings
from ovenbird.configstore import ConfigManager
from ovenbird.configstore.fields import EDITABLE, schema_payload
from ovenbird.control import controller_config
from ovenbird.testing import FakeClock
from ovenbird_core.catalogue import HeishaSignal
from ovenbird_core.control import QuietDefrost

ROOM = "room_temperature"
INPUTS = [{"topic": "room/t", "signal": ROOM, "unit": "°C"}]
NEW_FIELDS = (
    "control_feedback_upper_limit_k",
    "control_ramp_restart",
    "control_ramp_relaxed_hz",
    "control_ramp_tcap",
    "control_ramp_tcap_hz",
    "control_ramp_tcap_below_c",
    "control_ramp_max_restarts",
    "control_quiet_start_defrost",
    "control_room_fallback_enabled",
    "control_room_fallback_after_s",
    "control_room_fallback_min_c",
    "control_room_fallback_max_c",
    "control_room_fallback_max_held_s",
)


def settings(**values: object) -> Settings:
    """Validate Settings from the given field values."""
    return Settings.model_validate(values)


def test_the_defaults_keep_todays_controller() -> None:
    """Every option at its default gives the controller configuration of before."""
    config = controller_config(settings(control_quiet_start_enabled=True))
    assert config.feedback.upper_limit_k is None
    assert config.feedback.high_k == config.feedback.output_limit_k
    assert config.ramp.restart is False
    assert config.ramp.max_restarts == 7
    assert config.quiet_start is not None
    assert config.quiet_start.defrost is QuietDefrost.KEEP
    assert config.room_fallback is None


def test_the_upper_limit_reaches_the_feedback() -> None:
    """The upper limit is passed on; the output limit stays the cooling limit."""
    config = controller_config(settings(control_feedback_upper_limit_k=9.5, pump_pro_enabled=True))
    assert config.feedback.upper_limit_k == 9.5
    assert config.feedback.low_k == 3.0


def test_the_upper_limit_has_a_hard_range() -> None:
    """Above 15 K is refused, also in pro mode."""
    with pytest.raises(ValidationError):
        settings(control_feedback_upper_limit_k=16.0, pump_pro_enabled=True)


def test_up_to_five_kelvin_needs_no_pro_mode() -> None:
    """A cap of at most 5 K is allowed without pro mode."""
    config = controller_config(settings(control_feedback_upper_limit_k=5.0))
    assert config.feedback.upper_limit_k == 5.0


def test_above_five_kelvin_needs_pro_mode() -> None:
    """A cap above 5 K without pro mode is the ``upper_limit_needs_pro`` error."""
    with pytest.raises(ValidationError, match="needs pro mode"):
        settings(control_feedback_upper_limit_k=5.5)


def test_a_cap_above_five_kelvin_needs_pro_mode_in_the_config_api(
    make_settings: Callable[..., Settings],
) -> None:
    """The configuration API refuses a cap above 5 K while pro mode is off."""
    manager = ConfigManager.open(make_settings(), FakeClock())
    errors = manager.validate({"control_feedback_upper_limit_k": 8.0}).errors
    assert [(e.field, e.code, e.params) for e in errors] == [
        ("control_feedback_upper_limit_k", "upper_limit_needs_pro", {"max": 5.0})
    ]
    assert manager.validate({"control_feedback_upper_limit_k": 8.0, "pump_pro_enabled": True}).valid


def test_pro_mode_cannot_go_off_under_a_wide_cap(make_settings: Callable[..., Settings]) -> None:
    """Switching pro mode off while the cap is above 5 K is refused until the cap is lowered."""
    manager = ConfigManager.open(
        make_settings(pump_pro_enabled=True, control_feedback_upper_limit_k=8.0), FakeClock()
    )
    errors = manager.validate({"pump_pro_enabled": False}).errors
    assert [(e.field, e.code) for e in errors] == [
        ("control_feedback_upper_limit_k", "upper_limit_needs_pro")
    ]
    assert "lower the cap" in errors[0].message
    both = {"pump_pro_enabled": False, "control_feedback_upper_limit_k": 5.0}
    assert manager.validate(both).valid


def test_the_soft_start_restart_reaches_the_ramp() -> None:
    """The frequency-based restart settings reach the start ramp."""
    config = controller_config(
        settings(
            control_ramp_restart=True,
            control_ramp_relaxed_hz=24.0,
            control_ramp_tcap=True,
            control_ramp_tcap_hz=38.0,
            control_ramp_tcap_below_c=3.0,
            control_ramp_max_restarts=4,
        )
    )
    ramp = config.ramp
    assert (ramp.restart, ramp.relaxed_hz, ramp.tcap) == (True, 24.0, True)
    assert (ramp.tcap_hz, ramp.tcap_below_c, ramp.max_restarts) == (38.0, 3.0, 4)
    assert ramp.hold_s == 15 * 60.0


def test_the_quiet_defrost_choice_reaches_quiet_start() -> None:
    """``default_level`` reaches the quiet-start configuration; other text is refused."""
    config = controller_config(
        settings(control_quiet_start_enabled=True, control_quiet_start_defrost="default_level")
    )
    assert config.quiet_start is not None
    assert config.quiet_start.defrost is QuietDefrost.DEFAULT_LEVEL
    with pytest.raises(ValidationError):
        settings(control_quiet_start_defrost="loud")


def test_the_fallback_needs_and_follows_a_room_sensor() -> None:
    """The fallback is refused without a room sensor and carries the configured limits."""
    with pytest.raises(ValidationError, match="control_room_signal"):
        settings(control_room_fallback_enabled=True)
    config = controller_config(
        settings(
            control_room_signal=ROOM,
            mqtt_inputs=INPUTS,
            control_room_fallback_enabled=True,
            control_room_fallback_after_s=7200.0,
            control_room_fallback_min_c=8.0,
            control_room_fallback_max_c=30.0,
            control_room_fallback_max_held_s=12 * 3600.0,
        )
    )
    fallback = config.room_fallback
    assert fallback is not None
    assert fallback.signal == HeishaSignal.ROOM_THERMOSTAT_TEMP
    assert (fallback.after_s, fallback.plausible_min_c) == (7200.0, 8.0)
    assert (fallback.plausible_max_c, fallback.max_held_s) == (30.0, 12 * 3600.0)


def test_the_fallback_without_a_room_sensor_is_refused(
    make_settings: Callable[..., Settings],
) -> None:
    """Switching the fallback on without a room sensor is the ``room_signal_required`` error."""
    manager = ConfigManager.open(make_settings(), FakeClock())
    errors = manager.validate({"control_room_fallback_enabled": True}).errors
    assert [(e.field, e.code) for e in errors] == [
        ("control_room_fallback_enabled", "room_signal_required")
    ]


@pytest.mark.parametrize("name", NEW_FIELDS)
def test_every_option_is_an_editable_advanced_field(
    name: str, make_settings: Callable[..., Settings]
) -> None:
    """Each new field is editable in the configuration API at the advanced tier."""
    assert name in EDITABLE
    entry = schema_payload(make_settings())["fields"][name]
    assert entry["tier"] == "advanced"
    assert entry["read_only"] is False


def test_the_schema_groups_and_features(make_settings: Callable[..., Settings]) -> None:
    """The options sit in the groups (and features) of what they tune."""
    fields = schema_payload(make_settings())["fields"]
    assert fields["control_feedback_upper_limit_k"]["group"] == "feedback"
    assert fields["control_feedback_upper_limit_k"]["soft_max"] == 5.0
    assert fields["control_feedback_upper_limit_k"]["max"] == 15.0
    assert fields["control_ramp_restart"]["feature"] == "slow_start"
    assert fields["control_quiet_start_defrost"]["feature"] == "quiet"
    assert fields["control_room_fallback_enabled"]["group"] == "room"
