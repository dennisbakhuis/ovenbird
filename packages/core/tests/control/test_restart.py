"""Tests for the restart memory: pump values confirmed before a restart bridge the gap."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime

import pytest

from ovenbird_core.catalogue import HeishaSignal
from ovenbird_core.control import (
    LadderLevel,
    OvenbirdConfig,
    OvenbirdController,
    ReasonCode,
    RestartMemory,
    RestoredInput,
    control_inputs,
)
from ovenbird_core.control.record import InputRef
from ovenbird_core.control.restart import RESTORE_MAX_AGE_S, restored_clause
from ovenbird_core.heishamon import Heartbeat, LwtNotice
from ovenbird_core.instant import Instant
from ovenbird_core.readings import ParseError, ParseErrorKind, Reading, SourceKind, Value
from ovenbird_core.store import HEISHAMON_MAX_AGE_S, StateStore

T0 = 1_794_528_000.0
CTRL = OvenbirdController(OvenbirdConfig.preset("mixed"))
MODE = HeishaSignal.HEATING_MODE
OPERATING = HeishaSignal.OPERATING_MODE_STATE
OUTSIDE = HeishaSignal.OUTSIDE_TEMP
OUTLET = HeishaSignal.OUTLET_TEMP
PUMP: dict[str, Value] = {
    OUTSIDE: 7,
    OUTLET: 31.75,
    HeishaSignal.INLET_TEMP: 28.25,
    HeishaSignal.COMPRESSOR_FREQ: 0,
    HeishaSignal.DEFROSTING_STATE: 0,
    HeishaSignal.THREEWAY_VALVE_STATE: 0,
    MODE: 1,
    OPERATING: 0,
    HeishaSignal.Z1_WATER_TARGET_TEMP: 30,
    HeishaSignal.MAX_PUMP_DUTY: 144,
}
ACTUALS = frozenset({MODE, OPERATING, HeishaSignal.Z1_WATER_TARGET_TEMP})
DECIDED = -120.0
CONFIRMED_AGE = 250.0
BOARD_UP = 86_400.0


def at(seconds: float) -> Instant:
    """Return the instant ``seconds`` after the restart."""
    return Instant.from_unix(T0 + seconds)


def wall(seconds: float) -> datetime:
    """Return the wall-clock time ``seconds`` after the restart."""
    return at(seconds).wall


def previous_refs(age: float = CONFIRMED_AGE, **values: Value) -> list[InputRef]:
    """Return the previous run's last inputs, each confirmed ``age`` s before that decision."""
    pump = {**PUMP, **{getattr(HeishaSignal, k.upper()): v for k, v in values.items()}}
    refs = [
        InputRef(signal, value, age, True, "actual" if signal in ACTUALS else "heishamon")
        for signal, value in pump.items()
    ]
    refs.append(InputRef("stats", True, 4.0, True))
    refs.append(InputRef("ha/sensor.room", 21.9, 30.0, True, "room"))
    return refs


def memory(age: float = CONFIRMED_AGE, **values: Value) -> RestartMemory:
    """Return the memory of the previous run's last decision (made 120 s before the restart)."""
    built = RestartMemory.from_refs(wall(DECIDED), previous_refs(age, **values))
    assert built is not None
    return built


def restarted(
    *, uptime: float = BOARD_UP, live: tuple[str, ...] = (OUTLET,), **values: Value
) -> StateStore:
    """Return the store of a new run: the broker's retained replay, live stats, some live values.

    Parameters
    ----------
    uptime
        HeishaMon's uptime at the restart, in s.
    live
        Signals HeishaMon delivers live within the first minute (they changed).
    **values
        Retained values that differ from the previous run's (by catalogue name).
    """
    store = StateStore()
    pump = {**PUMP, **{getattr(HeishaSignal, k.upper()): v for k, v in values.items()}}
    for signal, value in pump.items():
        store.apply(Reading(signal, value, None, at(0.5), SourceKind.HEISHAMON, retained=True))
    for second in range(5, 65, 5):
        store.apply(Heartbeat(at(second), False, uptime_s=uptime + second))
    store.apply(LwtNotice(True, at(5), False))
    for signal in live:
        store.apply(Reading(signal, pump[signal], None, at(30), SourceKind.HEISHAMON))
    return store


def test_without_a_memory_the_replay_refuses_with_mode_unknown() -> None:
    """The gap itself: a retained Heating_Mode is not fresh, so the controller refuses."""
    snapshot = restarted().snapshot(at(60))
    decision = CTRL.step(CTRL.initial_state(), control_inputs(snapshot)).decision
    assert decision.reason is ReasonCode.MODE_UNKNOWN


def test_the_remembered_values_restore_at_their_real_age_and_control_resumes() -> None:
    """Unchanged retained values count as confirmed before the restart: control resumes."""
    snapshot = restarted().snapshot(at(60))
    bridged = memory().apply(snapshot)
    age = 60.0 - DECIDED + CONFIRMED_AGE
    assert age > HEISHAMON_MAX_AGE_S
    restored = {item.signal: item.age_s for item in bridged.restored}
    assert set(restored) == set(PUMP) - {OUTLET}
    assert restored[MODE] == pytest.approx(age)
    view = bridged.snapshot.get(MODE)
    assert view is not None
    assert view.fresh
    assert view.age == pytest.approx(age)
    assert snapshot.get(MODE).fresh is False  # type: ignore[union-attr]
    inputs = replace(control_inputs(bridged.snapshot), restored=bridged.restored)
    decision = CTRL.step(CTRL.initial_state(), inputs).decision
    assert decision.ladder is LadderLevel.CURVE_ONLY
    assert "Heating_Mode" in decision.note
    assert "from before the restart (up to 7 min old" in decision.note
    used = {ref.signal: ref for ref in decision.inputs_used}
    assert used[MODE].fresh
    assert used[MODE].age == pytest.approx(age)
    assert used[MODE].source == "actual"


def test_a_memory_older_than_the_bound_restores_nothing() -> None:
    """A confirmation older than twice the freshness limit is not used (stale memory)."""
    old = RESTORE_MAX_AGE_S - 60.0 - DECIDED + 1.0
    bridged = memory(age=old).apply(restarted().snapshot(at(60)))
    assert bridged.restored == ()
    assert bridged.memory is None
    decision = CTRL.step(CTRL.initial_state(), control_inputs(bridged.snapshot)).decision
    assert decision.reason is ReasonCode.MODE_UNKNOWN


def test_a_heishamon_reboot_since_the_confirmation_restores_nothing() -> None:
    """HeishaMon's uptime is shorter than the values' age: it rebooted, the memory ends."""
    bridged = memory().apply(restarted(uptime=100.0).snapshot(at(60)))
    assert bridged.restored == ()
    assert bridged.memory is None


def test_a_different_retained_value_is_newer_and_is_not_restored() -> None:
    """The mode changed while ovenbird was down: the replay differs, the signal waits."""
    bridged = memory().apply(restarted(heating_mode=0).snapshot(at(60)))
    restored = {item.signal for item in bridged.restored}
    assert MODE not in restored
    assert OPERATING in restored
    assert bridged.memory is not None
    assert MODE not in bridged.memory.values
    decision = CTRL.step(CTRL.initial_state(), control_inputs(bridged.snapshot)).decision
    assert decision.reason is ReasonCode.MODE_UNKNOWN


def test_a_live_delivery_takes_over_and_leaves_the_memory() -> None:
    """A live value is used as it is; the memory forgets the signal, and ends when all are live."""
    first = memory().apply(restarted(live=(OUTLET, MODE)).snapshot(at(60)))
    assert MODE not in {item.signal for item in first.restored}
    assert first.memory is not None
    assert MODE not in first.memory.values
    everything = tuple(PUMP)
    last = first.memory.apply(restarted(live=everything).snapshot(at(60)))
    assert last.restored == ()
    assert last.memory is None


def test_an_invalid_payload_is_not_restored() -> None:
    """A live invalid payload after the replay invalidates the signal: no restore."""
    store = restarted()
    store.apply(ParseError(MODE, ParseErrorKind.UNKNOWN_ENUM, "-1", "unknown enum", at(40)))
    bridged = memory().apply(store.snapshot(at(60)))
    assert MODE not in {item.signal for item in bridged.restored}


def test_an_offline_lwt_restores_nothing_this_tick_but_keeps_the_memory() -> None:
    """With the last LWT Offline nothing is restored; the memory waits for Online."""
    store = restarted()
    store.apply(LwtNotice(False, at(58), False))
    bridged = memory().apply(store.snapshot(at(60)))
    assert bridged.restored == ()
    assert bridged.memory is not None
    assert MODE in bridged.memory.values


def test_heishamon_not_yet_alive_keeps_the_memory_and_a_dropout_after_ends_it() -> None:
    """Before the first live stats the memory waits; a dropout after HeishaMon was seen ends it."""
    store = StateStore()
    for signal, value in PUMP.items():
        store.apply(Reading(signal, value, None, at(0.5), SourceKind.HEISHAMON, retained=True))
    waiting = memory().apply(store.snapshot(at(1)))
    assert waiting.restored == ()
    assert waiting.memory is not None
    assert not waiting.memory.seen_alive
    alive = restarted()
    seen = waiting.memory.apply(alive.snapshot(at(60)))
    assert seen.restored
    assert seen.memory is not None
    assert seen.memory.seen_alive
    dropped = seen.memory.apply(alive.snapshot(at(200)))
    assert dropped.restored == ()
    assert dropped.memory is None


def test_the_memory_takes_only_fresh_pump_values() -> None:
    """Room, stats, stale and unknown-age inputs are not remembered; none at all gives None."""
    refs = [
        InputRef(MODE, 1, 10.0, True, "actual"),
        InputRef(OPERATING, 0, 400.0, False, "actual"),
        InputRef(OUTSIDE, 7, None, False, "heishamon"),
        InputRef("ha/sensor.room", 21.9, 30.0, True, "room"),
        InputRef("stats", True, 4.0, True),
    ]
    built = RestartMemory.from_refs(wall(0), refs)
    assert built is not None
    assert set(built.values) == {MODE}
    assert built.values[MODE].confirmed == wall(-10)
    assert RestartMemory.from_refs(wall(0), refs[1:]) is None


def test_the_note_names_the_restored_values_and_their_age() -> None:
    """One value: its age; several: the oldest; none: nothing."""
    assert restored_clause(()) == ""
    one = restored_clause([RestoredInput(MODE, 700.0)])
    assert one.startswith("Heating_Mode from before the restart (12 min old;")
    two = restored_clause([RestoredInput(MODE, 300.0), RestoredInput(OPERATING, 420.0)])
    assert two.startswith("Heating_Mode and Operating_Mode_State from before the restart (up to 7")
