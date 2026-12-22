"""The operator's pump settings in the command adapter: the second closed allowlist."""

from __future__ import annotations

from typing import Any

import pytest

from ovenbird.control.adapter import (
    OPERATOR_EXPIRY_S,
    AdapterConfig,
    CommandAdapter,
    CommandEvent,
    CommandStatus,
    RestoredAdapter,
    SettingRefusedError,
)
from ovenbird.control.alarms import AlarmBoard, AlarmCode
from ovenbird.control.guard import ModeHold, PublishGuard
from ovenbird.testing import FakeClock
from ovenbird_core import (
    PRO_SETTINGS,
    PUMP_ACTIONS,
    PUMP_SETTINGS,
    HeishaSignal,
    Instant,
    PumpAction,
    PumpSetting,
    SignalView,
    SourceKind,
)
from ovenbird_core.control import CommandIntent, IntentKind, Mode, ReasonCode

BASE = "panasonic_heat_pump"
ACTOR = "admin from 192.168.1.20"
BASIC = [setting for setting in PumpSetting if setting not in PRO_SETTINGS]


def guard(mode: Mode = Mode.AUTO, hold: ModeHold | None = None) -> PublishGuard:
    """Build a publish guard in the given mode and hold that permits publishing."""
    return PublishGuard(
        mode, True, "mosquitto", 1883, frozenset({"mosquitto"}), hold=hold or ModeHold()
    )


class Pump:
    """Fake heat pump holding reported setting values with observation times."""

    def __init__(self, clock: FakeClock) -> None:
        """Start with healthy default values, all observed now and none stale."""
        self.clock = clock
        self.values: dict[str, int | str] = {
            HeishaSignal.HEATING_MODE: 1,
            HeishaSignal.OPERATING_MODE_STATE: 0,
            HeishaSignal.Z1_WATER_TARGET_TEMP: 30,
            HeishaSignal.MAX_PUMP_DUTY: 159,
            HeishaSignal.QUIET_MODE_LEVEL: 0,
            HeishaSignal.DEFROSTING_STATE: 0,
            HeishaSignal.THREEWAY_VALVE_STATE: 0,
            HeishaSignal.HEAT_DELTA: 5,
            HeishaSignal.PUMP_FLOWRATE_MODE: 0,
            HeishaSignal.HEATING_OFF_OUTDOOR_TEMP: 18,
            HeishaSignal.QUIET_MODE_PRIORITY: 0,
            HeishaSignal.POWERFUL_MODE_TIME: 0,
            HeishaSignal.HOLIDAY_MODE_STATE: 0,
            HeishaSignal.HEATER_ON_OUTDOOR_TEMP: -5,
            HeishaSignal.HEATER_DELAY_TIME: 20,
            HeishaSignal.HEATER_START_DELTA: -5,
            HeishaSignal.HEATER_STOP_DELTA: -2,
            HeishaSignal.COMPRESSOR_FREQ: 40,
            HeishaSignal.ERROR: "No error",
        }
        self.observed: dict[str, Instant] = dict.fromkeys(self.values, clock())
        self.stale: set[str] = set()

    def report(self, signal: str, value: int | str) -> None:
        """Report a new value for the signal half a second later."""
        self.clock.advance(0.5)
        self.values[signal] = value
        self.observed[signal] = self.clock()

    def read(self, signal: str) -> SignalView | None:
        """Return a view of the signal, stale if marked so, or None if unreported."""
        if signal not in self.values:
            return None
        return SignalView(
            signal=signal,
            value=self.values[signal],
            unit=None,
            source=SourceKind.HEISHAMON,
            observed=self.observed[signal],
            age=1.0,
            max_age=330.0,
            fresh=signal not in self.stale,
            retained=False,
            source_timestamp=None,
        )


class Rig:
    """Command adapter on a fake pump, clock and alarm board with a journal of events."""

    def __init__(self, publish: PublishGuard | None = None, **overrides: Any) -> None:
        """Build the adapter with test limits, overriding the config values given."""
        values: dict[str, Any] = {
            "base": BASE,
            "setpoint_register": "setcurves_target_high",
            "setpoint_range": (20, 40),
            "pump_duty_range": (80, 200),
            "max_retries": 2,
            "daily_budget": 50,
            "hold_s": 600.0,
        }
        values.update(overrides)
        self.clock = FakeClock()
        self.pump = Pump(self.clock)
        self.alarms = AlarmBoard()
        self.events: list[CommandEvent] = []
        self.adapter = CommandAdapter(
            AdapterConfig(**values),
            publish or guard(),
            self.alarms,
            journal=self.events.append,
        )

    def request(
        self, setting: PumpSetting, value: Any, expect: Any = None, actor: str = ACTOR
    ) -> CommandEvent:
        """Request an operator write, defaulting the expected value to the reported one."""
        current = self.pump.values.get(PUMP_SETTINGS[setting].signal)
        return self.adapter.request_setting(
            setting,
            value,
            current if expect is None else expect,
            actor,
            self.clock(),
            self.pump.read,
        )

    def tick(self, advance: float = 0.0) -> Any:
        """Advance the clock, tick the adapter and mark any command as published."""
        self.clock.advance(advance)
        command = self.adapter.tick(self.clock(), self.pump.read)
        if command is not None:
            self.adapter.published(command, self.clock())
        return command

    def refusal(self, setting: PumpSetting, value: Any, expect: Any = None) -> SettingRefusedError:
        """Request a write that must be refused and return the refusal."""
        with pytest.raises(SettingRefusedError) as caught:
            self.request(setting, value, expect)
        return caught.value


def test_the_second_allowlist_is_three_settings_without_pro_mode() -> None:
    """Without pro mode the operator allowlist holds three settings, their clamps and payloads."""
    config = AdapterConfig(BASE, "setcurves_target_high", (20, 40), (80, 200))
    assert config.setting_topics() - config.pro_topics() == {
        f"{BASE}/commands/SetFloorHeatDelta",
        f"{BASE}/commands/SetPumpFlowrateMode",
        f"{BASE}/commands/SetHeatingOffOutdoorTemp",
    }
    assert BASIC == [
        PumpSetting.HEAT_DELTA,
        PumpSetting.PUMP_FLOWRATE_MODE,
        PumpSetting.HEATING_OFF_OUTDOOR,
    ]
    assert not config.pro
    assert config.clamp_range(PumpSetting.HEAT_DELTA) == (3, 10)
    assert config.clamp_range(PumpSetting.PUMP_FLOWRATE_MODE) == (0, 1)
    assert config.clamp_range(PumpSetting.HEATING_OFF_OUTDOOR) == (10, 35)
    assert config.payload(PumpSetting.HEAT_DELTA, 4) == "4"


@pytest.mark.parametrize("setting", BASIC)
def test_each_setting_is_written_and_verified(setting: PumpSetting) -> None:
    """Each setting is queued, sent and verified, journalled and counted against the budget."""
    rig = Rig()
    spec = PUMP_SETTINGS[setting]
    current = rig.pump.values[spec.signal]
    value = spec.high if current != spec.high else spec.low
    queued = rig.request(setting, value)
    assert queued.status is CommandStatus.QUEUED
    assert queued.detail.startswith(f"operator: {ACTOR}: ")
    command = rig.tick()
    assert command.kind is setting
    assert command.topic == f"{BASE}/commands/{spec.command}"
    assert command.payload == str(value)
    rig.pump.report(spec.signal, value)
    rig.tick(1.0)
    statuses = [event.status for event in rig.events]
    assert statuses == [CommandStatus.QUEUED, CommandStatus.SENT, CommandStatus.VERIFIED]
    assert all(event.detail.startswith(f"operator: {ACTOR}") for event in rig.events)
    write = rig.adapter.operator_writes[setting]
    assert (write.from_value, write.to, write.status) == (current, value, CommandStatus.VERIFIED)
    assert write.to_json()["by"] == ACTOR
    assert rig.adapter.status()["budget"]["used"] == 1
    assert rig.alarms.active() == ()


@pytest.mark.parametrize(
    ("setting", "value", "code"),
    [
        (PumpSetting.HEAT_DELTA, 2, "out_of_range"),
        (PumpSetting.HEAT_DELTA, 11, "out_of_range"),
        (PumpSetting.HEAT_DELTA, 4.0, "not_an_integer"),
        (PumpSetting.HEAT_DELTA, "4", "not_an_integer"),
        (PumpSetting.HEAT_DELTA, True, "not_an_integer"),
        (PumpSetting.PUMP_FLOWRATE_MODE, 2, "out_of_range"),
        (PumpSetting.PUMP_FLOWRATE_MODE, -1, "out_of_range"),
        (PumpSetting.HEATING_OFF_OUTDOOR, 9, "out_of_range"),
        (PumpSetting.HEATING_OFF_OUTDOOR, 36, "out_of_range"),
    ],
)
def test_values_are_refused_not_clamped(setting: PumpSetting, value: Any, code: str) -> None:
    """Out-of-range and non-integer values are refused with 422 instead of clamped."""
    rig = Rig()
    refused = rig.refusal(setting, value)
    assert (refused.status, refused.code) == (422, code)
    assert rig.events == []
    assert rig.tick() is None


def test_compare_and_set_on_the_reported_value() -> None:
    """A write needs the expected value to match the reported fresh value and to change it."""
    rig = Rig()
    refused = rig.refusal(PumpSetting.HEAT_DELTA, 4, expect=6)
    assert (refused.status, refused.code, refused.params) == (409, "value_changed", {"reported": 5})
    assert rig.refusal(PumpSetting.HEAT_DELTA, 5).code == "unchanged"
    assert rig.refusal(PumpSetting.HEAT_DELTA, 4, expect="5").code == "expect_required"
    rig.pump.stale.add(HeishaSignal.HEAT_DELTA)
    assert rig.refusal(PumpSetting.HEAT_DELTA, 4).code == "not_fresh"
    del rig.pump.values[HeishaSignal.PUMP_FLOWRATE_MODE]
    refused = rig.refusal(PumpSetting.PUMP_FLOWRATE_MODE, 1, expect=0)
    assert (refused.status, refused.code) == (409, "not_fresh")


@pytest.mark.parametrize(
    ("signal", "code"),
    [(HeishaSignal.DEFROSTING_STATE, "defrost"), (HeishaSignal.THREEWAY_VALVE_STATE, "dhw")],
)
def test_refused_during_a_defrost_or_a_dhw_run(signal: str, code: str) -> None:
    """Writes are refused during a defrost or a hot-water run, or when that state is unknown."""
    rig = Rig()
    rig.pump.report(signal, 1)
    refused = rig.refusal(PumpSetting.HEAT_DELTA, 4)
    assert (refused.status, refused.code) == (409, code)
    rig.pump.stale.add(signal)
    assert rig.refusal(PumpSetting.HEAT_DELTA, 4).code == "state_unknown"


def test_a_queued_write_is_dropped_when_a_defrost_starts() -> None:
    """A queued write is dropped when a defrost starts before it is sent."""
    rig = Rig()
    rig.request(PumpSetting.HEAT_DELTA, 4)
    rig.pump.report(HeishaSignal.DEFROSTING_STATE, 1)
    assert rig.tick() is None
    assert rig.events[-1].status is CommandStatus.DROPPED
    assert "defrost" in rig.events[-1].detail
    assert rig.adapter.operator_writes[PumpSetting.HEAT_DELTA].status is CommandStatus.DROPPED


@pytest.mark.parametrize(
    "publish",
    [guard(Mode.SHADOW), guard(Mode.AUTO, ModeHold(paused=True))],
    ids=["shadow", "paused"],
)
def test_refused_in_shadow(publish: PublishGuard) -> None:
    """Writes are refused with 409 when the guard is in shadow mode or paused."""
    rig = Rig(publish)
    refused = rig.refusal(PumpSetting.HEAT_DELTA, 4)
    assert (refused.status, refused.code) == (409, "not_publishing")


def test_refused_during_a_hold_and_a_safety_hold() -> None:
    """Writes are refused during a foreign-writer hold and a safety hold."""
    rig = Rig()
    rig.adapter.submit(
        [CommandIntent(IntentKind.WATER_SETPOINT, 31, ReasonCode.CURVE)], rig.clock()
    )
    rig.tick()
    rig.pump.report(HeishaSignal.Z1_WATER_TARGET_TEMP, 31)
    rig.tick(1.0)
    rig.pump.report(HeishaSignal.Z1_WATER_TARGET_TEMP, 35)
    rig.tick(1.0)
    assert rig.adapter.hold_reason == "foreign writer"
    refused = rig.refusal(PumpSetting.HEAT_DELTA, 4)
    assert (refused.status, refused.code) == (409, "hold")
    other = Rig()
    other.adapter.safety_update(frozenset({AlarmCode.LOW_FLOW}), other.clock())
    assert other.refusal(PumpSetting.HEAT_DELTA, 4).code == "hold"


def test_one_write_at_a_time() -> None:
    """A second write is refused while one is queued or in flight."""
    rig = Rig()
    rig.request(PumpSetting.HEAT_DELTA, 4)
    refused = rig.refusal(PumpSetting.PUMP_FLOWRATE_MODE, 1)
    assert (refused.status, refused.code) == (409, "in_flight")
    rig.tick()
    assert rig.refusal(PumpSetting.PUMP_FLOWRATE_MODE, 1).code == "in_flight"


def test_a_write_behind_ovenbird_s_own_command_waits_and_is_sent_once() -> None:
    """A write behind a queued command of ovenbird waits for it and is sent once."""
    rig = Rig()
    (own,) = rig.adapter.submit(
        [CommandIntent(IntentKind.WATER_SETPOINT, 31, ReasonCode.CURVE)], rig.clock()
    )
    assert own.status is CommandStatus.QUEUED
    assert rig.tick().kind is IntentKind.WATER_SETPOINT
    queued = rig.request(PumpSetting.HEAT_DELTA, 4)
    assert queued.status is CommandStatus.QUEUED
    assert rig.tick(1.0) is None
    rig.pump.report(HeishaSignal.Z1_WATER_TARGET_TEMP, 31)
    sent = rig.tick(7.0)
    assert sent is not None
    assert sent.kind is PumpSetting.HEAT_DELTA
    rig.pump.report(HeishaSignal.HEAT_DELTA, 4)
    for _ in range(5):
        assert rig.tick(7.0) is None
    statuses = [e.status for e in rig.events if e.kind is PumpSetting.HEAT_DELTA]
    assert statuses == [CommandStatus.QUEUED, CommandStatus.SENT, CommandStatus.VERIFIED]
    write = rig.adapter.operator_writes[PumpSetting.HEAT_DELTA]
    assert (write.to, write.status) == (4, CommandStatus.VERIFIED)


def test_a_failed_verification_alarms_without_holding_setpoint_control() -> None:
    """A write whose verification fails raises an alarm without holding setpoint control."""
    rig = Rig()
    rig.request(PumpSetting.HEAT_DELTA, 4)
    assert rig.tick() is not None
    for _ in range(2):
        assert rig.tick(29.0) is None
        assert rig.tick(1.0) is not None
    assert rig.tick(30.0) is None
    statuses = [event.status.value for event in rig.events]
    assert statuses.count("retry") == 2
    assert statuses[-1] == "failed"
    assert rig.alarms.is_active(AlarmCode.VERIFICATION_FAILED)
    assert "not supported by this model?" in rig.alarms.active()[0].message
    assert rig.adapter.hold_reason is None
    (queued,) = rig.adapter.submit(
        [CommandIntent(IntentKind.WATER_SETPOINT, 31, ReasonCode.CURVE)], rig.clock()
    )
    assert queued.status is CommandStatus.QUEUED
    assert rig.tick(7.0).kind is IntentKind.WATER_SETPOINT
    rig.pump.report(HeishaSignal.Z1_WATER_TARGET_TEMP, 31)
    rig.tick(1.0)
    assert rig.alarms.is_active(AlarmCode.VERIFICATION_FAILED)
    rig.pump.report(HeishaSignal.HEAT_DELTA, 4)
    rig.tick(1.0)
    assert not rig.alarms.is_active(AlarmCode.VERIFICATION_FAILED)


def _write(rig: Rig, setting: PumpSetting) -> None:
    """Write a new low value for the setting and verify it, leaving it counted."""
    spec = PUMP_SETTINGS[setting]
    current = rig.pump.values[spec.signal]
    value = spec.low if current != spec.low else spec.low + 1
    rig.request(setting, value)
    rig.tick(7.0)
    rig.pump.report(spec.signal, value)
    rig.tick(1.0)


def test_rate_limits_per_setting_and_per_day() -> None:
    """Writes are limited per setting and per day."""
    rig = Rig()
    for setting in BASIC:
        _write(rig, setting)
    refused = rig.refusal(PumpSetting.HEAT_DELTA, 9)
    assert (refused.status, refused.code) == (429, "rate_limited")
    assert 0 < refused.params["retry_after"] <= 600
    rig.clock.advance(600.0)
    for setting in BASIC:
        _write(rig, setting)
    rig.clock.advance(600.0)
    refused = rig.refusal(PumpSetting.HEAT_DELTA, 9)
    assert (refused.status, refused.code) == (429, "day_limit")
    rig.clock.advance(86_400.0)
    assert rig.request(PumpSetting.HEAT_DELTA, 9).status is CommandStatus.QUEUED


def test_the_write_budget_is_shared_and_counted() -> None:
    """The daily write budget counts operator writes and refuses beyond it."""
    rig = Rig(daily_budget=1)
    rig.request(PumpSetting.HEAT_DELTA, 4)
    rig.tick()
    rig.pump.report(HeishaSignal.HEAT_DELTA, 4)
    rig.tick(1.0)
    assert rig.adapter.status()["budget"]["used"] == 1
    rig.clock.advance(600.0)
    refused = rig.refusal(PumpSetting.HEAT_DELTA, 5)
    assert (refused.status, refused.code) == (429, "write_budget")


def test_restored_requests_keep_the_rate_limit() -> None:
    """Operator requests restored from the journal keep their rate limit."""
    rig = Rig()
    stamp = rig.clock().wall.timestamp()
    rig.adapter.restore(
        RestoredAdapter(operator_requests=((stamp - 60.0, PumpSetting.HEAT_DELTA),)), rig.clock()
    )
    assert rig.refusal(PumpSetting.HEAT_DELTA, 4).code == "rate_limited"
    assert rig.request(PumpSetting.PUMP_FLOWRATE_MODE, 1).status is CommandStatus.QUEUED


def test_a_remote_change_is_an_info_alarm_not_a_hold() -> None:
    """A change by someone else is an info alarm that clears later, not a hold."""
    rig = Rig()
    rig.tick()
    rig.pump.report(HeishaSignal.HEAT_DELTA, 7)
    rig.tick(1.0)
    assert rig.alarms.is_active(AlarmCode.PUMP_SETTING_CHANGED)
    assert "Heat_Delta changed from 5 to 7" in rig.alarms.active()[0].message
    assert rig.adapter.hold_reason is None
    rig.tick(86_400.0)
    assert not rig.alarms.is_active(AlarmCode.PUMP_SETTING_CHANGED)


def test_ovenbird_s_own_write_is_not_a_remote_change() -> None:
    """A verified write by ovenbird itself does not raise the remote-change alarm."""
    rig = Rig()
    rig.tick()
    rig.request(PumpSetting.HEAT_DELTA, 4)
    rig.tick()
    rig.pump.report(HeishaSignal.HEAT_DELTA, 4)
    rig.tick(1.0)
    rig.tick(60.0)
    assert not rig.alarms.is_active(AlarmCode.PUMP_SETTING_CHANGED)


def test_operator_commands_stay_out_of_the_arbiter_and_reconcile() -> None:
    """Operator commands do not appear in the arbiter's view or reconcile, only in the status."""
    rig = Rig()
    rig.request(PumpSetting.HEAT_DELTA, 4)
    view = rig.adapter.view()
    assert view.queued == {}
    assert rig.adapter.reconcile([], rig.clock()) == ()
    command = rig.tick()
    assert command.kind is PumpSetting.HEAT_DELTA
    assert rig.adapter.view().in_flight == {}
    assert rig.adapter.status()["in_flight"]["kind"] == "heat_delta"


def test_the_controller_cannot_write_a_pump_setting() -> None:
    """The controller cannot submit a pump setting as an intent."""
    rig = Rig()
    intent = CommandIntent(PumpSetting.HEAT_DELTA, 4, ReasonCode.CURVE)  # type: ignore[arg-type]
    (event,) = rig.adapter.submit([intent], rig.clock())
    assert event.status is CommandStatus.REFUSED
    assert "not an allowed setting" in event.detail


PRO = sorted(PRO_SETTINGS)


def pro_rig(**overrides: Any) -> Rig:
    """Build a rig with pro mode on."""
    return Rig(pro=True, **overrides)


def _other(setting: PumpSetting, current: int) -> int:
    """Return a value inside the clamp of ``setting`` that differs from ``current``."""
    spec = PUMP_SETTINGS[setting]
    return spec.high if current != spec.high else spec.low


def _act(rig: Rig, action: PumpAction) -> CommandEvent:
    """Request a one-shot action as the test operator."""
    return rig.adapter.request_action(action, ACTOR, rig.clock(), rig.pump.read)


def _act_refusal(rig: Rig, action: PumpAction) -> SettingRefusedError:
    """Request an action that must be refused and return the refusal."""
    with pytest.raises(SettingRefusedError) as caught:
        _act(rig, action)
    return caught.value


@pytest.mark.parametrize("setting", PRO)
def test_pro_settings_are_refused_without_pro_mode(setting: PumpSetting) -> None:
    """Without pro mode every pro setting is refused with 409 pro_disabled and nothing queues."""
    rig = Rig()
    current = rig.pump.values[PUMP_SETTINGS[setting].signal]
    assert isinstance(current, int)
    refused = rig.refusal(setting, _other(setting, current))
    assert (refused.status, refused.code) == (409, "pro_disabled")
    assert rig.events == []
    assert rig.tick() is None


@pytest.mark.parametrize("action", list(PumpAction))
def test_actions_are_refused_without_pro_mode(action: PumpAction) -> None:
    """Without pro mode both one-shot actions are refused with 409 pro_disabled."""
    rig = Rig()
    rig.pump.report(HeishaSignal.ERROR, "H76")
    refused = _act_refusal(rig, action)
    assert (refused.status, refused.code) == (409, "pro_disabled")
    assert rig.events == []


@pytest.mark.parametrize("setting", PRO)
def test_each_pro_setting_is_written_and_verified(setting: PumpSetting) -> None:
    """In pro mode each pro setting is queued, sent on its own command and verified."""
    rig = pro_rig()
    spec = PUMP_SETTINGS[setting]
    current = rig.pump.values[spec.signal]
    assert isinstance(current, int)
    value = _other(setting, current)
    assert rig.request(setting, value).status is CommandStatus.QUEUED
    command = rig.tick()
    assert command.kind is setting
    assert command.topic == f"{BASE}/commands/{spec.command}"
    assert command.payload == str(value)
    rig.pump.report(spec.signal, value)
    rig.tick(1.0)
    statuses = [event.status for event in rig.events]
    assert statuses == [CommandStatus.QUEUED, CommandStatus.SENT, CommandStatus.VERIFIED]
    assert rig.adapter.operator_writes[setting].status is CommandStatus.VERIFIED
    assert rig.adapter.status()["budget"]["used"] == 1
    assert rig.alarms.active() == ()


def test_the_pro_commands_and_ranges_follow_heishamon() -> None:
    """Commands, read-back topics and ranges match HeishaMon and HeishaMoNR's dashboard."""
    expected = {
        PumpSetting.QUIET_MODE_PRIORITY: ("SetQuietModePriority", "Quiet_Mode_Priority", 0, 1),
        PumpSetting.POWERFUL_MODE_TIME: ("SetPowerfulMode", "Powerful_Mode_Time", 0, 3),
        PumpSetting.HOLIDAY_MODE: ("SetHolidayMode", "Holiday_Mode_State", 0, 1),
        PumpSetting.HEATER_ON_OUTDOOR: (
            "SetHeaterOnOutdoorTemp",
            "Heater_On_Outdoor_Temp",
            -15,
            20,
        ),
        PumpSetting.HEATER_DELAY_TIME: ("SetHeaterDelayTime", "Heater_Delay_Time", 0, 60),
        PumpSetting.HEATER_START_DELTA: ("SetHeaterStartDelta", "Heater_Start_Delta", -10, -2),
        PumpSetting.HEATER_STOP_DELTA: ("SetHeaterStopDelta", "Heater_Stop_Delta", -8, 0),
    }
    assert set(expected) == PRO_SETTINGS
    for setting, (command, signal, low, high) in expected.items():
        spec = PUMP_SETTINGS[setting]
        assert (spec.command, spec.signal, spec.low, spec.high) == (
            command,
            f"main/{signal}",
            low,
            high,
        )
    assert PUMP_ACTIONS[PumpAction.FORCE_DEFROST].command == "SetForceDefrost"
    assert PUMP_ACTIONS[PumpAction.ERROR_RESET].command == "SetReset"


@pytest.mark.parametrize(
    ("setting", "value"),
    [
        (PumpSetting.QUIET_MODE_PRIORITY, 2),
        (PumpSetting.POWERFUL_MODE_TIME, 4),
        (PumpSetting.POWERFUL_MODE_TIME, -1),
        (PumpSetting.HOLIDAY_MODE, 2),
        (PumpSetting.HEATER_ON_OUTDOOR, -16),
        (PumpSetting.HEATER_ON_OUTDOOR, 21),
        (PumpSetting.HEATER_DELAY_TIME, 61),
        (PumpSetting.HEATER_START_DELTA, -1),
        (PumpSetting.HEATER_START_DELTA, -11),
        (PumpSetting.HEATER_STOP_DELTA, 1),
        (PumpSetting.HEATER_STOP_DELTA, -9),
    ],
)
def test_pro_values_are_refused_not_clamped(setting: PumpSetting, value: int) -> None:
    """Pro values outside their clamp are refused with 422, never clamped."""
    rig = pro_rig()
    refused = rig.refusal(setting, value)
    assert (refused.status, refused.code) == (422, "out_of_range")
    assert rig.events == []


def test_pro_compare_and_set_on_the_reported_value() -> None:
    """A pro write needs the fresh reported value as ``expect`` and must change it."""
    rig = pro_rig()
    refused = rig.refusal(PumpSetting.HEATER_STOP_DELTA, -4, expect=-3)
    assert (refused.code, refused.params) == ("value_changed", {"reported": -2})
    assert rig.refusal(PumpSetting.HEATER_STOP_DELTA, -2).code == "unchanged"
    rig.pump.stale.add(HeishaSignal.HEATER_STOP_DELTA)
    assert rig.refusal(PumpSetting.HEATER_STOP_DELTA, -4).code == "not_fresh"


def test_holiday_mode_reads_scheduled_and_active_as_on() -> None:
    """Holiday mode 1 is verified by "scheduled" or "active"; "active" already counts as on."""
    rig = pro_rig()
    rig.request(PumpSetting.HOLIDAY_MODE, 1)
    rig.tick()
    rig.pump.report(HeishaSignal.HOLIDAY_MODE_STATE, 2)
    rig.tick(1.0)
    assert rig.events[-1].status is CommandStatus.VERIFIED
    assert rig.refusal(PumpSetting.HOLIDAY_MODE, 1, expect=2).code == "unchanged"
    assert rig.refusal(PumpSetting.HOLIDAY_MODE, 0, expect=1).code == "value_changed"
    rig.clock.advance(600.0)
    assert rig.request(PumpSetting.HOLIDAY_MODE, 0, expect=2).status is CommandStatus.QUEUED
    assert rig.adapter.operator_writes[PumpSetting.HOLIDAY_MODE].from_value == 2


@pytest.mark.parametrize(
    ("signal", "code"),
    [(HeishaSignal.DEFROSTING_STATE, "defrost"), (HeishaSignal.THREEWAY_VALVE_STATE, "dhw")],
)
def test_pro_requests_are_refused_during_a_defrost_or_a_dhw_run(signal: str, code: str) -> None:
    """Pro settings and actions are refused during a defrost or a DHW run."""
    rig = pro_rig()
    rig.pump.report(signal, 1)
    assert rig.refusal(PumpSetting.HEATER_DELAY_TIME, 30).code == code
    assert _act_refusal(rig, PumpAction.FORCE_DEFROST).code == code
    rig.pump.report(HeishaSignal.ERROR, "H76")
    assert _act_refusal(rig, PumpAction.ERROR_RESET).code == code


def test_pro_requests_are_refused_during_a_hold_and_in_shadow() -> None:
    """Pro settings and actions are refused during a safety hold and while not publishing."""
    rig = pro_rig()
    rig.adapter.safety_update(frozenset({AlarmCode.LOW_FLOW}), rig.clock())
    assert rig.refusal(PumpSetting.POWERFUL_MODE_TIME, 1).code == "hold"
    assert _act_refusal(rig, PumpAction.FORCE_DEFROST).code == "hold"
    shadow = Rig(guard(Mode.SHADOW), pro=True)
    assert shadow.refusal(PumpSetting.POWERFUL_MODE_TIME, 1).code == "not_publishing"
    assert _act_refusal(shadow, PumpAction.FORCE_DEFROST).code == "not_publishing"


def test_a_powerful_run_ending_is_not_a_remote_change() -> None:
    """The pump ending a powerful run raises nothing; a remote starting one is noticed."""
    rig = pro_rig()
    rig.request(PumpSetting.POWERFUL_MODE_TIME, 2)
    rig.tick()
    rig.pump.report(HeishaSignal.POWERFUL_MODE_TIME, 2)
    rig.tick(1.0)
    rig.pump.report(HeishaSignal.POWERFUL_MODE_TIME, 0)
    rig.tick(3600.0)
    assert not rig.alarms.is_active(AlarmCode.PUMP_SETTING_CHANGED)
    rig.pump.report(HeishaSignal.POWERFUL_MODE_TIME, 1)
    rig.tick(1.0)
    assert rig.alarms.is_active(AlarmCode.PUMP_SETTING_CHANGED)


def test_pro_settings_are_not_watched_without_pro_mode() -> None:
    """Without pro mode a remote change of a pro setting raises nothing (as before)."""
    rig = Rig()
    rig.tick()
    rig.pump.report(HeishaSignal.HEATER_DELAY_TIME, 30)
    rig.tick(1.0)
    assert not rig.alarms.is_active(AlarmCode.PUMP_SETTING_CHANGED)


def test_switching_pro_mode_off_drops_a_queued_pro_write() -> None:
    """A queued pro write is dropped when pro mode goes off before it is sent."""
    rig = pro_rig()
    rig.adapter.submit(
        [CommandIntent(IntentKind.WATER_SETPOINT, 31, ReasonCode.CURVE)], rig.clock()
    )
    rig.tick()
    rig.request(PumpSetting.HEATER_DELAY_TIME, 30)
    rig.adapter.set_pro(False)
    rig.pump.report(HeishaSignal.Z1_WATER_TARGET_TEMP, 31)
    assert rig.tick(7.0) is None
    dropped = rig.events[-1]
    assert (dropped.kind, dropped.status) == (PumpSetting.HEATER_DELAY_TIME, CommandStatus.DROPPED)
    assert "pro mode" in dropped.detail


def test_a_force_defrost_is_sent_once_and_verified_by_the_defrost() -> None:
    """A force defrost publishes 1, frees the queue at once and is verified by the defrost."""
    rig = pro_rig()
    queued = _act(rig, PumpAction.FORCE_DEFROST)
    assert queued.status is CommandStatus.QUEUED
    assert queued.detail.startswith(f"operator: {ACTOR}: force_defrost")
    command = rig.tick()
    assert (command.topic, command.payload) == (f"{BASE}/commands/SetForceDefrost", "1")
    assert rig.adapter.in_flight is None
    assert rig.adapter.operator_busy() is PumpAction.FORCE_DEFROST
    assert rig.refusal(PumpSetting.HEAT_DELTA, 4).code == "in_flight"
    rig.adapter.submit([CommandIntent(IntentKind.QUIET_MODE, 1, ReasonCode.CURVE)], rig.clock())
    assert rig.tick(7.0).kind is IntentKind.QUIET_MODE
    rig.pump.report(HeishaSignal.QUIET_MODE_LEVEL, 1)
    rig.pump.report(HeishaSignal.DEFROSTING_STATE, 1)
    rig.tick(60.0)
    events = [e for e in rig.events if e.kind is PumpAction.FORCE_DEFROST]
    assert [e.status for e in events] == [
        CommandStatus.QUEUED,
        CommandStatus.SENT,
        CommandStatus.VERIFIED,
    ]
    assert "Defrosting_State 1" in events[-1].detail
    assert rig.adapter.operator_writes[PumpAction.FORCE_DEFROST].status is CommandStatus.VERIFIED
    assert rig.adapter.operator_busy() is None
    assert rig.adapter.status()["budget"]["used"] == 2


def test_a_force_defrost_without_effect_fails_without_retry_or_alarm() -> None:
    """A force defrost the pump does not start fails after its timeout, not retried, no alarm."""
    rig = pro_rig()
    _act(rig, PumpAction.FORCE_DEFROST)
    rig.tick()
    assert rig.tick(599.0) is None
    assert [e.status for e in rig.events] == [CommandStatus.QUEUED, CommandStatus.SENT]
    assert rig.tick(2.0) is None
    assert rig.events[-1].status is CommandStatus.FAILED
    assert "not retried" in rig.events[-1].detail
    assert rig.alarms.active() == ()
    assert rig.adapter.hold_reason is None
    assert rig.tick(60.0) is None


def test_a_force_defrost_needs_a_running_compressor() -> None:
    """A force defrost is refused while the compressor stands still or is not reported."""
    rig = pro_rig()
    rig.pump.report(HeishaSignal.COMPRESSOR_FREQ, 0)
    refused = _act_refusal(rig, PumpAction.FORCE_DEFROST)
    assert (refused.status, refused.code) == (409, "compressor_off")
    rig.pump.stale.add(HeishaSignal.COMPRESSOR_FREQ)
    assert _act_refusal(rig, PumpAction.FORCE_DEFROST).code == "not_fresh"


def test_a_queued_force_defrost_is_dropped_when_the_compressor_stops() -> None:
    """A force defrost waiting behind another command is dropped when the compressor stops."""
    rig = pro_rig()
    rig.adapter.submit(
        [CommandIntent(IntentKind.WATER_SETPOINT, 31, ReasonCode.CURVE)], rig.clock()
    )
    rig.tick()
    _act(rig, PumpAction.FORCE_DEFROST)
    rig.pump.report(HeishaSignal.Z1_WATER_TARGET_TEMP, 31)
    rig.pump.report(HeishaSignal.COMPRESSOR_FREQ, 0)
    assert rig.tick(7.0) is None
    assert rig.events[-1].status is CommandStatus.DROPPED
    assert "compressor" in rig.events[-1].detail


def test_an_error_reset_needs_an_error_and_is_verified_by_no_error() -> None:
    """An error reset is refused without an error and verified when the error clears."""
    rig = pro_rig()
    refused = _act_refusal(rig, PumpAction.ERROR_RESET)
    assert (refused.status, refused.code) == (409, "no_error")
    rig.pump.report(HeishaSignal.ERROR, "H76")
    _act(rig, PumpAction.ERROR_RESET)
    command = rig.tick()
    assert (command.topic, command.payload) == (f"{BASE}/commands/SetReset", "1")
    rig.pump.report(HeishaSignal.ERROR, "No error")
    rig.tick(1.0)
    assert rig.events[-1].status is CommandStatus.VERIFIED
    assert rig.adapter.operator_writes[PumpAction.ERROR_RESET].to_json()["status"] == "verified"


def test_an_error_reset_fails_when_the_error_stays() -> None:
    """An error reset that leaves the error in place fails after five minutes."""
    rig = pro_rig()
    rig.pump.report(HeishaSignal.ERROR, "F12")
    _act(rig, PumpAction.ERROR_RESET)
    rig.tick()
    rig.pump.report(HeishaSignal.ERROR, "F12")
    rig.tick(301.0)
    assert rig.events[-1].status is CommandStatus.FAILED
    assert "F12" in rig.events[-1].detail


def test_actions_share_the_rate_limits_and_budget() -> None:
    """An action counts against the per-kind spacing, the daily limit and the budget."""
    rig = pro_rig(daily_budget=2)
    _act(rig, PumpAction.FORCE_DEFROST)
    rig.tick()
    rig.pump.report(HeishaSignal.DEFROSTING_STATE, 1)
    rig.tick(1.0)
    rig.pump.report(HeishaSignal.DEFROSTING_STATE, 0)
    refused = _act_refusal(rig, PumpAction.FORCE_DEFROST)
    assert (refused.status, refused.code) == (429, "rate_limited")
    rig.clock.advance(600.0)
    _write(rig, PumpSetting.HEAT_DELTA)
    rig.clock.advance(600.0)
    refused = _act_refusal(rig, PumpAction.FORCE_DEFROST)
    assert (refused.status, refused.code) == (429, "write_budget")


def test_restored_actions_keep_the_rate_limit() -> None:
    """Actions restored from the journal keep their spacing after a restart."""
    rig = pro_rig()
    stamp = rig.clock().wall.timestamp()
    rig.adapter.restore(
        RestoredAdapter(operator_requests=((stamp - 60.0, PumpAction.FORCE_DEFROST),)), rig.clock()
    )
    assert _act_refusal(rig, PumpAction.FORCE_DEFROST).code == "rate_limited"


def _link_back(rig: Rig) -> None:
    """Mark every reported value as freshly observed, as after a broker outage."""
    for signal in list(rig.pump.values):
        rig.pump.observed[signal] = rig.clock()


def test_operator_requests_expire_after_two_minutes() -> None:
    """The expiry window is short: a request belongs to the moment it was made."""
    assert OPERATOR_EXPIRY_S == 120.0


@pytest.mark.parametrize("action", list(PumpAction))
def test_a_queued_action_expires_while_the_link_is_down(action: PumpAction) -> None:
    """An action queued before a broker outage is dropped as expired, never sent hours later."""
    rig = pro_rig()
    rig.tick()
    rig.pump.report(HeishaSignal.ERROR, "H62")
    _act(rig, action)
    rig.clock.advance(4 * 3600.0)
    _link_back(rig)
    assert rig.adapter.tick(rig.clock(), rig.pump.read) is None
    last = rig.events[-1]
    assert (last.kind, last.status, last.attempt) == (action, CommandStatus.DROPPED, 0)
    assert last.detail.startswith(f"operator: {ACTOR}: expired:")
    assert "not sent within 2 min" in last.detail
    assert rig.adapter.operator_writes[action].to_json()["status"] == "dropped"
    assert rig.adapter.operator_busy() is None
    assert rig.adapter.status()["budget"]["used"] == 0


def test_a_queued_setting_expires_while_the_link_is_down() -> None:
    """An operator setting queued before an outage expires like an action."""
    rig = Rig()
    rig.tick()
    rig.request(PumpSetting.HEAT_DELTA, 4)
    rig.clock.advance(OPERATOR_EXPIRY_S + 1.0)
    _link_back(rig)
    assert rig.adapter.tick(rig.clock(), rig.pump.read) is None
    assert rig.events[-1].status is CommandStatus.DROPPED
    assert "expired" in rig.events[-1].detail
    assert rig.adapter.status()["queued"] == {}


def test_a_request_inside_the_window_still_goes_out() -> None:
    """A request just inside the window is released as usual."""
    rig = pro_rig()
    rig.tick()
    _act(rig, PumpAction.FORCE_DEFROST)
    rig.clock.advance(OPERATOR_EXPIRY_S - 1.0)
    _link_back(rig)
    command = rig.adapter.tick(rig.clock(), rig.pump.read)
    assert command is not None
    assert command.topic.endswith("SetForceDefrost")


def test_expiry_without_a_tick_of_the_adapter() -> None:
    """The control loop expires a request while the command link (and its ticks) is down."""
    rig = pro_rig()
    rig.tick()
    _act(rig, PumpAction.FORCE_DEFROST)
    rig.clock.advance(60.0)
    assert rig.adapter.expire_operator(rig.clock()) == ()
    rig.clock.advance(61.0)
    events = rig.adapter.expire_operator(rig.clock())
    assert [e.status for e in events] == [CommandStatus.DROPPED]
    assert rig.adapter.operator_writes[PumpAction.FORCE_DEFROST].status is CommandStatus.DROPPED
    assert rig.adapter.expire_operator(rig.clock()) == ()


def test_controller_commands_do_not_expire() -> None:
    """Only operator requests expire; a controller intent keeps waiting in the queue."""
    rig = Rig()
    rig.adapter.submit(
        [CommandIntent(IntentKind.WATER_SETPOINT, 31, ReasonCode.CURVE)], rig.clock()
    )
    rig.clock.advance(3600.0)
    assert rig.adapter.expire_operator(rig.clock()) == ()
    assert rig.adapter.status()["queued"] == {"water_setpoint": 31}


@pytest.mark.parametrize("action", list(PumpAction))
def test_a_failed_publish_of_an_action_is_never_sent_again(action: PumpAction) -> None:
    """A publish that raised (possibly delivered) concludes the action as failed, budget once."""
    rig = pro_rig()
    rig.tick()
    rig.pump.report(HeishaSignal.ERROR, "H62")
    _act(rig, action)
    first = rig.adapter.tick(rig.clock(), rig.pump.read)
    assert first is not None
    rig.adapter.publish_failed(first, rig.clock(), "MqttError")
    last = rig.events[-1]
    assert (last.kind, last.status, last.attempt) == (action, CommandStatus.FAILED, 1)
    assert "MqttError" in last.detail
    assert "may have reached the pump" in last.detail
    assert "not retried" in last.detail
    for _ in range(10):
        rig.clock.advance(60.0)
        assert rig.adapter.tick(rig.clock(), rig.pump.read) is None
    sent = [e for e in rig.events if e.kind is action]
    assert [e.status for e in sent] == [CommandStatus.QUEUED, CommandStatus.FAILED]
    assert rig.adapter.status()["budget"]["used"] == 1
    assert rig.adapter.counters.failed == 1
    assert rig.adapter.operator_writes[action].status is CommandStatus.FAILED
    assert rig.adapter.operator_busy() is None
    assert rig.alarms.active() == ()


def test_a_failed_publish_of_a_setting_is_still_retried() -> None:
    """An operator setting (compare-and-set, idempotent) goes back to the queue as before."""
    rig = Rig()
    rig.tick()
    rig.request(PumpSetting.HEAT_DELTA, 4)
    first = rig.adapter.tick(rig.clock(), rig.pump.read)
    assert first is not None
    rig.adapter.publish_failed(first, rig.clock(), "MqttError")
    rig.clock.advance(7.0)
    second = rig.adapter.tick(rig.clock(), rig.pump.read)
    assert second is not None
    assert second.kind is PumpSetting.HEAT_DELTA
