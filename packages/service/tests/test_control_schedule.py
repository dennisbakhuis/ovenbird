"""The time schedule in the service: settings, validation, status, preview, journal, floor."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from ovenbird.api.app import create_app
from ovenbird.config import Settings
from ovenbird.configstore import ConfigManager
from ovenbird.control import ControlLoop
from ovenbird.control.persist import decode_state, encode_state
from ovenbird.control.schedule import (
    SCHEDULE_JOURNAL_CODE,
    schedule_events,
    scheduled_floor_c,
)
from ovenbird.history import AlarmRow
from ovenbird.mqtt import MqttIngest
from ovenbird.runtime import Runtime
from ovenbird.service import build_control
from ovenbird.testing import FakeClock, pump_messages
from ovenbird_core import Instant, StateStore, ha_reading
from ovenbird_core.control import OvenbirdState, ReasonCode
from ovenbird_core.control.schedule import ScheduleAction

T0 = 1_800_000_000.0
HOUR = 3600.0
ROOM = "sensor.living_room_temperature"
HA: dict[str, Any] = {
    "ha_url": "http://ha.local:8123",
    "ha_token": "token",
    "ha_entities": (ROOM,),
    "control_room_signal": f"ha/{ROOM}",
    "control_comfort_c": 21.0,
}
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
SCHEDULE: dict[str, Any] = {
    "control_schedule_enabled": True,
    "control_schedule_setback_k": 3.0,
    "control_schedule_entries": [
        {"id": 1, "days": DAYS, "time": "07:00", "action": "room_comfort"},
        {"id": 2, "days": DAYS, "time": "08:30", "action": "room_setback"},
        {"id": 3, "days": DAYS, "time": "08:30", "action": "quiet", "value": 2},
    ],
}


async def no_sleep(_: float) -> None:
    """Replace the loop's sleep so ticks run without waiting."""
    return


class Journal:
    """Collects the alarm rows the loop journals."""

    def __init__(self) -> None:
        """Start empty."""
        self.alarms: list[AlarmRow] = []

    def offer_decision(self, row: Any) -> None:
        """Ignore decision rows."""

    def offer_command(self, row: Any) -> None:
        """Ignore command rows."""

    def offer_state(self, row: Any) -> None:
        """Ignore state rows."""

    def offer_alarm(self, row: AlarmRow) -> None:
        """Record an alarm row."""
        self.alarms.append(row)

    def messages(self, code: str) -> list[str]:
        """Return the messages journalled under ``code``."""
        return [row.message for row in self.alarms if row.code == code]


class Rig:
    """A control loop on a fake clock (Friday 08:00 UTC) fed with pump messages and a room."""

    def __init__(self, settings: Settings) -> None:
        """Build the runtime, ingest and control loop."""
        self.clock = FakeClock(T0)
        self.runtime = Runtime(
            StateStore(settings.staleness_policy()), clock=self.clock, ha_enabled=True
        )
        self.ingest = MqttIngest(settings, self.runtime)
        self.journal = Journal()
        self.loop, _ = build_control(
            settings,
            self.runtime,
            self.journal,  # type: ignore[arg-type]
            sleep=no_sleep,
        )

    def tick(self, minutes: int = 1, room: float = 21.0) -> None:
        """Feed the inputs and run one tick a minute, ``minutes`` times."""
        for _ in range(minutes):
            for message in pump_messages():
                self.ingest.ingest(message)
            self.runtime.apply(ha_reading(ROOM, f"{room:.1f}", instant=self.clock()))
            self.loop.tick()
            self.clock.advance(60.0)


def test_settings_build_the_schedule(make_settings: Callable[..., Settings]) -> None:
    """The entries become the controller's schedule in the configured zone."""
    settings = make_settings(**HA, **SCHEDULE, control_timezone="Europe/Amsterdam")
    schedule = settings.controller_config().schedule
    assert schedule is not None
    assert schedule.timezone == "Europe/Amsterdam"
    assert schedule.setback_k == 3.0
    assert [e.action for e in schedule.entries][:2] == [
        ScheduleAction.ROOM_COMFORT,
        ScheduleAction.ROOM_SETBACK,
    ]
    assert settings.controller_config().power is None
    off = make_settings(**HA, **(SCHEDULE | {"control_schedule_enabled": False}))
    assert off.controller_config().schedule is None


def test_schedule_power_needs_its_switch(make_settings: Callable[..., Settings]) -> None:
    """A power entry needs control_schedule_power, which adds the schedule cause."""
    entries = [{"id": 1, "days": DAYS, "time": "23:00", "action": "pump_power", "value": 0}]
    settings = make_settings(
        **HA,
        control_schedule_enabled=True,
        control_schedule_power=True,
        control_schedule_entries=entries,
    )
    power = settings.controller_config().power
    assert power is not None
    assert power.schedule
    assert not power.stove


def test_room_conditions_need_a_room_sensor(make_settings: Callable[..., Settings]) -> None:
    """A room condition without a room signal is refused."""
    manager = ConfigManager.open(make_settings(), FakeClock(T0))
    entry = {"id": 1, "days": DAYS, "time": "23:00", "action": "room_setback", "room_above_c": 20}
    result = manager.validate(
        {"control_schedule_enabled": True, "control_schedule_entries": [entry]}
    )
    assert [issue.code for issue in result.errors] == ["room_signal_required"]


def test_the_loop_applies_journals_and_reports(make_settings: Callable[..., Settings]) -> None:
    """The setback at 08:30 lowers the target, is journalled and reported with the next change."""
    rig = Rig(make_settings(**HA, **SCHEDULE))
    rig.tick()
    status = rig.loop.status()["schedule"]
    assert status["enabled"] is True
    assert [item["entry_id"] for item in status["active"]] == [3, 1]
    assert status["next"]["entry_id"] == 2
    assert status["next"]["local"] == "08:30"
    rig.tick(31)
    assert rig.loop.latest is not None
    assert rig.loop.latest["reason"] == ReasonCode.SCHEDULE.value
    status = rig.loop.status()["schedule"]
    room = next(item for item in status["active"] if item["slot"] == "room")
    assert room["target_c"] == 18.0
    assert room["since"] == "2027-01-15T08:30:00Z"
    assert room["paused"] is None
    assert {item["slot"] for item in status["active"]} == {"room", "quiet"}
    assert status["next"]["entry_id"] == 1
    assert status["next"]["local"] == "Sat 07:00"
    messages = rig.journal.messages(SCHEDULE_JOURNAL_CODE)
    assert messages == ["schedule: setback 18.0 °C from 08:30 (daily entry 2)"]
    assert rig.loop.lowered_target() == 18.0


def test_without_a_schedule_the_status_is_empty(make_settings: Callable[..., Settings]) -> None:
    """No schedule: an empty status, no journal, no floor change."""
    rig = Rig(make_settings(**HA))
    rig.tick(2)
    status = rig.loop.status()["schedule"]
    assert status == {
        "enabled": False,
        "power": False,
        "setback_k": None,
        "timezone": None,
        "active": [],
        "next": None,
    }
    assert rig.loop.status()["power"]["schedule"] is False
    assert rig.journal.messages(SCHEDULE_JOURNAL_CODE) == []
    assert rig.loop.lowered_target() is None


def test_the_floor_follows_a_recent_setback(make_settings: Callable[..., Settings]) -> None:
    """The scheduled setback lowers the floor while it lasts and for 6 h after it ended."""
    config = make_settings(**HA, **SCHEDULE).controller_config()
    state = OvenbirdState()
    assert scheduled_floor_c(config, state, Instant.from_unix(T0).wall) == 18.0
    comfort = make_settings(
        **HA, **(SCHEDULE | {"control_schedule_entries": SCHEDULE["control_schedule_entries"][:1]})
    ).controller_config()
    assert scheduled_floor_c(comfort, state, Instant.from_unix(T0).wall) is None


def test_no_event_without_a_previous_decision(make_settings: Callable[..., Settings]) -> None:
    """The first decision after a start resumes the state without a journal event."""
    config = make_settings(**HA, **SCHEDULE).controller_config()
    at = Instant.from_unix(T0).wall
    assert schedule_events(config, None, {"room": 2}, at) == []
    ((message, detail),) = schedule_events(config, {"room": 2}, {"room": 1}, at)
    assert message.startswith("schedule: comfort 21.0 °C")
    assert detail["entry_id"] == 1


def test_the_latched_verdicts_are_persisted() -> None:
    """The schedule fields survive the stored state and are left out at their defaults."""
    now = Instant(1000.0, Instant.from_unix(T0).wall)
    plain = encode_state(OvenbirdState(), now)
    assert "schedule" not in plain
    state = OvenbirdState(schedule_met=5, schedule_checked_at=900.0, schedule_sig=42)
    restored, _ = decode_state(encode_state(state, now), now, 600.0)
    assert restored is not None
    assert (restored.schedule_met, restored.schedule_sig) == (5, 42)
    assert restored.schedule_checked_at == pytest.approx(900.0)


def test_preview_endpoint(make_settings: Callable[..., Settings]) -> None:
    """``GET control/schedule/preview`` lists the coming changes and checks ``days``."""
    settings = make_settings(**HA, **SCHEDULE)
    clock = FakeClock(T0)
    manager = ConfigManager.open(settings, clock)
    runtime = Runtime(clock=clock)
    loop: ControlLoop
    loop, _ = build_control(manager.settings, runtime, None, sleep=no_sleep)
    client = TestClient(create_app(runtime, manager.settings, control=loop, config=manager))
    with client:
        body = client.get("/api/v1/control/schedule/preview", params={"days": 1}).json()
        assert body["from"] == "2027-01-15T08:00:00Z"
        assert body["to"] == "2027-01-16T08:00:00Z"
        assert [(c["entry_id"], c["local"]) for c in body["changes"]] == [
            (2, "08:30"),
            (1, "Sat 07:00"),
        ]
        assert client.get("/api/v1/control/schedule/preview?days=15").status_code == 422
