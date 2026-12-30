"""Regime awareness and deliberate stops: a decrease at a frequency floor (off by default)."""

from __future__ import annotations

from dataclasses import replace

import pytest

from ovenbird_core.control import (
    FloorStopMode,
    FrequencyRegime,
    OvenbirdConfig,
    OvenbirdController,
    OvenbirdState,
    Override,
    OverrideKind,
    ReasonCode,
    StepResult,
    StoveConfig,
    SummerConfig,
    carry_state,
    state_from_flat,
)
from ovenbird_core.control.safety import Bound, SafetyBounds
from ovenbird_core.control.stages import FloorStop, Stages, floor_stop, hard_constraints
from ovenbird_core.control.synthetic import PlantView, synthetic_inputs
from ovenbird_core.instant import Instant

T0 = 1_794_528_000.0
HOUR = 3600.0
MIXED = OvenbirdConfig.preset("mixed")
NO_RAMP = replace(MIXED, ramp=replace(MIXED.ramp, enabled=False))
CYCLING = MIXED.cycling
ON = replace(CYCLING, floor_stop=FloorStopMode.ON)
SHADOW = replace(CYCLING, floor_stop=FloorStopMode.SHADOW)
MILD = FrequencyRegime.MILD_FLOOR
FLOOR_KEYS = ("freq_regime", "floor_since", "at_floor_s", "floor_stop")
AT_FLOOR = PlantView(outside=6.0, outlet=32.4, compressor_hz=20, water_target=31)
TREND_TD_S = 4 * HOUR


def with_floor_stop(mode: FloorStopMode, config: OvenbirdConfig = NO_RAMP) -> OvenbirdConfig:
    """Return ``config`` with the floor-stop rule in ``mode``."""
    return replace(config, cycling=replace(config.cycling, floor_stop=mode))


def at(seconds: float) -> Instant:
    """Return the instant ``seconds`` after the test origin."""
    return Instant.from_unix(T0 + seconds)


def running_state(
    setpoint: int = 31, run_for_s: float = 2 * HOUR, **fields: object
) -> OvenbirdState:
    """Return a state one tick before ``T0``: the compressor runs at 31 °C, outside 6 °C."""
    base = OvenbirdState(
        setpoint=setpoint,
        last_change_at=T0 - 3 * HOUR,
        outside_filtered=6.0,
        outside_at=T0 - 60.0,
        last_tick_at=T0 - 60.0,
        running=True,
        run_started_at=T0 - run_for_s,
    )
    return replace(base, **fields)  # type: ignore[arg-type]


def tick(
    config: OvenbirdConfig,
    plant: PlantView,
    state: OvenbirdState | None = None,
    **kwargs: object,
) -> StepResult[OvenbirdState]:
    """Run one controller tick at ``T0`` from ``state`` (default: running at 31 °C)."""
    controller = OvenbirdController(config)
    inputs = synthetic_inputs(at(0.0), plant, **kwargs)  # type: ignore[arg-type]
    return controller.step(state or running_state(), inputs)


def check(
    candidate: int = 30,
    *,
    cc: object = ON,
    binding: str | None = None,
    regime: FrequencyRegime | None = MILD,
    hz: float | None = 20.0,
    outlet: float = 32.4,
    pre_round: float = 29.8,
    reference: int | None = 31,
    manual: bool = False,
    room_k: float | None = 0.3,
    slope: float | None = None,
    paused: bool = False,
) -> FloorStop | None:
    """Return the floor-stop check of a decrease from 31 °C (by default to 30 °C)."""
    return floor_stop(
        cc,  # type: ignore[arg-type]
        Stages(candidate, binding),
        regime=regime,
        hz=hz,
        outlet=outlet,
        pre_round=pre_round,
        reference=reference,
        manual=manual,
        room_k=room_k,
        slope_k_per_h=slope,
        paused=paused,
    )


class TestTheRule:
    """Which decreases count as a stop, and which stops are deliberate."""

    def test_a_rounding_decrease_at_the_floor_is_held(self) -> None:
        """30 °C under a 32.4 °C outlet meets the stop rule; 29.8 °C is no real drop."""
        found = check()
        assert found is not None
        assert not found.allowed
        assert not found.drop
        assert found.apply(FloorStopMode.ON) == Stages(31, "floor_hold")
        assert found.entry(FloorStopMode.ON) == "hold"

    def test_a_drop_of_the_stop_distance_is_a_deliberate_stop(self) -> None:
        """A continuous setpoint ``floor_stop_k`` below the current one stops on purpose."""
        found = check(29, pre_round=31 - CYCLING.floor_stop_k)
        assert found is not None
        assert found.drop
        assert found.allowed
        assert found.apply(FloorStopMode.ON) == Stages(29, "deliberate_stop")
        assert found.entry(FloorStopMode.ON) == "stop"

    @pytest.mark.parametrize(("slope", "allowed"), [(0.05, True), (0.0, True), (-0.05, False)])
    def test_a_warm_room_that_is_not_falling_may_stop(self, slope: float, allowed: bool) -> None:
        """Above target and rising or steady stops; above target and falling holds."""
        found = check(slope=slope)
        assert found is not None
        assert found.allowed is allowed

    @pytest.mark.parametrize("room_k", [0.0, -0.2, None])
    def test_a_room_at_or_below_target_holds(self, room_k: float | None) -> None:
        """At or below target (or without a room value) a rising room does not allow a stop."""
        found = check(room_k=room_k, slope=0.1)
        assert found is not None
        assert not found.allowed

    def test_without_a_trend_only_the_drop_counts(self) -> None:
        """Without a working trend term (``None``) a warm room still holds."""
        found = check(room_k=0.5, slope=None)
        assert found is not None
        assert not found.allowed

    def test_an_increase_is_not_checked(self) -> None:
        """An increase never stops the compressor."""
        assert check(32, pre_round=32.2) is None

    @pytest.mark.parametrize(
        "regime",
        [
            FrequencyRegime.MODULATING,
            FrequencyRegime.OFF,
            FrequencyRegime.UNKNOWN,
            None,
        ],
    )
    def test_away_from_a_floor_nothing_is_checked(self, regime: FrequencyRegime | None) -> None:
        """A modulating, stopped or unknown compressor follows the decrease."""
        assert check(regime=regime) is None

    def test_the_cold_floor_counts_too(self) -> None:
        """The cold floor holds a decrease like the mild one."""
        found = check(regime=FrequencyRegime.COLD_FLOOR, hz=35.0)
        assert found is not None
        assert "35 Hz cold floor" in found.clause(FloorStopMode.ON)

    def test_a_decrease_short_of_the_stop_rule_is_not_checked(self) -> None:
        """An outlet less than ``stop_delta_k - margin_k`` above the candidate does not stop."""
        assert check(outlet=31.4) is None
        assert check(outlet=31.5) is not None

    def test_a_setpoint_that_meets_the_rule_already_is_held_too(self) -> None:
        """When the current setpoint meets the stop rule as well, the decrease still holds."""
        found = check(outlet=33.0)
        assert found is not None
        assert not found.allowed

    @pytest.mark.parametrize("binding", ["rounding", "deadband", "dwell", "defrost_hold"])
    def test_a_held_candidate_is_not_checked(self, binding: str) -> None:
        """A candidate stage 5 already held stays as it is."""
        assert check(31, binding=binding) is None

    def test_a_manual_setpoint_is_not_checked(self) -> None:
        """A manual setpoint is issued as it is."""
        assert check(manual=True) is None

    @pytest.mark.parametrize("pre_round", [29.8, 27.0])
    def test_a_stove_or_summer_step_is_not_checked(self, pre_round: float) -> None:
        """While wood-stove mode, its tail or the summer switch acts, nothing is checked."""
        assert check(pre_round=pre_round) is not None
        assert check(pre_round=pre_round, paused=True) is None

    def test_off_checks_nothing(self) -> None:
        """With the rule off nothing is checked."""
        assert check(cc=CYCLING) is None

    def test_shadow_changes_nothing(self) -> None:
        """In shadow the verdict is kept for the record only."""
        found = check(cc=SHADOW)
        assert found is not None
        assert found.apply(FloorStopMode.SHADOW) is None
        assert found.entry(FloorStopMode.SHADOW) == "would_hold"
        assert found.clause(FloorStopMode.SHADOW).startswith("floor stop (shadow) would hold: ")

    def test_the_clauses_name_the_floor_the_outlet_and_the_room(self) -> None:
        """The note says why the stop is allowed or held."""
        stop = check(slope=0.05, room_k=0.25)
        assert stop is not None
        assert stop.clause(FloorStopMode.ON) == (
            "lowering to 30 °C stops the compressor (20 Hz mild floor, outlet 32.4 °C): "
            "room +0.25 K, rising"
        )
        hold = check(slope=-0.05, room_k=0.25)
        assert hold is not None
        assert hold.clause(FloorStopMode.ON) == (
            "lowering to 30 °C would stop the compressor (20 Hz mild floor, outlet 32.4 °C): "
            "room +0.25 K, falling; held"
        )
        drop = check(29, pre_round=29.3)
        assert drop is not None
        assert drop.clause(FloorStopMode.ON).endswith(": 1.7 K below 31 °C")


class TestHardConstraints:
    """The cycling floor and the safety envelope still have the last word."""

    def test_the_safety_maximum_clamps_a_held_setpoint(self) -> None:
        """A hold above the envelope maximum is clamped to it."""
        bounds = SafetyBounds(24.0, 30.0, Bound.MIN_SETPOINT, Bound.ENVELOPE_MAX)
        final, binding, _ = hard_constraints(MIXED, Stages(31, "floor_hold"), None, 31, bounds)
        assert (final, binding) == (30, Bound.ENVELOPE_MAX.value)

    def test_the_min_run_floor_keeps_a_deliberate_stop_from_happening(self) -> None:
        """Inside the minimum-run window the cycling floor lifts a deliberate stop."""
        bounds = SafetyBounds(24.0, 36.0, Bound.MIN_SETPOINT, Bound.ENVELOPE_MAX)
        floor = 32.4 - CYCLING.stop_delta_k + CYCLING.margin_k
        final, binding, _ = hard_constraints(
            MIXED, Stages(29, "deliberate_stop"), floor, 31, bounds
        )
        assert binding == "cycling_floor"
        assert final >= 31


class TestTheController:
    """The rule inside a controller tick (room 21.3 °C: pre_round 29.8 °C, a rounding decrease)."""

    def test_off_by_default_records_nothing(self) -> None:
        """The default lowers the setpoint and records no floor entries."""
        result = tick(NO_RAMP, replace(AT_FLOOR, room=21.3))
        assert result.decision.setpoint == 30
        assert not set(FLOOR_KEYS) & set(result.decision.controller_state)
        assert result.state.freq_regime is None

    def test_on_holds_a_rounding_decrease(self) -> None:
        """At the floor the decrease to 30 °C is held at 31 °C with binding floor_hold."""
        result = tick(with_floor_stop(FloorStopMode.ON), replace(AT_FLOOR, room=21.3))
        decision = result.decision
        assert decision.pre_round == pytest.approx(29.8)
        assert decision.setpoint == 31
        assert decision.binding == "floor_hold"
        assert decision.reason is ReasonCode.FLOOR_HOLD
        state = decision.controller_state
        assert state["freq_regime"] == "mild_floor"
        assert state["floor_stop"] == "hold"
        assert state["at_floor_s"] == 0.0
        assert "lowering to 30 °C would stop the compressor" in decision.note
        assert "setpoint stays 31 °C, a decrease would stop the compressor" in decision.note

    def test_on_allows_a_real_drop(self) -> None:
        """Room 21.5 °C gives 29.4 °C: 1.6 K below 31 °C, a deliberate stop to 29 °C."""
        result = tick(with_floor_stop(FloorStopMode.ON), replace(AT_FLOOR, room=21.5))
        decision = result.decision
        assert decision.setpoint == 29
        assert decision.binding == "deliberate_stop"
        assert decision.reason is ReasonCode.DELIBERATE_STOP
        assert decision.controller_state["floor_stop"] == "stop"
        assert "lowering to 29 °C stops the compressor (20 Hz mild floor" in decision.note
        assert "setpoint 31 → 29 °C" in decision.note

    def test_on_allows_a_stop_while_the_warm_room_still_rises(self) -> None:
        """With the trend term seeing the warm room rise, the rounding decrease may stop."""
        config = with_floor_stop(
            FloorStopMode.ON,
            replace(NO_RAMP, feedback=replace(NO_RAMP.feedback, trend_td_s=TREND_TD_S)),
        )
        state = running_state(room_fast_c=21.30, room_slow_c=21.28, room_trend_at=T0 - 60.0)
        result = tick(config, replace(AT_FLOOR, room=21.3), state)
        decision = result.decision
        slope = decision.controller_state["room_slope_k_per_h"]
        assert isinstance(slope, float)
        assert slope > 0.0
        assert decision.setpoint == 30
        assert decision.binding == "deliberate_stop"
        assert "room +0.30 K, rising" in decision.note

    def test_shadow_keeps_the_decision_and_records_the_verdict(self) -> None:
        """Shadow lowers to 30 °C as before and records ``would_hold``."""
        result = tick(with_floor_stop(FloorStopMode.SHADOW), replace(AT_FLOOR, room=21.3))
        decision = result.decision
        assert decision.setpoint == 30
        assert decision.binding is None
        assert decision.controller_state["floor_stop"] == "would_hold"
        assert "floor stop (shadow) would hold: lowering to 30 °C" in decision.note

    def test_modulating_follows_the_decrease(self) -> None:
        """At 30 Hz in mild weather the compressor modulates: the decrease goes through."""
        plant = replace(AT_FLOOR, room=21.3, compressor_hz=30)
        result = tick(with_floor_stop(FloorStopMode.ON), plant)
        assert result.decision.setpoint == 30
        assert result.decision.controller_state["freq_regime"] == "modulating"
        assert result.decision.controller_state["floor_stop"] is None

    def test_an_increase_at_the_floor_goes_through(self) -> None:
        """A raise is never held by the rule."""
        result = tick(with_floor_stop(FloorStopMode.ON), replace(AT_FLOOR, room=20.0))
        assert (result.decision.setpoint or 0) > 31
        assert result.decision.controller_state["floor_stop"] is None

    def test_the_min_run_window_wins(self) -> None:
        """Ten minutes into a run the cycling floor decides, not the floor-stop rule."""
        state = running_state(run_for_s=600.0)
        result = tick(with_floor_stop(FloorStopMode.ON), replace(AT_FLOOR, room=21.5), state)
        decision = result.decision
        assert decision.binding == "cycling_floor"
        assert decision.setpoint == 31
        assert decision.controller_state["floor_stop"] is None

    def test_a_manual_setpoint_is_not_held(self) -> None:
        """A manual setpoint is issued even when it stops the compressor."""
        manual = Override(OverrideKind.SETPOINT, 30.0)
        result = tick(
            with_floor_stop(FloorStopMode.ON), replace(AT_FLOOR, room=21.3), override=manual
        )
        assert result.decision.setpoint == 30
        assert result.decision.controller_state["floor_stop"] is None

    @pytest.mark.parametrize("mode", [FloorStopMode.ON, FloorStopMode.SHADOW])
    def test_a_stove_episode_is_not_a_floor_stop(self, mode: FloorStopMode) -> None:
        """The stove's lower setpoint is neither held nor recorded as a floor stop."""
        config = replace(with_floor_stop(mode), stove=StoveConfig())
        stove = Override(OverrideKind.STOVE, 1.0, at(HOUR), "admin")
        result = tick(config, replace(AT_FLOOR, room=21.3), override=stove)
        decision = result.decision
        assert decision.reason is ReasonCode.STOVE
        assert decision.binding not in ("floor_hold", "deliberate_stop")
        assert decision.controller_state["floor_stop"] is None
        assert "compressor (20 Hz" not in decision.note
        assert (decision.setpoint or 99) < 31

    def test_a_stove_tail_is_not_a_floor_stop(self) -> None:
        """After a stove episode, while its tail blocks a new detection, nothing is checked."""
        stove = StoveConfig()
        config = replace(with_floor_stop(FloorStopMode.ON), stove=stove)
        room = stove.exit_c(config.comfort_room_c) + 0.1
        state = running_state(stove_blocked=True)
        result = tick(config, replace(AT_FLOOR, room=room), state)
        decision = result.decision
        assert result.state.stove_blocked is True
        assert result.state.stove_source is None
        assert decision.binding not in ("floor_hold", "deliberate_stop")
        assert decision.controller_state["floor_stop"] is None

    def test_the_summer_switch_is_not_a_floor_stop(self) -> None:
        """The summer switch's drop to the minimum is not recorded as a deliberate stop."""
        config = replace(with_floor_stop(FloorStopMode.ON), summer=SummerConfig())
        state = running_state(
            summer_mean_c=20.0,
            summer_mean_at=T0 - 60.0,
            summer_mean_from=T0 - 2 * 86_400.0,
            summer_active=True,
        )
        result = tick(config, replace(AT_FLOOR, room=21.3, outside=20.0), state)
        decision = result.decision
        assert result.state.summer_active is True
        assert decision.binding not in ("floor_hold", "deliberate_stop")
        assert decision.controller_state["floor_stop"] is None
        assert (decision.setpoint or 99) < 31

    def test_the_time_at_the_floor_runs_on(self) -> None:
        """``at_floor_s`` counts from the first tick at a floor and ends off it."""
        config = with_floor_stop(FloorStopMode.SHADOW)
        controller = OvenbirdController(config)
        state = running_state()
        seen = []
        for minute, hz in enumerate((20, 20, 35, 30, 20)):
            plant = replace(AT_FLOOR, room=21.0, compressor_hz=hz, outside=3.0 if hz == 35 else 6.0)
            result = controller.step(state, synthetic_inputs(at(60.0 * minute), plant))
            state = result.state
            flat = result.decision.controller_state
            seen.append((flat["freq_regime"], flat["at_floor_s"]))
        assert seen == [
            ("mild_floor", 0.0),
            ("mild_floor", 60.0),
            ("cold_floor", 120.0),
            ("modulating", None),
            ("mild_floor", 0.0),
        ]

    def test_stale_inputs_give_unknown_and_hold_nothing(self) -> None:
        """A stale frequency makes the regime unknown."""
        stale = replace(AT_FLOOR, room=21.3, stale=frozenset({"main/Compressor_Freq"}))
        result = tick(with_floor_stop(FloorStopMode.ON), stale)
        assert result.state.freq_regime in (FrequencyRegime.UNKNOWN, None)
        assert result.decision.binding != "floor_hold"


class TestState:
    """The regime state survives a replay and is forgotten when the rule goes off."""

    def test_the_flat_state_round_trips(self) -> None:
        """``state_from_flat`` restores the regime and the floor's start."""
        state = replace(
            running_state(), freq_regime=FrequencyRegime.COLD_FLOOR, floor_since=T0 - 600.0
        )
        restored = state_from_flat(state.as_flat())
        assert restored.freq_regime is FrequencyRegime.COLD_FLOOR
        assert restored.floor_since == T0 - 600.0
        assert state.as_flat()["at_floor_s"] == 540.0

    def test_switching_the_rule_off_forgets_the_regime(self) -> None:
        """A configuration with the rule off drops the regime; on or shadow keeps it."""
        state = replace(running_state(), freq_regime=MILD, floor_since=T0 - 600.0)
        on = with_floor_stop(FloorStopMode.ON)
        off = carry_state(state, on, NO_RAMP)
        assert (off.freq_regime, off.floor_since) == (None, None)
        kept = carry_state(state, on, with_floor_stop(FloorStopMode.SHADOW))
        assert kept.freq_regime is MILD


class TestConfig:
    """The floor settings are validated."""

    def test_the_defaults_match_the_heishamonr_frequencies(self) -> None:
        """The floors default to the relaxed frequencies of the start ramp."""
        floors = CYCLING.floors
        assert (floors.mild_hz, floors.cold_hz) == (MIXED.ramp.relaxed_hz, MIXED.ramp.tcap_hz)
        assert (floors.cold_at_c, floors.mild_at_c) == (4.0, MIXED.ramp.tcap_below_c)
        assert CYCLING.floor_stop is FloorStopMode.OFF
        assert CYCLING.floor_stop_k == 1.5

    @pytest.mark.parametrize(
        "fields",
        [
            {"floor_mild_hz": 40.0, "floor_cold_hz": 36.0},
            {"floor_cold_at_c": 5.0, "floor_mild_at_c": 5.0},
            {"floor_stop_k": 0.2},
        ],
    )
    def test_crossed_floors_are_rejected(self, fields: dict[str, float]) -> None:
        """A mild floor above the cold one, crossed thresholds or a tiny stop distance fail."""
        with pytest.raises(ValueError, match="floor"):
            replace(CYCLING, **fields)  # type: ignore[arg-type]
