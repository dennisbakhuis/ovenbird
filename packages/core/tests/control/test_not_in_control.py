"""The room PI's integrator outside control: it holds, and the go-live may reset it."""

from __future__ import annotations

from dataclasses import replace

import pytest

from ovenbird_core.control import (
    ControlGap,
    ControlInputs,
    LadderLevel,
    Mode,
    OvenbirdConfig,
    OvenbirdController,
    OvenbirdState,
    Override,
    OverrideKind,
    StepResult,
    replay_inputs,
    state_from_flat,
)
from ovenbird_core.control.config import RoomFeedbackConfig
from ovenbird_core.control.integrator import control_gap, freezes, go_live, rollback
from ovenbird_core.control.synthetic import PlantView, synthetic_inputs
from ovenbird_core.control.types import ReasonCode
from ovenbird_core.instant import Instant

T0 = 1_794_528_000.0
HOUR = 3600.0
MIXED = OvenbirdConfig.preset("mixed")
CTRL = OvenbirdController(MIXED)
KP = MIXED.feedback.kp
TARGET = MIXED.comfort_room_c
WARM = PlantView(room=TARGET + 0.5)
AT_TARGET = PlantView(room=TARGET)


def inputs_at(
    t: float,
    plant: PlantView = WARM,
    *,
    mode: Mode = Mode.AUTO,
    paused: bool = False,
    reason: ControlGap | None = None,
) -> ControlInputs:
    """Return the synthetic inputs ``t`` seconds after the test epoch.

    ``paused`` sets ``uncontrolled_reason`` ``paused``; ``reason`` any other one.
    """
    base = synthetic_inputs(Instant.from_unix(T0 + t), plant, mode=mode)
    return replace(base, uncontrolled_reason=ControlGap.PAUSED if paused else reason)


def step(
    state: OvenbirdState,
    t: float,
    plant: PlantView = WARM,
    *,
    mode: Mode = Mode.AUTO,
    paused: bool = False,
    reason: ControlGap | None = None,
    controller: OvenbirdController = CTRL,
) -> StepResult[OvenbirdState]:
    """Step the controller once."""
    return controller.step(state, inputs_at(t, plant, mode=mode, paused=paused, reason=reason))


def run(
    state: OvenbirdState,
    start: float,
    minutes: int,
    plant: PlantView = WARM,
    **kwargs: object,
) -> list[StepResult[OvenbirdState]]:
    """Step once a minute for ``minutes`` from ``start``."""
    results = []
    for i in range(minutes):
        result = step(state, start + 60.0 * i, plant, **kwargs)  # type: ignore[arg-type]
        results.append(result)
        state = result.state
    return results


def wound(value: float = -3.0) -> OvenbirdState:
    """Return a state whose integrator was wound to ``value``."""
    return replace(CTRL.initial_state(), integral_k=value)


class TestFreeze:
    """The integrator never moves while ovenbird does not control."""

    @pytest.mark.parametrize(
        ("mode", "paused", "gap"),
        [
            (Mode.SHADOW, False, ControlGap.SHADOW),
            (Mode.SHADOW, True, ControlGap.PAUSED),
        ],
    )
    def test_shadow_holds_the_integral(self, mode: Mode, paused: bool, gap: ControlGap) -> None:
        """A room 0.5 K above target winds nothing down in shadow, paused or not."""
        results = run(wound(0.7), 0.0, 120, mode=mode, paused=paused)
        assert all(r.state.integral_k == 0.7 for r in results)
        state = results[-1].decision.controller_state
        assert "not_in_control" in str(state["frozen_by"]).split(",")
        assert state["control_gap"] == gap.value
        assert state["uncontrolled_since"] == Instant.from_unix(T0).monotonic

    def test_the_auto_counterpart_winds_down(self) -> None:
        """The same room in auto winds the integrator down (the freeze is the difference)."""
        results = run(wound(0.7), 0.0, 120)
        assert results[-1].state.integral_k < 0.7
        assert "control_gap" not in results[-1].decision.controller_state

    def test_shadow_keeps_the_proportional_part(self) -> None:
        """The Shadow decision still shows P plus the held integral."""
        result = step(wound(0.7), 0.0, mode=Mode.SHADOW)
        term = result.decision.term("room_feedback")
        assert term is not None
        assert term.raw == pytest.approx(KP * -0.5 + 0.7)
        assert result.decision.ladder is LadderLevel.SCHEDULE_CURVE_FEEDBACK
        assert "integral held: ovenbird not in control" in result.decision.note

    @pytest.mark.parametrize(
        ("plant", "mode", "reason"),
        [
            (replace(WARM, alive=False), Mode.AUTO, ReasonCode.HEISHAMON_DEAD),
            (replace(WARM, heating_mode=0), Mode.AUTO, ReasonCode.MODE_MISMATCH),
            (WARM, Mode.OFF, ReasonCode.MODE_OFF),
            (replace(WARM, alive=False), Mode.SHADOW, ReasonCode.HEISHAMON_DEAD),
        ],
    )
    def test_refusals_hold_the_integral_and_mark_the_gap(
        self, plant: PlantView, mode: Mode, reason: ReasonCode
    ) -> None:
        """A refused tick holds the integral and records why ovenbird does not control."""
        results = run(wound(0.7), 0.0, 10, plant, mode=mode)
        assert all(r.state.integral_k == 0.7 for r in results)
        last = results[-1]
        assert last.decision.reason is reason
        if reason is ReasonCode.MODE_OFF:
            assert last.decision.controller_state["control_gap"] == ControlGap.OFF.value
            assert last.state.uncontrolled_since == Instant.from_unix(T0).monotonic
        elif mode is Mode.SHADOW:
            assert last.decision.controller_state["control_gap"] == ControlGap.SHADOW.value
            assert last.state.uncontrolled_resets
        else:
            assert last.decision.controller_state["control_gap"] == ControlGap.REFUSED.value
            assert last.state.uncontrolled_since is None

    @pytest.mark.parametrize(
        "reason",
        [ControlGap.FOREIGN_WRITER, ControlGap.HOLD, ControlGap.BUDGET, ControlGap.NO_ADAPTER],
    )
    def test_auto_without_delivery_holds_the_integral(self, reason: ControlGap) -> None:
        """In auto an adapter hold, a spent budget or no adapter hold the integral too."""
        results = run(wound(0.7), 0.0, 120, reason=reason)
        assert all(r.state.integral_k == 0.7 for r in results)
        last = results[-1]
        assert last.decision.mode is Mode.AUTO
        assert last.decision.controller_state["control_gap"] == reason.value
        assert "not_in_control" in str(last.decision.controller_state["frozen_by"]).split(",")
        assert "integral held: ovenbird not in control" in last.decision.note
        marked = reason in (ControlGap.FOREIGN_WRITER, ControlGap.NO_ADAPTER)
        assert (last.state.uncontrolled_since is not None) is marked
        assert not last.state.uncontrolled_resets

    def test_a_hold_in_shadow_marks_the_gap(self) -> None:
        """A held tick in shadow (inputs missing) counts as a tick without control."""
        result = step(wound(0.7), 0.0, replace(WARM, outlet=None), mode=Mode.SHADOW)
        assert result.decision.ladder is LadderLevel.HOLD
        assert result.decision.controller_state["control_gap"] == ControlGap.SHADOW.value
        assert result.state.uncontrolled_since is not None

    def test_the_freeze_comes_last_in_the_fixed_order(self) -> None:
        """``not_in_control`` follows the other freezes in the record."""
        frozen = freezes(
            defrost=True,
            dhw=False,
            implausible=False,
            room=None,
            seen=None,
            stove=False,
            manual=True,
            not_in_control=True,
        )
        assert frozen == ["defrost", "no_room_sensor", "override", "not_in_control"]

    def test_no_rollback_outside_control(self) -> None:
        """The lost-device rollback waits while ovenbird does not control."""
        held, frozen = rollback(MIXED, -1.0, 0.5, None, [], defrost=False, dhw=False, lost=True)
        assert (held, frozen) == (0.5, ["room_lost_rollback"])
        kept, frozen = rollback(
            MIXED, -1.0, 0.5, None, [], defrost=False, dhw=False, lost=True, held=True
        )
        assert (kept, frozen) == (-1.0, [])

    def test_the_gap_kind_follows_the_inputs(self) -> None:
        """Off, a refusal, a paused and a configured shadow each name their gap."""
        auto = inputs_at(0.0)
        assert control_gap(auto, None) is None
        assert control_gap(replace(auto, mode=Mode.MANUAL), None) is None
        assert control_gap(replace(auto, mode=Mode.OFF), ReasonCode.MODE_OFF) is ControlGap.OFF
        assert control_gap(auto, ReasonCode.HEISHAMON_DEAD) is ControlGap.REFUSED
        assert control_gap(replace(auto, mode=Mode.SHADOW), None) is ControlGap.SHADOW
        shadow = replace(auto, mode=Mode.SHADOW, uncontrolled_reason=ControlGap.PAUSED)
        assert control_gap(shadow, None) is ControlGap.PAUSED
        held = replace(auto, uncontrolled_reason=ControlGap.FOREIGN_WRITER)
        assert control_gap(held, None) is ControlGap.FOREIGN_WRITER
        assert control_gap(held, ReasonCode.HEISHAMON_DEAD) is ControlGap.FOREIGN_WRITER
        assert control_gap(shadow, ReasonCode.HEISHAMON_DEAD) is ControlGap.PAUSED
        verification = replace(auto, uncontrolled_reason=ControlGap.HOLD)
        assert control_gap(verification, None) is ControlGap.HOLD
        assert control_gap(verification, ReasonCode.MODE_MISMATCH) is ControlGap.REFUSED
        assert control_gap(replace(auto, mode=Mode.MANUAL), ReasonCode.HEISHAMON_DEAD) is (
            ControlGap.REFUSED
        )
        budget = replace(auto, mode=Mode.SHADOW, uncontrolled_reason=ControlGap.BUDGET)
        assert control_gap(budget, None) is ControlGap.SHADOW
        manual = replace(auto, mode=Mode.MANUAL, uncontrolled_reason=ControlGap.HOLD)
        assert control_gap(manual, None) is None


class TestGoLive:
    """At the first controlled tick after a gap the integrator may start at 0."""

    def shadow_then_auto(
        self,
        hours: float,
        *,
        paused: bool,
        controller: OvenbirdController = CTRL,
        state: OvenbirdState | None = None,
    ) -> StepResult[OvenbirdState]:
        """Run ``hours`` in shadow (paused or configured), then one auto tick at target."""
        current = state or wound()
        for t in (0.0, hours * HOUR - 60.0):
            current = step(current, t, mode=Mode.SHADOW, paused=paused, controller=controller).state
        return step(current, hours * HOUR, AT_TARGET, controller=controller)

    def test_shadow_to_auto_resets(self) -> None:
        """Configured shadow, however short, ends with the integrator at 0."""
        result = self.shadow_then_auto(0.5, paused=False)
        assert result.state.integral_k == 0.0
        assert result.state.uncontrolled_since is None
        state = result.decision.controller_state
        assert state["integral_reset_k"] == -3.0
        assert "control_gap" not in state
        assert "uncontrolled_since" not in state
        assert "integral reset at go-live, was -3.0 K" in result.decision.note
        term = result.decision.term("room_feedback")
        assert term is not None
        assert term.raw == pytest.approx(0.0)

    def test_a_short_pause_keeps_the_integral(self) -> None:
        """A pause shorter than the reset time resumes with the held integrator."""
        result = self.shadow_then_auto(1.0, paused=True)
        assert result.state.integral_k == -3.0
        assert result.state.uncontrolled_since is None
        assert "integral_reset_k" not in result.decision.controller_state
        assert "integral reset" not in result.decision.note

    def test_a_long_pause_resets(self) -> None:
        """A pause of at least the reset time (6 h) resumes from 0."""
        result = self.shadow_then_auto(6.0, paused=True)
        assert result.state.integral_k == 0.0
        assert result.decision.controller_state["integral_reset_k"] == -3.0

    def test_zero_keeps_the_integral_after_a_long_pause(self) -> None:
        """``go_live_reset_after_s`` 0 turns the length-based reset off."""
        config = replace(MIXED, feedback=replace(MIXED.feedback, go_live_reset_after_s=0.0))
        result = self.shadow_then_auto(8.0, paused=True, controller=OvenbirdController(config))
        assert result.state.integral_k == -3.0
        assert result.state.uncontrolled_since is None

    def test_zero_still_resets_after_configured_shadow(self) -> None:
        """``go_live_reset_after_s`` 0 never keeps the integrator after configured shadow."""
        config = replace(MIXED, feedback=replace(MIXED.feedback, go_live_reset_after_s=0.0))
        result = self.shadow_then_auto(0.5, paused=False, controller=OvenbirdController(config))
        assert result.state.integral_k == 0.0
        assert result.decision.controller_state["integral_reset_k"] == -3.0

    def test_zero_still_resets_after_configured_off(self) -> None:
        """``go_live_reset_after_s`` 0 never keeps the integrator after configured off."""
        config = replace(MIXED, feedback=replace(MIXED.feedback, go_live_reset_after_s=0.0))
        controller = OvenbirdController(config)
        state = step(wound(), 0.0, mode=Mode.OFF, controller=controller).state
        assert step(state, 60.0, AT_TARGET, controller=controller).state.integral_k == 0.0

    def held_then_auto(self, hours: float, reason: ControlGap) -> StepResult[OvenbirdState]:
        """Run ``hours`` in auto with ``reason`` keeping the setpoint off the pump, then auto."""
        current = wound()
        for t in (0.0, hours * HOUR - 60.0):
            current = step(current, t, reason=reason).state
        return step(current, hours * HOUR, AT_TARGET)

    def test_a_long_foreign_writer_hold_resets(self) -> None:
        """Another writer for at least the reset time counts like a pause: start at 0."""
        result = self.held_then_auto(6.0, ControlGap.FOREIGN_WRITER)
        assert result.state.integral_k == 0.0
        assert result.decision.controller_state["integral_reset_k"] == -3.0

    def test_a_short_foreign_writer_hold_keeps_the_integral(self) -> None:
        """A foreign-writer hold shorter than the reset time keeps the held integrator."""
        assert self.held_then_auto(1.0, ControlGap.FOREIGN_WRITER).state.integral_k == -3.0

    @pytest.mark.parametrize("reason", [ControlGap.HOLD, ControlGap.BUDGET])
    def test_a_verification_hold_or_budget_never_resets(self, reason: ControlGap) -> None:
        """A failed verification or a spent budget freezes, however long, and never resets."""
        result = self.held_then_auto(12.0, reason)
        assert result.state.integral_k == -3.0
        assert "integral_reset_k" not in result.decision.controller_state

    def test_a_long_refusal_never_resets(self) -> None:
        """A HeishaMon dead for longer than the reset time keeps the held integrator."""
        state = step(wound(), 0.0, replace(WARM, alive=False)).state
        state = step(state, 8 * HOUR, replace(WARM, alive=False)).state
        assert state.uncontrolled_since is None
        result = step(state, 8 * HOUR + 60.0, AT_TARGET)
        assert result.state.integral_k == -3.0
        assert "integral_reset_k" not in result.decision.controller_state

    def test_a_refusal_inside_a_long_pause_counts_towards_it(self) -> None:
        """The pause's length runs from its first tick, through a refusal inside it."""
        state = step(wound(), 0.0, mode=Mode.SHADOW, paused=True).state
        dead = replace(WARM, alive=False)
        state = step(state, 7 * HOUR, dead, mode=Mode.SHADOW, paused=True).state
        assert state.uncontrolled_since == Instant.from_unix(T0).monotonic
        assert not state.uncontrolled_resets
        assert step(state, 7 * HOUR + 60.0, AT_TARGET).state.integral_k == 0.0

    def test_off_to_auto_resets(self) -> None:
        """A configured off, then auto: the integrator starts at 0."""
        state = step(wound(), 0.0, mode=Mode.OFF).state
        assert state.uncontrolled_resets
        result = step(state, 60.0, AT_TARGET)
        assert result.state.integral_k == 0.0

    def test_a_short_refusal_keeps_the_integral(self) -> None:
        """A HeishaMon outage of ten minutes resumes with the held integrator."""
        state = wound()
        for result in run(state, 0.0, 10, replace(WARM, alive=False)):
            state = result.state
        assert not state.uncontrolled_resets
        assert step(state, 600.0, AT_TARGET).state.integral_k == -3.0

    def test_a_refusal_in_configured_shadow_still_resets(self) -> None:
        """A refusal inside a configured shadow keeps the gap's reset."""
        state = step(wound(), 0.0, mode=Mode.SHADOW).state
        state = step(state, 60.0, replace(WARM, alive=False), mode=Mode.SHADOW).state
        assert state.uncontrolled_resets
        assert state.uncontrolled_since == Instant.from_unix(T0).monotonic
        assert step(state, 120.0, AT_TARGET).state.integral_k == 0.0

    def test_the_reset_clears_the_proof_of_life_and_stove_marks(self) -> None:
        """The integrator's proof-of-life mark and a stove's held value follow the reset."""
        state = replace(
            CTRL.initial_state(),
            integral_k=-2.0,
            integral_at_life_k=-1.5,
            stove_integral_k=-2.0,
            uncontrolled_since=0.0,
            uncontrolled_resets=True,
        )
        reset, was = go_live(MIXED, state, 10.0)
        assert was == -2.0
        assert (reset.integral_k, reset.integral_at_life_k, reset.stove_integral_k) == (
            0.0,
            0.0,
            0.0,
        )
        assert (reset.uncontrolled_since, reset.uncontrolled_resets) == (None, False)

    def test_no_gap_changes_nothing(self) -> None:
        """A controlled tick without a gap before it keeps the state as it is."""
        state = wound()
        assert go_live(MIXED, state, 10.0) == (state, None)

    def test_a_hold_keeps_the_gap_open(self) -> None:
        """A held tick in control ends no gap: the next controlled tick does."""
        state = step(wound(), 0.0, mode=Mode.SHADOW).state
        held = step(state, 60.0, AT_TARGET, mode=Mode.MANUAL)
        assert held.decision.ladder is LadderLevel.HOLD
        assert held.state.uncontrolled_since is not None
        assert held.state.integral_k == -3.0

    def test_manual_counts_as_control(self) -> None:
        """A manual setpoint is ovenbird's own control: it ends a gap like auto."""
        state = step(wound(), 0.0, mode=Mode.SHADOW).state
        inputs = replace(
            inputs_at(60.0, AT_TARGET, mode=Mode.MANUAL),
            override=Override(OverrideKind.SETPOINT, 28),
        )
        result = CTRL.step(state, inputs)
        assert result.decision.setpoint == 28
        assert result.state.uncontrolled_since is None
        assert result.state.integral_k == 0.0


class TestRecordAndReplay:
    """The gap's marks survive the flat record and a replay reproduces them."""

    def test_flat_round_trip(self) -> None:
        """``state_from_flat`` restores the gap's marks."""
        state = step(wound(), 0.0, mode=Mode.SHADOW).state
        assert state_from_flat(state.as_flat()) == state

    def test_records_without_a_gap_carry_no_gap_keys(self) -> None:
        """A controlled tick records exactly what it did before."""
        flat = step(wound(), 0.0).decision.controller_state
        assert not {"uncontrolled_since", "uncontrolled_resets", "control_gap"} & set(flat)

    def test_a_paused_tick_replays_as_paused(self) -> None:
        """The replay of a paused tick passes ``uncontrolled_reason`` ``paused`` again."""
        record = step(wound(), 0.0, mode=Mode.SHADOW, paused=True).decision
        replayed = replay_inputs(record, room_signal=None)
        assert replayed.uncontrolled_reason is ControlGap.PAUSED
        configured = step(wound(), 0.0, mode=Mode.SHADOW).decision
        assert replay_inputs(configured, room_signal=None).uncontrolled_reason is None

    @pytest.mark.parametrize(
        "reason",
        [ControlGap.FOREIGN_WRITER, ControlGap.HOLD, ControlGap.BUDGET, ControlGap.NO_ADAPTER],
    )
    def test_a_held_auto_tick_replays_with_its_reason(self, reason: ControlGap) -> None:
        """The replay of an auto tick the adapter kept from the pump passes the reason again."""
        record = step(wound(), 0.0, reason=reason).decision
        replayed = replay_inputs(record, room_signal=None)
        assert replayed.uncontrolled_reason is reason
        assert CTRL.step(wound(), replayed).state.integral_k == -3.0

    def test_a_refused_tick_replays_without_a_reason(self) -> None:
        """A refusal is the controller's own gap: the replay passes no reason."""
        record = step(wound(), 0.0, replace(WARM, alive=False)).decision
        assert replay_inputs(record, room_signal=None).uncontrolled_reason is None


class TestSetting:
    """``go_live_reset_after_s`` is a validated setting."""

    def test_default_is_six_hours(self) -> None:
        """The default reset time is 6 h."""
        assert RoomFeedbackConfig().go_live_reset_after_s == 6 * HOUR

    def test_negative_is_rejected(self) -> None:
        """A negative reset time is refused."""
        with pytest.raises(ValueError, match="go_live_reset_after_s"):
            RoomFeedbackConfig(go_live_reset_after_s=-1.0)
