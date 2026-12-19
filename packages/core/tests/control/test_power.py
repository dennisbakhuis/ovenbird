"""Pump power: the wall panel as the general override and ovenbird's own power-off rule."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from ovenbird_core.catalogue import HeishaSignal
from ovenbird_core.control import (
    CommandIntent,
    IntentKind,
    LadderLevel,
    Mode,
    OvenbirdConfig,
    OvenbirdController,
    OvenbirdState,
    Override,
    OverrideKind,
    PowerCause,
    PowerConfig,
    PowerMode,
    PumpPower,
    ReasonCode,
    StepResult,
    StoveConfig,
    SummerConfig,
    replay_inputs,
    state_from_flat,
)
from ovenbird_core.control.power import held_intent
from ovenbird_core.control.synthetic import PlantView, synthetic_inputs
from ovenbird_core.instant import Instant

T0 = 1_794_528_000.0
MINUTE = 60.0
COMFORT = 21.0
STOVE_ON = Override(OverrideKind.STOVE, 1.0)


def config(power: PowerConfig | None = None, **overrides: Any) -> OvenbirdConfig:
    """Return the mixed preset with wood-stove mode and the given power-off rule."""
    values: dict[str, Any] = {"comfort_room_c": COMFORT, "stove": StoveConfig(), "power": power}
    values.update(overrides)
    return OvenbirdConfig.preset("mixed", **values)


class Run:
    """Step a controller once a minute through pump power states and room values."""

    def __init__(self, cfg: OvenbirdConfig, state: OvenbirdState | None = None) -> None:
        """Start a run of a controller with ``cfg`` from ``state`` at time zero."""
        self.ctrl = OvenbirdController(cfg)
        self.state = state or self.ctrl.initial_state()
        self.t = 0.0

    def step(
        self,
        room: float | None = 21.0,
        pump: int | None = 1,
        *,
        mode: Mode = Mode.AUTO,
        override: Override | None = STOVE_ON,
        room_override: Override | None = None,
        **plant: Any,
    ) -> StepResult[OvenbirdState]:
        """Step once with the pump reporting ``pump`` and the room at ``room``, then a minute on."""
        view = PlantView(room=room, heatpump_state=pump, **plant)
        inputs = synthetic_inputs(
            Instant.from_unix(T0 + self.t),
            view,
            mode=mode,
            override=override,
            room_override=room_override,
        )
        result = self.ctrl.step(self.state, inputs)
        self.state = result.state
        self.t += MINUTE
        return result

    def steps(self, minutes: int, *args: Any, **kwargs: Any) -> list[StepResult[OvenbirdState]]:
        """Step ``minutes`` times with the same inputs."""
        return [self.step(*args, **kwargs) for _ in range(minutes)]


def power_intent(result: StepResult[OvenbirdState]) -> CommandIntent | None:
    """Return the decision's pump power intent, if any."""
    return next((i for i in result.intents if i.kind is IntentKind.PUMP_POWER), None)


def switched_off(run: Run, room: float = 23.4) -> None:
    """Bring ``run`` into ovenbird's own off episode for the wood stove (pump reports off)."""
    first = run.step(room)
    assert power_intent(first) == CommandIntent(IntentKind.PUMP_POWER, 0, ReasonCode.STOVE)
    run.step(room, 0)
    assert run.state.power_off_seen


STOVE_RULE = PowerConfig(stove=True)


def test_panel_off_refuses_without_intents_and_holds_the_integrator() -> None:
    """A pump switched off at the panel turns the whole system off; power-on resumes."""
    run = Run(config(), OvenbirdState(integral_k=1.25))
    run.steps(3, 20.0, override=None)
    before = run.state.integral_k
    off = run.steps(30, 19.0, 0, override=None)
    assert all(r.decision.ladder is LadderLevel.REFUSE for r in off)
    assert all(r.decision.reason is ReasonCode.PUMP_OFF_PANEL for r in off)
    assert all(r.intents == () for r in off)
    assert run.state.integral_k == before
    record = off[-1].decision
    assert record.controller_state["pump_power"] == "off_panel"
    assert record.controller_state["frozen_by"] == "pump_off_panel"
    assert any(ref.signal == HeishaSignal.HEATPUMP_STATE for ref in record.inputs_used)
    assert "switched off at the panel" in record.note
    back = run.step(19.0, 1, override=None)
    assert back.decision.ladder is not LadderLevel.REFUSE
    assert run.state.power_panel_off is False
    assert not run.state.power_tracked


def test_pump_on_without_the_rule_records_what_it_did_before() -> None:
    """A pump reporting on, or nothing, adds no reference, state key or note."""
    with_state = Run(config()).step(21.0, 1, override=None).decision
    without = Run(config()).step(21.0, None, override=None).decision
    assert with_state.controller_state == without.controller_state
    assert with_state.note == without.note
    assert [r.signal for r in with_state.inputs_used] == [r.signal for r in without.inputs_used]
    assert "pump_power" not in with_state.controller_state
    assert not any(k.startswith("power_") for k in with_state.controller_state)


def test_panel_off_holds_the_stove_detection() -> None:
    """While the panel has the pump off the wood-stove state does not move."""
    run = Run(config())
    run.step(23.0)
    assert run.state.stove_active
    held = run.state
    run.steps(20, 25.0, 0, override=None)
    assert run.state.stove_source == held.stove_source
    assert run.state.stove_since == held.stove_since
    assert run.state.stove_high_c == held.stove_high_c


def test_stove_switches_the_pump_off_and_on_again() -> None:
    """Off at or above 23 °C during an episode, on again below 22.5 °C after the minimum off."""
    run = Run(config(STOVE_RULE))
    below = run.step(22.9)
    assert power_intent(below) is None
    assert below.decision.controller_state["power_off_c"] == 23.0
    off = run.step(23.0)
    assert power_intent(off) == CommandIntent(IntentKind.PUMP_POWER, 0, ReasonCode.STOVE)
    assert run.state.power_owner is PowerCause.STOVE
    assert run.state.power_sent
    assert "switching the pump off for the wood stove" in off.decision.note
    own = run.step(23.2, 0)
    assert own.decision.ladder is not LadderLevel.REFUSE
    assert own.decision.controller_state["pump_power"] == "off_ovenbird"
    assert "pump_off" in str(own.decision.controller_state["frozen_by"])
    assert power_intent(own) == CommandIntent(IntentKind.PUMP_POWER, 0, ReasonCode.STOVE)
    waiting = run.steps(18, 22.4, 0)
    assert all(power_intent(r) == off.intents[-1] for r in waiting)
    assert "minimum off time" in waiting[-1].decision.note
    on = run.step(22.4, 0)
    assert power_intent(on) == CommandIntent(IntentKind.PUMP_POWER, 1, ReasonCode.PUMP_POWER_ON)
    assert run.state.power_on_wanted
    assert run.step(22.4, 0).intents[-1].value == 1
    done = run.step(22.4, 1)
    assert power_intent(done) is None
    assert run.state.power_owner is None
    assert not run.state.power_on_wanted
    assert run.state.power_on_at == pytest.approx(done.decision.at.monotonic)


def test_minimum_on_time_delays_the_next_switch_off() -> None:
    """After the pump came on, ovenbird waits ``min_on_s`` before switching it off again."""
    run = Run(config(PowerConfig(stove=True, min_off_s=0.0, min_on_s=600.0)))
    switched_off(run)
    run.step(22.0, 0)
    run.step(22.0, 1)
    assert run.state.power_owner is None
    early = run.steps(9, 23.5, 1)
    assert all(power_intent(r) is None for r in early)
    assert "less than 10 min" in early[0].decision.note
    assert power_intent(run.step(23.5, 1)) is not None


def test_relative_thresholds_follow_the_room_target() -> None:
    """Relative mode: off at target + 2 K, on below target + 1.5 K; a boost moves both."""
    rule = PowerConfig(stove=True, mode=PowerMode.RELATIVE, min_off_s=0.0)
    run = Run(config(rule))
    plain = run.step(22.9)
    assert plain.decision.controller_state["power_off_c"] == 23.0
    assert plain.decision.controller_state["power_on_c"] == 22.5
    boost = Override(OverrideKind.ROOM_TARGET, 1.0)
    held = run.step(23.5, room_override=boost)
    assert held.decision.controller_state["power_off_c"] == 24.0
    assert power_intent(held) is None
    assert power_intent(run.step(24.0, room_override=boost)) is not None


def test_absolute_thresholds_ignore_the_room_target() -> None:
    """Absolute mode keeps 23 / 22.5 °C whatever the target."""
    run = Run(config(STOVE_RULE))
    boost = Override(OverrideKind.ROOM_TARGET, 1.0)
    result = run.step(23.0, room_override=boost)
    assert result.decision.controller_state["power_off_c"] == 23.0
    assert power_intent(result) is not None


def test_wall_on_during_the_episode_wins_until_it_ends() -> None:
    """The panel switches the pump on: ovenbird leaves it on until the episode ends."""
    run = Run(config(STOVE_RULE))
    switched_off(run)
    wall = run.step(23.5, 1)
    assert run.state.power_wall_override
    assert power_intent(wall) is None
    assert "switched on at the panel" in wall.decision.note
    assert all(power_intent(r) is None for r in run.steps(40, 23.5, 1))
    run.step(23.5, 1, override=Override(OverrideKind.STOVE, 0.0))
    assert run.state.power_owner is None
    assert not run.state.power_wall_override


def test_wall_off_after_a_wall_on_is_the_panel_again() -> None:
    """After a wall override, an off at the wall refuses control (the panel's off)."""
    run = Run(config(STOVE_RULE))
    switched_off(run)
    run.step(23.5, 1)
    off = run.step(23.5, 0)
    assert off.decision.reason is ReasonCode.PUMP_OFF_PANEL
    assert off.intents == ()


def test_panel_off_before_ovenbird_never_starts_a_power_episode() -> None:
    """An off at the panel before the stove asks for it: no stove power intent, no claim."""
    run = Run(config(STOVE_RULE))
    results = run.steps(5, 23.5, 0)
    assert all(r.decision.reason is ReasonCode.PUMP_OFF_PANEL for r in results)
    assert run.state.power_owner is None
    back = run.step(23.5, 1)
    assert run.state.power_on_at == pytest.approx(back.decision.at.monotonic)
    assert power_intent(back) is None


def test_shadow_records_would_switch_but_never_claims_the_off() -> None:
    """Shadow decides as auto, but a pump that goes off then is the panel's."""
    run = Run(config(STOVE_RULE))
    would = run.step(23.5, mode=Mode.SHADOW)
    assert power_intent(would) is not None
    assert "would switch the pump off (shadow)" in would.decision.note
    assert run.state.power_owner is PowerCause.STOVE
    assert not run.state.power_sent
    off = run.step(23.5, 0, mode=Mode.SHADOW)
    assert off.decision.reason is ReasonCode.PUMP_OFF_PANEL


def test_shadow_episode_ends_with_would_switch_on() -> None:
    """A shadow episode ends with a recorded "would switch on" and no ownership left."""
    run = Run(config(PowerConfig(stove=True, min_off_s=0.0)))
    run.step(23.5, mode=Mode.SHADOW)
    end = run.step(22.0, mode=Mode.SHADOW)
    assert power_intent(end) == CommandIntent(IntentKind.PUMP_POWER, 1, ReasonCode.PUMP_POWER_ON)
    assert "would switch the pump on again (shadow)" in end.decision.note
    assert run.state.power_owner is None


@pytest.mark.parametrize("mode", [Mode.OFF, Mode.SHADOW])
def test_off_or_shadow_leaves_a_pump_ovenbird_switched_off_off(mode: Mode) -> None:
    """Off and shadow (pause) issue no power intent that goes out; the ownership is kept."""
    run = Run(config(PowerConfig(stove=True, min_off_s=0.0)))
    switched_off(run)
    result = run.step(22.0, 0, mode=mode)
    assert run.state.power_owner is PowerCause.STOVE
    if mode is Mode.OFF:
        assert result.intents == ()
        assert result.decision.reason is ReasonCode.MODE_OFF
    else:
        assert result.decision.ladder is not LadderLevel.REFUSE
        assert "would switch the pump on again (shadow)" in result.decision.note
    resumed = run.step(22.0, 0)
    assert power_intent(resumed) == CommandIntent(
        IntentKind.PUMP_POWER, 1, ReasonCode.PUMP_POWER_ON
    )


def test_room_losing_trust_switches_the_pump_on() -> None:
    """A stale room value ends the stove power-off (after the minimum off time)."""
    run = Run(config(PowerConfig(stove=True, min_off_s=0.0)))
    switched_off(run)
    result = run.step(23.5, 0, stale=frozenset({"ha/sensor.living_room_temperature"}))
    assert power_intent(result) == CommandIntent(IntentKind.PUMP_POWER, 1, ReasonCode.PUMP_POWER_ON)
    assert "not trusted" in result.decision.note


def test_summer_switches_the_pump_off_without_a_room_value() -> None:
    """The summer cause needs no room value; the end of summer switches the pump on."""
    summer = SummerConfig()
    state = OvenbirdState(
        summer_mean_c=20.0, summer_mean_at=-60.0, summer_mean_from=-200_000.0, summer_active=True
    )
    run = Run(config(PowerConfig(summer=True, min_off_s=0.0), summer=summer), state)
    off = run.step(None, override=None, outside=25.0)
    assert power_intent(off) == CommandIntent(IntentKind.PUMP_POWER, 0, ReasonCode.SUMMER)
    run.step(None, 0, override=None, outside=25.0)
    assert run.state.power_owner is PowerCause.SUMMER
    assert run.state.power_off_seen
    run.state = replace(run.state, summer_mean_c=10.0, summer_active=False)
    on = run.step(None, 0, override=None, outside=5.0)
    assert power_intent(on) == CommandIntent(IntentKind.PUMP_POWER, 1, ReasonCode.PUMP_POWER_ON)
    assert "summer switch ended" in on.decision.note


def test_no_switch_off_while_defrosting_hot_water_or_unknown() -> None:
    """A defrost, a hot-water run or an unknown power state postpone the switch-off."""
    plants: tuple[dict[str, Any], ...] = ({"defrost": 1}, {"valve": 1})
    for plant in plants:
        run = Run(config(STOVE_RULE))
        result = run.step(23.5, 1, **plant)
        assert power_intent(result) is None
        assert "not yet" in result.decision.note
    run = Run(config(STOVE_RULE))
    assert power_intent(run.step(23.5, None)) is None


def test_a_configuration_without_the_rule_switches_on_at_once() -> None:
    """Removing the rule during ovenbird's off episode switches the pump on without waiting."""
    run = Run(config(STOVE_RULE))
    switched_off(run)
    run.ctrl = OvenbirdController(config(None))
    result = run.step(23.5, 0)
    assert power_intent(result) == CommandIntent(IntentKind.PUMP_POWER, 1, ReasonCode.PUMP_POWER_ON)
    assert "no longer configured" in result.decision.note


def test_manual_mode_switches_on_at_once() -> None:
    """Manual mode ends ovenbird's off episode at once."""
    run = Run(config(STOVE_RULE))
    switched_off(run)
    result = run.step(23.5, 0, mode=Mode.MANUAL, override=Override(OverrideKind.SETPOINT, 30.0))
    assert power_intent(result) == CommandIntent(IntentKind.PUMP_POWER, 1, ReasonCode.PUMP_POWER_ON)


def test_a_hold_repeats_the_power_intent() -> None:
    """Missing inputs hold: the off intent of ovenbird's episode is repeated."""
    run = Run(config(STOVE_RULE))
    switched_off(run)
    held = run.step(23.5, 0, outlet=None)
    assert held.decision.ladder is LadderLevel.HOLD
    assert power_intent(held) == CommandIntent(IntentKind.PUMP_POWER, 0, ReasonCode.STOVE)
    assert held_intent(OvenbirdState()) is None


def test_the_ownership_survives_the_flat_form() -> None:
    """The flat state (decision record, restart) keeps who switched the pump off."""
    run = Run(config(STOVE_RULE))
    switched_off(run)
    restored = state_from_flat(run.state.as_flat())
    assert restored.power_owner is PowerCause.STOVE
    assert restored.power_sent
    assert restored.power_off_seen
    assert restored.power_off_at == run.state.power_off_at
    after = Run(config(STOVE_RULE), restored)
    after.t = run.t
    assert after.step(23.5, 0).decision.ladder is not LadderLevel.REFUSE


def test_replay_rebuilds_the_power_state() -> None:
    """An open-loop replay of a panel-off tick refuses again."""
    run = Run(config())
    record = run.step(20.0, 0, override=None).decision
    inputs = replay_inputs(record, room_signal=None)
    assert inputs.actual.heatpump_state is not None
    assert inputs.actual.heatpump_state.value == 0
    again = OvenbirdController(config()).step(OvenbirdState(), inputs)
    assert again.decision.reason is ReasonCode.PUMP_OFF_PANEL


def test_power_config_validates_its_thresholds() -> None:
    """The on threshold must lie below the off threshold in both modes."""
    with pytest.raises(ValueError, match="power-on temperature"):
        PowerConfig(off_c=22.0, on_c=22.0)
    with pytest.raises(ValueError, match="power-on margin"):
        PowerConfig(off_k=1.0, on_k=1.5)
    assert PowerConfig(mode="relative").mode is PowerMode.RELATIVE  # type: ignore[arg-type]
    assert PumpPower.OFF_PANEL.value == "off_panel"
