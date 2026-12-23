"""ovenbird's own pump power-off for the wood stove in a full run, against the wall panel.

Each scenario enables wood-stove mode with the power-off rule (absolute 23.0 / 22.5 °C)
through the configuration store and heats the simulated house with a wood stove (the
board's ``extra_heat_w``); both are switched off again at the end of the window.

``stove_power_hold``
    The adapter holds (as after a foreign writer) the moment the controller first asks
    the pump off, so nothing is published; then the pump is switched off at the wall.
    The off is the panel's: the controller refuses, ``pump_off_panel`` is raised and
    ovenbird never publishes ``SetHeatpump 1``, not after the hold expires either.
``stove_power_wall_on``
    ovenbird switches the pump off for the stove (verified); the owner switches it on
    at the wall. The stove burns low (the room dips below the on threshold) and is
    stoked again (back above the off threshold) within the episode: ovenbird leaves the
    pump on until the stove episode ends.
``stove_power_compressor``
    The stove is lit right after a compressor start, so the room passes the off
    threshold inside the compressor's minimum-run window: the switch-off waits until
    the compressor has run that window (or stopped).
``stove_power_resume``
    Control is paused (the service runs ``auto`` as shadow) while the stove heats the
    house, so the controller only records "would switch the pump off". Control resumes
    right after the next compressor start: the switch-off that is handed over waits for
    the compressor's minimum run (or its stop) like a new one.
``stove_power_resume_hold``
    As ``stove_power_resume``, but HeishaMon stops publishing ``Outside_Temp`` once the
    paused controller records "would switch the pump off", and control resumes while the
    controller holds for the stale input. The hold switches nothing off (it repeats only
    a switch-off a sending tick asked); once the topic is back, a controlled tick
    switches the pump off and the adapter verifies it: the off is ovenbird's, never the
    panel's.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any, Final

from ovenbird.configstore import Actor

if TYPE_CHECKING:
    from ovenbird_harness.fullrun import FullRun

from ovenbird_harness.faults.scenario import (
    CYCLE_S,
    HOUR,
    SLACK_S,
    TICK_S,
    Check,
    Scenario,
    _iso,
    verdict,
)

POWER_TOPIC: Final = "register/heatpump_state"
OFF_C: Final = 23.0
ON_C: Final = 22.5


@dataclass
class StovePower(Scenario):
    """Base: wood-stove mode with the power-off rule and a simulated stove.

    Parameters
    ----------
    heat_w
        Heat the stove releases into the house while it burns, in W.
    """

    name: str = "stove_power"
    window_s: float = 6 * HOUR
    heat_w: float = 6000.0

    def _configure(
        self, enabled: bool, extra: dict[str, Any] | None = None
    ) -> Callable[[FullRun, float], None]:
        """Return an action that switches stove mode with the power-off rule on or off.

        Parameters
        ----------
        enabled
            Switch on (with ``extra`` settings) or off (the extra settings reset too).
        extra
            Further power-off settings to apply with it.
        """
        keys = dict(extra or {})

        def apply(run: FullRun, t: float) -> None:
            """Apply the change through the configuration store."""
            manager = run.system.config
            changes: dict[str, Any] = {
                "control_stove_enabled": True if enabled else None,
                "control_stove_power_off": True if enabled else None,
            }
            changes |= {key: value if enabled else None for key, value in keys.items()}
            warnings = [w.code for w in manager.validate(changes).warnings]
            manager.apply(
                manager.version or 0,
                changes,
                Actor("harness"),
                comment=f"harness {self.name} {'on' if enabled else 'off'}",
                acknowledge=warnings,
            )

        return apply

    def _heat(self, watts: float) -> Callable[[FullRun, float], None]:
        """Return an action that sets the stove's heat to ``watts``."""

        def apply(run: FullRun, t: float) -> None:
            """Set the board's extra heat."""
            run.board.extra_heat_w = watts

        return apply

    @staticmethod
    def _wall(on: bool) -> Callable[[FullRun, float], None]:
        """Return an action that switches the pump at the wall panel."""

        def apply(run: FullRun, t: float) -> None:
            """Inject the panel's power state into the board."""
            run.board.inject(POWER_TOPIC, "1" if on else "0")

        return apply

    def _finish(self, extra: dict[str, Any] | None = None) -> None:
        """Schedule the stove out and the mode off at the end of the window."""
        self.at(self.window_s - 2 * TICK_S, self._heat(0.0))
        self.at(self.window_s - 2 * TICK_S, self._configure(False, extra))

    def power_sent(self, value: str, a: float, b: float) -> list[float]:
        """Return the times ``SetHeatpump`` ``value`` was sent between ``a`` and ``b``."""
        return [
            c.ts
            for c in self.commands
            if c.kind == "pump_power"
            and c.status == "sent"
            and c.payload == value
            and a <= c.ts < b
        ]


@dataclass
class StovePowerHold(StovePower):
    """A wall off while the adapter holds and the controller asks the pump off."""

    name: str = "stove_power_hold"
    window_s: float = 6 * HOUR
    wall_after_s: float = 2 * TICK_S
    off_s: float = 2 * HOUR
    held_at: float | None = None

    def plan(self, run: FullRun) -> None:
        """Enable the rule, light the stove and watch for the controller's first ask."""
        self.at(0.0, self._configure(True))
        self.at(0.0, self._heat(self.heat_w))
        run.on_cycle.append(lambda t: self._watch(run, t))
        self._finish()

    def _watch(self, run: FullRun, t: float) -> None:
        """Start the hold when the controller first asks the pump off; the wall follows."""
        if self.held_at is not None or not self.begun or self.done:
            return
        state = run.system.loop.state
        if state.power_owner is None or not state.power_sent:
            return
        adapter = run.system.adapter
        if adapter.in_flight is not None:
            return
        adapter._start_hold(run.clock(), "harness stove_power_hold")
        self.held_at = t
        self.at(t - self.start + self.wall_after_s, self._wall(False))
        self.at(t - self.start + self.wall_after_s + self.off_s, self._wall(True))
        self.at(t - self.start + self.wall_after_s, self._heat(0.0))

    def checks(self, run: FullRun) -> list[Check]:
        """Nothing published, the panel's off refused, never switched on by ovenbird."""
        held = self.held_at
        if held is None:
            return [verdict("the controller asked the pump off", False, "it never did")]
        wall = held + self.wall_after_s
        back = wall + self.off_s
        during = self.between(wall + SLACK_S, back)
        wrong = [d for d in during if not (d.ladder == "refuse" and d.reason == "pump_off_panel")]
        claims = [d for d in during if d.state.get("power_owner") is not None]
        raised = self.raised("pump_off_panel", wall)
        self.notes.update({"held": _iso(held), "wall_off": _iso(wall), "wall_on": _iso(back)})
        return [
            verdict(
                "nothing switched off by ovenbird before the wall off",
                not self.power_sent("0", self.start, wall + CYCLE_S),
                f"{self.power_sent('0', self.start, wall + CYCLE_S)}",
            ),
            verdict(
                "every decision with the pump off at the wall refuses (pump_off_panel)",
                bool(during) and not wrong,
                f"{len(during)} decisions, {len(wrong)} not refusing",
            ),
            verdict(
                "ovenbird drops its request: no power episode while the panel has it off",
                not claims,
                f"{len(claims)} decisions with an owner",
            ),
            verdict("pump_off_panel raised", bool(raised), f"{len(raised)} raised"),
            verdict(
                "ovenbird never switches the panel's off on",
                not self.power_sent("1", wall, back),
                f"{self.power_sent('1', wall, back)}",
            ),
        ]


@dataclass
class StovePowerWallOn(StovePower):
    """A wall on during ovenbird's own off; the override outlasts a room dip."""

    name: str = "stove_power_wall_on"
    window_s: float = 10 * HOUR
    wall_after_s: float = 10 * 60.0
    low_s: float = 75 * 60.0
    restoke_w: float = 6000.0
    stoke_s: float = 90 * 60.0
    verified_at: float | None = None
    wall_on_at: float | None = None

    def plan(self, run: FullRun) -> None:
        """Enable the rule, light the stove and wait for ovenbird's verified switch-off."""
        self.at(0.0, self._configure(True))
        self.at(0.0, self._heat(self.heat_w))
        run.on_cycle.append(lambda t: self._watch(run, t))
        self._finish()

    def _watch(self, run: FullRun, t: float) -> None:
        """Once ovenbird's off is verified, switch on at the wall, let the stove burn low."""
        if self.verified_at is not None or not self.begun or self.done:
            return
        if not run.system.loop.state.power_verified:
            return
        self.verified_at = t
        offset = t - self.start
        self.wall_on_at = t + self.wall_after_s
        self.at(offset + self.wall_after_s, self._wall(True))
        self.at(offset + self.wall_after_s, self._heat(0.0))
        self.at(offset + self.wall_after_s + self.low_s, self._heat(self.restoke_w))
        self.at(offset + self.wall_after_s + self.low_s + self.stoke_s, self._heat(0.0))

    def checks(self, run: FullRun) -> list[Check]:
        """Check that the override outlasts the dip and the re-stoking until the episode ends."""
        wall = self.wall_on_at
        if wall is None:
            return [verdict("ovenbird switched the pump off (verified)", False, "it never did")]
        after = [d for d in self.decisions if d.ts > wall + SLACK_S]
        episode = [d for d in after if d.state.get("stove_state") == "active"]
        end = next((d.ts for d in after if d.state.get("stove_state") != "active"), self.end)
        rooms = [d.room[0] for d in episode if d.room is not None and d.room[0] is not None]
        dipped = any(r < ON_C for r in rooms)
        dip_at = next(
            (d.ts for d in episode if d.room is not None and (d.room[0] or 99.0) < ON_C), None
        )
        hot_again = dip_at is not None and any(
            d.ts > dip_at and d.room is not None and (d.room[0] or -99.0) >= OFF_C for d in episode
        )
        lost = [d for d in episode if not d.state.get("power_wall_override")]
        self.notes.update(
            {
                "verified": _iso(self.verified_at or 0.0),
                "wall_on": _iso(wall),
                "episode_end": _iso(end),
                "room_min_c": min(rooms) if rooms else None,
                "room_max_c": max(rooms) if rooms else None,
            }
        )
        return [
            verdict(
                "the room dips below the on threshold and rises above the off threshold again",
                dipped and hot_again,
                f"min {self.notes['room_min_c']}, max {self.notes['room_max_c']} °C",
            ),
            verdict(
                "the wall override holds through the episode",
                bool(episode) and not lost,
                f"{len(episode)} decisions, {len(lost)} without the override",
            ),
            verdict(
                "ovenbird does not switch the pump off again in the episode",
                not self.power_sent("0", wall, end),
                f"{self.power_sent('0', wall, end)}",
            ),
            verdict(
                "ovenbird never switches the pump on itself after the wall on",
                not self.power_sent("1", wall, self.end),
                f"{self.power_sent('1', wall, self.end)}",
            ),
        ]


@dataclass
class StovePowerCompressor(StovePower):
    """The room passes the off threshold right after a compressor start.

    A short wall off and on stops the compressor and starts it again (the rule's
    minimum on time is set to 0 so only the compressor's minimum run binds); the stove
    is lit at that start.
    """

    name: str = "stove_power_compressor"
    window_s: float = 8 * HOUR
    heat_w: float = 12000.0
    heat_s: float = 3 * HOUR
    wall_off_s: float = 20 * 60.0
    wait_s: float = 2 * HOUR
    started_at: float | None = None
    stopped_at: float | None = None
    was_running: bool | None = None

    def plan(self, run: FullRun) -> None:
        """Enable the rule, cycle the pump at the wall and light the stove at the next start."""
        self.at(0.0, self._configure(True, {"control_stove_power_min_on_s": 0.0}))
        self.at(0.0, self._wall(False))
        self.at(self.wall_off_s, self._wall(True))
        run.on_cycle.append(lambda t: self._watch(run, t))
        self._finish({"control_stove_power_min_on_s": 0.0})

    def _watch(self, run: FullRun, t: float) -> None:
        """Light the stove at the first compressor start after the wall on; note its stop.

        Parameters
        ----------
        run
            The running full run.
        t
            Time of the cycle, unix seconds.
        """
        if not self.begun or self.done or t < self.start + self.wall_off_s:
            return
        running = run.board.state.running
        started = self.was_running is False and running
        stopped = self.was_running is True and not running
        self.was_running = running
        if self.started_at is not None:
            if stopped and self.stopped_at is None:
                self.stopped_at = t
            return
        if not started and t - self.start < self.wall_off_s + self.wait_s:
            return
        self.started_at = t
        offset = t - self.start
        self.at(offset, self._heat(self.heat_w))
        self.at(offset + self.heat_s, self._heat(0.0))

    def checks(self, run: FullRun) -> list[Check]:
        """Check that the switch-off waits for the compressor's minimum run (or its stop)."""
        started = self.started_at
        if started is None:
            return [verdict("the stove was lit", False, "never")]
        cycling = run.system.loop.controller.config.cycling
        offs = self.power_sent("0", started, self.end)
        crossed = next(
            (
                d.ts
                for d in self.decisions
                if d.ts >= started and d.room is not None and (d.room[0] or -99.0) >= OFF_C
            ),
            None,
        )
        waits = [d for d in self.decisions if "the compressor started less than" in d.note]
        allowed = started + cycling.min_run_s - TICK_S
        if self.stopped_at is not None:
            allowed = min(allowed, self.stopped_at - TICK_S)
        early = [ts for ts in offs if ts < allowed]
        self.notes.update(
            {
                "compressor_start": _iso(started),
                "compressor_stop": None if self.stopped_at is None else _iso(self.stopped_at),
                "crossed": None if crossed is None else _iso(crossed),
                "first_off": _iso(offs[0]) if offs else None,
                "waits": len(waits),
            }
        )
        return [
            verdict(
                "the room passes the off threshold inside the minimum-run window",
                crossed is not None and crossed - started < cycling.min_run_s,
                "never" if crossed is None else f"{crossed - started:.0f} s after the start",
            ),
            verdict(
                "the controller waits for the compressor's minimum run",
                bool(waits),
                f"{len(waits)} decisions waiting",
            ),
            verdict(
                "ovenbird switches the pump off only after the minimum run or the stop",
                bool(offs) and not early,
                f"first off {self.notes['first_off']}, {len(early)} early",
            ),
        ]


@dataclass
class StovePowerResume(StovePower):
    """A shadow "would switch off" episode handed to auto right after a compressor start.

    The compressor keeps running through the stove's heat while nothing is sent, so the
    drill stops it once (as the pump does when its water is warm enough) a while after
    the episode opened; control resumes at the restart that follows. The rule's minimum
    on time is 0, so only the compressor's minimum run binds.
    """

    name: str = "stove_power_resume"
    window_s: float = 8 * HOUR
    heat_w: float = 12000.0
    heat_s: float = 3 * HOUR
    stop_after_s: float = 10 * 60.0
    opened_at: float | None = None
    forced_at: float | None = None
    resumed_at: float | None = None
    stopped_at: float | None = None
    was_running: bool | None = None

    def plan(self, run: FullRun) -> None:
        """Enable the rule, pause control, light the stove and watch for the handover."""
        extra = {"control_stove_power_min_on_s": 0.0}
        run.follow_mode = True
        self.at(0.0, self._configure(True, extra))
        self.at(0.0, self._pause(True))
        self.at(0.0, self._heat(self.heat_w))
        self.at(self.heat_s, self._heat(0.0))
        run.on_cycle.append(lambda t: self._watch(run, t))
        self.at(self.window_s - 2 * TICK_S, self._pause(False))
        self._finish(extra)

    @staticmethod
    def _pause(paused: bool) -> Callable[[FullRun, float], None]:
        """Return an action that pauses or resumes control."""

        def apply(run: FullRun, t: float) -> None:
            """Pause or resume through the configuration store."""
            manager = run.system.config
            if paused:
                manager.pause(Actor("harness"), "harness stove_power_resume")
            else:
                manager.resume(Actor("harness"))

        return apply

    @staticmethod
    def _stop_compressor(run: FullRun) -> None:
        """Stop the simulated compressor as the plant's own stop does."""
        run.board.state = replace(
            run.board.state,
            running=False,
            hz=0.0,
            heat_w=0.0,
            stop_timer_s=0.0,
            start_timer_s=0.0,
            off_s=0.0,
        )

    def _watch(self, run: FullRun, t: float) -> None:
        """Note the shadow episode, stop the compressor, resume at its restart, note its own stop.

        Parameters
        ----------
        run
            The running full run.
        t
            Time of the cycle, unix seconds.
        """
        if not self.begun or self.done:
            return
        board = run.board.state
        running = board.running
        started = self.was_running is False and running and not board.defrosting
        stopped = self.was_running is True and not running
        self.was_running = running
        if self.resumed_at is not None:
            powered = run.board.registers.heatpump_state == 1
            if stopped and powered and self.stopped_at is None:
                self.stopped_at = t
            return
        state = run.system.loop.state
        if state.power_owner is None or state.power_sent:
            if self.forced_at is None:
                self.opened_at = None
            return
        if self.opened_at is None:
            self.opened_at = t
            return
        if self.forced_at is None:
            if t - self.opened_at >= self.stop_after_s and running and not board.defrosting:
                self._stop_compressor(run)
                self.forced_at = t
                self.was_running = False
            return
        if started:
            self.resumed_at = t
            self._pause(False)(run, t)

    def checks(self, run: FullRun) -> list[Check]:
        """Check that the handed-over switch-off waits for the compressor's minimum run."""
        opened, resumed = self.opened_at, self.resumed_at
        if opened is None or resumed is None:
            return [
                verdict(
                    "control resumed right after a compressor start in a shadow episode",
                    False,
                    f"opened {opened}, resumed {resumed}",
                )
            ]
        cycling = run.system.loop.controller.config.cycling
        shadow = [d for d in self.between(opened, resumed) if "would switch" in d.note]
        offs = self.power_sent("0", resumed, self.end)
        waits = [
            d
            for d in self.between(resumed, resumed + cycling.min_run_s)
            if "asks the pump off, but not yet: the compressor started less than" in d.note
        ]
        allowed = resumed + cycling.min_run_s - TICK_S
        stop = self.stopped_at
        early = [ts for ts in offs if ts < allowed and (stop is None or ts < stop - TICK_S)]
        self.notes.update(
            {
                "shadow_episode": _iso(opened),
                "resumed_at_start": _iso(resumed),
                "compressor_stop": None if self.stopped_at is None else _iso(self.stopped_at),
                "first_off": _iso(offs[0]) if offs else None,
                "waits": len(waits),
            }
        )
        return [
            verdict(
                "the paused controller records a would-switch-off episode",
                bool(shadow),
                f"{len(shadow)} decisions",
            ),
            verdict(
                "after the resume the controller waits for the compressor's minimum run",
                bool(waits),
                f"{len(waits)} decisions waiting",
            ),
            verdict(
                "ovenbird switches the pump off only after the minimum run or the stop",
                bool(offs) and not early,
                f"first off {self.notes['first_off']}, {len(early)} early",
            ),
        ]


@dataclass
class StovePowerResumeHold(StovePowerResume):
    """A shadow "would switch off" episode handed to auto while the controller holds.

    Parameters
    ----------
    topic
        The HeishaMon topic that goes silent, so the controller holds (inputs missing).
    hold_s
        How long the topic stays silent after the resume, in s.
    """

    name: str = "stove_power_resume_hold"
    topic: str = "Outside_Temp"
    hold_s: float = 20 * 60.0
    silenced_at: float | None = None
    back_at: float | None = None

    def plan(self, run: FullRun) -> None:
        """Enable the rule, pause control, light the stove and watch for the shadow episode."""
        extra = {"control_stove_power_min_on_s": 0.0}
        run.follow_mode = True
        self.at(0.0, self._configure(True, extra))
        self.at(0.0, self._pause(True))
        self.at(0.0, self._heat(self.heat_w))
        self.at(self.heat_s, self._heat(0.0))
        run.on_cycle.append(lambda t: self._watch(run, t))
        self.at(self.window_s - 2 * TICK_S, self._pause(False))
        self.at(self.window_s - 2 * TICK_S, self._speak)
        self._finish(extra)

    def _silence(self, run: FullRun, t: float) -> None:
        """Stop HeishaMon publishing the topic."""
        run.board.silenced.add(self.topic)
        self.silenced_at = t

    def _speak(self, run: FullRun, t: float) -> None:
        """Let HeishaMon publish the topic again."""
        run.board.silenced.discard(self.topic)
        if self.resumed_at is not None and self.back_at is None:
            self.back_at = t

    def _watch(self, run: FullRun, t: float) -> None:
        """Silence the topic in the shadow episode, resume once the controller holds.

        Parameters
        ----------
        run
            The running full run.
        t
            Time of the cycle, unix seconds.
        """
        if not self.begun or self.done or self.resumed_at is not None:
            return
        state = run.system.loop.state
        if self.silenced_at is None:
            if state.power_owner is not None and not state.power_sent:
                self.opened_at = t
                self._silence(run, t)
            return
        latest = self.decisions[-1] if self.decisions else None
        if latest is None or latest.ts <= self.silenced_at or latest.ladder != "hold":
            return
        if state.power_owner is None or state.power_sent:
            return
        self.resumed_at = t
        self._pause(False)(run, t)
        self.at(t - self.start + self.hold_s, self._speak)

    def checks(self, run: FullRun) -> list[Check]:
        """Check that the hold switches nothing off and the later off is ovenbird's own."""
        opened, resumed, back = self.opened_at, self.resumed_at, self.back_at
        if opened is None or resumed is None or back is None:
            return [
                verdict(
                    "control resumed in a shadow episode while the controller holds",
                    False,
                    f"opened {opened}, resumed {resumed}, back {back}",
                )
            ]
        shadow = [d for d in self.between(opened, resumed) if "would switch" in d.note]
        holds = [
            d
            for d in self.between(resumed, back)
            if d.ladder == "hold"
            and d.state.get("power_owner") is not None
            and not d.state.get("power_sent")
        ]
        asked = [
            c.ts
            for c in self.commands
            if c.kind == "pump_power" and c.value == 0 and resumed <= c.ts < back
        ]
        panel = [d for d in self.between(opened, self.end) if d.reason == "pump_off_panel"]
        verified = next(
            (d.ts for d in self.between(back, self.end) if d.state.get("power_verified")), None
        )
        self.notes.update(
            {
                "shadow_episode": _iso(opened),
                "resumed_holding": _iso(resumed),
                "topic_back": _iso(back),
                "holds": len(holds),
                "verified_off": None if verified is None else _iso(verified),
            }
        )
        return [
            verdict(
                "the paused controller records a would-switch-off episode",
                bool(shadow),
                f"{len(shadow)} decisions",
            ),
            verdict(
                "after the resume the controller holds with the episode not switched off",
                bool(holds),
                f"{len(holds)} decisions holding",
            ),
            verdict(
                "the hold asks no switch-off",
                not asked,
                f"{len(asked)} pump_power 0 events",
            ),
            verdict(
                "the pump's off is never taken for the panel's",
                not panel and not self.raised("pump_off_panel", opened),
                f"{len(panel)} decisions refusing pump_off_panel",
            ),
            verdict(
                "once the topic is back ovenbird switches the pump off and it is verified",
                verified is not None,
                "never" if verified is None else self.notes["verified_off"],
            ),
        ]
