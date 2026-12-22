"""The time schedule inside the controller: room target, quiet, power and feature switches."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, time, timedelta
from typing import Any

import pytest

from ovenbird_core.control import (
    CommandIntent,
    IntentKind,
    Mode,
    OvenbirdConfig,
    OvenbirdController,
    OvenbirdState,
    Override,
    OverrideKind,
    PlanSlice,
    PlanSource,
    PowerCause,
    PowerCommand,
    PowerConfig,
    QuietModeConfig,
    QuietWindow,
    ReasonCode,
    StepResult,
    StoveConfig,
    SummerConfig,
    carry_state,
    state_from_flat,
)
from ovenbird_core.control.schedule import (
    ScheduleAction,
    ScheduleConditions,
    ScheduleConfig,
    ScheduleEntry,
)
from ovenbird_core.control.synthetic import PlantView, synthetic_inputs
from ovenbird_core.instant import Instant

START = datetime(2026, 12, 14, 20, 0, tzinfo=UTC)
MINUTE = 60.0
COMFORT = 21.0
DAILY = frozenset(range(7))


def entry(
    id: int, at: str, action: ScheduleAction, value: float | None = None, **conditions: float
) -> ScheduleEntry:
    """Return a daily entry at ``HH:MM`` UTC."""
    return ScheduleEntry(
        id, DAILY, time.fromisoformat(at), action, value, ScheduleConditions(**conditions)
    )


def schedule(*entries: ScheduleEntry, **overrides: Any) -> ScheduleConfig:
    """Return a UTC schedule with a 3 K setback."""
    values: dict[str, Any] = {"timezone": "UTC", "setback_k": 3.0}
    values.update(overrides)
    return ScheduleConfig(entries, **values)


SETBACK = schedule(
    entry(1, "07:00", ScheduleAction.ROOM_COMFORT),
    entry(3, "20:30", ScheduleAction.ROOM_SETBACK),
)


def config(sched: ScheduleConfig | None, **overrides: Any) -> OvenbirdConfig:
    """Return the mixed preset with ``sched``."""
    values: dict[str, Any] = {"comfort_room_c": COMFORT, "schedule": sched}
    values.update(overrides)
    return OvenbirdConfig.preset("mixed", **values)


class Run:
    """Step a controller once a minute from :data:`START`, playing a perfect command adapter."""

    def __init__(self, cfg: OvenbirdConfig, state: OvenbirdState | None = None) -> None:
        """Start a run of ``cfg``."""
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
        override: Override | None = None,
        room_override: Override | None = None,
        plan: PlanSlice | None = None,
        room_signal: str | None = "ha/sensor.living_room_temperature",
        **plant: Any,
    ) -> StepResult[OvenbirdState]:
        """Step once with the room at ``room`` and the pump reporting ``pump`` in ``mode``."""
        if self.command is PowerCommand.SENT and pump == 0:
            self.command = PowerCommand.VERIFIED
        now = Instant(self.t, START + timedelta(seconds=self.t))
        inputs = synthetic_inputs(
            now,
            PlantView(room=room, heatpump_state=pump, **plant),
            mode=mode,
            override=override,
            room_override=room_override,
            plan=plan,
            room_signal=room_signal,
        )
        result = self.ctrl.step(self.state, replace(inputs, power_command=self.command))
        self.state = result.state
        self.t += MINUTE
        if self.state.power_owner is None or not self.state.power_sent:
            self.command = PowerCommand.NONE
        elif power(result) is not None and self.command is PowerCommand.NONE and mode is Mode.AUTO:
            self.command = PowerCommand.SENT
        return result

    def until(self, hh_mm: str, *args: Any, **kwargs: Any) -> StepResult[OvenbirdState]:
        """Step until the clock reaches ``hh_mm`` UTC (same or next day); return the last."""
        target = time.fromisoformat(hh_mm)
        result = self.step(*args, **kwargs)
        while (START + timedelta(seconds=self.t)).time() != target:
            result = self.step(*args, **kwargs)
        return result


def owner(run: Run) -> PowerCause | None:
    """Return the run's power owner now."""
    return run.state.power_owner


def power(result: StepResult[OvenbirdState]) -> CommandIntent | None:
    """Return the pump power intent of a decision."""
    return next((i for i in result.intents if i.kind is IntentKind.PUMP_POWER), None)


def quiet(result: StepResult[OvenbirdState]) -> int | None:
    """Return the quiet intent's level."""
    return next((i.value for i in result.intents if i.kind is IntentKind.QUIET_MODE), None)


def term(result: StepResult[OvenbirdState], name: str) -> Any:
    """Return the decision term ``name`` (``None`` when absent)."""
    return next((t for t in result.decision.terms if t.name == name), None)


def test_without_a_schedule_nothing_is_recorded() -> None:
    """No schedule: no term, no state keys, no clause."""
    result = Run(config(None)).step()
    assert term(result, "schedule") is None
    assert not any(k.startswith("schedule") for k in result.decision.controller_state)
    assert "schedule" not in result.decision.note


def test_a_setback_moves_the_room_target_and_says_so() -> None:
    """At 20:30 the setback lowers the room target by 3 K; the note names the entry."""
    run = Run(config(SETBACK))
    before = run.step()
    assert before.decision.controller_state["room_target_c"] == pytest.approx(COMFORT)
    assert before.decision.controller_state["schedule_room_entry"] == 1
    assert before.decision.reason is not ReasonCode.SCHEDULE
    after = run.until("20:31")
    state = after.decision.controller_state
    assert state["room_target_c"] == pytest.approx(18.0)
    assert state["schedule_room"] == pytest.approx(18.0)
    assert state["schedule_room_entry"] == 3
    assert state["schedule_room_paused"] is None
    assert after.decision.reason is ReasonCode.SCHEDULE
    assert "schedule: setback 18.0 °C since 20:30 (daily entry 3)" in after.decision.note
    assert term(after, "schedule").value == 0.0


def test_away_and_boost_win_over_the_schedule() -> None:
    """A manual room target replaces the scheduled one (paused, noted)."""
    run = Run(config(SETBACK))
    run.until("20:31")
    boost = Override(OverrideKind.ROOM_TARGET, 1.0)
    result = run.step(room_override=boost)
    state = result.decision.controller_state
    assert state["room_target_c"] == pytest.approx(COMFORT + 1.0)
    assert state["schedule_room_paused"] == "room_target"
    assert "manual room target or away is active" in result.decision.note


def test_the_plan_stays_on_top_of_the_schedule() -> None:
    """Target = scheduled comfort + plan offset."""
    run = Run(config(SETBACK))
    run.until("20:31")
    now = START + timedelta(seconds=run.t)
    plan = PlanSlice(
        -0.5,
        ReasonCode.PLAN_SETBACK,
        Instant(run.t - 60.0, now - timedelta(minutes=1)),
        Instant(run.t + 3600.0, now + timedelta(hours=1)),
        PlanSource.OPTIMISER,
    )
    result = run.step(plan=plan)
    assert result.decision.controller_state["room_target_c"] == pytest.approx(17.5)


def test_without_a_room_sensor_the_setback_maps_to_water() -> None:
    """No room value: the scheduled shift goes through the curve slope."""
    run = Run(config(SETBACK))
    result = run.until("20:31", room=None, room_signal=None)
    scheduled = term(result, "schedule")
    assert scheduled.value < 0.0
    assert "mapped via curve slope" in scheduled.note


def test_the_day_shift_entry_pauses_a_rule_slice() -> None:
    """With the day shift switched off by the schedule a rule slice has no effect."""
    sched = schedule(entry(2, "19:00", ScheduleAction.DAY_SHIFT, 0))
    run = Run(config(sched))
    now = START
    plan = PlanSlice(
        0.5,
        ReasonCode.PLAN_PREHEAT,
        Instant(-60.0, now - timedelta(minutes=1)),
        Instant(3600.0, now + timedelta(hours=1)),
        PlanSource.RULE,
    )
    result = run.step(plan=plan)
    assert "schedule has the day shift off" in result.decision.note
    assert result.decision.controller_state["room_target_c"] == pytest.approx(COMFORT)
    assert result.decision.controller_state["schedule_day_shift"] == 0
    assert "Schedule: day shift off since 19:00 (daily entry 2)" in result.decision.note


@pytest.mark.parametrize(("window", "scheduled", "expected"), [(1, 2, 2), (3, 1, 3), (None, 2, 2)])
def test_the_stricter_quiet_level_wins(window: int | None, scheduled: int, expected: int) -> None:
    """Quiet windows and quiet entries coexist: the higher level is asked."""
    windows = () if window is None else (QuietWindow(time(0), time(23, 59), window),)
    quiet_cfg = QuietModeConfig(windows, "UTC")
    sched = schedule(entry(5, "19:00", ScheduleAction.QUIET, scheduled))
    assert quiet(Run(config(sched, quiet=quiet_cfg)).step()) == expected


def test_a_quiet_entry_without_windows_asks_its_level() -> None:
    """A quiet entry alone asks its level; level 0 asks quiet off."""
    sched = schedule(
        entry(5, "19:00", ScheduleAction.QUIET, 2), entry(6, "20:30", ScheduleAction.QUIET, 0)
    )
    run = Run(config(sched))
    assert quiet(run.step()) == 2
    assert quiet(run.until("20:31")) == 0


def test_stove_detection_off_blocks_an_automatic_episode() -> None:
    """The schedule switching stove detection off keeps the room heat from entering stove mode."""
    sched = schedule(entry(4, "19:00", ScheduleAction.STOVE_DETECTION, 0))
    off = Run(config(sched, stove=StoveConfig()))
    for _ in range(3):
        off.step(23.5)
    assert not off.state.stove_active
    on = Run(config(None, stove=StoveConfig()))
    on.step(23.5)
    assert on.state.stove_active


def test_summer_off_by_schedule_resumes_heating() -> None:
    """A summer switch entry 0 keeps the summer switch from acting."""
    state = OvenbirdState(
        summer_mean_c=20.0, summer_mean_at=-60.0, summer_mean_from=-200_000.0, summer_active=True
    )
    sched = schedule(entry(4, "19:00", ScheduleAction.SUMMER_SWITCH, 0))
    result = Run(config(sched, summer=SummerConfig()), state).step(outside=20.0)
    assert result.decision.reason is not ReasonCode.SUMMER
    assert result.decision.controller_state["summer_state"] == "inactive"
    plain = Run(config(None, summer=SummerConfig()), state).step(outside=20.0)
    assert plain.decision.reason is ReasonCode.SUMMER


POWER_NIGHT = schedule(
    entry(7, "20:30", ScheduleAction.PUMP_POWER, 0),
    entry(8, "23:00", ScheduleAction.PUMP_POWER, 1),
    power=True,
)


def power_rule(**overrides: Any) -> PowerConfig:
    """Return the power rule with the schedule cause and short dwell times."""
    values: dict[str, Any] = {"schedule": True, "min_off_s": 600.0, "min_on_s": 0.0}
    values.update(overrides)
    return PowerConfig(**values)


def test_a_scheduled_power_off_and_on() -> None:
    """The pump is asked off at 20:30 (reason schedule) and on again at 23:00."""
    run = Run(config(POWER_NIGHT, power=power_rule()))
    assert power(run.step()) is None
    asked = run.until("20:31")
    assert power(asked) == CommandIntent(IntentKind.PUMP_POWER, 0, ReasonCode.SCHEDULE)
    assert run.state.power_owner is PowerCause.SCHEDULE
    assert "asking the pump off for the schedule" in asked.decision.note
    run.step(pump=0)
    assert run.state.power_verified
    held = run.until("22:59", pump=0)
    assert power(held) == CommandIntent(IntentKind.PUMP_POWER, 0, ReasonCode.SCHEDULE)
    on = run.until("23:01", pump=0)
    assert power(on) == CommandIntent(IntentKind.PUMP_POWER, 1, ReasonCode.PUMP_POWER_ON)
    assert "the schedule's power-off period ended" in on.decision.note
    run.step(pump=1)
    assert run.state.power_owner is None


def test_power_entries_need_the_rule() -> None:
    """Without the schedule cause in the power rule no power intent is ever asked."""
    for rule in (None, PowerConfig(stove=True)):
        run = Run(config(POWER_NIGHT, power=rule))
        steps = [run.step() for _ in range(60)]
        assert all(power(r) is None for r in steps)
        assert run.state.power_owner is None


def test_a_panel_off_blocks_the_scheduled_on() -> None:
    """The pump off at the panel stays off: refusal, no power intent, even at 23:00."""
    run = Run(config(POWER_NIGHT, power=power_rule()))
    result = run.until("23:05", pump=0)
    assert result.intents == ()
    assert result.decision.reason is ReasonCode.PUMP_OFF_PANEL


def test_a_wall_on_during_the_scheduled_off_holds_until_it_ends() -> None:
    """Switched on at the wall: ovenbird leaves it on until 23:00, then the episode ends."""
    run = Run(config(POWER_NIGHT, power=power_rule()))
    run.until("20:31")
    run.step(pump=0)
    wall = run.step(pump=1)
    assert run.state.power_wall_override
    assert power(wall) is None
    during = [run.step(pump=1) for _ in range(60)]
    assert all(power(r) is None for r in during)
    run.until("23:01", pump=1)
    assert run.state.power_owner is None
    assert not run.state.power_wall_override


def test_a_stove_off_passes_to_the_schedule_without_switching_on() -> None:
    """Owner stove, then the schedule's off begins and the stove ends: the pump stays off."""
    cfg = config(POWER_NIGHT, power=power_rule(stove=True), stove=StoveConfig(min_active_s=600.0))
    run = Run(cfg)
    run.step(23.5, override=Override(OverrideKind.STOVE, 1.0))
    run.step(23.5, 0, override=Override(OverrideKind.STOVE, 1.0))
    assert run.state.power_owner is PowerCause.STOVE
    assert run.state.power_verified
    run.until("20:31", 23.5, 0, override=Override(OverrideKind.STOVE, 1.0))
    assert owner(run) is PowerCause.SCHEDULE
    ended = [run.step(21.0, 0, override=Override(OverrideKind.STOVE, 0.0)) for _ in range(30)]
    assert all(
        power(r) == CommandIntent(IntentKind.PUMP_POWER, 0, ReasonCode.SCHEDULE) for r in ended
    )
    assert run.state.power_verified


def test_the_schedule_state_survives_the_flat_form_and_a_config_change() -> None:
    """The latched verdicts travel in the record; a configuration without a schedule drops them."""
    sched = schedule(entry(1, "20:00", ScheduleAction.ROOM_SETBACK, outside_above_c=0.0))
    run = Run(config(sched))
    result = run.step(outside=5.0)
    assert run.state.schedule_met == 1
    assert run.state.schedule_sig == sched.signature
    rebuilt = state_from_flat(result.decision.controller_state)
    assert (rebuilt.schedule_met, rebuilt.schedule_sig) == (1, sched.signature)
    assert rebuilt.schedule_checked_at == run.state.schedule_checked_at
    dropped = carry_state(run.state, config(sched), config(None))
    assert (dropped.schedule_met, dropped.schedule_sig, dropped.schedule_checked_at) == (
        0,
        None,
        None,
    )


def test_a_failed_condition_keeps_the_entry_before() -> None:
    """An entry whose condition fails is skipped and named in the note when it holds."""
    sched = schedule(
        entry(1, "07:00", ScheduleAction.ROOM_COMFORT),
        entry(2, "20:00", ScheduleAction.ROOM_SETBACK, outside_above_c=6.0),
    )
    cold = Run(config(sched)).step(outside=5.0)
    assert cold.decision.controller_state["schedule_room_entry"] == 1
    mild = Run(config(sched)).step(outside=8.0)
    assert mild.decision.controller_state["schedule_room_entry"] == 2
    assert "if outside above 6 °C" in mild.decision.note


def test_a_shadow_schedule_off_handed_to_auto_waits_for_the_compressors_minimum_run() -> None:
    """Shadow "would switch off", then auto while the compressor just started: it waits."""
    cfg = config(POWER_NIGHT, power=power_rule())
    run = Run(cfg)
    run.until("20:35", mode=Mode.SHADOW, compressor_hz=0)
    assert owner(run) is PowerCause.SCHEDULE
    assert not run.state.power_sent
    run.step(mode=Mode.SHADOW, compressor_hz=40)
    handed = run.step(compressor_hz=40)
    assert power(handed) is None
    assert "the schedule asks the pump off, but not yet: the compressor started" in (
        handed.decision.note
    )
    waiting = [run.step(compressor_hz=40) for _ in range(28)]
    assert all(power(r) is None for r in waiting)
    late = run.step(compressor_hz=40)
    assert power(late) == CommandIntent(IntentKind.PUMP_POWER, 0, ReasonCode.SCHEDULE)


def test_a_shadow_schedule_off_handed_to_auto_waits_for_a_defrost() -> None:
    """Resumed during a defrost: the scheduled switch-off waits for its end."""
    run = Run(config(POWER_NIGHT, power=power_rule()))
    run.until("20:35", mode=Mode.SHADOW)
    assert power(run.step(defrost=1, compressor_hz=40)) is None
    assert power(run.step()) == CommandIntent(IntentKind.PUMP_POWER, 0, ReasonCode.SCHEDULE)


def test_switching_the_schedule_power_off_during_a_hold_sends_no_scheduled_off() -> None:
    """A hold after ``control_schedule_power`` went off repeats no off; then the pump comes on."""
    run = Run(config(POWER_NIGHT, power=power_rule()))
    run.until("20:31")
    run.step(pump=0)
    assert run.state.power_verified
    plain = replace(POWER_NIGHT, power=False)
    before = run.ctrl.config
    run.ctrl = OvenbirdController(config(plain, power=None))
    run.state = carry_state(run.state, before, run.ctrl.config)
    held = run.step(pump=0, outside=None)
    assert power(held) is None
    assert owner(run) is PowerCause.SCHEDULE
    on = run.step(pump=0)
    assert power(on) == CommandIntent(IntentKind.PUMP_POWER, 1, ReasonCode.PUMP_POWER_ON)
    assert "no longer configured" in on.decision.note


def test_an_off_only_schedule_keeps_the_pump_off() -> None:
    """A ``pump_power`` 0 entry without an on entry keeps the pump off, whatever the room."""
    sched = schedule(entry(7, "20:30", ScheduleAction.PUMP_POWER, 0), power=True)
    run = Run(config(sched, power=power_rule()))
    run.until("20:31")
    run.step(pump=0)
    cold = [run.step(8.0, 0) for _ in range(24 * 60)]
    assert all(
        power(r) == CommandIntent(IntentKind.PUMP_POWER, 0, ReasonCode.SCHEDULE) for r in cold
    )
    assert owner(run) is PowerCause.SCHEDULE
