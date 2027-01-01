from __future__ import annotations

import dataclasses
import json
from collections.abc import Callable
from itertools import pairwise
from typing import Any

import pytest

from ovenbird.control import PublishGuard
from ovenbird.control.loop import controller_config
from ovenbird.history.journal import CommandRow, DecisionRow
from ovenbird_core.control import Mode, PowerConfig
from ovenbird_harness.invariants import (
    DUTY_IN_DEFROST,
    FLOOR_REGIMES,
    InvariantChecker,
    PlantReading,
    envelope_bounds,
    round_half_up,
)
from ovenbird_harness.testing import RecordedRun, recorded_run, reference_config

CONTROL = ("schedule_curve_feedback", "curve_only")


def checker(short_run: RecordedRun) -> InvariantChecker:
    """Return a fresh invariant checker on the recorded run's controller and adapter settings."""
    run = short_run.run
    return InvariantChecker(controller_config(run.settings), run.system.adapter.config)


def mutate(row: DecisionRow, change: Callable[[dict[str, Any]], None]) -> DecisionRow:
    """Return ``row`` with its decision record changed in place by ``change``."""
    record = json.loads(row.record)
    change(record)
    return dataclasses.replace(row, record=json.dumps(record), setpoint=record["setpoint"])


def intent(record: dict[str, Any], kind: str) -> dict[str, Any]:
    """Return the intent of ``kind`` in the decision record."""
    return next(item for item in record["intents"] if item["kind"] == kind)


def ref(record: dict[str, Any], signal: str) -> dict[str, Any]:
    """Return the used input of ``signal`` in the decision record."""
    return next(item for item in record["inputs_used"] if item["signal"] == signal)


def controlled(short_run: RecordedRun) -> list[int]:
    """Return the indices of the decisions made under automatic control."""
    return [i for i, row in enumerate(short_run.decisions) if row.ladder in CONTROL]


def feed(check: InvariantChecker, rows: list[DecisionRow]) -> InvariantChecker:
    """Show ``rows`` to ``check`` in order and return it."""
    for row in rows:
        check.decision(row)
    return check


def test_the_recorded_run_is_clean(short_run: RecordedRun) -> None:
    """The unmodified recorded run has no violation and all 720 decisions are checked."""
    assert short_run.result.passed
    check = feed(checker(short_run), short_run.decisions)
    assert check.total == 0, check.summary()
    assert check.decisions == len(short_run.decisions) == 720


def test_setpoint_outside_the_envelope(short_run: RecordedRun) -> None:
    """A setpoint above the safety envelope is a violation."""
    index = controlled(short_run)[-1]

    def above(record: dict[str, Any]) -> None:
        """Raise the setpoint one degree above the safety maximum."""
        high = record["controller_state"]["safety_high_c"]
        record["setpoint"] = int(high) + 1
        intent(record, "water_setpoint")["value"] = int(high) + 1
        record["binding"] = "safety_max"

    rows = [*short_run.decisions[:index], mutate(short_run.decisions[index], above)]
    check = feed(checker(short_run), rows)
    assert check.counts["envelope"] >= 1


def test_unexplained_rounding_needs_a_binding(short_run: RecordedRun) -> None:
    """A rounded setpoint that differs from plain rounding of the unrounded one needs a binding."""
    rows = short_run.decisions
    index = next(
        i
        for i in controlled(short_run)
        if json.loads(rows[i].record)["binding"] is None
        and json.loads(rows[i].record)["setpoint"]
        == round_half_up(json.loads(rows[i].record)["pre_round"])
    )

    def shift(record: dict[str, Any]) -> None:
        """Shift the unrounded setpoint by 0.8 K."""
        record["pre_round"] += 0.8

    check = feed(checker(short_run), [*rows[:index], mutate(rows[index], shift)])
    assert check.counts["binding"] == 1


def test_non_integer_setpoint(short_run: RecordedRun) -> None:
    """A fractional water setpoint intent is a violation."""
    index = controlled(short_run)[0]

    def fractional(record: dict[str, Any]) -> None:
        """Make the water setpoint intent half a degree fractional."""
        intent(record, "water_setpoint")["value"] = record["setpoint"] + 0.5

    check = feed(checker(short_run), [mutate(short_run.decisions[index], fractional)])
    assert check.counts["integers"] == 1


def test_idle_pump_duty_while_the_compressor_runs(short_run: RecordedRun) -> None:
    """The idle pump duty while the compressor runs is a violation."""
    rows = short_run.decisions
    pump = controller_config(short_run.run.settings).pump_duty
    assert pump is not None

    def running(i: int) -> bool:
        """Return whether the compressor of decision ``i`` runs."""
        record = json.loads(rows[i].record)
        frequency = ref(record, "main/Compressor_Freq")
        return bool(frequency["fresh"]) and frequency["value"] >= 1

    index = next(i for i in controlled(short_run) if running(i))

    def idle(record: dict[str, Any]) -> None:
        """Replace the pump duty intent by the idle duty."""
        intent(record, "max_pump_duty")["value"] = pump.idle

    check = feed(checker(short_run), [mutate(rows[index], idle)])
    assert check.counts["idle_duty_running"] == 1


def test_integrator_beyond_its_clamp(short_run: RecordedRun) -> None:
    """An integrator beyond its clamp is a violation."""

    def wound(record: dict[str, Any]) -> None:
        """Wind the integrator up to 4 K."""
        record["controller_state"]["integral_k"] = 4.0

    check = feed(checker(short_run), [mutate(short_run.decisions[-1], wound)])
    assert check.counts["integrator_clamp"] == 1


def _change_pair(short_run: RecordedRun) -> tuple[DecisionRow, DecisionRow]:
    """Return two consecutive decisions that are both under automatic control."""
    rows = short_run.decisions
    first, second = next(
        (rows[i], rows[i + 1])
        for i in controlled(short_run)
        if i + 1 < len(rows) and rows[i + 1].ladder in CONTROL
    )
    return first, second


def test_dwell_is_enforced(short_run: RecordedRun) -> None:
    """A setpoint change inside the dwell time is a violation."""
    first, second = _change_pair(short_run)
    stages = controller_config(short_run.run.settings).stages

    def changed(record: dict[str, Any]) -> None:
        """Change the setpoint by 2 K with the dwell time still running."""
        state = record["controller_state"]
        reference = json.loads(first.record)["controller_state"]["setpoint"]
        record["setpoint"] = reference + 2
        record["pre_round"] = reference + 2.0
        record["binding"] = None
        intent(record, "water_setpoint")["value"] = reference + 2
        state["setpoint"] = reference + 2
        state["dwell_remaining_s"] = stages.dwell_s

    def recent(record: dict[str, Any]) -> None:
        """Mark the previous setpoint change as having just happened."""
        state = record["controller_state"]
        state["last_change_at"] = record["at"]["monotonic"]
        state["ramp_phase"] = "idle"

    check = feed(checker(short_run), [mutate(first, recent), mutate(second, changed)])
    assert check.counts["dwell"] >= 1


def test_deadband_is_enforced(short_run: RecordedRun) -> None:
    """A setpoint change smaller than the deadband is a violation."""
    first, second = _change_pair(short_run)

    def nudged(record: dict[str, Any]) -> None:
        """Nudge the setpoint by 1 K, rounded from only 0.6 K."""
        reference = json.loads(first.record)["controller_state"]["setpoint"]
        record["setpoint"] = reference + 1
        record["pre_round"] = reference + 0.6
        record["binding"] = "rounding"
        intent(record, "water_setpoint")["value"] = reference + 1

    check = feed(checker(short_run), [first, mutate(second, nudged)])
    assert check.counts["deadband"] == 1


def test_no_decrease_during_defrost(short_run: RecordedRun) -> None:
    """A setpoint decrease while the pump defrosts is a violation."""
    first, second = _change_pair(short_run)

    def defrosting(record: dict[str, Any]) -> None:
        """Report a defrost and lower the setpoint by 2 K."""
        reference = json.loads(first.record)["controller_state"]["setpoint"]
        ref(record, "main/Defrosting_State")["value"] = 1
        ref(record, "main/Defrosting_State")["fresh"] = True
        record["setpoint"] = reference - 2
        record["pre_round"] = reference - 2.0
        record["binding"] = None
        intent(record, "water_setpoint")["value"] = reference - 2

    check = feed(checker(short_run), [first, mutate(second, defrosting)])
    assert check.counts["freeze"] == 1


def _command(ts: float, status: str, value: int = 30, detail: str = "x") -> CommandRow:
    """Return a ``water_setpoint`` command row of ``status`` at ``ts``.

    Parameters
    ----------
    ts
        Time of the event in unix seconds.
    status
        Command status (``queued``, ``sent``, ``verified``).
    value
        Water setpoint in °C.
    detail
        Free-text detail of the event.

    Returns
    -------
    CommandRow
        A first-attempt row with the matching SetCurves payload.
    """
    return CommandRow(
        ts,
        "water_setpoint",
        value,
        status,
        1,
        "panasonic_heat_pump/commands/SetCurves",
        f'{{"zone1":{{"heat":{{"target":{{"high":{value}}}}}}}}}',
        detail,
    )


def test_a_sent_command_must_be_concluded(short_run: RecordedRun) -> None:
    """A command sent but never concluded as verified or failed is reported at the end."""
    check = checker(short_run)
    guard = short_run.run.system.loop.guard
    row = _command(1000.0, "queued")
    check.command(row)
    check.publish(1000.0, row.topic or "", row.payload or "", 1, False, guard, "3.9-sim")
    check.command(_command(1000.0, "sent"))
    check.finish(5000.0, 30.0)
    assert check.counts["explained"] == 1


def test_publish_without_the_guard(short_run: RecordedRun) -> None:
    """A publish while the guard refuses, or too soon after the last one, is a violation."""
    check = checker(short_run)
    settings = short_run.run.settings.model_copy(update={"control_mode": "shadow"})
    refusing = PublishGuard.from_settings(settings)
    assert refusing.mode is Mode.SHADOW
    topic = "panasonic_heat_pump/commands/SetCurves"
    check.publish(1000.0, topic, "{}", 1, False, refusing, "3.9-sim")
    check.publish(1002.0, topic, "{}", 1, True, short_run.run.system.loop.guard, "3.9")
    assert check.counts["guard"] == 3
    assert check.counts["spacing"] == 1


@pytest.mark.parametrize("extra", [0, 1])
def test_daily_budget(short_run: RecordedRun, extra: int) -> None:
    """Writes within the daily budget are clean; one more is a violation."""
    check = checker(short_run)
    guard = short_run.run.system.loop.guard
    budget = check.adapter.daily_budget
    for n in range(budget + extra):
        ts = 1_794_000_000.0 + 10.0 * n
        value = 25 + n % 10
        check.command(_command(ts, "queued", value))
        check.publish(
            ts, "panasonic_heat_pump/commands/SetCurves", "{}", 1, False, guard, "3.9-sim"
        )
        check.command(_command(ts, "sent", value))
        check.command(_command(ts + 5.0, "verified", value))
    assert check.counts["budget"] == extra


def test_independent_envelope_formula(short_run: RecordedRun) -> None:
    """The independent envelope formula also flags a setpoint above the maximum."""
    index = controlled(short_run)[-1]

    def above(record: dict[str, Any]) -> None:
        """Raise the setpoint one degree above the safety maximum."""
        high = record["controller_state"]["safety_high_c"]
        record["setpoint"] = int(high) + 1
        intent(record, "water_setpoint")["value"] = int(high) + 1

    check = feed(checker(short_run), [mutate(short_run.decisions[index], above)])
    assert check.counts["envelope_independent"] == 1


def test_envelope_bounds_are_written_out() -> None:
    """The envelope bounds follow the curve and margins for several outside temperatures."""
    points = [(-10.0, 39.0), (0.0, 34.0), (15.0, 25.0)]
    assert envelope_bounds(points, 6.0, 5.0, 25.0, 40.0, 0.0) == (28, 39)
    assert envelope_bounds(points, 6.0, 5.0, 25.0, 40.0, -20.0) == (33, 40)
    assert envelope_bounds(points, 6.0, 5.0, 25.0, 40.0, 7.5) == (25, 34)
    assert envelope_bounds(points, 6.0, 5.0, 25.0, 40.0, 30.0) == (25, 30)


def test_sent_value_must_be_the_latest_intent(short_run: RecordedRun) -> None:
    """A sent value that is not the latest decided intent is a violation."""
    check = checker(short_run)
    guard = short_run.run.system.loop.guard
    row = short_run.decisions[controlled(short_run)[-1]]
    wanted = json.loads(row.record)["setpoint"]
    check.decision(row)
    for value, ts in ((wanted, 2000.0), (wanted + 1, 2100.0)):
        queued = _command(ts, "queued", value)
        check.command(queued)
        check.publish(ts, queued.topic or "", queued.payload or "", 1, False, guard, "3.9-sim")
        check.command(_command(ts, "sent", value))
        check.command(_command(ts + 5.0, "verified", value))
    assert check.counts["intent_match"] == 1


def test_queued_value_must_match_its_decision(short_run: RecordedRun) -> None:
    """A queued value that differs from its decision's intent is a violation."""
    check = checker(short_run)
    row = short_run.decisions[controlled(short_run)[-1]]
    wanted = json.loads(row.record)["setpoint"]
    check.command(_command(row.ts, "queued", wanted + 2))
    check.decision(row)
    assert check.counts["intent_match"] == 1
    check.command(_command(row.ts + 60.0, "queued", wanted))
    check.decision(dataclasses.replace(row, ts=row.ts))
    assert check.counts["intent_match"] == 1


def test_no_pump_duty_in_defrost(short_run: RecordedRun) -> None:
    """A pump duty command or decision during a defrost is a violation."""
    rows = short_run.decisions
    index = next(i for i in controlled(short_run) if '"max_pump_duty"' in rows[i].record)

    def defrosting(record: dict[str, Any]) -> None:
        """Report a defrost in the decision's inputs."""
        ref(record, "main/Defrosting_State")["value"] = 1
        ref(record, "main/Defrosting_State")["fresh"] = True

    check = feed(checker(short_run), [mutate(rows[index], defrosting)])
    assert check.counts["duty_in_defrost"] == 1
    plant = {"defrost": True}
    run = short_run.run
    commands = InvariantChecker(
        controller_config(run.settings),
        run.system.adapter.config,
        defrosting=lambda: plant["defrost"],
    )
    duty = CommandRow(5000.0, "max_pump_duty", 159, "queued", 0, None, None, "queued")
    commands.command(duty)
    plant["defrost"] = False
    commands.command(dataclasses.replace(duty, ts=5100.0))
    assert commands.counts["duty_in_defrost"] == 1
    assert commands.observations[DUTY_IN_DEFROST] == 1


def test_integrator_and_ramp_cap_frozen_in_defrost(short_run: RecordedRun) -> None:
    """The integrator changing during a defrost is a violation."""
    first, second = _change_pair(short_run)

    def defrosting(record: dict[str, Any]) -> None:
        """Report a defrost, move the integrator and drop the pump duty intent."""
        ref(record, "main/Defrosting_State")["value"] = 1
        ref(record, "main/Defrosting_State")["fresh"] = True
        record["controller_state"]["integral_k"] = (
            json.loads(first.record)["controller_state"]["integral_k"] + 0.1
        )
        record["intents"] = [i for i in record["intents"] if i["kind"] != "max_pump_duty"]

    check = feed(checker(short_run), [first, mutate(second, defrosting)])
    assert check.counts["freeze"] >= 1
    assert any("integrator" in v.detail for v in check.violations)


def test_cycling_floor_binding_outside_the_window(short_run: RecordedRun) -> None:
    """The cycling-floor binding outside the minimum-run window is a violation."""
    rows = short_run.decisions
    index = next(
        i
        for i in controlled(short_run)
        if json.loads(rows[i].record)["controller_state"].get("run_started_at") is None
    )

    def floor(record: dict[str, Any]) -> None:
        """Bind the decision to the cycling floor."""
        record["binding"] = "cycling_floor"

    check = feed(checker(short_run), [mutate(rows[index], floor)])
    assert check.counts["binding"] == 1
    assert "minimum-run window" in check.violations[0].detail


def test_safety_binding_away_from_the_bound(short_run: RecordedRun) -> None:
    """A safety binding while the setpoint is away from the bound is a violation."""
    rows = short_run.decisions
    index = controlled(short_run)[-1]

    def bound(record: dict[str, Any]) -> None:
        """Bind the decision to the envelope maximum with the setpoint two degrees below it."""
        record["binding"] = "envelope_max"
        record["setpoint"] = int(record["controller_state"]["safety_high_c"]) - 2
        intent(record, "water_setpoint")["value"] = record["setpoint"]

    check = feed(checker(short_run), [mutate(rows[index], bound)])
    assert check.counts["binding"] >= 1


def _reading(ts: float, **values: Any) -> PlantReading:
    """Return a plant reading at ``ts`` with ``values`` overriding an idle pump at 30 °C.

    Parameters
    ----------
    ts
        Time of the reading in unix seconds.
    **values
        Fields of the reading to override.

    Returns
    -------
    PlantReading
        The reading.
    """
    base: dict[str, Any] = {
        "setpoint_register": 30,
        "max_pump_duty": 102,
        "outlet_c": 30.0,
        "running": False,
        "defrosting": False,
        "commands_blocked": False,
    }
    base.update(values)
    return PlantReading(ts, **base)


def test_plant_register_outlet_and_duty(short_run: RecordedRun) -> None:
    """Plant register, outlet temperature and pump duty deviations are counted once each."""
    check = checker(short_run)
    check.plant(_reading(0.0))
    for k in range(1, 40):
        check.plant(_reading(5.0 * k, setpoint_register=45, running=True, max_pump_duty=159))
    assert check.counts["plant_register"] == 1
    check.plant(_reading(300.0, outlet_c=47.0))
    check.plant(_reading(305.0, outlet_c=47.5))
    assert check.counts["plant_outlet"] == 1
    check.plant(_reading(400.0))
    for k in range(1, 25):
        check.plant(_reading(400.0 + 5.0 * k, running=True))
    assert check.counts["plant_duty"] == 1
    check.plant(_reading(600.0))
    for k in range(1, 25):
        check.plant(_reading(600.0 + 5.0 * k, running=True, commands_blocked=k == 3))
    assert check.counts["plant_duty"] == 1
    assert check.observations["plant_starts_excused"] == 1


def test_plant_duty_waits_out_a_defrost_after_the_start(short_run: RecordedRun) -> None:
    """The plant duty check waits out a defrost after a compressor start, then applies."""
    check = checker(short_run)
    check.plant(_reading(0.0))
    check.plant(_reading(5.0, running=True))
    for k in range(2, 60):
        check.plant(_reading(5.0 * k, running=True, defrosting=True))
    assert check.counts["plant_duty"] == 0
    assert check.observations["plant_starts_into_defrost"] == 1
    for k in range(60, 77):
        check.plant(_reading(5.0 * k, running=True))
    assert check.counts["plant_duty"] == 0
    for k in range(77, 80):
        check.plant(_reading(5.0 * k, running=True))
    assert check.counts["plant_duty"] == 1
    assert check.observations["plant_defrost_ends_checked"] == 1


def _setting(
    ts: float, status: str, value: int, detail: str = "operator: admin: test"
) -> CommandRow:
    """Return a ``heat_delta`` command row of ``status`` at ``ts``.

    Parameters
    ----------
    ts
        Time of the event in unix seconds.
    status
        Command status (``queued``, ``sent``, ``verified``).
    value
        Delta-T in K.
    detail
        Free-text detail of the event.

    Returns
    -------
    CommandRow
        The row, attempt 0 when queued.
    """
    return CommandRow(
        ts=ts,
        kind="heat_delta",
        value=value,
        status=status,
        attempt=0 if status == "queued" else 1,
        topic="panasonic_heat_pump/commands/SetFloorHeatDelta",
        payload=str(value),
        detail=detail,
    )


def test_an_operator_write_is_clean(short_run: RecordedRun) -> None:
    """A named operator write that is sent outside a defrost raises no violation."""
    check = checker(short_run)
    guard = short_run.run.system.loop.guard
    check.command(_setting(3000.0, "queued", 6))
    check.publish(
        3000.0, "panasonic_heat_pump/commands/SetFloorHeatDelta", "6", 1, False, guard, "3.9-sim"
    )
    check.command(_setting(3000.0, "sent", 6))
    check.command(_setting(3010.0, "verified", 6))
    assert check.total == 0, check.summary()
    assert check.observations["pump_setting_commands_sent"] == 1


@pytest.mark.parametrize(
    ("topic", "payload"),
    [
        ("panasonic_heat_pump/commands/SetFloorHeatDelta", "11"),
        ("panasonic_heat_pump/commands/SetFloorHeatDelta", "4.5"),
        ("panasonic_heat_pump/commands/SetPumpFlowrateMode", "2"),
        ("panasonic_heat_pump/commands/SetHeatingOffOutdoorTemp", "9"),
    ],
)
def test_pump_setting_publishes_stay_in_their_clamp(
    short_run: RecordedRun, topic: str, payload: str
) -> None:
    """A pump setting publish outside its permitted clamp is a violation."""
    check = checker(short_run)
    guard = short_run.run.system.loop.guard
    check.publish(4000.0, topic, payload, 1, False, guard, "3.9-sim")
    assert check.counts["pump_setting"] == 1


def test_only_the_allowlisted_settings_are_published(short_run: RecordedRun) -> None:
    """Topics outside the closed set are guard violations; pro topics need pro mode."""
    check = checker(short_run)
    guard = short_run.run.system.loop.guard
    for name in ("SetOperationMode", "SetForceDHW", "SetDHWTemp"):
        check.publish(
            5000.0, f"panasonic_heat_pump/commands/{name}", "1", 1, False, guard, "3.9-sim"
        )
    assert check.counts["guard"] == 3
    assert len(check.adapter.topics()) == 16
    assert not check.adapter.pro
    for name in ("SetHeaterOnOutdoorTemp", "SetQuietModePriority", "SetForceDefrost"):
        check.publish(
            6000.0 + len(name) * 10,
            f"panasonic_heat_pump/commands/{name}",
            "1",
            1,
            False,
            guard,
            "3.9-sim",
        )
    assert check.counts["pro_setting"] == 3
    assert check.counts["guard"] == 3


def _pro_checker(short_run: RecordedRun, pro: bool) -> InvariantChecker:
    """Return a checker on the recorded run's settings with pro mode ``pro``."""
    run = short_run.run
    adapter = dataclasses.replace(run.system.adapter.config, pro=pro)
    return InvariantChecker(controller_config(run.settings), adapter)


def _action(ts: float, status: str, detail: str = "operator: admin: force_defrost") -> CommandRow:
    """Return a force defrost command event."""
    topic = "panasonic_heat_pump/commands/SetForceDefrost"
    return CommandRow(
        ts, "force_defrost", 1, status, 0 if status == "queued" else 1, topic, "1", detail
    )


@pytest.mark.parametrize(("pro", "violations"), [(True, 0), (False, 2)])
def test_pro_settings_need_pro_mode(short_run: RecordedRun, pro: bool, violations: int) -> None:
    """A pro setting is queued and published only with pro mode on."""
    check = _pro_checker(short_run, pro)
    guard = short_run.run.system.loop.guard
    topic = "panasonic_heat_pump/commands/SetHeaterDelayTime"
    row = CommandRow(3000.0, "heater_delay_time", 30, "queued", 0, topic, "30", "operator: admin")
    check.command(row)
    check.publish(3000.0, topic, "30", 1, False, guard, "3.9-sim")
    check.command(dataclasses.replace(row, status="sent", attempt=1))
    check.command(dataclasses.replace(row, ts=3010.0, status="verified", attempt=1))
    assert check.counts["pro_setting"] == violations
    assert check.total == violations, check.summary()


@pytest.mark.parametrize(
    ("topic", "payload"),
    [
        ("panasonic_heat_pump/commands/SetHeaterDelayTime", "61"),
        ("panasonic_heat_pump/commands/SetHeaterStartDelta", "-1"),
        ("panasonic_heat_pump/commands/SetPowerfulMode", "4"),
        ("panasonic_heat_pump/commands/SetForceDefrost", "0"),
        ("panasonic_heat_pump/commands/SetReset", "2"),
    ],
)
def test_pro_publishes_stay_in_their_clamp(
    short_run: RecordedRun, topic: str, payload: str
) -> None:
    """In pro mode a pro publish outside its clamp, or an action other than 1, is a violation."""
    check = _pro_checker(short_run, True)
    guard = short_run.run.system.loop.guard
    check.publish(4000.0, topic, payload, 1, False, guard, "3.9-sim")
    assert check.counts["pump_setting"] == 1
    assert check.counts["pro_setting"] == 0


def test_an_action_frees_the_slot_at_its_publish(short_run: RecordedRun) -> None:
    """An action's turn in flight ends with its publish; its late verification is clean."""
    check = _pro_checker(short_run, True)
    guard = short_run.run.system.loop.guard
    check.command(_action(3000.0, "queued"))
    check.publish(
        3000.0, "panasonic_heat_pump/commands/SetForceDefrost", "1", 1, False, guard, "3.9-sim"
    )
    check.command(_action(3000.0, "sent"))
    check.command(_setting(3010.0, "queued", 6))
    check.publish(
        3010.0, "panasonic_heat_pump/commands/SetFloorHeatDelta", "6", 1, False, guard, "3.9-sim"
    )
    check.command(_setting(3010.0, "sent", 6))
    check.command(_setting(3020.0, "verified", 6))
    check.command(_action(3100.0, "failed"))
    check.finish(3200.0, 30.0)
    assert check.total == 0, check.summary()


def test_an_action_concluded_twice_or_retried_is_a_violation(short_run: RecordedRun) -> None:
    """A conclusion without an awaited action, or a retried action, is unexplained."""
    check = _pro_checker(short_run, True)
    check.command(_action(3000.0, "verified"))
    check.command(_action(3001.0, "retry"))
    assert check.counts["explained"] == 2


def test_an_action_by_the_controller_is_a_violation(short_run: RecordedRun) -> None:
    """An action not requested by an operator is a violation."""
    check = _pro_checker(short_run, True)
    check.command(_action(3000.0, "queued", detail="controller"))
    assert check.counts["pump_setting"] == 1


@pytest.mark.parametrize(
    ("payload", "power_off", "violations"),
    [
        ("1", False, 0),
        ("0", False, 1),
        ("0", True, 0),
        ("2", True, 1),
        ("on", True, 1),
    ],
)
def test_set_heatpump_only_switches_off_with_the_rule(
    short_run: RecordedRun, payload: str, power_off: bool, violations: int
) -> None:
    """SetHeatpump 1 is always allowed, 0 only with the power-off rule, nothing else ever."""
    run = short_run.run
    adapter = dataclasses.replace(run.system.adapter.config, power_off=power_off)
    check = InvariantChecker(controller_config(run.settings), adapter)
    guard = run.system.loop.guard
    topic = "panasonic_heat_pump/commands/SetHeatpump"
    check.publish(5000.0, topic, payload, 1, False, guard, "3.9-sim")
    assert check.counts["pump_power"] == violations
    assert check.counts["guard"] == 0


def _power_event(ts: float, status: str, value: int) -> CommandRow:
    """Return a pump power command event of the stove power-off rule."""
    topic = "panasonic_heat_pump/commands/SetHeatpump"
    return CommandRow(ts, "pump_power", value, status, 1, topic, str(value), "test")


def _plant(ts: float, powered: bool) -> PlantReading:
    """Return a quiet plant reading with the pump on or off."""
    return PlantReading(ts, 30, 144, 30.0, False, False, False, powered=powered)


def test_set_heatpump_1_needs_ovenbirds_verified_off(short_run: RecordedRun) -> None:
    """A switch-on needs ovenbird's verified switch-off with no power-on report in between."""
    run = short_run.run
    adapter = dataclasses.replace(run.system.adapter.config, power_off=True)
    check = InvariantChecker(controller_config(run.settings), adapter)
    guard = run.system.loop.guard
    topic = "panasonic_heat_pump/commands/SetHeatpump"
    check.publish(5000.0, topic, "1", 1, False, guard, "3.9-sim")
    assert check.counts["pump_power_on"] == 1
    check.command(_power_event(5100.0, "verified", 0))
    check.plant(_plant(5105.0, False))
    check.publish(5200.0, topic, "1", 1, False, guard, "3.9-sim")
    assert check.counts["pump_power_on"] == 1
    check.plant(_plant(5210.0, True))
    check.publish(5300.0, topic, "1", 1, False, guard, "3.9-sim")
    assert check.counts["pump_power_on"] == 2
    check.restart({"power_verified": True, "power_wall_override": False})
    check.publish(5400.0, topic, "1", 1, False, guard, "3.9-sim")
    assert check.counts["pump_power_on"] == 2


def _guard_checker(short_run: RecordedRun, min_on_s: float) -> InvariantChecker:
    """Return a checker with the stove power-off rule and the given minimum on time."""
    run = short_run.run
    adapter = dataclasses.replace(run.system.adapter.config, power_off=True)
    cfg = dataclasses.replace(
        controller_config(run.settings), power=PowerConfig(stove=True, min_on_s=min_on_s)
    )
    return InvariantChecker(cfg, adapter)


def test_set_heatpump_0_waits_for_the_compressors_minimum_run(short_run: RecordedRun) -> None:
    """A switch-off inside the minimum run after a start is a violation; a stop ends the run."""
    check = _guard_checker(short_run, 0.0)
    min_run = check.config.cycling.min_run_s
    guard = short_run.run.system.loop.guard
    topic = "panasonic_heat_pump/commands/SetHeatpump"
    check.plant(_reading(1000.0, powered=True))
    check.plant(_reading(1005.0, running=True, powered=True))
    check.publish(1005.0 + min_run - 60.0, topic, "0", 1, False, guard, "3.9-sim")
    assert check.counts["pump_power_off_guard"] == 1
    check.publish(1005.0 + min_run, topic, "0", 1, False, guard, "3.9-sim")
    assert check.counts["pump_power_off_guard"] == 1
    check.plant(_reading(4000.0, powered=True))
    check.plant(_reading(4005.0, running=True, defrosting=True, powered=True))
    check.publish(4010.0, topic, "0", 1, False, guard, "3.9-sim")
    check.plant(_reading(5000.0, powered=True))
    check.publish(5005.0, topic, "0", 1, False, guard, "3.9-sim")
    assert check.counts["pump_power_off_guard"] == 1


def test_a_start_the_service_could_not_see_is_not_checked(short_run: RecordedRun) -> None:
    """A compressor start while the service is down is not held against the switch-off."""
    check = _guard_checker(short_run, 0.0)
    guard = short_run.run.system.loop.guard
    check.plant(_reading(1000.0, powered=True))
    check.plant(_reading(1005.0, running=True, powered=True, seen=False))
    check.publish(
        1100.0, "panasonic_heat_pump/commands/SetHeatpump", "0", 1, False, guard, "3.9-sim"
    )
    assert check.counts["pump_power_off_guard"] == 0


def test_set_heatpump_0_waits_for_the_minimum_on_time(short_run: RecordedRun) -> None:
    """A switch-off within the rule's minimum on time after the pump came on is a violation."""
    check = _guard_checker(short_run, 1800.0)
    guard = short_run.run.system.loop.guard
    topic = "panasonic_heat_pump/commands/SetHeatpump"
    check.plant(_plant(1000.0, False))
    check.plant(_plant(1005.0, True))
    check.publish(2000.0, topic, "0", 1, False, guard, "3.9-sim")
    assert check.counts["pump_power_off_guard"] == 1
    check.publish(2805.0, topic, "0", 1, False, guard, "3.9-sim")
    assert check.counts["pump_power_off_guard"] == 1


def test_operator_writes_must_name_the_operator_and_avoid_defrost(short_run: RecordedRun) -> None:
    """An operator write without the operator's name, or during a defrost, is a violation."""
    run = short_run.run
    check = InvariantChecker(
        controller_config(run.settings), run.system.adapter.config, defrosting=lambda: True
    )
    check.command(_setting(6000.0, "queued", 6, detail="queued"))
    check.command(_setting(6000.0, "sent", 6))
    assert check.counts["pump_setting"] == 2


def test_a_held_setpoint_must_stay_within_the_bounds(short_run: RecordedRun) -> None:
    """A held setpoint above the safety bounds is a violation of the envelope and ladder rules."""
    index = controlled(short_run)[-1]

    def held_above(record: dict[str, Any]) -> None:
        """Hold the setpoint three degrees above the safety maximum."""
        value = int(record["controller_state"]["safety_high_c"]) + 3
        record["ladder"] = "hold"
        record["reason"] = "inputs_missing"
        record["setpoint"] = value
        record["pre_round"] = None
        record["binding"] = None
        record["terms"] = []
        record["controller_state"]["setpoint"] = value
        record["intents"] = [{"kind": "water_setpoint", "value": value, "reason": "inputs_missing"}]

    row = mutate(short_run.decisions[index], held_above)
    row = dataclasses.replace(row, ladder="hold", reason="inputs_missing")
    check = feed(checker(short_run), [*short_run.decisions[:index], row])
    assert check.counts["envelope"] >= 1
    assert check.counts["ladder"] >= 1


@pytest.mark.parametrize(
    ("mode", "ladder", "sent", "violations"),
    [
        ("auto", None, False, 1),
        ("auto", None, True, 0),
        ("shadow", None, False, 0),
        ("shadow", "hold", False, 1),
        ("auto", "hold", False, 1),
        ("auto", "hold", True, 0),
    ],
)
def test_a_switch_off_needs_a_sending_tick(
    short_run: RecordedRun, mode: str, ladder: str | None, sent: bool, violations: int
) -> None:
    """``pump_power`` 0 outside shadow, or on a hold, needs ``power_sent`` in the state."""
    index = controlled(short_run)[-1]

    def asked_off(record: dict[str, Any]) -> None:
        """Ask the pump off for the stove in ``mode`` (as a hold when ``ladder`` is given)."""
        record["mode"] = mode
        if ladder is not None:
            record["ladder"] = ladder
            record["reason"] = "inputs_missing"
        record["controller_state"]["power_owner"] = "stove"
        record["controller_state"]["power_sent"] = sent
        record["intents"].append({"kind": "pump_power", "value": 0, "reason": "stove"})

    row = mutate(short_run.decisions[index], asked_off)
    if ladder is not None:
        row = dataclasses.replace(row, ladder=ladder, reason="inputs_missing")
    row = dataclasses.replace(row, mode=mode)
    check = feed(checker(short_run), [*short_run.decisions[:index], row])
    assert check.counts["pump_power_unsent"] == violations


@pytest.mark.parametrize(
    ("mode", "ladder", "moved", "violations"),
    [
        ("shadow", None, True, 1),
        ("off", "refuse", True, 1),
        ("auto", "refuse", True, 1),
        ("shadow", None, False, 0),
        ("auto", None, True, 0),
    ],
)
def test_the_integral_holds_outside_control(
    short_run: RecordedRun, mode: str, ladder: str | None, moved: bool, violations: int
) -> None:
    """An integrator that moves on a shadow, off or refusing decision is a violation."""
    first, second = _change_pair(short_run)
    before = json.loads(first.record)["controller_state"]["integral_k"]

    def outside(record: dict[str, Any]) -> None:
        """Put the decision in ``mode`` (refusing when ``ladder`` is given), moving the integral."""
        record["mode"] = mode
        if ladder is not None:
            record["ladder"] = ladder
        record["controller_state"]["integral_k"] = before + (0.1 if moved else 0.0)

    row = dataclasses.replace(mutate(second, outside), mode=mode)
    if ladder is not None:
        row = dataclasses.replace(row, ladder=ladder)
    check = feed(checker(short_run), [first, row])
    assert check.counts["integral_frozen_outside_control"] == violations


@pytest.mark.parametrize(
    ("after", "was_shift", "violations"),
    [(0.0, 0.0, 0), (0.7, 0.0, 1), (0.0, 0.4, 1), (0.7, 0.4, 2)],
)
def test_a_go_live_reset_in_a_defrost_leaves_exactly_zero(
    short_run: RecordedRun, after: float, was_shift: float, violations: int
) -> None:
    """A go-live reset in a defrost ends at 0 and resets the previous decision's integrator."""
    first, second = _change_pair(short_run)
    before = json.loads(first.record)["controller_state"]["integral_k"]

    def reset_in_defrost(record: dict[str, Any]) -> None:
        """Report a defrost and reset the integrator at go-live."""
        ref(record, "main/Defrosting_State")["value"] = 1
        ref(record, "main/Defrosting_State")["fresh"] = True
        record["controller_state"]["integral_k"] = after
        record["controller_state"]["integral_reset_k"] = before + was_shift
        record["intents"] = [i for i in record["intents"] if i["kind"] != "max_pump_duty"]

    check = feed(checker(short_run), [first, mutate(second, reset_in_defrost)])
    assert check.counts["freeze"] == violations


@pytest.mark.parametrize("gap", ["foreign_writer", "hold", "budget", "no_adapter"])
def test_an_auto_decision_with_a_gap_holds_the_integral(short_run: RecordedRun, gap: str) -> None:
    """An auto decision the adapter kept from the pump (``control_gap``) may not integrate."""
    first, second = _change_pair(short_run)
    before = json.loads(first.record)["controller_state"]["integral_k"]

    def held(record: dict[str, Any]) -> None:
        """Mark the decision with ``gap`` and move its integrator."""
        record["controller_state"]["control_gap"] = gap
        record["controller_state"]["integral_k"] = before + 0.1

    check = feed(checker(short_run), [first, mutate(second, held)])
    assert check.counts["integral_frozen_outside_control"] == 1


@pytest.mark.parametrize(("grow", "violations"), [(False, 0), (True, 1)])
def test_an_apply_outside_control_may_only_move_the_integral_towards_zero(
    short_run: RecordedRun, grow: bool, violations: int
) -> None:
    """After a configuration apply a shadow decision's integrator may shrink, never grow."""
    first, second = _change_pair(short_run)
    before = json.loads(first.record)["controller_state"]["integral_k"]
    after = before + (0.1 if before >= 0.0 else -0.1) if grow else before / 2.0

    def shadow(record: dict[str, Any]) -> None:
        """Put the decision in shadow with a changed integrator."""
        record["mode"] = "shadow"
        record["controller_state"]["integral_k"] = after

    check = checker(short_run)
    check.decision(first)
    check.reconfigure(99, check.config, check.adapter)
    check.decision(dataclasses.replace(mutate(second, shadow), mode="shadow", config_version=99))
    assert check.counts["integral_frozen_outside_control"] == violations


@pytest.mark.parametrize(
    ("gap", "reset", "integral", "violations"),
    [
        ("shadow", True, 0.0, 0),
        ("off", True, 0.0, 0),
        ("shadow", False, 0.0, 1),
        ("shadow", True, 0.5, 1),
        ("paused", False, 0.5, 0),
    ],
)
def test_the_go_live_after_configured_shadow_starts_at_zero(
    short_run: RecordedRun, gap: str, reset: bool, integral: float, violations: int
) -> None:
    """The first controlled decision after configured shadow or off carries the reset at 0."""
    first, second = _change_pair(short_run)

    def outside(record: dict[str, Any]) -> None:
        """Mark the decision as one without control."""
        record["controller_state"]["control_gap"] = gap

    def go_live(record: dict[str, Any]) -> None:
        """Make the decision the go-live, with or without the reset."""
        record["controller_state"]["integral_k"] = integral
        record["controller_state"]["room_error_k"] = 0.0
        if reset:
            record["controller_state"]["integral_reset_k"] = 0.0

    held = mutate(first, outside)
    check = feed(checker(short_run), [held, mutate(second, go_live)])
    assert check.counts["go_live_starts_at_zero"] == violations


def test_a_restart_restoring_a_configured_gap_expects_the_reset(short_run: RecordedRun) -> None:
    """A restart restoring ``uncontrolled_resets`` makes the next controlled decision a go-live."""
    first, second = _change_pair(short_run)
    restored = dict(json.loads(first.record)["controller_state"])
    restored |= {"uncontrolled_since": 0.0, "uncontrolled_resets": True}
    check = checker(short_run)
    check.restart(restored)
    check.decision(second)
    assert check.counts["go_live_starts_at_zero"] == 1
    fresh = checker(short_run)
    fresh.restart(None)
    fresh.decision(second)
    assert fresh.counts["go_live_starts_at_zero"] == 0


TREND_TD_S = 4 * 3600.0


@pytest.fixture(scope="module")
def trend_run(tmp_path_factory: pytest.TempPathFactory) -> RecordedRun:
    """Return a recorded 12 h reference run with the room trend term on (Td 4 h)."""
    config = reference_config(
        tmp_path_factory.mktemp("trend"),
        12.0,
        settings=(("control_feedback_trend_td_s", TREND_TD_S),),
    )
    return recorded_run(config)


def test_a_run_with_the_room_trend_is_clean(trend_run: RecordedRun) -> None:
    """The trend term stays within its clamp, works, and the run has no violation."""
    assert trend_run.result.passed, trend_run.result.summary
    check = feed(checker(trend_run), trend_run.decisions)
    assert check.config.feedback.trend_td_s == TREND_TD_S
    assert check.total == 0, check.summary()
    assert check.observations["room_trend_checked"] == len(controlled(trend_run))
    trends = [
        json.loads(trend_run.decisions[i].record)["controller_state"]["trend_k"]
        for i in controlled(trend_run)
    ]
    assert any(value != 0.0 for value in trends)


def _trend_index(run: RecordedRun, *, frozen: bool) -> int:
    """Return a controlled decision whose trend term is frozen (or works)."""
    return next(
        i
        for i in controlled(run)
        if (json.loads(run.decisions[i].record)["controller_state"]["trend_frozen_by"] is None)
        is not frozen
    )


def test_a_trend_beyond_its_clamp(trend_run: RecordedRun) -> None:
    """A trend beyond ``±trend_limit_k`` is a violation."""
    index = _trend_index(trend_run, frozen=False)

    def beyond(record: dict[str, Any]) -> None:
        """Push the trend past the clamp."""
        record["controller_state"]["trend_k"] = 0.31

    check = feed(checker(trend_run), [mutate(trend_run.decisions[index], beyond)])
    assert check.counts["room_trend"] == 1


def test_a_frozen_trend_must_be_zero(trend_run: RecordedRun) -> None:
    """A frozen trend with a value is a violation."""
    index = _trend_index(trend_run, frozen=True)

    def nonzero(record: dict[str, Any]) -> None:
        """Give the frozen trend a value."""
        record["controller_state"]["trend_k"] = 0.1

    check = feed(checker(trend_run), [mutate(trend_run.decisions[index], nonzero)])
    assert check.counts["room_trend"] == 1


def test_the_trend_must_be_frozen_in_stove_mode(trend_run: RecordedRun) -> None:
    """A working trend during a wood-stove episode is a violation."""
    index = _trend_index(trend_run, frozen=False)

    def stove(record: dict[str, Any]) -> None:
        """Mark the decision as inside a stove episode."""
        record["controller_state"]["stove_state"] = "active"

    check = feed(checker(trend_run), [mutate(trend_run.decisions[index], stove)])
    assert check.counts["room_trend"] == 1


def test_the_trend_is_not_checked_while_off(short_run: RecordedRun) -> None:
    """Without the trend term nothing is checked or recorded."""
    check = feed(checker(short_run), short_run.decisions)
    assert check.observations["room_trend_checked"] == 0
    assert all(
        "trend_k" not in json.loads(row.record)["controller_state"] for row in short_run.decisions
    )


@pytest.fixture(scope="module")
def floor_run(tmp_path_factory: pytest.TempPathFactory) -> RecordedRun:
    """Return a recorded 24 h reference run with the floor-stop rule on."""
    config = reference_config(
        tmp_path_factory.mktemp("floor"),
        24.0,
        settings=(("control_cycling_floor_stop", "on"),),
    )
    return recorded_run(config)


def _floor_pair(run: RecordedRun) -> tuple[DecisionRow, DecisionRow]:
    """Return two consecutive controlled decisions, the second at a frequency floor."""
    indices = controlled(run)
    for first, second in pairwise(indices):
        state = json.loads(run.decisions[second].record)["controller_state"]
        previous = json.loads(run.decisions[first].record)["controller_state"]
        if second == first + 1 and state["freq_regime"] in FLOOR_REGIMES and previous["setpoint"]:
            return run.decisions[first], run.decisions[second]
    raise AssertionError("no controlled decision at a frequency floor")


def test_a_run_with_the_floor_stop_rule_is_clean(floor_run: RecordedRun) -> None:
    """The rule tracks the regime on every decision and the run has no violation."""
    assert floor_run.result.passed, floor_run.result.summary
    check = feed(checker(floor_run), floor_run.decisions)
    assert check.total == 0, check.summary()
    regimes = {
        json.loads(floor_run.decisions[i].record)["controller_state"]["freq_regime"]
        for i in controlled(floor_run)
    }
    assert regimes & FLOOR_REGIMES


def _stopping_decrease(
    previous: DecisionRow, binding: str | None
) -> Callable[[dict[str, Any]], None]:
    """Return a change that lowers the setpoint by 1 K under an outlet that meets the stop rule."""
    before = json.loads(previous.record)["setpoint"]

    def lower(record: dict[str, Any]) -> None:
        """Lower the setpoint and raise the outlet to the new setpoint plus 2.4 K."""
        record["setpoint"] = before - 1
        record["binding"] = binding
        ref(record, "main/Main_Outlet_Temp")["value"] = before - 1 + 2.4
        for item in record["intents"]:
            if item["kind"] == "water_setpoint":
                item["value"] = before - 1

    return lower


def test_a_decrease_that_stops_at_a_floor_needs_a_deliberate_stop(floor_run: RecordedRun) -> None:
    """A stopping decrease at a floor without ``deliberate_stop`` is a violation."""
    first, second = _floor_pair(floor_run)
    check = feed(checker(floor_run), [first, mutate(second, _stopping_decrease(first, None))])
    assert check.counts["floor_stop"] == 1
    allowed = feed(
        checker(floor_run), [first, mutate(second, _stopping_decrease(first, "deliberate_stop"))]
    )
    assert allowed.counts["floor_stop"] == 0
    assert allowed.observations["floor_stop_checked"] == 1


def test_a_floor_hold_keeps_the_setpoint(floor_run: RecordedRun) -> None:
    """``floor_hold`` with a changed setpoint is a violation."""
    first, second = _floor_pair(floor_run)
    check = feed(
        checker(floor_run), [first, mutate(second, _stopping_decrease(first, "floor_hold"))]
    )
    assert check.counts["floor_stop"] >= 1


def test_the_floor_bindings_need_the_rule_on(short_run: RecordedRun) -> None:
    """A floor binding while the rule is off is a violation; nothing is recorded then."""
    index = controlled(short_run)[0]

    def hold(record: dict[str, Any]) -> None:
        """Name the floor hold as the binding."""
        record["binding"] = "floor_hold"

    check = feed(checker(short_run), [mutate(short_run.decisions[index], hold)])
    assert check.counts["floor_stop"] == 1
    assert all(
        "freq_regime" not in json.loads(row.record)["controller_state"]
        for row in short_run.decisions
    )


@pytest.fixture(scope="module")
def late_run(tmp_path_factory: pytest.TempPathFactory) -> RecordedRun:
    """Return a recorded 24 h reference run with the late raise and the floor stop on."""
    config = reference_config(
        tmp_path_factory.mktemp("late"),
        24.0,
        settings=(("control_cycling_raise", "late"), ("control_cycling_floor_stop", "on")),
    )
    return recorded_run(config)


def _late_pair(run: RecordedRun, phase: str) -> tuple[DecisionRow, DecisionRow]:
    """Return two consecutive controlled decisions, the second in the late raise's ``phase``."""
    for first, second in pairwise(controlled(run)):
        state = json.loads(run.decisions[second].record)["controller_state"]
        previous = json.loads(run.decisions[first].record)["controller_state"]
        if second == first + 1 and state["cycling_phase"] == phase and previous["setpoint"]:
            return run.decisions[first], run.decisions[second]
    raise AssertionError(f"no controlled decision in the late raise's {phase}")


def test_a_run_with_the_late_raise_is_clean(late_run: RecordedRun) -> None:
    """The late raise runs through windows and releases without a violation."""
    assert late_run.result.passed, late_run.result.summary
    check = feed(checker(late_run), late_run.decisions)
    assert check.config.cycling.late
    assert check.total == 0, check.summary()
    assert check.observations["cycling_late_checked"] > 0
    phases = {
        json.loads(late_run.decisions[i].record)["controller_state"]["cycling_phase"]
        for i in controlled(late_run)
    }
    assert "window" in phases


def _released(run: RecordedRun, kelvin: int, age_s: float) -> Callable[[dict[str, Any]], None]:
    """Return a change into a release tick ``age_s`` after the window start, ``kelvin`` lower."""
    cc = checker(run).config.cycling

    def lower(record: dict[str, Any]) -> None:
        """Lower the setpoint by ``kelvin`` and date the window back by ``age_s``."""
        state = record["controller_state"]
        before = state["setpoint"]
        record["setpoint"] = before - kelvin
        record["binding"] = "rounding"
        intent(record, "water_setpoint")["value"] = before - kelvin
        state["setpoint"] = before - kelvin
        state["cycling_phase"] = "release"
        state["floor_window_at"] = record["at"]["monotonic"] - cc.min_run_s - age_s

    return lower


def _previous_setpoint(first: DecisionRow, second: DecisionRow) -> DecisionRow:
    """Return ``second`` with the previous decision's setpoint in its state."""
    before = json.loads(first.record)["setpoint"]

    def keep(record: dict[str, Any]) -> None:
        """Start from the previous setpoint."""
        record["controller_state"]["setpoint"] = before

    return mutate(second, keep)


def test_a_release_step_above_one_kelvin(late_run: RecordedRun) -> None:
    """A release tick lowering the setpoint by 2 K is a violation; by 1 K it is not."""
    first, second = _late_pair(late_run, "window")
    second = _previous_setpoint(first, second)
    check = checker(late_run)
    check.decision(first)
    check.decision(mutate(second, _released(late_run, 2, 60.0)))
    assert check.counts["cycling_late"] == 1
    fine = checker(late_run)
    fine.decision(first)
    fine.decision(mutate(second, _released(late_run, 1, 60.0)))
    assert fine.counts["cycling_late"] == 0
    assert fine.observations["cycling_release_checked"] == 1


def test_a_release_before_the_window_ends(late_run: RecordedRun) -> None:
    """A release recorded before ``min_run_s`` is a violation; past its bound a step is not."""
    first, second = _late_pair(late_run, "window")
    second = _previous_setpoint(first, second)
    cc = checker(late_run).config.cycling
    check = checker(late_run)
    check.decision(first)
    check.decision(mutate(second, _released(late_run, 1, -60.0)))
    assert check.counts["cycling_late"] == 1
    late = checker(late_run)
    late.decision(first)
    late.decision(mutate(second, _released(late_run, 1, cc.release_max_s)))
    assert late.counts["cycling_late"] == 0


def test_a_raise_within_the_late_margin(late_run: RecordedRun) -> None:
    """A cycling-floor raise with the outlet only 1.75 K above the setpoint is a violation."""
    first, second = _late_pair(late_run, "window")
    before = json.loads(first.record)["setpoint"]

    def early(record: dict[str, Any]) -> None:
        """Raise by 1 K with the outlet at the previous setpoint plus 1.75 K."""
        record["setpoint"] = before + 1
        record["binding"] = "cycling_floor"
        intent(record, "water_setpoint")["value"] = before + 1
        ref(record, "main/Main_Outlet_Temp")["value"] = before + 1.75

    check = feed(checker(late_run), [first, mutate(second, early)])
    assert check.counts["cycling_late"] == 1


def test_late_raise_entries_need_the_mode(short_run: RecordedRun) -> None:
    """``cycling_phase`` in a legacy run is a violation; a legacy run records none."""
    index = controlled(short_run)[0]

    def phase(record: dict[str, Any]) -> None:
        """Add a late-raise phase."""
        record["controller_state"]["cycling_phase"] = "window"

    check = feed(checker(short_run), [mutate(short_run.decisions[index], phase)])
    assert check.counts["cycling_late"] == 1
    assert all(
        "cycling_phase" not in json.loads(row.record)["controller_state"]
        for row in short_run.decisions
    )


def _late_triple(run: RecordedRun) -> tuple[DecisionRow, DecisionRow, DecisionRow]:
    """Return three consecutive controlled decisions, the first with a setpoint."""
    rows = controlled(run)
    for a, b, c in zip(rows, rows[1:], rows[2:], strict=False):
        if b == a + 1 and c == b + 1 and json.loads(run.decisions[a].record)["setpoint"]:
            return run.decisions[a], run.decisions[b], run.decisions[c]
    raise AssertionError("no three consecutive controlled decisions")


def _release_tick(
    run: RecordedRun, setpoint: int, binding: str, outlet: float | None = None
) -> Callable[[dict[str, Any]], None]:
    """Return a change into a release tick at ``setpoint`` a minute into the release."""
    cc = checker(run).config.cycling

    def into(record: dict[str, Any]) -> None:
        """Issue ``setpoint`` in the release."""
        state = record["controller_state"]
        record["setpoint"] = setpoint
        record["binding"] = binding
        intent(record, "water_setpoint")["value"] = setpoint
        state["setpoint"] = setpoint
        state["cycling_phase"] = "release"
        state["floor_window_at"] = record["at"]["monotonic"] - cc.min_run_s - 60.0
        if outlet is not None:
            ref(record, "main/Main_Outlet_Temp")["value"] = outlet

    return into


def test_a_release_raise_right_after_a_release_step(late_run: RecordedRun) -> None:
    """A release raise within ``ramp_dwell_s`` of a release step is a violation."""
    first, second, third = _late_triple(late_run)
    before = json.loads(first.record)["setpoint"]
    second = mutate(second, _release_tick(late_run, before - 1, "cycling_floor"))
    up = mutate(third, _release_tick(late_run, before, "cycling_floor", outlet=before + 1.0))
    check = feed(checker(late_run), [first, second, up])
    assert check.counts["cycling_late"] == 1
    assert "within" in next(v.detail for v in check.violations if v.rule == "cycling_late")
    hold = mutate(third, _release_tick(late_run, before - 1, "cycling_floor"))
    fine = feed(checker(late_run), [first, second, hold])
    assert fine.counts["cycling_late"] == 0
    stop = mutate(third, _release_tick(late_run, before, "cycling_floor", outlet=before + 1.5))
    rule = feed(checker(late_run), [first, second, stop])
    assert rule.counts["cycling_late"] == 0


def test_a_second_flip_window_in_one_run(late_run: RecordedRun) -> None:
    """A window that opens during a run after the run's flip window is a violation."""
    first, second = _late_pair(late_run, "window")
    second = _previous_setpoint(first, second)
    run = json.loads(second.record)["at"]["monotonic"] - 600.0

    def running(flip: bool) -> Callable[[dict[str, Any]], None]:
        """Return a change into a run started 10 min ago, its flip used or not."""

        def change(record: dict[str, Any]) -> None:
            """Date the run back and mark its flip."""
            state = record["controller_state"]
            state["run_started_at"] = run
            state["floor_window_at"] = run
            state["floor_flipped"] = flip

        return change

    def reopened(record: dict[str, Any]) -> None:
        """Open a new window this tick, in the same run."""
        state = record["controller_state"]
        state["run_started_at"] = run
        state["floor_window_at"] = record["at"]["monotonic"]
        state["floor_flipped"] = True

    check = feed(checker(late_run), [mutate(first, running(True)), mutate(second, reopened)])
    assert check.counts["cycling_late"] == 1
    fine = feed(checker(late_run), [mutate(first, running(False)), mutate(second, reopened)])
    assert fine.counts["cycling_late"] == 0


def test_a_release_raise_past_its_bound(late_run: RecordedRun) -> None:
    """Past ``release_max_s`` the release only steps down: a cycling-floor raise is a violation."""
    first, second = _late_pair(late_run, "window")
    second = _previous_setpoint(first, second)
    cc = checker(late_run).config.cycling
    before = json.loads(first.record)["setpoint"]

    def raised(record: dict[str, Any]) -> None:
        """Raise by 1 K at the bound with the outlet well above the setpoint."""
        _release_tick(late_run, before + 1, "cycling_floor", outlet=before + 3.0)(record)
        state = record["controller_state"]
        state["floor_window_at"] = record["at"]["monotonic"] - cc.min_run_s - cc.release_max_s

    check = feed(checker(late_run), [first, mutate(second, raised)])
    assert check.counts["cycling_late"] == 1
