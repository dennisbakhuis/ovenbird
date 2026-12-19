"""The HeishaMoNR control options: room correction cap, soft-start restart, quiet in a
defrost and the room-sensor fallback.

Each option is off (or at today's value) by default; with the default the decision record
is the one the controller made before the option existed.
"""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import time

import pytest

from ovenbird_core.catalogue import HeishaSignal
from ovenbird_core.control import (
    DecisionRecord,
    IntentKind,
    OvenbirdConfig,
    OvenbirdController,
    OvenbirdState,
    PlanSlice,
    PlanSource,
    QuietDefrost,
    QuietModeConfig,
    QuietStartConfig,
    QuietWindow,
    RampPhase,
    ReasonCode,
    RoomFallbackConfig,
    RoomFeedbackConfig,
    RoomProfile,
    RoomSensorProfile,
    StartRampConfig,
    StepResult,
    StoveConfig,
    carry_state,
    replay_inputs,
    state_from_flat,
)
from ovenbird_core.control.synthetic import ROOM_SIGNAL, PlantView, synthetic_inputs
from ovenbird_core.instant import Instant

T0 = 1_794_528_000.0
MIXED = OvenbirdConfig.preset("mixed")
HOUR = 3600.0
IDLE = PlantView()
RUNNING = PlantView(compressor_hz=35, outlet=26.0)


def at(seconds: float) -> Instant:
    """Return the instant ``seconds`` after the test origin."""
    return Instant.from_unix(T0 + seconds)


def run(
    controller: OvenbirdController,
    plants: list[tuple[float, PlantView]],
    state: OvenbirdState | None = None,
    **kwargs: object,
) -> list[StepResult[OvenbirdState]]:
    """Run consecutive ticks and return every result."""
    current = state or controller.initial_state()
    results = []
    for t, plant in plants:
        inputs = synthetic_inputs(at(t), plant, **kwargs)  # type: ignore[arg-type]
        result = controller.step(current, inputs)
        results.append(result)
        current = result.state
    return results


def every(
    plant: PlantView, count: int, step: float = 60.0, start: float = 0.0
) -> list[tuple[float, PlantView]]:
    """Return ``count`` ticks of ``plant``, ``step`` seconds apart."""
    return [(start + step * i, plant) for i in range(count)]


def feedback(record: DecisionRecord) -> float:
    """Return the room feedback term's value of ``record``."""
    term = record.term("room_feedback")
    assert term is not None
    return term.value


class TestRoomCorrectionCap:
    """The upper and lower limits of the room feedback, and its integrator."""

    def test_the_default_is_three_kelvin_both_ways(self) -> None:
        """Without an upper limit both sides and the integrator are clamped at 3 K."""
        fb = RoomFeedbackConfig()
        assert (fb.high_k, fb.low_k) == (3.0, 3.0)
        assert (fb.integral_high_k, fb.integral_low_k) == (3.0, 3.0)
        assert fb.clamp_output(7.0) == 3.0
        assert fb.clamp_output(-7.0) == -3.0

    def test_the_upper_limit_raises_only_the_heating_side(self) -> None:
        """An 8 K upper limit lets a cold room raise the water by 8 K; cooling stays at 3 K."""
        ctrl = OvenbirdController(replace(MIXED, feedback=RoomFeedbackConfig(upper_limit_k=8.0)))
        cold = run(ctrl, [(0.0, replace(IDLE, room=16.0))])[0].decision
        warm = run(ctrl, [(0.0, replace(IDLE, room=26.0))])[0].decision
        assert feedback(cold) == pytest.approx(8.0)
        assert feedback(warm) == pytest.approx(-3.0)
        plain = run(OvenbirdController(MIXED), [(0.0, replace(IDLE, room=16.0))])[0].decision
        assert feedback(plain) == pytest.approx(3.0)

    def test_the_integrator_clamp_scales_with_the_upper_limit(self) -> None:
        """The integrator may hold the larger steady correction, in the same ratio."""
        fb = RoomFeedbackConfig(output_limit_k=2.0, integral_limit_k=1.5, upper_limit_k=12.0)
        assert fb.integral_high_k == pytest.approx(9.0)
        assert fb.integral_low_k == 1.5
        assert fb.clamp_integral(20.0) == pytest.approx(9.0)
        assert fb.clamp_integral(-20.0) == -1.5

    def test_no_integral_without_a_feedback_clamp(self) -> None:
        """A zero feedback clamp leaves no integrator room, whatever the upper limit."""
        fb = RoomFeedbackConfig(output_limit_k=0.0, integral_limit_k=0.0, upper_limit_k=5.0)
        assert fb.integral_high_k == 0.0
        assert fb.clamp_output(9.0) == 5.0

    @pytest.mark.parametrize("value", [-0.5, 15.5])
    def test_the_upper_limit_has_a_range(self, value: float) -> None:
        """The upper limit lies in 0 to 15 K."""
        with pytest.raises(ValueError, match="upper_limit_k"):
            RoomFeedbackConfig(upper_limit_k=value)

    def test_the_safety_envelope_still_has_the_last_word(self) -> None:
        """With a 15 K upper limit a very cold room still ends at the envelope's top."""
        ctrl = OvenbirdController(replace(MIXED, feedback=RoomFeedbackConfig(upper_limit_k=15.0)))
        record = run(ctrl, [(0.0, replace(IDLE, room=12.0))])[0].decision
        assert record.pre_round == pytest.approx(record.controller_state["safety_high_c"])
        assert record.setpoint is not None
        assert record.setpoint <= MIXED.safety.max_supply_c

    def test_the_integrator_stops_at_the_upper_limit(self) -> None:
        """Above the upper limit the integrator does not wind up (anti-windup)."""
        ctrl = OvenbirdController(replace(MIXED, feedback=RoomFeedbackConfig(upper_limit_k=4.0)))
        results = run(ctrl, every(replace(IDLE, room=17.0), 5))
        assert results[-1].state.integral_k == 0.0
        assert "anti_windup" in str(results[-1].decision.controller_state["frozen_by"])

    def test_the_integrator_winds_past_three_kelvin_below_the_upper_limit(self) -> None:
        """A long small deficit lets the integrator pass 3 K up to its scaled clamp."""
        fb = RoomFeedbackConfig(kp=0.5, ti_s=600.0, upper_limit_k=10.0)
        safety = replace(MIXED.safety, envelope_above_k=10.0)
        ctrl = OvenbirdController(replace(MIXED, feedback=fb, safety=safety))
        cold = replace(IDLE, room=19.5, outside=10.0)
        results = run(ctrl, every(cold, 120))
        assert results[-1].state.integral_k > 3.0
        assert results[-1].state.integral_k <= fb.integral_high_k

    def test_carry_state_clamps_to_the_new_asymmetric_limits(self) -> None:
        """A configuration change clamps the integrator to the new upper and lower clamps."""
        wide = replace(MIXED, feedback=RoomFeedbackConfig(upper_limit_k=9.0))
        state = OvenbirdState(integral_k=8.0, integral_at_life_k=-4.0)
        carried = carry_state(state, wide, MIXED)
        assert carried.integral_k == 3.0
        assert carried.integral_at_life_k == -3.0
        kept = carry_state(state, MIXED, wide)
        assert kept.integral_k == 8.0


def ramp_controller(**ramp: object) -> OvenbirdController:
    """Return the mixed preset with the frequency-based restart and ``ramp`` overrides."""
    fields: dict[str, object] = {"hold_s": 900.0, "restart": True}
    fields.update(ramp)
    return OvenbirdController(replace(MIXED, ramp=StartRampConfig(**fields)))  # type: ignore[arg-type]


def started(plant: PlantView, minutes: int) -> list[tuple[float, PlantView]]:
    """Return one idle tick and then ``minutes`` one-minute ticks of ``plant`` from t = 60 s."""
    return every(IDLE, 1) + every(plant, minutes, start=60.0)


class TestSoftStartRestart:
    """The hold phase starts again while the compressor has not relaxed."""

    def test_off_by_default(self) -> None:
        """Without the option the hold ends after its time and the ramp releases."""
        assert not StartRampConfig().restart
        results = run(OvenbirdController(MIXED), started(RUNNING, 20))
        assert results[17].state.ramp_phase is RampPhase.RELEASE
        assert all(r.state.ramp_restarts == 0 for r in results)
        assert "ramp_relaxed_hz" not in results[-1].decision.controller_state

    def test_restarts_the_hold_above_the_relaxed_frequency(self) -> None:
        """At 35 Hz (above 21 Hz) the hold restarts at its end and the note says so."""
        results = run(ramp_controller(), started(RUNNING, 20))
        restart = results[16]
        assert restart.state.ramp_restarts == 1
        assert restart.state.ramp_phase is RampPhase.HOLD
        assert restart.state.ramp_elapsed_s == 0.0
        assert results[-1].state.ramp_phase is RampPhase.HOLD
        term = restart.decision.term("start_ramp")
        assert term is not None
        assert "hold restarted 1 of 7 times" in term.note
        assert restart.decision.controller_state["ramp_restarts"] == 1
        assert restart.decision.controller_state["ramp_relaxed_hz"] == 21.0

    def test_no_restart_once_relaxed(self) -> None:
        """At 20 Hz the compressor counts as relaxed: the hold ends as usual."""
        relaxed = replace(RUNNING, compressor_hz=20)
        results = run(ramp_controller(), started(relaxed, 20))
        assert results[17].state.ramp_phase is RampPhase.RELEASE
        assert results[-1].state.ramp_restarts == 0

    def test_at_most_the_configured_restarts(self) -> None:
        """Two restarts at most: then the hold releases although the compressor runs high."""
        results = run(ramp_controller(max_restarts=2, hold_s=300.0), started(RUNNING, 30))
        counts = [r.state.ramp_restarts for r in results]
        assert max(counts) == 2
        assert results[-1].state.ramp_phase is RampPhase.RELEASE

    @pytest.mark.parametrize(
        ("tcap", "outside", "restarts"),
        [(False, 2.0, 1), (True, 2.0, 0), (True, 8.0, 1)],
    )
    def test_a_tcap_unit_relaxes_at_36_hz_below_5_degrees(
        self, tcap: bool, outside: float, restarts: int
    ) -> None:
        """At 30 Hz a T-CAP unit below 5 °C counts as relaxed; above 5 °C it does not."""
        plant = replace(RUNNING, compressor_hz=30, outside=outside)
        results = run(
            ramp_controller(tcap=tcap),
            every(replace(IDLE, outside=outside), 1) + every(plant, 18, start=60.0),
        )
        assert results[-1].state.ramp_restarts == restarts

    def test_the_tcap_threshold_without_an_outside_temperature(self) -> None:
        """A T-CAP unit without an outside reading uses its higher frequency."""
        rc = StartRampConfig(restart=True, tcap=True)
        assert rc.threshold_hz(None) == 36.0
        assert rc.threshold_hz(5.0) == 21.0
        assert rc.threshold_hz(4.0) == 36.0

    def test_the_count_starts_again_with_a_new_run(self) -> None:
        """A compressor stop resets the restart count; the next run may restart again."""
        plants = (
            started(RUNNING, 20) + every(IDLE, 3, start=1260.0) + every(RUNNING, 20, start=1440.0)
        )
        results = run(ramp_controller(), plants)
        assert results[22].state.ramp_restarts == 0
        assert results[-1].state.ramp_restarts == 1

    def test_the_hold_clock_pauses_in_a_defrost(self) -> None:
        """Defrost minutes do not count: the restart comes that much later."""
        defrost = replace(RUNNING, defrost=1)
        plants = (
            every(IDLE, 1)
            + every(RUNNING, 5, start=60.0)
            + every(defrost, 5, start=360.0)
            + every(RUNNING, 15, start=660.0)
        )
        results = run(ramp_controller(), plants)
        counts = [r.state.ramp_restarts for r in results]
        assert counts.index(1) == 21

    def test_the_restart_count_survives_the_flat_form(self) -> None:
        """The restart count and the untrusted time round-trip; zero is left out."""
        state = OvenbirdState(ramp_restarts=3, room_untrusted_since=12.0)
        assert state_from_flat(state.as_flat()) == state
        assert "ramp_restarts" not in OvenbirdState().as_flat()
        assert "room_untrusted_since" not in OvenbirdState().as_flat()

    def test_carry_state_ends_the_count_with_the_ramp(self) -> None:
        """Switching the ramp off ends a running ramp and its restart count."""
        state = OvenbirdState(ramp_phase=RampPhase.HOLD, ramp_restarts=2)
        off = replace(MIXED, ramp=StartRampConfig(enabled=False))
        assert carry_state(state, MIXED, off).ramp_restarts == 0


def quiet_controller(
    defrost: QuietDefrost, windows: tuple[QuietWindow, ...] = ()
) -> OvenbirdController:
    """Return the mixed preset with quiet level 3 for ten minutes after a start."""
    quiet = QuietModeConfig(windows, "UTC") if windows else None
    start = QuietStartConfig(duration_s=600.0, level=3, arm_before_start=False, defrost=defrost)
    return OvenbirdController(replace(MIXED, quiet=quiet, quiet_start=start))


def quiet_levels(results: list[StepResult[OvenbirdState]]) -> list[int | None]:
    """Return the quiet-mode intent of every tick."""
    levels: list[int | None] = []
    for result in results:
        intent = result.intent(IntentKind.QUIET_MODE)
        levels.append(None if intent is None else intent.value)
    return levels


def defrost_after_start() -> list[tuple[float, PlantView]]:
    """Return a start, two running minutes, five defrost minutes and two more running."""
    defrost = replace(RUNNING, defrost=1)
    return (
        every(IDLE, 1)
        + every(RUNNING, 2, start=60.0)
        + every(defrost, 5, start=180.0)
        + every(RUNNING, 2, start=480.0)
    )


class TestQuietDuringDefrost:
    """``keep`` holds the start level through a defrost; ``default_level`` drops to the schedule."""

    def test_keep_is_the_default(self) -> None:
        """By default the level is kept through a defrost and no extra key is recorded."""
        assert QuietStartConfig().defrost is QuietDefrost.KEEP
        results = run(quiet_controller(QuietDefrost.KEEP), defrost_after_start())
        assert quiet_levels(results)[1:] == [3] * 9
        assert "quiet_start_defrost" not in results[-1].decision.controller_state

    def test_default_level_asks_the_scheduled_level_in_a_defrost(self) -> None:
        """From the first defrost tick level 0 is asked; after it the start window applies again."""
        results = run(quiet_controller(QuietDefrost.DEFAULT_LEVEL), defrost_after_start())
        assert quiet_levels(results)[1:] == [3, 3, 0, 0, 0, 0, 0, 3, 3]
        record = results[3].decision
        assert record.controller_state["quiet_start_defrost"] == "default_level"
        assert "defrost: quiet level 0 (the scheduled level)" in record.note
        intent = results[3].intent(IntentKind.QUIET_MODE)
        assert intent is not None
        assert intent.reason is ReasonCode.QUIET_SCHEDULE

    def test_default_level_follows_the_schedule_window(self) -> None:
        """Inside a level-1 quiet window the defrost asks level 1, not 0."""
        window = (QuietWindow(time(0, 0), time(23, 59), 1),)
        results = run(quiet_controller(QuietDefrost.DEFAULT_LEVEL, window), defrost_after_start())
        assert quiet_levels(results)[3:8] == [1] * 5

    def test_a_text_value_is_accepted(self) -> None:
        """The setting accepts its text value (as the service passes it)."""
        config = QuietStartConfig(defrost="default_level")  # type: ignore[arg-type]
        assert config.defrost is QuietDefrost.DEFAULT_LEVEL
        with pytest.raises(ValueError, match="nope"):
            QuietStartConfig(defrost="nope")  # type: ignore[arg-type]


STALE = frozenset({ROOM_SIGNAL})


def fallback_controller(
    fallback: RoomFallbackConfig | None = None, **overrides: object
) -> OvenbirdController:
    """Return the mixed preset with the room-sensor fallback (one hour by default)."""
    config = fallback or RoomFallbackConfig(after_s=HOUR)
    return OvenbirdController(replace(MIXED, room_fallback=config, **overrides))  # type: ignore[arg-type]


def silent(thermostat: float | None = 19.0, **fields: object) -> PlantView:
    """Return an idle plant whose room sensor is stale and whose thermostat reads ``thermostat``."""
    values: dict[str, object] = {"room": 21.0, "stale": STALE, "thermostat": thermostat}
    values.update(fields)
    return replace(IDLE, **values)  # type: ignore[arg-type]


class TestRoomFallback:
    """The pump's thermostat stands in for a room sensor that has been silent for long."""

    def test_off_by_default(self) -> None:
        """Without the option a long silence stays stale and no fallback key is recorded."""
        results = run(OvenbirdController(MIXED), every(silent(), 10, step=900.0))
        record = results[-1].decision
        assert record.reason is ReasonCode.ROOM_STALE
        assert not any(key.startswith("room_fallback") for key in record.controller_state)
        assert "room_untrusted_since" not in record.controller_state

    def test_used_after_the_silence_and_named_in_the_record(self) -> None:
        """After one hour without a trusted value the thermostat drives the feedback."""
        results = run(fallback_controller(), every(silent(19.0), 6, step=600.0))
        early, late = results[0].decision, results[-1].decision
        assert early.reason is ReasonCode.ROOM_STALE
        assert early.controller_state["room_fallback"] is False
        assert late.reason is ReasonCode.ROOM_FALLBACK
        assert late.controller_state["room_fallback"] is True
        assert late.controller_state["room_fallback_c"] == 19.0
        assert late.controller_state["room_fallback_signal"] == HeishaSignal.ROOM_THERMOSTAT_TEMP
        assert late.controller_state["room_error_k"] == pytest.approx(2.0)
        term = late.term("room_feedback")
        assert term is not None
        assert term.note.startswith("fallback room input main/Room_Thermostat_Temp")
        assert "fallback room input" in late.note
        expected = MIXED.feedback.kp * 2.0 + results[-2].state.integral_k
        assert feedback(late) == pytest.approx(MIXED.feedback.clamp_output(expected))

    def test_the_silence_counts_from_the_last_proof_of_life(self) -> None:
        """A first tick with an already stale value counts its age towards the hour."""
        result = run(fallback_controller(), [(0.0, silent())])[0]
        since = result.state.room_untrusted_since
        assert since is not None
        assert result.decision.controller_state["room_untrusted_s"] == pytest.approx(1860.0)

    def test_the_sensor_takes_over_at_its_first_trusted_value(self) -> None:
        """The room sensor's first fresh value ends the fallback at once."""
        back_plant = replace(IDLE, room=20.5, thermostat=19.0)
        plants = [*every(silent(), 6, step=600.0), (3600.0, back_plant)]
        results = run(fallback_controller(), plants)
        back = results[-1].decision
        assert back.reason is ReasonCode.ROOM_FEEDBACK
        assert back.controller_state["room_fallback"] is False
        assert results[-1].state.room_untrusted_since is None

    @pytest.mark.parametrize(
        ("plant", "why"),
        [
            (silent(-128.0), "implausible"),
            (silent(0.0), "implausible"),
            (silent(41.0), "implausible"),
            (silent(None), "has no value"),
            (silent(20.0, thermostat_held_s=3 * 86_400.0), "constant default"),
            (silent(20.0, thermostat_held_s=None), "no known change time"),
            (
                silent(20.0, stale=STALE | {HeishaSignal.ROOM_THERMOSTAT_TEMP}),
                "is stale",
            ),
        ],
    )
    def test_an_implausible_thermostat_is_not_used(self, plant: PlantView, why: str) -> None:
        """A default, out-of-range, stale or frozen thermostat value is not used."""
        record = run(fallback_controller(), every(plant, 8, step=600.0))[-1].decision
        assert record.reason is ReasonCode.ROOM_STALE
        assert record.controller_state["room_fallback"] is False
        assert why in str(record.controller_state["room_fallback_reason"])

    def test_the_crosscheck_offset_is_taken_off(self) -> None:
        """With the cross-check on the thermostat its learned offset is subtracted."""
        room = RoomSensorProfile(crosscheck=HeishaSignal.ROOM_THERMOSTAT_TEMP)
        ctrl = fallback_controller(room=room)
        learned = run(ctrl, every(replace(IDLE, room=21.0, thermostat=22.0), 3))
        state = learned[-1].state
        assert state.crosscheck_offset_k == pytest.approx(1.0)
        later = run(ctrl, every(silent(21.0), 8, step=600.0, start=600.0), state=state)
        record = later[-1].decision
        assert record.controller_state["room_fallback_c"] == pytest.approx(20.0)
        assert record.controller_state["room_fallback_offset_k"] == pytest.approx(1.0)
        assert "cross-check offset +1.0 K taken off" in record.note

    def test_no_stove_episode_on_the_fallback(self) -> None:
        """A warm thermostat under the fallback never starts the wood-stove mode."""
        ctrl = fallback_controller(stove=StoveConfig())
        results = run(ctrl, every(silent(26.0), 10, step=600.0))
        assert results[-1].decision.reason is ReasonCode.ROOM_FALLBACK
        assert not any(r.state.stove_active for r in results)

    def test_a_plan_slice_stays_paused(self) -> None:
        """A plan slice does not shift the target while the thermostat stands in."""
        plan = PlanSlice(0.5, ReasonCode.PLAN_PREHEAT, at(0.0), at(10 * HOUR), PlanSource.RULE)
        results = run(fallback_controller(), every(silent(), 8, step=600.0), plan=plan)
        term = results[-1].decision.term("plan")
        assert term is not None
        assert "room value not trusted" in term.note
        assert results[-1].decision.controller_state["room_target_c"] == MIXED.comfort_room_c

    @staticmethod
    def wound_up(ctrl: OvenbirdController, room: float) -> OvenbirdState:
        """Return the state after four hours of a running plant with the room at ``room``."""
        warmup = every(replace(RUNNING, room=room, thermostat=room), 240, step=60.0)
        return run(ctrl, warmup)[-1].state

    @staticmethod
    def on_warm_fallback(
        ctrl: OvenbirdController, state: OvenbirdState
    ) -> list[StepResult[OvenbirdState]]:
        """Return twelve hours on a thermostat reading 22 °C after the sensor went silent."""
        warm = replace(silent(22.0, thermostat_held_s=600.0), compressor_hz=35, outlet=26.0)
        return run(ctrl, every(warm, 144, step=300.0, start=240 * 60.0), state=state)

    @pytest.mark.parametrize("profile", [RoomProfile.PERIODIC, RoomProfile.ON_CHANGE])
    def test_the_integrator_unwinds_on_the_fallback(self, profile: RoomProfile) -> None:
        """A thermostat above target brings the integrator down for either sensor profile."""
        ctrl = fallback_controller(room=RoomSensorProfile(kind=profile), comfort_room_c=20.5)
        state = self.wound_up(ctrl, 20.0)
        later = self.on_warm_fallback(ctrl, state)
        used = [r for r in later if r.decision.controller_state.get("room_fallback")]
        assert used
        last = used[-1]
        assert last.state.integral_k < state.integral_k - 0.2
        assert last.state.integral_at_life_k is None
        frozen = str(last.decision.controller_state.get("frozen_by") or "")
        assert "room_lost_rollback" not in frozen

    def test_the_wide_cap_unwinds_on_the_fallback(self) -> None:
        """With the cap at 15 K a large integrator still comes down on the fallback."""
        fb = replace(MIXED.feedback, upper_limit_k=15.0)
        room = RoomSensorProfile(kind=RoomProfile.ON_CHANGE)
        ctrl = fallback_controller(room=room, comfort_room_c=20.5, feedback=fb)
        state = replace(self.wound_up(ctrl, 20.0), integral_k=10.0, integral_at_life_k=10.0)
        later = self.on_warm_fallback(ctrl, state)
        used = [r for r in later if r.decision.controller_state.get("room_fallback")]
        assert used[-1].state.integral_k < 9.0

    def test_the_lost_sensor_still_rolls_back_before_the_fallback(self) -> None:
        """Until the fallback is used a lost ``on_change`` sensor keeps its rollback mark."""
        room = RoomSensorProfile(kind=RoomProfile.ON_CHANGE)
        ctrl = fallback_controller(room=room, comfort_room_c=20.5)
        state = self.wound_up(ctrl, 20.0)
        later = self.on_warm_fallback(ctrl, state)
        before = [r for r in later if not r.decision.controller_state.get("room_fallback")]
        assert before
        assert before[0].state.integral_at_life_k is not None

    def test_carry_state_forgets_the_untrusted_time_without_the_fallback(self) -> None:
        """A configuration without the fallback drops since when the room is untrusted."""
        state = OvenbirdState(room_untrusted_since=5.0)
        with_fallback = replace(MIXED, room_fallback=RoomFallbackConfig())
        assert carry_state(state, with_fallback, MIXED).room_untrusted_since is None
        assert carry_state(state, MIXED, with_fallback).room_untrusted_since == 5.0

    @pytest.mark.parametrize(
        "field", ["after_s", "plausible_min_c", "plausible_max_c", "max_held_s", "step_k"]
    )
    def test_the_settings_have_ranges(self, field: str) -> None:
        """Each setting refuses a value far outside its range."""
        with pytest.raises(ValueError, match=field):
            RoomFallbackConfig(**{field: 1e9})  # type: ignore[arg-type]

    def test_a_replay_reproduces_the_fallback(self) -> None:
        """The record keeps what a replay needs to decide the fallback again."""
        ctrl = fallback_controller()
        results = run(ctrl, every(silent(19.0), 6, step=600.0))
        record = DecisionRecord.from_json_dict(
            json.loads(json.dumps(results[-1].decision.to_json_dict()))
        )
        state = state_from_flat(results[-2].decision.controller_state)
        replayed = ctrl.step(state, replay_inputs(record, room_signal=ROOM_SIGNAL)).decision
        assert replayed.reason is ReasonCode.ROOM_FALLBACK
        assert replayed.setpoint == record.setpoint
        assert replayed.controller_state["room_fallback_c"] == 19.0


def test_every_option_off_leaves_the_record_unchanged() -> None:
    """The defaults of all four options give the record of the preset itself."""
    plain = OvenbirdController(MIXED)
    defaults = OvenbirdController(
        replace(
            MIXED,
            feedback=replace(MIXED.feedback, upper_limit_k=None),
            ramp=replace(MIXED.ramp, restart=False),
        )
    )
    plants = started(RUNNING, 20) + every(silent(), 4, step=600.0, start=1300.0)
    first = [r.decision.to_json_dict() for r in run(plain, plants)]
    second = [r.decision.to_json_dict() for r in run(defaults, plants)]
    assert first == second


def test_synthetic_inputs_without_a_thermostat_are_unchanged() -> None:
    """The synthetic snapshot only carries the thermostat when the plant reports one."""
    inputs = synthetic_inputs(at(0.0), IDLE)
    assert inputs.snapshot.get(HeishaSignal.ROOM_THERMOSTAT_TEMP) is None
