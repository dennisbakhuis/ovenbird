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
    PowerCommand,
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
from ovenbird_core.control.power import CAUSE_REASON, held_intent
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
    """Step a controller once a minute through pump power states and room values.

    Without an explicit ``command`` the run plays a perfect command adapter: a
    switch-off the controller asks for in ``auto`` is published at once and verified
    as soon as the pump reports off.
    """

    def __init__(self, cfg: OvenbirdConfig, state: OvenbirdState | None = None) -> None:
        """Start a run of a controller with ``cfg`` from ``state`` at time zero."""
        self.ctrl = OvenbirdController(cfg)
        self.state = state or self.ctrl.initial_state()
        self.t = 0.0
        self.command = PowerCommand.NONE

    def step(
        self,
        room: float | None = 21.0,
        pump: int | None = 1,
        *,
        mode: Mode = Mode.AUTO,
        override: Override | None = STOVE_ON,
        room_override: Override | None = None,
        command: PowerCommand | None = None,
        **plant: Any,
    ) -> StepResult[OvenbirdState]:
        """Step once with the pump reporting ``pump`` and the room at ``room``, then a minute on."""
        if command is None:
            if self.command is PowerCommand.SENT and pump == 0:
                self.command = PowerCommand.VERIFIED
        else:
            self.command = command
        view = PlantView(room=room, heatpump_state=pump, **plant)
        inputs = synthetic_inputs(
            Instant.from_unix(T0 + self.t),
            view,
            mode=mode,
            override=override,
            room_override=room_override,
        )
        inputs = replace(inputs, power_command=self.command)
        result = self.ctrl.step(self.state, inputs)
        self.state = result.state
        self.t += MINUTE
        self._adapter(result, mode, explicit=command is not None)
        return result

    def _adapter(self, result: StepResult[OvenbirdState], mode: Mode, *, explicit: bool) -> None:
        """Follow the switch-off command as a perfect adapter would (unless given explicitly)."""
        state = result.state
        if state.power_owner is None or not state.power_sent:
            self.command = PowerCommand.NONE
            return
        asked = power_intent(result) == CommandIntent(
            IntentKind.PUMP_POWER, 0, CAUSE_REASON[state.power_owner]
        )
        if not explicit and asked and mode is Mode.AUTO and self.command is PowerCommand.NONE:
            self.command = PowerCommand.SENT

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
    assert "asking the pump off for the wood stove" in off.decision.note
    own = run.step(23.2, 0)
    assert own.decision.ladder is not LadderLevel.REFUSE
    assert own.decision.controller_state["pump_power"] == "off_ovenbird"
    assert "pump_off" in str(own.decision.controller_state["frozen_by"])
    assert power_intent(own) == CommandIntent(IntentKind.PUMP_POWER, 0, ReasonCode.STOVE)
    assert run.state.power_verified
    assert run.state.power_off_at == pytest.approx(own.decision.at.monotonic)
    waiting = run.steps(19, 22.4, 0)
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
    assert held_intent(OvenbirdState(), STOVE_RULE) is None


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


def power_intents(results: list[StepResult[OvenbirdState]]) -> list[int]:
    """Return the values of every pump power intent of ``results``."""
    return [i.value for r in results for i in r.intents if i.kind is IntentKind.PUMP_POWER]


@pytest.mark.parametrize("command", [PowerCommand.NONE, PowerCommand.QUEUED])
def test_a_wall_off_before_the_switch_off_went_out_is_the_panels(command: PowerCommand) -> None:
    """Asked off but nothing published (a hold, the queue): a pump that goes off is the panel's.

    ovenbird drops its request and never switches the pump on, not after the stove
    episode either.
    """
    run = Run(config(PowerConfig(stove=True, min_off_s=0.0)))
    asked = run.step(23.5, command=command)
    assert power_intent(asked) == CommandIntent(IntentKind.PUMP_POWER, 0, ReasonCode.STOVE)
    assert not run.state.power_verified
    wall = run.steps(5, 23.5, 0, command=command)
    assert all(r.decision.reason is ReasonCode.PUMP_OFF_PANEL for r in wall)
    assert all(r.intents == () for r in wall)
    assert wall[-1].decision.controller_state["pump_power"] == "off_panel"
    assert run.state.power_owner is None
    assert run.state.power_panel_off
    after = run.steps(30, 21.0, 0, override=Override(OverrideKind.STOVE, 0.0))
    assert power_intents(after) == []
    back = run.step(21.0, 1, override=None)
    assert back.decision.ladder is not LadderLevel.REFUSE
    assert power_intent(back) is None


def test_the_off_becomes_ovenbirds_only_once_verified() -> None:
    """In flight, an off counts as ovenbird's pending; the verification claims it."""
    run = Run(config(STOVE_RULE))
    asked = run.step(23.5, command=PowerCommand.NONE)
    assert "asking the pump off for the wood stove" in asked.decision.note
    unsent = run.step(23.5, command=PowerCommand.NONE)
    assert "nothing sent yet" in unsent.decision.note
    queued = run.step(23.5, command=PowerCommand.QUEUED)
    assert "waits in the queue" in queued.decision.note
    sent = run.step(23.5, command=PowerCommand.SENT)
    assert "sent, waiting for the pump to confirm" in sent.decision.note
    pending = run.step(23.5, 0, command=PowerCommand.SENT)
    assert pending.decision.ladder is not LadderLevel.REFUSE
    assert pending.decision.controller_state["pump_power"] == "off_ovenbird"
    assert pending.decision.controller_state["power_command"] == "sent"
    assert not run.state.power_verified
    verified = run.step(23.5, 0, command=PowerCommand.VERIFIED)
    assert run.state.power_verified
    assert run.state.power_off_at == pytest.approx(verified.decision.at.monotonic)
    assert "off by ovenbird for the wood stove" in verified.decision.note
    restored = state_from_flat(run.state.as_flat())
    assert restored.power_verified


def test_a_dropped_switch_off_claims_nothing_and_is_asked_again() -> None:
    """A switch-off that was sent and then dropped or failed leaves no claim."""
    run = Run(config(STOVE_RULE))
    run.step(23.5, command=PowerCommand.SENT)
    lost = run.step(23.5, 1, command=PowerCommand.NONE)
    assert power_intent(lost) == CommandIntent(IntentKind.PUMP_POWER, 0, ReasonCode.STOVE)
    assert not run.state.power_verified
    wall = run.step(23.5, 0, command=PowerCommand.NONE)
    assert wall.decision.reason is ReasonCode.PUMP_OFF_PANEL
    assert run.state.power_owner is None


def test_an_episode_that_ends_before_the_verification_switches_nothing_on() -> None:
    """The stove ends while the switch-off is queued: the request is dropped, no switch-on."""
    run = Run(config(PowerConfig(stove=True, min_off_s=0.0)))
    run.step(23.5, command=PowerCommand.QUEUED)
    end = run.step(21.0, command=PowerCommand.QUEUED, override=Override(OverrideKind.STOVE, 0.0))
    assert power_intent(end) is None
    assert "no longer asks the pump off" in end.decision.note
    assert run.state.power_owner is None


def test_an_episode_end_waits_for_a_switch_off_in_flight() -> None:
    """Ended while the switch-off is in flight: wait; once verified, switch on as usual."""
    run = Run(config(PowerConfig(stove=True, min_off_s=0.0)))
    stop = Override(OverrideKind.STOVE, 0.0)
    run.step(23.5, command=PowerCommand.SENT)
    wait = run.step(21.0, command=PowerCommand.SENT, override=stop)
    assert power_intent(wait) is None
    assert "in flight, waiting for its outcome" in wait.decision.note
    assert run.state.power_owner is PowerCause.STOVE
    on = run.step(21.0, 0, command=PowerCommand.VERIFIED, override=stop)
    assert power_intent(on) == CommandIntent(IntentKind.PUMP_POWER, 1, ReasonCode.PUMP_POWER_ON)


def test_a_hold_repeats_a_switch_on_only_after_a_verified_off() -> None:
    """``held_intent`` never asks the pump on for an off ovenbird has not verified."""
    asked_on = OvenbirdState(power_owner=PowerCause.STOVE, power_sent=True, power_on_wanted=True)
    assert held_intent(asked_on, None) is None
    verified = replace(asked_on, power_verified=True)
    assert held_intent(verified, None) == CommandIntent(
        IntentKind.PUMP_POWER, 1, ReasonCode.PUMP_POWER_ON
    )


def test_a_wall_on_wins_through_a_room_dip_and_a_lost_room() -> None:
    """The wall override ends only with the stove episode, not on the room's threshold or trust."""
    run = Run(config(PowerConfig(stove=True, min_off_s=0.0, min_on_s=0.0)))
    switched_off(run)
    run.step(23.5, 1)
    assert run.state.power_wall_override
    dip = run.steps(3, 22.0, 1)
    lost = run.steps(3, 23.5, 1, stale=frozenset({"ha/sensor.living_room_temperature"}))
    hot = run.steps(30, 23.5, 1)
    assert power_intents([*dip, *lost, *hot]) == []
    assert run.state.power_wall_override
    assert run.state.power_owner is PowerCause.STOVE
    run.step(21.0, 1, override=Override(OverrideKind.STOVE, 0.0))
    assert run.state.power_owner is None
    assert not run.state.power_wall_override


def test_a_wall_on_wins_through_manual_mode() -> None:
    """Manual mode in between does not end the wall override of the stove episode."""
    run = Run(config(PowerConfig(stove=True, min_off_s=0.0, min_on_s=0.0)))
    switched_off(run)
    run.step(23.5, 1)
    run.step(23.5, 1, mode=Mode.MANUAL, override=Override(OverrideKind.SETPOINT, 30.0))
    assert run.state.power_wall_override
    assert power_intents(run.steps(5, 23.5, 1)) == []


def test_no_switch_off_inside_the_compressors_minimum_run() -> None:
    """A compressor that started minutes ago runs its minimum-run window before the switch-off."""
    cfg = config(PowerConfig(stove=True, min_on_s=0.0))
    run = Run(cfg)
    run.step(21.0, 1, override=None, compressor_hz=0)
    run.steps(2, 21.0, 1, override=None, compressor_hz=40)
    early = run.step(23.5, 1, compressor_hz=40)
    assert power_intent(early) is None
    assert "the compressor started less than 30 min ago" in early.decision.note
    window = run.steps(27, 23.5, 1, compressor_hz=40)
    assert power_intents(window) == []
    late = run.step(23.5, 1, compressor_hz=40)
    assert power_intent(late) == CommandIntent(IntentKind.PUMP_POWER, 0, ReasonCode.STOVE)


def test_a_stopped_compressor_may_be_switched_off_at_once() -> None:
    """A compressor that stopped is no reason to wait."""
    run = Run(config(PowerConfig(stove=True, min_on_s=0.0)))
    run.steps(2, 21.0, 1, override=None, compressor_hz=40)
    result = run.step(23.5, 1, compressor_hz=0)
    assert power_intent(result) == CommandIntent(IntentKind.PUMP_POWER, 0, ReasonCode.STOVE)


def summer_off(state: OvenbirdState) -> OvenbirdState:
    """Return ``state`` inside ovenbird's verified summer off, as a stale restart keeps it."""
    return replace(
        state,
        power_owner=PowerCause.SUMMER,
        power_sent=True,
        power_verified=True,
        power_off_seen=True,
        power_off_at=-7200.0,
    )


def test_a_reset_summer_mean_keeps_the_summer_off() -> None:
    """After a stale restart the young summer mean does not switch the pump on."""
    summer = SummerConfig()
    run = Run(config(PowerConfig(summer=True, min_off_s=0.0), summer=summer))
    run.state = summer_off(run.state)
    warming = run.steps(120, None, 0, override=None, outside=25.0)
    assert power_intents(warming) == [0] * 120
    assert run.state.power_owner is PowerCause.SUMMER
    assert not run.state.summer_active


def test_a_cold_young_summer_mean_ends_the_summer_off() -> None:
    """A young mean already below the summer switch's on threshold ends the off."""
    summer = SummerConfig()
    run = Run(config(PowerConfig(summer=True, min_off_s=0.0), summer=summer))
    run.state = summer_off(run.state)
    on = run.step(None, 0, override=None, outside=5.0)
    assert power_intent(on) == CommandIntent(IntentKind.PUMP_POWER, 1, ReasonCode.PUMP_POWER_ON)
    assert "summer switch ended" in on.decision.note


SUMMER_STATE = OvenbirdState(
    summer_mean_c=20.0, summer_mean_at=-60.0, summer_mean_from=-200_000.0, summer_active=True
)


def shadow_episode(cause: PowerCause) -> tuple[Run, dict[str, Any]]:
    """Open a "would switch off" episode for ``cause`` in shadow; return the run and its inputs."""
    if cause is PowerCause.STOVE:
        run = Run(config(PowerConfig(stove=True, min_on_s=0.0)))
        inputs: dict[str, Any] = {"room": 23.5}
    else:
        rule = PowerConfig(summer=True, min_on_s=0.0)
        run = Run(config(rule, summer=SummerConfig()), SUMMER_STATE)
        inputs = {"room": None, "override": None, "outside": 25.0}
    would = run.step(mode=Mode.SHADOW, compressor_hz=0, **inputs)
    assert "would switch the pump off" in would.decision.note
    assert run.state.power_owner is cause
    assert not run.state.power_sent
    return run, inputs


@pytest.mark.parametrize("cause", [PowerCause.STOVE, PowerCause.SUMMER])
def test_a_shadow_episode_handed_to_auto_waits_for_the_compressors_minimum_run(
    cause: PowerCause,
) -> None:
    """Shadow to auto while the compressor just started: no switch-off inside its minimum run."""
    run, inputs = shadow_episode(cause)
    run.steps(2, mode=Mode.SHADOW, compressor_hz=40, **inputs)
    handed = run.step(compressor_hz=40, **inputs)
    assert power_intent(handed) is None
    assert "asks the pump off, but not yet: the compressor started less than" in (
        handed.decision.note
    )
    assert run.state.power_owner is cause
    assert not run.state.power_sent
    window = run.steps(27, compressor_hz=40, **inputs)
    assert power_intents(window) == []
    late = run.step(compressor_hz=40, **inputs)
    assert power_intent(late) == CommandIntent(IntentKind.PUMP_POWER, 0, CAUSE_REASON[cause])
    assert run.state.power_sent


@pytest.mark.parametrize("plant", [{"defrost": 1}, {"valve": 1}])
def test_a_shadow_episode_handed_to_auto_waits_for_a_defrost_or_hot_water(
    plant: dict[str, Any],
) -> None:
    """Resumed (or handed to auto) during a defrost or a hot-water run: the switch-off waits."""
    run, inputs = shadow_episode(PowerCause.STOVE)
    handed = run.step(**inputs, **plant)
    assert power_intent(handed) is None
    assert "not yet" in handed.decision.note
    assert not run.state.power_sent
    after = run.step(**inputs)
    assert power_intent(after) == CommandIntent(IntentKind.PUMP_POWER, 0, ReasonCode.STOVE)


def test_a_shadow_episode_handed_to_auto_waits_for_the_minimum_on_time() -> None:
    """An episode opened in shadow still honours the pump's minimum on time once sending."""
    run = Run(config(PowerConfig(stove=True, min_on_s=1800.0)))
    run.state = replace(run.state, power_owner=PowerCause.STOVE, power_on_at=T0 - 600.0)
    handed = run.step(23.5)
    assert power_intent(handed) is None
    assert "it has been on for less than 30 min" in handed.decision.note
    run.t = 1200.0
    assert power_intent(run.step(23.5)) == CommandIntent(IntentKind.PUMP_POWER, 0, ReasonCode.STOVE)


def test_a_shadow_episode_that_ends_while_waiting_switches_nothing() -> None:
    """The cause ends while the handed-over switch-off waits: dropped, nothing on."""
    run, inputs = shadow_episode(PowerCause.STOVE)
    run.step(compressor_hz=40, **inputs)
    end = run.step(21.0, compressor_hz=40, override=Override(OverrideKind.STOVE, 0.0))
    assert power_intent(end) is None
    assert run.state.power_owner is None


def test_a_hold_emits_nothing_for_a_cause_no_longer_allowed() -> None:
    """Holding after the cause was switched off repeats no off; the next tick switches on."""
    run = Run(config(STOVE_RULE))
    switched_off(run)
    run.ctrl = OvenbirdController(config(PowerConfig(summer=True)))
    held = run.step(23.5, 0, outlet=None)
    assert held.decision.ladder is LadderLevel.HOLD
    assert power_intent(held) is None
    assert run.state.power_owner is PowerCause.STOVE
    on = run.step(23.5, 0)
    assert power_intent(on) == CommandIntent(IntentKind.PUMP_POWER, 1, ReasonCode.PUMP_POWER_ON)
    assert "no longer configured" in on.decision.note


def test_held_intent_follows_the_configured_causes() -> None:
    """``held_intent`` repeats the off only while the rule still allows the owning cause."""
    off = OvenbirdState(power_owner=PowerCause.SCHEDULE, power_sent=True, power_verified=True)
    asked = CommandIntent(IntentKind.PUMP_POWER, 0, ReasonCode.SCHEDULE)
    assert held_intent(off, PowerConfig(schedule=True)) == asked
    assert held_intent(off, PowerConfig(stove=True)) is None
    assert held_intent(off, None) is None
    on = replace(off, power_on_wanted=True)
    assert held_intent(on, None) == CommandIntent(
        IntentKind.PUMP_POWER, 1, ReasonCode.PUMP_POWER_ON
    )


def test_held_intent_repeats_only_a_sent_switch_off() -> None:
    """``held_intent`` repeats a switch-off only after ovenbird asked it in a sending mode."""
    would = OvenbirdState(power_owner=PowerCause.STOVE)
    assert held_intent(would, STOVE_RULE) is None
    sent = replace(would, power_sent=True)
    assert held_intent(sent, STOVE_RULE) == CommandIntent(
        IntentKind.PUMP_POWER, 0, ReasonCode.STOVE
    )


@pytest.mark.parametrize("cause", [PowerCause.STOVE, PowerCause.SUMMER])
def test_a_shadow_episode_handed_to_auto_while_holding_sends_nothing(cause: PowerCause) -> None:
    """Shadow to auto on a holding tick: no switch-off; the next controlled tick checks first."""
    run, inputs = shadow_episode(cause)
    held_shadow = run.step(mode=Mode.SHADOW, compressor_hz=40, outlet=None, **inputs)
    assert held_shadow.decision.ladder is LadderLevel.HOLD
    assert power_intent(held_shadow) is None
    held = run.step(compressor_hz=40, outlet=None, **inputs)
    assert held.decision.ladder is LadderLevel.HOLD
    assert power_intent(held) is None
    assert run.state.power_owner is cause
    assert not run.state.power_sent
    assert not run.state.power_panel_off
    handed = run.step(compressor_hz=40, **inputs)
    assert handed.decision.ladder is not LadderLevel.REFUSE
    assert power_intent(handed) is None
    assert "asks the pump off, but not yet: the compressor started less than" in (
        handed.decision.note
    )
    assert not run.state.power_panel_off
