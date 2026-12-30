"""The room trend term: derivative on the measured room value, off by default."""

from __future__ import annotations

import json
import math
from dataclasses import replace
from itertools import pairwise
from typing import ClassVar

import pytest

from ovenbird_core.control import (
    ControlGap,
    DecisionRecord,
    Mode,
    OvenbirdConfig,
    OvenbirdController,
    OvenbirdState,
    Override,
    OverrideKind,
    PlanSlice,
    RoomProfile,
    StepResult,
    SummerConfig,
    carry_state,
    replay_inputs,
    state_from_flat,
)
from ovenbird_core.control.config import RoomFallbackConfig, RoomFeedbackConfig, StoveConfig
from ovenbird_core.control.synthetic import ROOM_SIGNAL, PlantView, synthetic_inputs
from ovenbird_core.control.trend import RoomTrend, TrendFreeze, freeze_reason, room_trend
from ovenbird_core.control.types import ReasonCode
from ovenbird_core.instant import Instant

T0 = 1_794_528_000.0
HOUR = 3600.0
TICK = 60.0
MIXED = OvenbirdConfig.preset("mixed")
TD = 4 * HOUR
TREND_KEYS = ("room_slope_k_per_h", "trend_k", "trend_frozen_by")
STATE_KEYS = ("room_fast_c", "room_slow_c", "room_trend_at")


def feedback_with(**fields: float) -> RoomFeedbackConfig:
    """Return the mixed preset's room feedback with ``fields`` replaced."""
    return replace(MIXED.feedback, **fields)


def with_trend(config: OvenbirdConfig = MIXED, **fields: float) -> OvenbirdConfig:
    """Return ``config`` with the trend term on (Td 4 h unless given)."""
    values: dict[str, float] = {"trend_td_s": TD}
    values.update(fields)
    return replace(config, feedback=replace(config.feedback, **values))


def at(seconds: float) -> Instant:
    """Return the instant ``seconds`` after the test origin."""
    return Instant.from_unix(T0 + seconds)


def follow(
    fb: RoomFeedbackConfig,
    rooms: list[float],
    step: float = TICK,
    state: OvenbirdState | None = None,
) -> list[RoomTrend]:
    """Run the trend alone over ``rooms`` sampled every ``step`` seconds."""
    current = state or OvenbirdState()
    out: list[RoomTrend] = []
    for index, room in enumerate(rooms):
        trend = room_trend(fb, current, room, index * step, None)
        assert trend is not None
        out.append(trend)
        current = trend.state(current)
    return out


def quantised(value: float, step: float = 0.05) -> float:
    """Return ``value`` on the sensor grid of ``step``."""
    return round(round(value / step) * step, 2)


def run(
    controller: OvenbirdController,
    plants: list[tuple[float, PlantView]],
    state: OvenbirdState | None = None,
    **kwargs: object,
) -> list[StepResult[OvenbirdState]]:
    """Run consecutive controller ticks and return every result."""
    current = state or controller.initial_state()
    results = []
    for t, plant in plants:
        inputs = synthetic_inputs(at(t), plant, **kwargs)  # type: ignore[arg-type]
        result = controller.step(current, inputs)
        results.append(result)
        current = result.state
    return results


def falling(
    hours: float, rate_k_per_h: float = 0.1, start: float = 0.0
) -> list[tuple[float, PlantView]]:
    """Return one tick a minute of an idle plant whose room falls at ``rate_k_per_h``."""
    count = int(hours * HOUR / TICK)
    return [
        (start + i * TICK, PlantView(room=quantised(21.0 - rate_k_per_h * i * TICK / HOUR)))
        for i in range(count)
    ]


class TestFilters:
    """The slope estimate of the two filters."""

    def test_off_by_default(self) -> None:
        """Td 0 (the default) computes nothing."""
        assert not MIXED.feedback.trend_on
        assert room_trend(MIXED.feedback, OvenbirdState(), 21.0, 0.0, None) is None

    def test_the_first_tick_only_samples(self) -> None:
        """The first tick sets both filters to the room and gives 0 (``start``)."""
        first = follow(feedback_with(trend_td_s=TD), [20.5])[0]
        assert (first.fast_c, first.slow_c, first.at) == (20.5, 20.5, 0.0)
        assert first.trend_k == 0.0
        assert first.frozen is TrendFreeze.START

    def test_a_ramp_gives_its_slope(self) -> None:
        """On a ramp the filter difference over the time-constant difference is the slope."""
        fb = feedback_with(trend_td_s=HOUR, trend_limit_k=1.0)
        rooms = [21.0 - 0.2 * i * TICK / HOUR for i in range(int(10 * HOUR / TICK))]
        last = follow(fb, rooms)[-1]
        assert last.slope_k_per_h == pytest.approx(-0.2, rel=0.01)
        assert last.trend_k == pytest.approx(0.2, rel=0.01)

    def test_a_step_rises_and_decays(self) -> None:
        """A room step gives a bounded pulse of the opposite sign that decays to 0."""
        fb = feedback_with(trend_td_s=HOUR, trend_limit_k=1.0)
        rooms = [21.0] * 10 + [21.5] * int(12 * HOUR / TICK)
        trends = follow(fb, rooms)
        values = [t.trend_k for t in trends]
        tau_f, tau_s = fb.trend_fast_s, fb.trend_slow_s
        t_peak = math.log(tau_s / tau_f) * tau_f * tau_s / (tau_s - tau_f)
        peak = 0.5 * (math.exp(-t_peak / tau_s) - math.exp(-t_peak / tau_f))
        expected = -fb.trend_td_s * peak / (tau_s - tau_f)
        assert min(values) == pytest.approx(expected, rel=0.02)
        assert max(values) <= 0.0
        assert abs(values[-1]) < 0.01

    def test_a_quantised_sensor_with_holds(self) -> None:
        """A 0.05 K staircase held between reports still gives the ramp's slope on average.

        The filters advance every tick while the value is held, so the slope does not
        jump per report: it ripples around the ramp rate.
        """
        fb = feedback_with(trend_td_s=HOUR, trend_limit_k=1.0)
        count = int(12 * HOUR / TICK)
        rooms = [quantised(21.0 - 0.1 * i * TICK / HOUR) for i in range(count)]
        trends = follow(fb, rooms)
        settled = [t.slope_k_per_h for t in trends[int(6 * HOUR / TICK) :]]
        assert sum(settled) / len(settled) == pytest.approx(-0.1, rel=0.05)
        assert all(-0.16 < value < -0.04 for value in settled)

    def test_the_filters_advance_while_the_value_is_held(self) -> None:
        """A held value (no report) keeps moving the filters: the trend decays in time."""
        fb = feedback_with(trend_td_s=HOUR, trend_limit_k=1.0)
        ramp = [21.0 - 0.3 * i * TICK / HOUR for i in range(int(4 * HOUR / TICK))]
        held = [ramp[-1]] * 60
        trends = follow(fb, ramp + held)
        during = [t.trend_k for t in trends[len(ramp) :]]
        assert all(b < a for a, b in pairwise(during[5:]))
        assert during[-1] < 0.75 * max(during)
        assert trends[-1].fast_c != trends[len(ramp)].fast_c

    def test_ticks_of_another_length_agree(self) -> None:
        """The estimate depends on time, not on how many ticks (or reports) there were."""
        fb = feedback_with(trend_td_s=HOUR, trend_limit_k=1.0)
        minute = follow(fb, [21.0 - 0.2 * i / 60.0 for i in range(6 * 60)], step=60.0)
        five = follow(fb, [21.0 - 0.2 * i * 5 / 60.0 for i in range(6 * 12)], step=300.0)
        assert minute[-1].slope_k_per_h == pytest.approx(five[-1].slope_k_per_h, rel=0.03)

    def test_the_clamp(self) -> None:
        """A steep fall is clamped to the limit and the clause says so."""
        fb = feedback_with(trend_td_s=TD)
        rooms = [21.0 - 1.0 * i * TICK / HOUR for i in range(int(4 * HOUR / TICK))]
        last = follow(fb, rooms)[-1]
        assert last.raw_k > fb.trend_limit_k
        assert last.trend_k == fb.trend_limit_k
        assert last.clamped
        assert last.clause().endswith("(limited)")
        rising = follow(fb, [21.0 + 1.0 * i * TICK / HOUR for i in range(240)])[-1]
        assert rising.trend_k == -fb.trend_limit_k

    def test_a_gap_resets(self) -> None:
        """No advance for longer than ``max_integration_step_s`` resets to the room."""
        fb = feedback_with(trend_td_s=TD)
        state = OvenbirdState(room_fast_c=21.0, room_slow_c=21.3, room_trend_at=0.0)
        later = fb.max_integration_step_s + 1.0
        trend = room_trend(fb, state, 20.8, later, None)
        assert trend is not None
        assert trend.frozen is TrendFreeze.GAP
        assert (trend.fast_c, trend.slow_c, trend.at, trend.trend_k) == (20.8, 20.8, later, 0.0)
        kept = room_trend(fb, state, 20.8, fb.max_integration_step_s, None)
        assert kept is not None
        assert kept.frozen is None

    @pytest.mark.parametrize("reason", list(TrendFreeze))
    def test_a_freeze_resets_to_the_room(self, reason: TrendFreeze) -> None:
        """Any freeze gives 0 and resets both filters to the room (cleared without one)."""
        fb = feedback_with(trend_td_s=TD)
        state = OvenbirdState(room_fast_c=21.0, room_slow_c=21.3, room_trend_at=0.0)
        trend = room_trend(fb, state, 20.9, 60.0, reason)
        assert trend is not None
        assert (trend.fast_c, trend.slow_c, trend.at) == (20.9, 20.9, 60.0)
        assert (trend.trend_k, trend.slope_k_per_s, trend.frozen) == (0.0, 0.0, reason)
        cleared = room_trend(fb, state, None, 60.0, reason)
        assert cleared is not None
        assert (cleared.fast_c, cleared.slow_c, cleared.at) == (None, None, None)


class TestFreezeReason:
    """What freezes the term before its own checks."""

    BASE: ClassVar[dict[str, object]] = {
        "room": 21.0,
        "seen": True,
        "fallback": False,
        "stove": False,
        "stove_tail": False,
        "summer": False,
        "go_live": False,
    }

    @pytest.mark.parametrize(
        ("changes", "expected"),
        [
            ({}, None),
            ({"room": None, "seen": False}, TrendFreeze.NO_ROOM),
            ({"room": None}, TrendFreeze.UNTRUSTED),
            ({"room": None, "fallback": True}, TrendFreeze.FALLBACK),
            ({"stove": True, "summer": True}, TrendFreeze.STOVE),
            ({"stove_tail": True}, TrendFreeze.STOVE_TAIL),
            ({"summer": True}, TrendFreeze.SUMMER),
            ({"go_live": True}, TrendFreeze.GO_LIVE),
        ],
    )
    def test_each_reason(self, changes: dict[str, object], expected: TrendFreeze | None) -> None:
        """Each condition names its reason, the room value's first."""
        assert freeze_reason(**{**self.BASE, **changes}) is expected  # type: ignore[arg-type]


class TestConfig:
    """The trend's settings."""

    def test_defaults(self) -> None:
        """Off, 30 and 90 min filters and a ±0.3 K clamp."""
        fb = RoomFeedbackConfig()
        assert (fb.trend_td_s, fb.trend_fast_s, fb.trend_slow_s, fb.trend_limit_k) == (
            0.0,
            1800.0,
            5400.0,
            0.3,
        )

    @pytest.mark.parametrize(
        "fields",
        [
            {"trend_fast_s": 5400.0},
            {"trend_fast_s": 6000.0},
            {"trend_fast_s": 0.0},
            {"trend_td_s": 9 * HOUR},
            {"trend_td_s": -1.0},
            {"trend_limit_k": 1.5},
        ],
    )
    def test_rejected(self, fields: dict[str, float]) -> None:
        """Fast not below slow, a non-positive filter, Td above 8 h, a clamp above 1 K."""
        with pytest.raises(ValueError, match="trend"):
            RoomFeedbackConfig(**fields)


class TestController:
    """The term inside the room feedback."""

    def test_off_gives_identical_decisions(self) -> None:
        """With Td 0 other trend settings change nothing, and nothing is recorded."""
        other = replace(
            MIXED, feedback=feedback_with(trend_fast_s=600.0, trend_slow_s=900.0, trend_limit_k=1.0)
        )
        plants = falling(6.0, 0.3)
        plain = run(OvenbirdController(MIXED), plants)
        tuned = run(OvenbirdController(other), plants)
        assert [r.decision.to_json_dict() for r in plain] == [
            r.decision.to_json_dict() for r in tuned
        ]
        last = plain[-1]
        assert not any(key in last.decision.controller_state for key in (*TREND_KEYS, *STATE_KEYS))
        assert (last.state.room_fast_c, last.state.room_slow_c, last.state.room_trend_at) == (
            None,
            None,
            None,
        )
        assert "trend" not in last.decision.term("room_feedback").note  # type: ignore[union-attr]

    def test_the_trend_enters_with_the_gain(self) -> None:
        """``u_raw = kp * (error + trend_k) + I`` on a falling room, and the record says so."""
        cfg = with_trend()
        results = run(OvenbirdController(cfg), falling(6.0))
        previous, last = results[-2], results[-1]
        state = last.decision.controller_state
        trend_k = state["trend_k"]
        assert isinstance(trend_k, float)
        assert 0.2 < trend_k <= 0.3
        assert state["room_slope_k_per_h"] == pytest.approx(-0.1, abs=0.05)
        assert state["trend_frozen_by"] is None
        error = state["room_error_k"]
        assert isinstance(error, float)
        term = last.decision.term("room_feedback")
        assert term is not None
        expected = cfg.feedback.kp * (error + trend_k) + previous.state.integral_k
        assert term.raw == pytest.approx(expected)
        assert "trend " in term.note
        assert "K/h →" in term.note

    def test_the_integrator_sees_only_the_error(self) -> None:
        """The integrator winds exactly as without the term."""
        plants = falling(6.0)
        plain = run(OvenbirdController(MIXED), plants)
        trended = run(OvenbirdController(with_trend()), plants)
        assert [r.state.integral_k for r in trended] == [r.state.integral_k for r in plain]
        assert any(
            r.decision.term("room_feedback").raw != p.decision.term("room_feedback").raw  # type: ignore[union-attr]
            for r, p in zip(trended, plain, strict=True)
        )

    def test_a_target_step_does_not_kick(self) -> None:
        """A manual room target, away or a plan slice stepping in leave the trend as it was."""
        cfg = with_trend()
        plants = falling(6.0)
        half = len(plants) // 2
        plain = run(OvenbirdController(cfg), plants)
        before = plain[half - 1].state
        steps: list[dict[str, object]] = [
            {"room_override": Override(OverrideKind.ROOM_TARGET, 1.0, at(10 * HOUR), "admin")},
            {"room_override": Override(OverrideKind.AWAY, -2.0, at(10 * HOUR), "admin")},
            {"plan": PlanSlice(1.0, ReasonCode.PLAN_PREHEAT, at(0.0), at(10 * HOUR))},
        ]
        for step in steps:
            stepped = run(OvenbirdController(cfg), plants[half:], state=before, **step)
            first = stepped[0].decision.controller_state
            assert first["room_error_k"] != plain[half].decision.controller_state["room_error_k"]
            for a, b in zip(plain[half:], stepped, strict=True):
                assert (
                    b.decision.controller_state["trend_k"]
                    == (a.decision.controller_state["trend_k"])
                )
                assert b.state.room_fast_c == a.state.room_fast_c
        assert plain[half].decision.controller_state["trend_k"] != 0.0

    def test_no_room_sensor(self) -> None:
        """Without a room value the term is frozen and holds no filters."""
        results = run(OvenbirdController(with_trend()), [(0.0, PlantView(room=None))])
        state = results[-1].decision.controller_state
        assert state["trend_frozen_by"] == TrendFreeze.NO_ROOM.value
        assert state["trend_k"] == 0.0
        assert "room_trend_at" not in state

    def test_a_stale_room_value(self) -> None:
        """A stale room value freezes the term; the fresh value after it starts again."""
        plants = falling(3.0)
        stale = replace(plants[-1][1], stale=frozenset({ROOM_SIGNAL}))
        tail = [(plants[-1][0] + TICK, stale), (plants[-1][0] + 2 * TICK, plants[-1][1])]
        results = run(OvenbirdController(with_trend()), plants + tail)
        assert results[-2].decision.controller_state["trend_frozen_by"] == "room_untrusted"
        assert results[-2].state.room_trend_at is None
        assert results[-1].decision.controller_state["trend_frozen_by"] == "start"

    def test_the_fallback_room_input(self) -> None:
        """On the pump's thermostat the term is frozen."""
        cfg = with_trend(replace(MIXED, room_fallback=RoomFallbackConfig(after_s=HOUR)))
        silent = PlantView(room=21.0, stale=frozenset({ROOM_SIGNAL}), thermostat=19.0)
        results = run(OvenbirdController(cfg), [(i * 600.0, silent) for i in range(8)])
        last = results[-1].decision
        assert last.controller_state["room_fallback"] is True
        assert last.controller_state["trend_frozen_by"] == "fallback"
        assert last.controller_state["trend_k"] == 0.0

    def test_wood_stove_mode(self) -> None:
        """A wood-stove episode freezes the term and resets the filters to the room."""
        cfg = with_trend(replace(MIXED, stove=StoveConfig()))
        stove = Override(OverrideKind.STOVE, 1.0, at(10 * HOUR), "admin")
        results = run(OvenbirdController(cfg), falling(2.0), override=stove)
        last = results[-1]
        assert last.decision.controller_state["trend_frozen_by"] == "stove"
        assert last.state.room_fast_c == last.state.room_slow_c

    def test_the_stove_tail(self) -> None:
        """While the stove's detection waits for the room to cool the term is frozen."""
        cfg = with_trend(replace(MIXED, stove=StoveConfig()))
        warm = PlantView(room=MIXED.comfort_room_c + 3.0)
        state = replace(OvenbirdState(), stove_blocked=True)
        results = run(OvenbirdController(cfg), [(0.0, warm), (TICK, warm)], state=state)
        assert results[-1].state.stove_blocked
        assert results[-1].decision.controller_state["trend_frozen_by"] == "stove_tail"

    def test_the_summer_switch(self) -> None:
        """While the summer switch is on the term is frozen."""
        cfg = with_trend(replace(MIXED, summer=SummerConfig(mean_tau_s=6 * HOUR)))
        warm = PlantView(outside=22.0, room=21.0)
        results = run(OvenbirdController(cfg), [(i * 600.0, warm) for i in range(48)])
        last = results[-1]
        assert last.state.summer_active
        assert last.decision.controller_state["trend_frozen_by"] == "summer"

    def test_go_live_restarts_the_term(self) -> None:
        """Shadow keeps the term working; the go-live tick resets it."""
        ctrl = OvenbirdController(with_trend())
        plants = falling(4.0)
        shadow = run(ctrl, plants[:-1], mode=Mode.SHADOW)
        assert shadow[-1].decision.controller_state["control_gap"] == ControlGap.SHADOW.value
        assert shadow[-1].decision.controller_state["trend_k"] != 0.0
        live = run(ctrl, plants[-1:], state=shadow[-1].state)[-1]
        assert live.decision.controller_state["trend_frozen_by"] == "go_live"
        assert live.decision.controller_state["trend_k"] == 0.0
        assert live.state.room_fast_c == live.state.room_slow_c

    def test_a_tick_gap(self) -> None:
        """A tick gap above ``max_integration_step_s`` resets the term."""
        plants = falling(3.0)
        later = plants[-1][0] + MIXED.feedback.max_integration_step_s + TICK
        results = run(OvenbirdController(with_trend()), [*plants, (later, plants[-1][1])])
        assert results[-2].decision.controller_state["trend_frozen_by"] is None
        assert results[-1].decision.controller_state["trend_frozen_by"] == "gap"

    def test_the_state_round_trips(self) -> None:
        """The filters survive the flat form and leave nothing behind without them."""
        results = run(OvenbirdController(with_trend()), falling(1.0))
        state = results[-1].state
        assert state.room_trend_at is not None
        assert state_from_flat(state.as_flat()) == state
        assert not any(key in OvenbirdState().as_flat() for key in STATE_KEYS)

    def test_carry_state_forgets_the_filters_when_turned_off(self) -> None:
        """Switching the term off forgets its filters; a change of its settings keeps them."""
        cfg = with_trend()
        state = run(OvenbirdController(cfg), falling(1.0))[-1].state
        off = carry_state(state, cfg, MIXED)
        assert (off.room_fast_c, off.room_slow_c, off.room_trend_at) == (None, None, None)
        kept = carry_state(state, cfg, with_trend(trend_td_s=2 * HOUR))
        assert kept.room_fast_c == state.room_fast_c

    def test_carry_state_forgets_the_filters_on_another_room_signal(self) -> None:
        """Another room sensor starts the filters afresh; the same one keeps them."""
        cfg = with_trend()
        state = run(OvenbirdController(cfg), falling(1.0))[-1].state
        assert state.room_fast_c is not None
        moved = carry_state(state, cfg, cfg, room_signal_changed=True)
        assert (moved.room_fast_c, moved.room_slow_c, moved.room_trend_at) == (None, None, None)
        same = carry_state(state, cfg, cfg, room_signal_changed=False)
        assert same.room_fast_c == state.room_fast_c

    def test_carry_state_forgets_the_filters_on_another_room_profile(self) -> None:
        """A room sensor that reports another way (its profile or step) starts them afresh."""
        cfg = with_trend()
        state = run(OvenbirdController(cfg), falling(1.0))[-1].state
        other = (
            RoomProfile.ON_CHANGE if cfg.room.kind is RoomProfile.PERIODIC else RoomProfile.PERIODIC
        )
        kind = carry_state(state, cfg, replace(cfg, room=replace(cfg.room, kind=other)))
        assert (kind.room_fast_c, kind.room_slow_c, kind.room_trend_at) == (None, None, None)
        step = carry_state(state, cfg, replace(cfg, room=replace(cfg.room, step_k=0.5)))
        assert step.room_fast_c is None
        silence = replace(cfg.room, silence_limit_s=cfg.room.silence_limit_s + HOUR)
        assert carry_state(state, cfg, replace(cfg, room=silence)).room_fast_c == state.room_fast_c

    def test_replay_reproduces_the_term(self) -> None:
        """Replaying the records with the same configuration gives the same trend and setpoint."""
        cfg = with_trend()
        ctrl = OvenbirdController(cfg)
        results = run(ctrl, falling(6.0, 0.3))
        records = [
            DecisionRecord.from_json_dict(json.loads(json.dumps(r.decision.to_json_dict())))
            for r in results
        ]
        state = ctrl.initial_state()
        for record in records:
            inputs = replay_inputs(record, room_signal=ROOM_SIGNAL, room_profile=cfg.room)
            result = ctrl.step(state, inputs)
            assert result.decision.setpoint == record.setpoint
            assert result.decision.pre_round == record.pre_round
            assert result.decision.controller_state["trend_k"] == record.controller_state["trend_k"]
            state = state_from_flat(record.controller_state)
