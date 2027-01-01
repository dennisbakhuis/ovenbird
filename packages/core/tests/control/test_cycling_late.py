"""The cycling floor's late raise: raise near the stop rule, release in steps (off by default)."""

from __future__ import annotations

from dataclasses import dataclass, replace
from itertools import pairwise

import pytest

from ovenbird_core.control import (
    CyclingConfig,
    CyclingRaise,
    FloorStopMode,
    FrequencyRegime,
    OvenbirdConfig,
    OvenbirdController,
    OvenbirdState,
    Override,
    OverrideKind,
    RestoredInput,
    StepResult,
    StoveConfig,
    carry_state,
    state_from_flat,
)
from ovenbird_core.control.safety import Bound, SafetyBounds
from ovenbird_core.control.stages import Stages, hard_constraints
from ovenbird_core.control.synthetic import PlantView, synthetic_inputs
from ovenbird_core.control.terms import Floor, FloorPhase, late_floor
from ovenbird_core.instant import Instant

T0 = 1_794_528_000.0
MINUTE = 60.0
HOUR = 3600.0
FIXED = OvenbirdConfig.preset("mixed", weather_compensation=False, fixed_water_c=34.0)
LEGACY = replace(FIXED, ramp=replace(FIXED.ramp, enabled=False))
LATE = replace(LEGACY, cycling=replace(LEGACY.cycling, raise_mode=CyclingRaise.LATE))
CC = LATE.cycling
BOUNDS = SafetyBounds(25.0, 40.0, Bound.MIN_SETPOINT, Bound.ENVELOPE_MAX)
WINDOW_END = CC.min_run_s
RELEASE_END = CC.min_run_s + CC.release_max_s
LATE_KEYS = ("floor_window_at", "cycling_phase")


def at(seconds: float) -> Instant:
    """Return the instant ``seconds`` after the test origin."""
    return Instant.from_unix(T0 + seconds)


def floor_at(
    age_s: float,
    outlet: float,
    reference: int | None = 34,
    *,
    raw_sum: float = 34.0,
    base: float = 34.0,
    room_warm: bool = False,
    paused: bool = False,
    cc: object = CC,
    latched: bool = False,
    step_at: float | None = None,
    restored: bool = False,
) -> Floor:
    """Return the late floor ``age_s`` after the window started at ``T0``."""
    return late_floor(
        cc,  # type: ignore[arg-type]
        T0,
        T0 + age_s,
        outlet=outlet,
        base=base,
        raw_sum=raw_sum,
        reference=reference,
        room_warm=room_warm,
        paused=paused,
        keep=T0,
        latched=latched,
        step_at=step_at,
        restored=restored,
        undo_s=LATE.stages.ramp_dwell_s,
    )


def issued(floor: Floor, reference: int = 34, candidate: int | None = None) -> int:
    """Return the setpoint the hard constraints make of ``floor`` from ``reference``."""
    stages = Stages(reference if candidate is None else candidate, None)
    final, _, _ = hard_constraints(
        LATE, stages, floor.floor, reference, BOUNDS, headroom=not floor.release
    )
    return final


def running_state(
    setpoint: int = 34, run_for_s: float = 2 * HOUR, **fields: object
) -> OvenbirdState:
    """Return a state one tick before ``T0``: the compressor runs at ``setpoint``."""
    base = OvenbirdState(
        setpoint=setpoint,
        last_change_at=T0 - 3 * HOUR,
        outside_filtered=0.0,
        outside_at=T0 - MINUTE,
        last_tick_at=T0 - MINUTE,
        running=True,
        run_started_at=T0 - run_for_s,
    )
    return replace(base, **fields)  # type: ignore[arg-type]


def tick(
    config: OvenbirdConfig,
    plant: PlantView,
    state: OvenbirdState,
    seconds: float = 0.0,
    **kwargs: object,
) -> StepResult[OvenbirdState]:
    """Run one controller tick ``seconds`` after ``T0`` from ``state``."""
    inputs = synthetic_inputs(at(seconds), plant, **kwargs)  # type: ignore[arg-type]
    return OvenbirdController(config).step(state, inputs)


def plant(
    outlet: float,
    hz: int = 40,
    outside: float = 0.0,
    defrost: int = 0,
    valve: int = 0,
    room: float | None = 21.0,
) -> PlantView:
    """Return a running plant at ``outlet`` with the room at ``room`` (its target by default)."""
    return PlantView(
        outside=outside,
        outlet=outlet,
        inlet=outlet - 5.0,
        compressor_hz=hz,
        defrost=defrost,
        valve=valve,
        room=room,
    )


def released(setpoint: int = 37, **fields: object) -> OvenbirdState:
    """Return a running state at ``setpoint`` at the end of the window (the release starts)."""
    return running_state(
        setpoint=setpoint,
        run_for_s=WINDOW_END,
        last_change_at=T0 - 10 * MINUTE,
        floor_window_at=T0 - WINDOW_END,
        **fields,
    )


def run_minutes(
    config: OvenbirdConfig,
    state: OvenbirdState,
    views: list[PlantView],
    restored: tuple[RestoredInput, ...] = (),
    start: int = 0,
) -> tuple[list[int], OvenbirdState]:
    """Tick once a minute from minute ``start`` through ``views``; return setpoints and state."""
    setpoints: list[int] = []
    controller = OvenbirdController(config)
    for minute, view in enumerate(views, start):
        inputs = replace(synthetic_inputs(at(minute * MINUTE), view), restored=restored)
        result = controller.step(state, inputs)
        state = result.state
        assert result.decision.setpoint is not None
        setpoints.append(result.decision.setpoint)
    return setpoints, state


def writes(start: int, setpoints: list[int]) -> int:
    """Return the number of setpoint changes in ``setpoints`` after ``start``."""
    return sum(a != b for a, b in pairwise([start, *setpoints]))


class TestTheRaise:
    """Inside the window the floor raises only once the outlet is beyond the late margin."""

    @pytest.mark.parametrize("outlet", [35.0, 35.5, 35.75])
    def test_no_raise_up_to_the_late_margin(self, outlet: float) -> None:
        """Up to setpoint + 1.75 K the pump lowers its own frequency: the setpoint stays."""
        floor = floor_at(10 * MINUTE, outlet)
        assert floor.phase is FloorPhase.WINDOW
        assert issued(floor) == 34
        assert "within sp 34 + 1.75" in floor.term.note

    def test_legacy_raises_one_step_earlier(self) -> None:
        """At +1.75 K the legacy floor (outlet - 1.5 K, rounded up) already raises."""
        legacy = LEGACY.cycling
        floor = 35.75 - legacy.stop_delta_k + legacy.margin_k
        final, binding, _ = hard_constraints(LEGACY, Stages(34, None), floor, 34, BOUNDS)
        assert (final, binding) == (35, "cycling_floor")

    def test_a_raise_beyond_the_margin(self) -> None:
        """At +2.0 K (the first 0.25 K step beyond 1.75 K) it raises into the hold band."""
        floor = floor_at(10 * MINUTE, 36.0)
        assert issued(floor) == 35
        assert floor.term.note == "late raise: outlet 36 ≥ sp 34 + 1.75 → keep ≥ 34.50 °C"

    @pytest.mark.parametrize(("outlet", "expected"), [(36.25, 35), (36.5, 35), (36.75, 36)])
    def test_the_raise_lands_in_the_hold_band(self, outlet: float, expected: int) -> None:
        """One write puts the outlet at most ``stop_delta_k - margin_k`` above the setpoint."""
        final = issued(floor_at(10 * MINUTE, outlet))
        assert final == expected
        assert outlet - final <= CC.hold_k

    def test_the_raise_is_capped(self) -> None:
        """Never more than ``max_raise_k`` above the unconstrained setpoint."""
        floor = floor_at(10 * MINUTE, 40.0)
        assert issued(floor) == 37
        assert "(at most +3 K)" in floor.term.note

    def test_a_decrease_in_the_window_keeps_its_headroom(self) -> None:
        """A decrease inside the window keeps ``decrease_headroom_k`` to the late floor."""
        floor = floor_at(10 * MINUTE, 35.5, reference=35, raw_sum=33.0)
        assert issued(floor, reference=35, candidate=33) == 35
        floor = floor_at(10 * MINUTE, 35.25, reference=35, raw_sum=33.0)
        assert issued(floor, reference=35, candidate=33) == 34


@dataclass
class ToyPump:
    """A pump with the live frequency band: hold within -0.5..+1.5 K, fall above, stop at +2 K.

    The outlet reads the inlet plus 0.15 K per hertz in 0.25 K steps; the inlet warms at
    ``rise`` K per minute; the pump stops after three minutes at or above setpoint + 2 K.
    """

    hz: float = 67.0
    inlet: float = 27.0
    rise: float = 0.15
    over_s: float = 0.0

    def outlet(self) -> float:
        """Return the outlet reading on its 0.25 K grid."""
        return round((self.inlet + 0.15 * self.hz) * 4.0) / 4.0

    def advance(self, minute: int, setpoint: int) -> bool:
        """Advance one minute at ``setpoint``; return whether the pump stopped."""
        gap = self.outlet() - setpoint
        if minute >= 5:
            if gap < -0.5:
                self.hz += 1.25
            elif gap >= 2.0:
                self.hz -= 7.0
            elif gap >= 1.5:
                self.hz -= 5.0
        self.hz = max(self.hz, 35.0)
        self.over_s = self.over_s + MINUTE if gap >= 2.0 else 0.0
        self.inlet += self.rise
        return self.over_s >= 3 * MINUTE


def toy_run(config: OvenbirdConfig, minutes: int = 50) -> tuple[list[int], int | None]:
    """Run a start on the toy pump; return the setpoints and the minute the pump stopped."""
    pump = ToyPump()
    controller = OvenbirdController(config)
    state = OvenbirdState(
        setpoint=34,
        last_change_at=T0 - 2 * HOUR,
        outside_filtered=0.0,
        outside_at=T0 - MINUTE,
        last_tick_at=T0 - MINUTE,
        running=False,
        stopped_at=T0 - HOUR,
    )
    setpoints: list[int] = []
    for minute in range(minutes):
        view = PlantView(
            outside=0.0,
            outlet=pump.outlet(),
            inlet=round(pump.inlet * 4.0) / 4.0,
            compressor_hz=round(pump.hz),
            water_target=state.setpoint,
            room=21.0,
        )
        result = controller.step(state, synthetic_inputs(at(minute * MINUTE), view))
        state = result.state
        setpoint = result.decision.setpoint
        assert setpoint is not None
        setpoints.append(setpoint)
        if pump.advance(minute, setpoint):
            return setpoints, minute
    return setpoints, None


class TestTheRatchet:
    """The live ratchet: a start burst and a warming loop, 34 °C asked for."""

    def test_legacy_ratchets_to_the_cap_and_stops_at_the_release_cliff(self) -> None:
        """The legacy floor keeps the pump in its hold band up to +3 K, then drops at once."""
        setpoints, stopped = toy_run(LEGACY)
        assert max(setpoints) == 37
        assert stopped is not None
        assert WINDOW_END / MINUTE <= stopped <= WINDOW_END / MINUTE + 5

    def test_late_raises_at_most_two_and_keeps_running(self) -> None:
        """The pump's own frequency cut acts first; the stepped release avoids the cliff."""
        setpoints, stopped = toy_run(LATE)
        assert 35 <= max(setpoints[: int(WINDOW_END / MINUTE)]) <= 36
        assert max(setpoints) <= 37
        assert stopped is None or stopped > WINDOW_END / MINUTE + 8
        drops = [a - b for a, b in pairwise(setpoints)]
        assert max(drops) <= 1


class TestTheRelease:
    """After the window the setpoint comes down 1 K at a time, for a bounded time."""

    def test_a_step_of_one_kelvin(self) -> None:
        """37 °C with the controller at 34 °C and the outlet at 37 °C steps to 36 °C."""
        floor = floor_at(WINDOW_END, 37.0, reference=37)
        assert floor.release
        assert issued(floor, reference=37, candidate=34) == 36
        assert floor.term.note.startswith("stepped release 37 → 36 °C")

    def test_the_outlet_guard_holds(self) -> None:
        """A step that would put the outlet more than 1.5 K above the setpoint waits."""
        floor = floor_at(WINDOW_END + 5 * MINUTE, 38.0, reference=37)
        assert issued(floor, reference=37, candidate=34) == 37
        assert floor.term.note.startswith("stepped release holds 37 °C")

    def test_a_cool_room_keeps_the_late_raise(self) -> None:
        """Below its target the room still needs the run: an outlet at +2 K raises the setpoint."""
        floor = floor_at(WINDOW_END + 5 * MINUTE, 36.0, reference=34)
        assert floor.release
        assert issued(floor, reference=34, candidate=34) == 35
        assert floor.term.note.startswith("stepped release: outlet 36 ≥ sp 34 + 1.75")
        assert issued(floor_at(WINDOW_END + 5 * MINUTE, 35.75, reference=34)) == 34

    def test_the_release_raise_keeps_the_cap(self) -> None:
        """The release raises no more than ``max_raise_k`` above the controller's value."""
        floor = floor_at(WINDOW_END + 5 * MINUTE, 40.0, reference=37, base=34.0)
        assert issued(floor, reference=37, candidate=34) == 37

    def test_a_warm_room_gets_no_release_raise(self) -> None:
        """Above its target the room gets no raise after the window."""
        floor = floor_at(WINDOW_END + 5 * MINUTE, 36.0, reference=34, room_warm=True)
        assert issued(floor, reference=34, candidate=34) == 34

    def test_a_warm_room_lifts_the_guard_but_not_the_step(self) -> None:
        """Above its target the room asks for the release: 1 K steps, no outlet guard."""
        floor = floor_at(WINDOW_END + 5 * MINUTE, 38.0, reference=37, room_warm=True)
        assert issued(floor, reference=37, candidate=34) == 36
        assert "room above target, no outlet guard" in floor.term.note

    def test_the_release_ends_once_the_floor_no_longer_binds(self) -> None:
        """At the calculated setpoint the release ends and forgets the window."""
        floor = floor_at(WINDOW_END + 5 * MINUTE, 35.0, reference=35, raw_sum=34.6)
        assert floor.floor is None
        assert floor.window_at is None
        assert floor.term.note.startswith("stepped release ended")

    def test_the_release_is_bounded(self) -> None:
        """After ``release_max_s`` the outlet guard is gone: the release ends in 1 K steps."""
        floor = floor_at(RELEASE_END, 38.0, reference=37)
        assert floor.floor == 36.0
        done = floor_at(RELEASE_END + 10 * MINUTE, 38.0, reference=35, raw_sum=34.0)
        assert done.floor is None
        assert done.window_at is None
        assert done.term.note == "stepped release ended: the calculated setpoint needs no floor"

    def test_no_release_without_a_release_time(self) -> None:
        """``release_max_s`` 0 ends the floor with the window, as the legacy floor does."""
        floor = floor_at(WINDOW_END, 38.0, reference=37, cc=replace(CC, release_max_s=0.0))
        assert floor.floor is None
        assert floor.term.note == "outside min-run window"

    def test_a_stove_episode_or_the_summer_switch_ends_it(self) -> None:
        """Their setpoint steps are their own: no release while they act."""
        floor = floor_at(WINDOW_END, 38.0, reference=37, paused=True)
        assert floor.floor is None
        assert floor.window_at is None

    def test_the_controller_steps_down_once_per_ramp_dwell(self) -> None:
        """A raised 37 °C comes down 37 → 36 → 35 → 34, each step a ramp dwell apart."""
        state = running_state(
            setpoint=37,
            run_for_s=WINDOW_END,
            last_change_at=T0 - 10 * MINUTE,
            floor_window_at=T0 - WINDOW_END,
        )
        seen: list[tuple[float, int]] = []
        notes: list[str] = []
        for minute in range(20):
            result = tick(LATE, plant(36.0 - 0.1 * minute), state, minute * MINUTE)
            state = result.state
            assert result.decision.setpoint is not None
            seen.append((minute * MINUTE, result.decision.setpoint))
            notes.append(result.decision.note)
        changes = [(t, b) for (_, a), (t, b) in pairwise(seen) if a != b]
        assert seen[0][1] == 36
        values = [value for _, value in seen]
        assert values[-1] == 34
        assert all(a - b <= 1 for a, b in pairwise(values))
        times = [t for t, _ in changes]
        assert all(b - a >= LATE.stages.ramp_dwell_s for a, b in pairwise(times))
        assert any("stepped release 37 → 36 °C" in note for note in notes)
        assert state.floor_window_at is None


class TestTheFlipWindow:
    """A flip from the mild to the cold frequency floor during a run opens a new window."""

    def test_a_flip_to_the_cold_floor_opens_a_window(self) -> None:
        """Reading 5 → 4 °C steps the compressor from 20 to 35 Hz: the window starts again."""
        state = running_state(freq_regime=FrequencyRegime.MILD_FLOOR, floor_since=T0 - HOUR)
        mild = tick(LATE, plant(35.0, hz=20, outside=5.0), state)
        assert mild.state.floor_window_at is None
        cold = tick(LATE, plant(35.5, hz=35, outside=4.0), mild.state, MINUTE)
        assert cold.state.freq_regime is FrequencyRegime.COLD_FLOOR
        assert cold.state.floor_window_at == pytest.approx(T0 + MINUTE, abs=1e-3)
        assert cold.decision.controller_state["cycling_phase"] == "window"
        raised = tick(LATE, plant(36.25, hz=35, outside=4.0), cold.state, 2 * MINUTE)
        assert raised.decision.setpoint == 35
        assert raised.decision.binding == "cycling_floor"

    def test_a_flip_back_to_the_mild_floor_does_not(self) -> None:
        """Only the step up to the cold floor overshoots the outlet."""
        state = running_state(freq_regime=FrequencyRegime.COLD_FLOOR, floor_since=T0 - HOUR)
        result = tick(LATE, plant(35.0, hz=20, outside=5.0), state)
        assert result.state.freq_regime is FrequencyRegime.MILD_FLOOR
        assert result.state.floor_window_at is None

    def test_legacy_has_no_flip_window(self) -> None:
        """The legacy floor neither tracks the regime nor opens a window on a flip."""
        state = running_state()
        mild = tick(LEGACY, plant(35.0, hz=20, outside=5.0), state)
        cold = tick(LEGACY, plant(36.25, hz=35, outside=4.0), mild.state, MINUTE)
        assert cold.state.freq_regime is None
        assert cold.decision.setpoint == 34

    def test_a_start_opens_a_window_and_a_stop_ends_it(self) -> None:
        """The window starts with the compressor and is forgotten when it stops."""
        off = running_state(running=False, run_started_at=None, stopped_at=T0 - HOUR)
        start = tick(LATE, plant(30.0), off)
        assert start.state.floor_window_at == pytest.approx(T0, abs=1e-3)
        stop = tick(LATE, plant(30.0, hz=0), start.state, MINUTE)
        assert stop.state.floor_window_at is None


class TestExclusions:
    """Defrost, DHW and a manual setpoint have no floor; the safety clamp has the last word."""

    @pytest.mark.parametrize("fields", [{"defrost": 1}, {"valve": 1}])
    def test_no_floor_in_defrost_or_dhw(self, fields: dict[str, int]) -> None:
        """No raise during a defrost or a DHW run; the window is kept for afterwards."""
        state = running_state(run_for_s=10 * MINUTE, floor_window_at=T0 - 10 * MINUTE)
        result = tick(LATE, plant(37.0, **fields), state)
        assert result.decision.setpoint == 34
        assert result.decision.binding != "cycling_floor"
        assert result.state.floor_window_at == pytest.approx(T0 - 10 * MINUTE, abs=1e-3)
        assert result.decision.controller_state["cycling_phase"] is None

    def test_no_release_in_defrost(self) -> None:
        """A defrost after the window keeps the no-decrease rule and no release floor."""
        state = running_state(setpoint=37, run_for_s=WINDOW_END, floor_window_at=T0 - WINDOW_END)
        result = tick(LATE, plant(36.0, defrost=1), state)
        assert result.decision.setpoint == 37
        assert result.decision.binding == "defrost_hold"

    def test_manual_wins(self) -> None:
        """A manual setpoint is issued inside the window and in the release."""
        manual = Override(OverrideKind.SETPOINT, 30.0)
        for age in (10 * MINUTE, WINDOW_END + MINUTE):
            state = running_state(setpoint=36, run_for_s=age, floor_window_at=T0 - age)
            result = tick(LATE, plant(37.0), state, override=manual)
            assert result.decision.setpoint == 30

    def test_the_safety_clamp_wins(self) -> None:
        """The raise never passes the safety envelope's upper bound."""
        state = running_state(run_for_s=10 * MINUTE, floor_window_at=T0 - 10 * MINUTE)
        high = LATE.safety.bounds(5.0).high_int
        result = tick(LATE, plant(40.0, outside=5.0), state)
        assert high < 37
        assert result.decision.setpoint == high
        assert result.decision.binding == "envelope_max"

    def test_a_stove_episode_has_no_release(self) -> None:
        """The stove's lower setpoint is not held up by the release."""
        config = replace(LATE, stove=StoveConfig())
        stove = Override(OverrideKind.STOVE, 1.0, at(HOUR), "admin")
        state = running_state(setpoint=37, run_for_s=WINDOW_END, floor_window_at=T0 - WINDOW_END)
        result = tick(config, plant(37.0), state, override=stove)
        assert result.decision.controller_state["cycling_phase"] is None
        assert result.state.floor_window_at is None


class TestWithTheFloorStop:
    """The late raise and the floor stop together at the cold floor."""

    def test_a_release_step_at_the_floor_is_held_then_the_bound_stops_deliberately(self) -> None:
        """At 35 Hz a release step that meets the stop rule is held; past the bound it goes.

        Past the bound the floor-stop check measures the controller's own value (34 °C,
        2 K below), so the first 1 K step is a deliberate stop rather than a hold.
        """
        config = replace(LATE, cycling=replace(CC, floor_stop=FloorStopMode.ON))
        age = WINDOW_END + 5 * MINUTE
        state = running_state(
            setpoint=36,
            run_for_s=age,
            floor_window_at=T0 - age,
            freq_regime=FrequencyRegime.COLD_FLOOR,
            floor_since=T0 - HOUR,
        )
        held = tick(config, plant(36.5, hz=35, outside=2.0), state)
        assert held.decision.setpoint == 36
        assert held.decision.binding == "floor_hold"
        assert held.decision.controller_state["cycling_phase"] == "release"
        after = running_state(
            setpoint=36,
            run_for_s=RELEASE_END,
            floor_window_at=T0 - RELEASE_END,
            freq_regime=FrequencyRegime.COLD_FLOOR,
            floor_since=T0 - HOUR,
        )
        stopped = tick(config, plant(36.5, hz=35, outside=2.0), after)
        assert stopped.decision.setpoint == 35
        assert stopped.decision.binding == "deliberate_stop"


class TestDefaultsAndState:
    """Off by default: nothing new recorded; the window survives a replay and a config apply."""

    def test_legacy_is_the_default_and_records_nothing_new(self) -> None:
        """The default floor raises as before and records no late-raise keys."""
        assert CyclingConfig().raise_mode is CyclingRaise.LEGACY
        assert OvenbirdConfig.preset("mixed").cycling.raise_mode is CyclingRaise.LEGACY
        state = running_state(run_for_s=10 * MINUTE)
        result = tick(LEGACY, plant(35.75), state)
        assert result.decision.setpoint == 35
        assert not set(LATE_KEYS) & set(result.decision.controller_state)
        assert "freq_regime" not in result.decision.controller_state

    def test_the_late_margin_must_lie_below_the_stop_delta(self) -> None:
        """With the late raise ``late_raise_at_k`` must stay below ``stop_delta_k``."""
        with pytest.raises(ValueError, match="late_raise_at_k"):
            CyclingConfig(raise_mode=CyclingRaise.LATE, stop_delta_k=1.75)
        assert CyclingConfig(stop_delta_k=1.75).stop_delta_k == 1.75

    def test_the_flat_state_round_trips(self) -> None:
        """``state_from_flat`` restores the window start."""
        state = running_state(floor_window_at=T0 - 5 * MINUTE)
        restored = state_from_flat(state.as_flat())
        assert restored.floor_window_at == pytest.approx(T0 - 5 * MINUTE, abs=1e-3)

    def test_switching_on_during_a_run_opens_the_window_at_its_start(self) -> None:
        """The first late tick of a run keeps the run's window."""
        state = running_state(run_for_s=10 * MINUTE)
        carried = carry_state(state, LEGACY, LATE)
        assert carried.floor_window_at == pytest.approx(T0 - 10 * MINUTE, abs=1e-3)
        assert carry_state(carried, LATE, LATE).floor_window_at == carried.floor_window_at

    def test_switching_off_forgets_the_window_and_the_regime(self) -> None:
        """Back to legacy, the window and the regime are gone."""
        state = running_state(
            floor_window_at=T0 - MINUTE, freq_regime=FrequencyRegime.MILD_FLOOR, floor_since=T0
        )
        carried = carry_state(state, LATE, LEGACY)
        assert carried.floor_window_at is None
        assert carried.freq_regime is None


def flicker(minutes: int, outlet: float = 38.5) -> list[PlantView]:
    """Return a plant whose room alternates 0.05 K above and below its target each minute."""
    return [plant(outlet, room=21.05 if m % 2 == 0 else 20.95) for m in range(minutes)]


class TestTheWarmLatch:
    """A room hovering at its target does not flap the release; a raise does not undo a step."""

    def test_a_room_flickering_at_its_target_does_not_flap(self) -> None:
        """Warm once is warm for the rest of the release: 37 → 36 → 35 → 34, never back up."""
        setpoints, state = run_minutes(LATE, released(), flicker(34))
        assert all(b <= a for a, b in pairwise(setpoints))
        assert writes(37, setpoints) == 3
        assert setpoints[-1] == 34
        assert state.floor_warm is False

    def test_the_latch_is_state_and_recorded_only_while_set(self) -> None:
        """The latch is kept in the state during the release and left out of the record without."""
        warm = tick(LATE, plant(38.5, room=21.05), released())
        assert warm.state.floor_warm is True
        assert warm.decision.controller_state["floor_warm"] is True
        assert state_from_flat(warm.state.as_flat()).floor_warm is True
        cool = tick(LATE, plant(38.5, room=20.95), released())
        assert cool.state.floor_warm is False
        assert "floor_warm" not in cool.decision.controller_state

    def test_a_latched_room_keeps_the_guard_off(self) -> None:
        """With the latch set a room just below its target still gets 1 K steps, no guard."""
        floor = floor_at(WINDOW_END + 5 * MINUTE, 38.0, reference=37, latched=True)
        assert issued(floor, reference=37, candidate=34) == 36
        assert floor.warm

    def test_the_room_is_warm_only_beyond_its_sensor_step(self) -> None:
        """0.05 K above the target on a 0.1 K sensor is no warm room: the guard holds."""
        inputs = synthetic_inputs(at(0.0), plant(38.5, room=21.05))
        assert inputs.room is not None
        inputs = replace(inputs, room=replace(inputs.room, quantum_k=0.1))
        result = OvenbirdController(LATE).step(released(), inputs)
        assert result.decision.setpoint == 37
        assert result.state.floor_warm is False

    def test_a_raise_does_not_undo_a_step_within_the_ramp_dwell(self) -> None:
        """A release step is not raised back before ``ramp_dwell_s`` has passed."""
        now = WINDOW_END + 5 * MINUTE
        recent = floor_at(
            now, 37.0, reference=35, raw_sum=33.0, base=33.0, step_at=T0 + now - MINUTE
        )
        assert issued(recent, reference=35, candidate=33) == 35
        assert recent.release
        assert "no raise within 3 min of a step" in recent.term.note
        dwell = LATE.stages.ramp_dwell_s
        older = floor_at(now, 37.0, reference=35, raw_sum=33.0, base=33.0, step_at=T0 + now - dwell)
        assert issued(older, reference=35, candidate=33) == 36

    def test_a_raise_meeting_the_stop_rule_is_not_held(self) -> None:
        """An outlet beyond the pump's stop overshoot raises at once, also right after a step."""
        now = WINDOW_END + 5 * MINUTE
        stopping = floor_at(
            now, 37.5, reference=35, raw_sum=33.0, base=33.0, step_at=T0 + now - MINUTE
        )
        assert issued(stopping, reference=35, candidate=33) == 36
        assert "no raise within" not in stopping.term.note

    def test_the_controller_raises_at_once_when_the_pump_would_stop(self) -> None:
        """A step at 37.5 °C, then the outlet at 39.25 °C: the raise does not wait."""
        views = [plant(37.5, room=20.9)] + [plant(39.25, room=20.9)] * 3
        setpoints, _ = run_minutes(LATE, released(), views)
        assert setpoints[0] == 36
        assert setpoints[1] > 36

    def test_a_held_raise_keeps_the_release(self) -> None:
        """A raise held back at the calculated setpoint keeps the release for a later raise."""
        now = WINDOW_END + 5 * MINUTE
        held = floor_at(now, 36.0, reference=34, step_at=T0 + now - MINUTE)
        assert held.release
        assert held.cycling == 0.0
        assert issued(held, reference=34, candidate=34) == 34

    def test_the_controller_waits_before_raising_after_a_step(self) -> None:
        """A step at 37.5 °C, then the outlet at 38 °C: the raise waits a ramp dwell."""
        views = [plant(37.5, room=20.9)] + [plant(38.0, room=20.9)] * 5
        setpoints, state = run_minutes(LATE, released(), views)
        dwell = int(LATE.stages.ramp_dwell_s / MINUTE)
        assert setpoints[:dwell] == [36] * dwell
        assert setpoints[dwell] == 37
        assert state.floor_step_at == pytest.approx(T0, abs=1e-3)


class TestBoundedFlipWindows:
    """A compressor that follows a 4/5 °C toggle does not open a window on every flip."""

    def toggle(self, config: OvenbirdConfig, minutes: int) -> tuple[list[int], list[float]]:
        """Flip between the mild and the cold floor every two minutes; return setpoints, windows."""
        state = running_state(setpoint=34, run_for_s=3 * HOUR)
        controller = OvenbirdController(config)
        setpoints: list[int] = []
        starts: list[float] = []
        for minute in range(minutes):
            cold = (minute // 2) % 2 == 1
            outlet, hz, outside = (36.5, 35, 4.0) if cold else (35.0, 20, 5.0)
            view = plant(outlet, hz=hz, outside=outside)
            result = controller.step(state, synthetic_inputs(at(minute * MINUTE), view))
            state = result.state
            assert result.decision.setpoint is not None
            setpoints.append(result.decision.setpoint)
            window = state.floor_window_at
            if window is not None and (not starts or starts[-1] != window):
                starts.append(window)
        return setpoints, starts

    def test_alternating_flips_open_one_window_per_run(self) -> None:
        """Only the run's first flip opens a window: writes stop once its release is over."""
        setpoints, starts = self.toggle(LATE, 180)
        assert starts == [pytest.approx(T0 + 2 * MINUTE, abs=1e-3)]
        assert writes(34, setpoints) <= 8
        after = int((2 * MINUTE + RELEASE_END) / MINUTE) + 1
        assert writes(setpoints[after], setpoints[after:]) == 0

    def test_the_runs_first_flip_restarts_a_running_window(self) -> None:
        """The run's first flip opens a new window also while one still runs."""
        state = running_state(
            freq_regime=FrequencyRegime.MILD_FLOOR,
            floor_since=T0 - HOUR,
            floor_window_at=T0 - 10 * MINUTE,
        )
        cold = tick(LATE, plant(35.5, hz=35, outside=4.0), state)
        assert cold.state.freq_regime is FrequencyRegime.COLD_FLOOR
        assert cold.state.floor_window_at == pytest.approx(T0, abs=1e-3)
        assert cold.state.floor_flipped is True

    def test_a_second_flip_in_the_run_opens_none(self) -> None:
        """After the run's flip window a later flip keeps the window as it is."""
        state = running_state(freq_regime=FrequencyRegime.MILD_FLOOR, floor_since=T0 - HOUR)
        first = tick(LATE, plant(35.5, hz=35, outside=4.0), state)
        assert first.state.floor_window_at == pytest.approx(T0, abs=1e-3)
        assert first.state.floor_flipped is True
        assert first.decision.controller_state["floor_flipped"] is True
        later = replace(first.state, freq_regime=FrequencyRegime.MILD_FLOOR, floor_window_at=None)
        second = tick(LATE, plant(35.5, hz=35, outside=4.0), later, HOUR)
        assert second.state.floor_window_at is None
        assert second.state.floor_flipped is True

    def test_a_new_run_may_flip_again(self) -> None:
        """A stop forgets the run's flip; the next run has one of its own."""
        state = running_state(
            freq_regime=FrequencyRegime.MILD_FLOOR, floor_since=T0 - HOUR, floor_flipped=True
        )
        stopped = tick(LATE, plant(30.0, hz=0, outside=4.0), state)
        assert stopped.state.floor_flipped is False
        assert "floor_flipped" not in stopped.decision.controller_state


class TestTheStepsReachTheBound:
    """The release steps with a wide deadband and keeps stepping past its time bound."""

    def test_a_wide_deadband_still_steps(self) -> None:
        """A deadband above 1 K does not hold the 1 K release step."""
        config = replace(LATE, stages=replace(LATE.stages, deadband_k=1.5))
        views = [plant(36.0 - 0.1 * m) for m in range(34)]
        setpoints, _ = run_minutes(config, released(), views)
        dwell = int(LATE.stages.ramp_dwell_s / MINUTE)
        assert setpoints[0] == 36
        assert setpoints[dwell] == 35
        assert all(a - b <= 1 for a, b in pairwise([37, *setpoints]))

    def test_past_the_bound_the_release_keeps_stepping(self) -> None:
        """Without a room value the guard holds to the bound; then 1 K per ramp dwell, no cliff."""
        views = [plant(38.5, room=None) for _ in range(45)]
        setpoints, state = run_minutes(LATE, released(), views)
        bound = int(CC.release_max_s / MINUTE)
        dwell = int(LATE.stages.ramp_dwell_s / MINUTE)
        assert setpoints[: bound - 1] == [37] * (bound - 1)
        assert all(a - b <= 1 for a, b in pairwise([37, *setpoints]))
        assert setpoints[bound] == 36
        assert setpoints[bound + dwell] == 35
        assert state.floor_window_at is None

    def test_the_release_ends_at_the_safety_minimum(self) -> None:
        """A release whose next step lies at or below the safety minimum ends there."""
        args = {
            "outlet": 38.0,
            "base": 22.0,
            "raw_sum": 22.0,
            "reference": 27,
            "room_warm": False,
            "paused": False,
            "keep": T0,
        }
        ending = late_floor(CC, T0, T0 + RELEASE_END, lowest=26.2, **args)  # type: ignore[arg-type]
        assert ending.floor is None
        assert "safety minimum" in ending.term.note
        going = late_floor(CC, T0, T0 + RELEASE_END, **args)  # type: ignore[arg-type]
        assert going.release

    def test_the_step_past_the_bound_has_no_guard_and_no_raise(self) -> None:
        """Past the bound the floor is the 1 K step whatever the outlet and the room."""
        floor = floor_at(RELEASE_END, 38.0, reference=37)
        assert floor.release
        assert floor.overdue
        assert issued(floor, reference=37, candidate=34) == 36
        assert "past its" in floor.term.note
        rising = floor_at(RELEASE_END + MINUTE, 38.0, reference=35, raw_sum=33.0, base=33.0)
        assert issued(rising, reference=35, candidate=33) == 34


class TestRestoredInputs:
    """While restart memory holds the inputs nothing is written, so the release holds."""

    def test_no_release_step_while_inputs_are_restored(self) -> None:
        """The release holds while inputs are restored and steps 1 K once they are live."""
        restored = (RestoredInput("main/Heating_Mode", 30.0),)
        views = [plant(36.0) for _ in range(8)]
        held, state = run_minutes(LATE, released(), views, restored=restored)
        assert held == [37] * 8
        assert state.floor_step_at is None
        live, _ = run_minutes(LATE, state, [plant(36.0)], start=8)
        assert live == [36]
