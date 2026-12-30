"""After a restart the loop bridges HeishaMon's retained replay with the previous run's values."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from ovenbird.config import Settings
from ovenbird.control.persist import restart_memory
from ovenbird.history import DecisionRow, open_history
from ovenbird.history.journal import write_journal
from ovenbird.mqtt import MqttIngest
from ovenbird.runtime import Runtime
from ovenbird.service import build_control
from ovenbird.testing import DIRECT_PUMP, FakeClock, inbound, pump_messages, stats_message
from ovenbird_core.control.observe import PumpActualSignals

T0 = datetime(2026, 1, 15, 12, tzinfo=UTC).timestamp()
BASE = "panasonic_heat_pump"
CHANGING = ("Main_Outlet_Temp", "Main_Inlet_Temp")


async def no_sleep(_: float) -> None:
    """Skip sleeping."""
    return


def previous_run(settings: Settings, at: float) -> DecisionRow:
    """Run a first service at ``at`` on live pump values and journal its decision."""
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    runtime = Runtime(clock=FakeClock(at - 30.0))
    ingest = MqttIngest(settings, runtime)
    for message in pump_messages():
        ingest.ingest(message)
    loop, _ = build_control(settings, runtime, None, sleep=no_sleep)
    clock = runtime.clock
    assert isinstance(clock, FakeClock)
    clock.advance(30.0)
    ingest.ingest(stats_message(BASE, 86_000.0))
    row = loop.tick()
    assert row.ladder == "curve_only", row.reason
    conn = open_history(settings.history_path)
    try:
        write_journal(conn, [row], [])
    finally:
        conn.close()
    return row


def restarted(
    settings: Settings, at: float, *, uptime_s: float = 86_400.0, **retained: str
) -> tuple[Any, Runtime, MqttIngest]:
    """Start a new service at ``at``: the broker's retained replay, then live stats.

    Parameters
    ----------
    settings
        Service settings (same data directory as the previous run).
    at
        Start time in unix seconds.
    uptime_s
        HeishaMon's uptime in the live stats.
    **retained
        Retained payloads that differ from the previous run's (by ``main/*`` name).
    """
    runtime = Runtime(clock=FakeClock(at))
    loop, _ = build_control(settings, runtime, None, sleep=no_sleep)
    ingest = MqttIngest(settings, runtime)
    for name, payload in {**DIRECT_PUMP, **retained}.items():
        ingest.ingest(inbound(f"{BASE}/main/{name}", payload, retained=True))
    clock = runtime.clock
    assert isinstance(clock, FakeClock)
    clock.advance(5.0)
    ingest.ingest(stats_message(BASE, uptime_s))
    for name in CHANGING:
        ingest.ingest(inbound(f"{BASE}/main/{name}", DIRECT_PUMP[name]))
    clock.advance(25.0)
    ingest.ingest(stats_message(BASE, uptime_s + 25.0))
    return loop, runtime, ingest


def arbiter(row: DecisionRow) -> dict[str, dict[str, Any]]:
    """Return the arbiter's entries of a decision row by kind."""
    return {entry["kind"]: entry for entry in json.loads(row.arbiter)}


def test_the_memory_comes_from_the_latest_decision(make_settings: Callable[..., Settings]) -> None:
    """The memory holds the fresh pump values of the last journalled decision."""
    settings = make_settings()
    assert restart_memory(settings.history_path, FakeClock(T0)()) is None
    previous_run(settings, T0 - 120.0)
    memory = restart_memory(settings.history_path, FakeClock(T0)())
    assert memory is not None
    assert memory.values["main/Heating_Mode"].value == 1
    assert "main/Outside_Temp" in memory.values
    assert not any(signal.startswith("ha/") for signal in memory.values)


def test_a_decision_from_the_future_gives_no_memory(
    make_settings: Callable[..., Settings],
) -> None:
    """A journal newer than the clock (a simulated clock that restarted) is not used."""
    settings = make_settings()
    previous_run(settings, T0 + 600.0)
    assert restart_memory(settings.history_path, FakeClock(T0)()) is None


def test_control_resumes_on_the_first_tick_after_a_restart(
    make_settings: Callable[..., Settings],
) -> None:
    """Unchanged retained values count from the previous run: control, not mode_unknown."""
    settings = make_settings()
    previous_run(settings, T0 - 120.0)
    loop, _, _ = restarted(settings, T0)
    row = loop.tick()
    assert row.ladder == "curve_only"
    assert "from before the restart" in row.payload()["note"]
    assert "Heating_Mode" in row.payload()["note"]
    water = arbiter(row)["water_setpoint"]
    assert water["action"] == "skip"
    assert water["reason"] == "actual unknown or stale"


def test_without_a_journal_the_restart_refuses_until_heishamon_confirms(
    make_settings: Callable[..., Settings],
) -> None:
    """Without a previous decision the retained mode is not fresh: mode_unknown."""
    settings = make_settings()
    settings.data_dir.mkdir(parents=True)
    loop, _, _ = restarted(settings, T0)
    row = loop.tick()
    assert row.reason == "mode_unknown"
    assert loop.restart_memory is None


def test_a_stale_memory_is_not_used(make_settings: Callable[..., Settings]) -> None:
    """A previous decision more than twice the freshness limit ago restores nothing."""
    settings = make_settings()
    previous_run(settings, T0 - 700.0)
    loop, _, _ = restarted(settings, T0)
    row = loop.tick()
    assert row.reason == "mode_unknown"
    assert "from before the restart" not in row.payload()["note"]


def test_a_heishamon_reboot_in_between_is_not_bridged(
    make_settings: Callable[..., Settings],
) -> None:
    """HeishaMon rebooted after the previous run's values: its uptime says so, nothing restored."""
    settings = make_settings()
    previous_run(settings, T0 - 120.0)
    loop, _, _ = restarted(settings, T0, uptime_s=60.0)
    row = loop.tick()
    assert row.reason == "mode_unknown"
    assert loop.restart_memory is None


def test_a_mode_changed_while_down_is_not_bridged(
    make_settings: Callable[..., Settings],
) -> None:
    """The broker's retained mode differs from the previous run's: the mode waits."""
    settings = make_settings()
    previous_run(settings, T0 - 120.0)
    loop, _, _ = restarted(settings, T0, Heating_Mode="0")
    row = loop.tick()
    assert row.reason == "mode_unknown"
    assert "Operating_Mode_State" in row.payload()["note"]


def test_the_memory_ends_once_heishamon_confirms_everything(
    make_settings: Callable[..., Settings],
) -> None:
    """After HeishaMon's full dump every value is live and the memory is gone."""
    settings = make_settings()
    previous_run(settings, T0 - 120.0)
    loop, runtime, ingest = restarted(settings, T0)
    assert "from before the restart" in loop.tick().payload()["note"]
    assert loop.restart_memory is not None
    clock = runtime.clock
    assert isinstance(clock, FakeClock)
    clock.advance(60.0)
    for message in pump_messages():
        ingest.ingest(message)
    row = loop.tick()
    assert "from before the restart" not in row.payload()["note"]
    assert loop.restart_memory is None
    assert arbiter(row)["water_setpoint"]["reason"] != "actual unknown or stale"


def test_nothing_is_sent_while_inputs_are_restored(make_settings: Callable[..., Settings]) -> None:
    """A live water target alone does not send: the mode and defrost are from before the restart."""
    settings = make_settings()
    previous_run(settings, T0 - 120.0)
    loop, _, ingest = restarted(settings, T0)
    name = PumpActualSignals().water_target.removeprefix("main/")
    ingest.ingest(inbound(f"{BASE}/main/{name}", "25"))
    row = loop.tick()
    assert row.ladder == "curve_only"
    assert "Heating_Mode" in row.payload()["note"]
    water = arbiter(row)["water_setpoint"]
    assert water["actual"] == 25
    assert water["action"] == "skip"
    assert water["reason"] == "inputs from before the restart"
    assert not any(entry["action"] == "send" for entry in json.loads(row.arbiter))


def test_sending_resumes_once_heishamon_confirms_everything(
    make_settings: Callable[..., Settings],
) -> None:
    """After HeishaMon's full dump the memory is gone and a differing setpoint is sent."""
    settings = make_settings()
    previous_run(settings, T0 - 120.0)
    loop, runtime, ingest = restarted(settings, T0)
    loop.tick()
    clock = runtime.clock
    assert isinstance(clock, FakeClock)
    clock.advance(60.0)
    for message in pump_messages():
        ingest.ingest(message)
    name = PumpActualSignals().water_target.removeprefix("main/")
    ingest.ingest(inbound(f"{BASE}/main/{name}", "25"))
    row = loop.tick()
    assert loop.restart_memory is None
    water = arbiter(row)["water_setpoint"]
    assert water["action"] == "send"


def test_the_switch_off_builds_no_memory(make_settings: Callable[..., Settings]) -> None:
    """With ``control_restart_memory_enabled`` off the restart waits for HeishaMon as before."""
    settings = make_settings(control_restart_memory_enabled=False)
    previous_run(settings, T0 - 120.0)
    loop, _, _ = restarted(settings, T0)
    assert loop.restart_memory is None
    row = loop.tick()
    assert row.reason == "mode_unknown"
    assert "from before the restart" not in row.payload()["note"]


def test_switching_it_off_live_drops_the_memory(make_settings: Callable[..., Settings]) -> None:
    """Applying the switch off drops a memory that is still bridging, from the next tick."""
    settings = make_settings()
    previous_run(settings, T0 - 120.0)
    loop, runtime, _ = restarted(settings, T0)
    assert loop.restart_memory is not None
    loop.reconfigure(settings.model_copy(update={"control_restart_memory_enabled": False}), 2)
    clock = runtime.clock
    assert isinstance(clock, FakeClock)
    clock.advance(10.0)
    row = loop.tick()
    assert loop.restart_memory is None
    assert row.reason == "mode_unknown"
