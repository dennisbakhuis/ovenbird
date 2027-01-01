from __future__ import annotations

import pytest
from pydantic import ValidationError

from ovenbird.config import Settings
from ovenbird.config.validation.issues import control_issues
from ovenbird.control import controller_config
from ovenbird_core.control import CyclingRaise, FloorStopMode


def settings(**values: object) -> Settings:
    """Validate Settings from the given field values."""
    return Settings.model_validate(values)


def test_pump_duty_is_off_by_default() -> None:
    """The pump duty limiter is disabled unless switched on."""
    assert controller_config(settings()).pump_duty is None


def test_pump_duty_switched_on_uses_the_example_values() -> None:
    """Switching the pump duty on uses the example heat, idle and delay values."""
    duty = controller_config(settings(control_pump_duty=True)).pump_duty
    assert duty is not None
    assert (duty.heat, duty.idle, duty.idle_delay_s) == (159, 102, 300.0)


def test_pump_duty_values_are_configurable() -> None:
    """Configured pump duty values reach the controller config."""
    duty = controller_config(
        settings(
            control_pump_duty=True,
            control_pump_duty_heat=160,
            control_pump_duty_idle=100,
            control_pump_duty_idle_delay_s=60,
        )
    ).pump_duty
    assert duty is not None
    assert (duty.heat, duty.idle, duty.idle_delay_s) == (160, 100, 60.0)


def test_pump_duty_reads_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pump duty settings are read from OVENBIRD_ environment variables."""
    monkeypatch.setenv("OVENBIRD_CONTROL_PUMP_DUTY", "false")
    monkeypatch.setenv("OVENBIRD_CONTROL_PUMP_DUTY_HEAT", "150")
    loaded = Settings()
    assert loaded.control_pump_duty is False
    assert loaded.control_pump_duty_heat == 150


@pytest.mark.parametrize(
    "values",
    [
        {"control_pump_duty_heat": 90, "control_pump_duty_idle": 120},
        {"control_pump_duty_idle": 50},
        {"control_pump_duty_heat": 230},
    ],
)
def test_inconsistent_pump_duty_values_are_rejected(values: dict[str, object]) -> None:
    """Pump duty values that contradict each other or leave the allowed range are rejected."""
    with pytest.raises(ValidationError):
        settings(**values)


def test_min_setpoint_defaults_to_the_preset() -> None:
    """The minimum setpoint defaults to the preset value of 20 degC."""
    assert controller_config(settings()).safety.min_setpoint_c == 20.0


def test_min_setpoint_is_configurable() -> None:
    """A configured minimum setpoint reaches the safety config and keeps the maximum supply."""
    config = controller_config(settings(control_min_setpoint_c=26))
    assert config.safety.min_setpoint_c == 26.0
    assert config.safety.max_supply_c == controller_config(settings()).safety.max_supply_c


def test_min_setpoint_above_the_preset_maximum_is_rejected() -> None:
    """A minimum setpoint above the preset maximum supply is rejected."""
    with pytest.raises(ValueError, match="max_supply_c"):
        controller_config(settings(control_min_setpoint_c=40))


def test_the_room_trend_is_off_by_default() -> None:
    """Without a derivative time the trend term is off, with the core defaults."""
    feedback = controller_config(settings()).feedback
    assert not feedback.trend_on
    assert (feedback.trend_fast_s, feedback.trend_slow_s, feedback.trend_limit_k) == (
        1800.0,
        5400.0,
        0.3,
    )


def test_the_room_trend_settings_reach_the_controller() -> None:
    """The four trend settings reach the room feedback."""
    feedback = controller_config(
        settings(
            control_feedback_trend_td_s=14_400,
            control_feedback_trend_fast_s=1200,
            control_feedback_trend_slow_s=3600,
            control_feedback_trend_limit_k=0.5,
        )
    ).feedback
    assert (
        feedback.trend_td_s,
        feedback.trend_fast_s,
        feedback.trend_slow_s,
        feedback.trend_limit_k,
    ) == (14_400.0, 1200.0, 3600.0, 0.5)


def test_the_room_trend_is_off_without_feedback() -> None:
    """With the room feedback off the trend term is off too."""
    config = controller_config(
        settings(control_feedback_enabled=False, control_feedback_trend_td_s=14_400)
    )
    assert not config.feedback.trend_on


@pytest.mark.parametrize(
    "values",
    [
        {"control_feedback_trend_fast_s": 5400},
        {"control_feedback_trend_fast_s": 3600, "control_feedback_trend_slow_s": 1800},
        {"control_feedback_trend_td_s": 30_000},
        {"control_feedback_trend_limit_k": 1.5},
        {"control_feedback_trend_fast_s": 0},
    ],
)
def test_invalid_room_trend_settings_are_rejected(values: dict[str, object]) -> None:
    """A fast filter not below the slow one, Td above 8 h or a clamp above 1 K is rejected."""
    with pytest.raises(ValueError, match="trend"):
        settings(**values)


def test_the_floor_stop_rule_is_off_by_default() -> None:
    """The floor-stop rule is off with the HeishaMoNR floors and 1.5 K."""
    cycling = controller_config(settings()).cycling
    assert cycling.floor_stop is FloorStopMode.OFF
    assert cycling.floor_stop_k == 1.5
    assert (cycling.floor_mild_hz, cycling.floor_cold_hz) == (21.0, 36.0)
    assert (cycling.floor_cold_at_c, cycling.floor_mild_at_c) == (4.0, 5.0)


def test_the_floor_stop_settings_reach_the_controller() -> None:
    """The mode, the stop distance and the floors reach the cycling configuration."""
    cycling = controller_config(
        settings(
            control_cycling_floor_stop="shadow",
            control_cycling_floor_stop_k=2.0,
            control_cycling_floor_mild_hz=22.0,
            control_cycling_floor_cold_hz=38.0,
            control_cycling_floor_cold_at_c=3.0,
            control_cycling_floor_mild_at_c=6.0,
        )
    ).cycling
    assert cycling.floor_stop is FloorStopMode.SHADOW
    assert cycling.floor_stop_k == 2.0
    assert (cycling.floor_mild_hz, cycling.floor_cold_hz) == (22.0, 38.0)
    assert (cycling.floor_cold_at_c, cycling.floor_mild_at_c) == (3.0, 6.0)


@pytest.mark.parametrize(
    "values",
    [
        {"control_cycling_floor_stop": "always"},
        {"control_cycling_floor_stop_k": 0.1},
        {"control_cycling_floor_mild_hz": 5.0},
    ],
)
def test_invalid_floor_stop_settings_are_rejected(values: dict[str, object]) -> None:
    """An unknown mode or a value outside its range is rejected."""
    with pytest.raises(ValidationError):
        settings(**values)


def test_the_late_raise_is_off_by_default() -> None:
    """The cycling floor raises as before: legacy, with the late raise's values at rest."""
    cycling = controller_config(settings()).cycling
    assert cycling.raise_mode is CyclingRaise.LEGACY
    assert cycling.late_raise_at_k == 1.75
    assert cycling.release_max_s == 1800.0


def test_the_late_raise_settings_reach_the_controller() -> None:
    """The mode, the raise margin and the release time reach the cycling configuration."""
    cycling = controller_config(
        settings(
            control_cycling_raise="late",
            control_cycling_late_raise_at_k=1.9,
            control_cycling_release_max_s=1200.0,
        )
    ).cycling
    assert cycling.raise_mode is CyclingRaise.LATE
    assert cycling.late_raise_at_k == 1.9
    assert cycling.release_max_s == 1200.0


@pytest.mark.parametrize(
    "values",
    [
        {"control_cycling_raise": "early"},
        {"control_cycling_late_raise_at_k": 1.25},
        {"control_cycling_late_raise_at_k": 2.0},
        {"control_cycling_release_max_s": 9000.0},
    ],
)
def test_invalid_late_raise_settings_are_rejected(values: dict[str, object]) -> None:
    """An unknown mode, a raise margin outside [1.5, 2) K or a release above 2 h is rejected."""
    with pytest.raises(ValidationError):
        settings(**values)


def test_crossed_floors_are_rejected_by_the_controller() -> None:
    """A mild floor above the cold one fails the controller's own check."""
    with pytest.raises(ValueError, match="floor"):
        controller_config(settings(control_cycling_floor_mild_hz=40.0))


@pytest.mark.parametrize(
    ("values", "field", "code", "params"),
    [
        (
            {"control_cycling_floor_mild_hz": 40.0},
            "control_cycling_floor_mild_hz",
            "floor_mild_above_cold",
            {"max": 36.0},
        ),
        (
            {"control_cycling_floor_cold_at_c": 5.0},
            "control_cycling_floor_cold_at_c",
            "floor_cold_not_below_mild",
            {"max": 5.0},
        ),
        (
            {"control_cycling_floor_cold_at_c": 3.0, "control_cycling_floor_mild_at_c": 2.0},
            "control_cycling_floor_cold_at_c",
            "floor_cold_not_below_mild",
            {"max": 2.0},
        ),
    ],
)
def test_crossed_floors_are_field_issues(
    values: dict[str, object], field: str, code: str, params: dict[str, float]
) -> None:
    """Crossed floors name the field and the bound instead of a generic refusal."""
    crossed = settings().model_copy(update=values)
    issues = control_issues(crossed)
    assert [(issue.field, issue.code, issue.params) for issue in issues] == [(field, code, params)]


def test_consistent_floors_raise_no_issue() -> None:
    """Equal frequency floors and thresholds 1 K apart are fine."""
    same = settings().model_copy(
        update={"control_cycling_floor_mild_hz": 36.0, "control_cycling_floor_cold_at_c": 4.0}
    )
    assert control_issues(same) == []


def test_a_late_raise_at_the_stop_delta_is_a_field_issue() -> None:
    """With the late raise its margin must lie below the pump's stop overshoot.

    The stop overshoot is an installation setting (not editable in the store), so the
    check meets it in the loaded settings rather than in a store change.
    """
    late = settings(control_cycling_stop_delta_k=1.75).model_copy(
        update={"control_cycling_raise": "late"}
    )
    issues = control_issues(late)
    assert [(issue.field, issue.code, issue.params) for issue in issues] == [
        ("control_cycling_late_raise_at_k", "late_raise_not_below_stop", {"max": 1.75})
    ]
    with pytest.raises(ValueError, match="late_raise_at_k"):
        controller_config(late)


def test_a_legacy_floor_ignores_the_late_raise_margin() -> None:
    """The legacy floor does not use the late margin, so a low stop overshoot stays valid."""
    legacy = settings(control_cycling_stop_delta_k=1.75)
    assert control_issues(legacy) == []
    assert controller_config(legacy).cycling.stop_delta_k == 1.75
