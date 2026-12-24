"""Golden drills: operator and plant paths the fault catalogue does not reach.

Each drill is a :class:`~ovenbird_harness.faults.Scenario` that the golden decision log
(:mod:`ovenbird_harness.golden`) runs alone on the example house, so the decisions,
command events, alarm transitions and persisted state of these paths are part of the
byte comparison. The drills are not in :data:`~ovenbird_harness.faults.SCENARIOS`; their
checks only document what each drill reached (the golden header carries them). The
run's invariants assume uninterrupted automatic control, so a drill that pauses control
or overrides the setpoint shows the expected ``mode`` or ``dwell`` violations there.

``defrost_hold``
    The pump reports a defrost (longer than the ``defrost_stuck`` limit, so that alarm
    is raised and cleared as well) while an operator lowers the comfort temperature,
    and later a DHW run while it is lowered again: the setpoint is held (bindings
    ``defrost_hold`` and ``dhw_hold``) until each ends.
``manual_override``
    A manual water setpoint for an hour, then a boost for an hour, handed to the
    controller through the loop's manual request slot (the service has no API for
    these override kinds; the slot is the path its wood-stove request takes).
``latched_hold``
    A foreign writer three times in a row (with ten-minute holds) latches the command
    hold; ovenbird restarts with the latch, then an operator releases it.
``go_live_restore``
    An operator raises the comfort temperature, then releases control: the go-live
    snapshot's water setpoint is restored through the adapter and control pauses;
    later the operator reverts the comfort and resumes.
``stuck_warm_flagged``
    A house that has learned a large positive integrator: the room sensor sticks at a
    warm reading that keeps the PI unsaturated (so the integrator winds down on it)
    and far enough from the pump's thermostat that the cross-check flags it within
    its sustain time, before the alive ramp acts. The flag undoes the cooling since
    the last proof of life (``room_lost_rollback``) and the held offset applies until
    the sensor reports again.
``schedule_week``
    A week of the time schedule in Europe/Amsterdam across the end of daylight saving
    time (26 October 2025): weekday comfort at 06:30 and setback at 22:30, weekend
    comfort at 08:00 and setback at 23:00, and a quiet entry on Sunday at 02:30, a time
    that exists twice that night. Every change takes effect at its local time (an hour
    later in UTC after the change), the Sunday entry once, at its first instance, and
    the setback lowers the room target by the setback.
``forged_target_hold``
    The pump reports an error (a critical alarm: the adapter's safety hold) while a
    manual water setpoint above ovenbird's verified one waits in the queue; then another
    broker client publishes a ``Z1_Water_Target_Temp`` above the queued value. The
    forged reading releases nothing (a setpoint goes out during the hold only below both
    the reading and ovenbird's verified value); the queued setpoint goes out once the
    error clears.
``go_live_after_warm_shadow``
    Control is paused for seven days while another controller (a PI on the board's
    setpoint, the drill's own) holds the room about 0.5 K above ovenbird's target, as
    HeishaMoNR did before the first live night. The integrator ovenbird held at the
    pause (-1.5 K, learned in other weather) holds through that shadow
    (``not_in_control``) instead of winding down to its limit, and the go-live after the
    long pause starts it at 0: the room stays within 0.3 K below the target in the
    first 24 h.
``go_live_after_shadow_restart``
    The real incident's path: ovenbird is restarted in configured ``shadow`` while the
    same foreign controller holds the room warm, and five hours later restarted in
    ``auto``. The integrator holds through both restarts and the first ``auto``
    decision starts it at 0 although the shadow was shorter than
    ``go_live_reset_after_s``: after a configured ``shadow`` the reset is unconditional.
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, Final
from zoneinfo import ZoneInfo

from ovenbird.configstore import Actor
from ovenbird.control.adapter import RESTORE_PREFIX
from ovenbird.control.alarms import AlarmCode
from ovenbird.history.journal import DecisionRow
from ovenbird.stove.request import StoveRequest
from ovenbird_core import HeishaSignal, Instant
from ovenbird_core.control import IntentKind, Mode, Override, OverrideKind
from ovenbird_harness.faults import (
    CYCLE_S,
    DEFROST_TOPIC,
    FOREIGN_STEP_K,
    HARNESS_ADMIN,
    HOUR,
    TICK_S,
    Check,
    Scenario,
    verdict,
)
from ovenbird_harness.faults.scenario import Seen

if TYPE_CHECKING:
    from ovenbird_harness.fullrun import FullRun

DRILL_ACTOR: Final = "harness drill"
DRILL_HOLD_S: Final = 600.0
SETTLING: Final = ("start_ramp", "dwell")
LOWER_ROOM_K: Final = 2.0
ERROR_TOPIC: Final = HeishaSignal.ERROR.removeprefix("main/")
TARGET_TOPIC: Final = HeishaSignal.Z1_WATER_TARGET_TEMP.removeprefix("main/")
WARM_CHECK: Final = "the foreign controller holds the room warm in the shadow"


def _wall(ts: float) -> datetime:
    """Return the wall-clock datetime of the simulation timestamp ``ts``."""
    return datetime.fromtimestamp(ts, UTC)


def _verified_idle(run: FullRun) -> int | None:
    """Return ovenbird's verified water setpoint when nothing is queued or in flight."""
    status = run.system.adapter.status(run.clock())
    if status["in_flight"] is not None or status["queued"]:
        return None
    value = status["verified"].get(IntentKind.WATER_SETPOINT.value)
    return value if isinstance(value, int) else None


def _comfort(run: FullRun, comfort: float | None, comment: str) -> None:
    """Apply an operator comfort temperature (°C) through the config manager; None reverts it."""
    manager = run.system.config
    changes = {"control_comfort_c": comfort}
    warnings = [w.code for w in manager.validate(changes).warnings]
    manager.apply(
        manager.version or 0, changes, Actor(DRILL_ACTOR), comment=comment, acknowledge=warnings
    )


@dataclass(frozen=True, slots=True)
class ManualRequest(StoveRequest):
    """A manual setpoint or boost request in the loop's manual request slot.

    Parameters
    ----------
    kind
        ``setpoint`` or ``boost``.
    value
        The water setpoint (°C) or the boost (K).
    """

    kind: OverrideKind = OverrideKind.SETPOINT
    value: float = 0.0

    def override(self, now: Instant) -> Override:
        """Return the controller override of the request at ``now``."""
        until = StoveRequest.override(self, now).until
        return Override(self.kind, self.value, until, self.actor)


@dataclass
class Drill(Scenario):
    """A scenario that also keeps the binding of every decision in its window.

    Parameters
    ----------
    begins
        Its own start (``None``: the golden sweep's start).
    """

    begins: datetime | None = None
    bindings: list[tuple[float, str | None]] = field(default_factory=list)
    latest: dict[str, Any] = field(default_factory=dict)

    def _decision(self, row: DecisionRow) -> None:
        """Record the decision's binding and keep its record as the latest one."""
        super()._decision(row)
        record = json.loads(row.record)
        self.latest = record
        if self._inside(row.ts):
            self.bindings.append((row.ts, record["binding"]))

    def bound(self, binding: str, a: float, b: float) -> int:
        """Count the decisions with ``a <= ts < b`` that ``binding`` determined."""
        return sum(1 for ts, seen in self.bindings if a <= ts < b and seen == binding)

    def retry(self, t: float, action: Callable[[FullRun, float], None]) -> None:
        """Run ``action`` again at the next cycle."""
        self.at(t - self.start + CYCLE_S, action)


@dataclass
class DefrostHold(Drill):
    """A reported defrost and a DHW run, each while the comfort temperature is lowered.

    The DHW run starts when no start ramp or dwell holds the setpoint and the room
    feedback's cooling authority can still lower it by a few kelvin, so the lowered
    comfort asks for a lower setpoint while the run lasts.
    """

    name: str = "defrost_hold"
    window_s: float = 5 * HOUR
    max_wait_s: float = HOUR
    defrost_s: float = 1500.0
    dhw_after_s: float = 2 * HOUR
    dhw_s: float = 1500.0
    lower_k: float = 2.0
    defrost_at: float | None = None
    dhw_at: float | None = None

    def plan(self, run: FullRun) -> None:
        """Wait for a verified setpoint outside a defrost and a DHW run, then start."""
        self._arm(run, self.start)

    def _arm(self, run: FullRun, t: float) -> None:
        """Start the defrost once a verified setpoint is idle outside a defrost and a DHW run."""
        board = run.board
        quiet = not board.state.defrosting and not board.dhw
        if _verified_idle(run) is None or not quiet:
            if t - self.start < self.max_wait_s:
                self.retry(t, self._arm)
            return
        board.overrides[DEFROST_TOPIC] = "1"
        self.defrost_at = t
        offset = t - self.start
        self.at(offset + 60.0, self._lower)
        self.at(offset + self.defrost_s, self._defrost_end)
        self.at(offset + HOUR, self._revert)
        self.at(offset + self.dhw_after_s, self._arm_dhw)

    def _arm_dhw(self, run: FullRun, t: float) -> None:
        """Start the DHW run once no start ramp or dwell holds the setpoint, then lower."""
        ready = self._room_to_lower(run) and _verified_idle(run) is not None
        if run.board.state.defrosting or not ready:
            assert self.defrost_at is not None
            if t - self.defrost_at - self.dhw_after_s < self.max_wait_s:
                self.retry(t, self._arm_dhw)
            return
        self._dhw_start(run, t)
        offset = t - self.start
        self.at(offset + 60.0, self._lower)
        self.at(offset + self.dhw_s, self._dhw_end)
        self.at(offset + self.dhw_s + HOUR, self._revert)

    def _room_to_lower(self, run: FullRun) -> bool:
        """Whether the latest setpoint is settled and the room feedback can still lower it.

        Neither a start ramp nor a dwell holds it, and it lies at least
        :data:`LOWER_ROOM_K` above the curve minus the room feedback's clamp.
        """
        record = self.latest
        if not record or record.get("binding") in SETTLING or record.get("setpoint") is None:
            return False
        terms = {t.get("name"): t.get("value") for t in record.get("terms", [])}
        curve = terms.get("curve")
        if not isinstance(curve, int | float):
            return False
        floor = curve - run.system.loop.controller.config.feedback.output_limit_k
        return bool(record["setpoint"] >= floor + LOWER_ROOM_K)

    def _lower(self, run: FullRun, t: float) -> None:
        """Lower the comfort temperature by :attr:`lower_k`."""
        comfort = round(run.settings.control_comfort_c - self.lower_k, 1)
        _comfort(run, comfort, "golden drill: comfort lowered")
        self.notes.setdefault("comfort_c", []).append(comfort)

    def _defrost_end(self, run: FullRun, t: float) -> None:
        """Clear the reported defrost."""
        run.board.overrides.pop(DEFROST_TOPIC, None)

    def _dhw_start(self, run: FullRun, t: float) -> None:
        """Start the DHW run and remember when."""
        run.board.dhw = True
        self.dhw_at = t

    def _dhw_end(self, run: FullRun, t: float) -> None:
        """End the DHW run."""
        run.board.dhw = False

    def _revert(self, run: FullRun, t: float) -> None:
        """Revert the comfort temperature to the configured one."""
        _comfort(run, None, "golden drill: comfort reverted")

    def checks(self, run: FullRun) -> list[Check]:
        """Check that the holds bind during the defrost and the DHW run."""
        if self.defrost_at is None or self.dhw_at is None:
            return [Check("drill started", "fail", "no verified setpoint to start from")]
        defrost = self.bound("defrost_hold", self.defrost_at, self.defrost_at + self.defrost_s)
        dhw = self.bound("dhw_hold", self.dhw_at, self.dhw_at + self.dhw_s)
        self.notes["defrost_hold"] = defrost
        self.notes["dhw_hold"] = dhw
        return [
            verdict("defrost_hold binds during the defrost", defrost > 0, f"{defrost} decisions"),
            verdict("dhw_hold binds during the DHW run", dhw > 0, f"{dhw} decisions"),
        ]


@dataclass
class ManualOverride(Drill):
    """A manual water setpoint for an hour, then a boost for an hour."""

    name: str = "manual_override"
    window_s: float = 4 * HOUR
    max_wait_s: float = HOUR
    hold_s: float = HOUR
    step_k: int = 3
    boost_k: float = 2.0
    set_at: float | None = None
    boost_at: float | None = None

    def plan(self, run: FullRun) -> None:
        """Wait for a verified setpoint, then request the manual setpoint."""
        self._set(run, self.start)

    def _request(self, run: FullRun, t: float, kind: OverrideKind, value: float) -> None:
        """Put a manual request of ``kind`` and ``value`` into the loop's manual request slot.

        Parameters
        ----------
        run
            The full run.
        t
            Simulation time of the call in unix seconds.
        kind
            Override kind.
        value
            Water setpoint in °C or boost in K.
        """
        wall = _wall(t)
        request = ManualRequest(True, _wall(t + self.hold_s), DRILL_ACTOR, wall, kind, value)
        run.system.loop.stove_request = request
        self.notes.setdefault("requests", []).append({"kind": kind.value, "value": value})

    def _set(self, run: FullRun, t: float) -> None:
        """Request the manual setpoint, a few kelvin off the verified one, once it is idle."""
        verified = _verified_idle(run)
        if verified is None:
            if t - self.start < self.max_wait_s:
                self.retry(t, self._set)
            return
        low, high = run.system.adapter.config.setpoint_range
        value = min(max(verified + self.step_k, low), high)
        self._request(run, t, OverrideKind.SETPOINT, float(value))
        self.set_at = t
        self.at(t - self.start + self.hold_s + 120.0, self._boost)

    def _boost(self, run: FullRun, t: float) -> None:
        """Request the boost."""
        self._request(run, t, OverrideKind.BOOST, self.boost_k)
        self.boost_at = t

    def checks(self, run: FullRun) -> list[Check]:
        """Check that the manual setpoint and the boost reach the decisions and expire."""
        if self.set_at is None or self.boost_at is None:
            return [Check("drill started", "fail", "no verified setpoint to start from")]
        manual = self.bound("override", self.set_at, self.set_at + self.hold_s)
        boosted = [
            d
            for d in self.between(self.boost_at, self.boost_at + self.hold_s)
            if "boost" in d.terms
        ]
        after = [d for d in self.decisions if d.ts > self.boost_at + self.hold_s + 120.0]
        left = [d for d in after if "boost" in d.terms or "override" in d.terms]
        self.notes["override_bound"] = manual
        self.notes["boosted"] = len(boosted)
        return [
            verdict("the manual setpoint binds", manual > 0, f"{manual} decisions"),
            verdict("the boost term is applied", bool(boosted), f"{len(boosted)} decisions"),
            verdict("both expire", bool(after) and not left, f"{len(left)} after the end"),
        ]


@dataclass
class LatchedHold(Drill):
    """Three foreign writes latch the hold; a restart keeps it; an operator releases it.

    A foreign write that lands while ovenbird's own write is in flight is overwritten
    before the adapter reads it back (the last writer wins); the drill then writes again.
    """

    name: str = "latched_hold"
    window_s: float = 5 * HOUR
    writes: int = 0
    pending: bool = False
    latched_at: float | None = None
    released_at: float | None = None
    restart_after_s: float = 1200.0
    down_s: float = 300.0
    release_after_s: float = 2400.0
    give_up_s: float = 3 * HOUR

    def plan(self, run: FullRun) -> None:
        """Shorten the holds, then start writing."""
        adapter = run.system.adapter
        adapter.config = replace(adapter.config, hold_s=DRILL_HOLD_S)
        self._write(run, self.start)

    def _write(self, run: FullRun, t: float) -> None:
        """Write a foreign setpoint, or schedule the restart and release once the hold latches.

        Parameters
        ----------
        run
            The full run.
        t
            Simulation time of the call in unix seconds.
        """
        adapter = run.system.adapter
        hold = adapter.hold
        if hold is not None and hold.latched:
            self.latched_at = t
            offset = t - self.start
            self.at(offset + self.restart_after_s, self._stop)
            self.at(offset + self.restart_after_s + self.down_s, self._start)
            self.at(offset + self.release_after_s, self._release)
            return
        verified = _verified_idle(run)
        if hold is not None or (verified is not None and self._overwritten(run, verified)):
            self.pending = False
        if hold is None and verified is not None and not self.pending:
            low, high = adapter.config.setpoint_range
            up = verified + FOREIGN_STEP_K
            value = min(max(up if up <= high else verified - FOREIGN_STEP_K, low), high)
            payload = json.dumps({"zone1": {"heat": {"target": {"high": value}}}})
            run.board.receive(f"{run.board.config.base}/commands/SetCurves", payload)
            self.writes += 1
            self.pending = True
            self.notes.setdefault("foreign", []).append(value)
        if t - self.start < self.give_up_s:
            self.retry(t, self._write)

    def _overwritten(self, run: FullRun, verified: int) -> bool:
        """Whether ovenbird's own write replaced the foreign value before it was read back."""
        return self.pending and run.board.registers.curve_target_high == verified

    def _stop(self, run: FullRun, t: float) -> None:
        """Stop the service."""
        run.stop_service()

    def _start(self, run: FullRun, t: float) -> None:
        """Start the service again and record whether the latch survived."""
        run.start_service()
        hold = run.system.adapter.hold
        self.notes["latched_after_restart"] = hold is not None and hold.latched

    def _release(self, run: FullRun, t: float) -> None:
        """Release the latched hold as an operator and record the outcome."""
        released = run.system.adapter.release_hold(run.clock(), HARNESS_ADMIN)
        self.released_at = t
        self.notes["released"] = None if released is None else released.to_json()

    def checks(self, run: FullRun) -> list[Check]:
        """Check that the hold latches, survives the restart and is released."""
        latched = [a for a in self.alarms if a.code == "hold_latched" and a.event == "raised"]
        return [
            verdict("the hold latches", self.latched_at is not None, f"{self.writes} writes"),
            verdict(
                "the latch survives a restart",
                bool(self.notes.get("latched_after_restart")) and len(latched) >= 2,
                f"{len(latched)} hold_latched raised",
            ),
            verdict(
                "an operator releases it",
                self.notes.get("released") is not None,
                f"{self.notes.get('released')}",
            ),
        ]


@dataclass
class GoLiveRestore(Drill):
    """An operator releases control (the go-live snapshot is restored) and resumes later."""

    name: str = "go_live_restore"
    window_s: float = 5 * HOUR
    raise_k: float = 2.0
    release_after_s: float = 1.5 * HOUR
    resume_after_s: float = 3 * HOUR
    released: dict[str, Any] | None = None

    def plan(self, run: FullRun) -> None:
        """Raise the comfort, release, then revert and resume."""
        self.at(0.0, self._raise)
        self.at(self.release_after_s, self._release)
        self.at(self.resume_after_s, self._resume)

    def _raise(self, run: FullRun, t: float) -> None:
        """Raise the comfort temperature by :attr:`raise_k`."""
        comfort = round(run.settings.control_comfort_c + self.raise_k, 1)
        _comfort(run, comfort, "golden drill: comfort raised")

    def _release(self, run: FullRun, t: float) -> None:
        """Release control through the go-live release, restoring the snapshot."""
        release = run.system.loop.release
        assert release is not None
        release.config = run.system.config
        release.start(Actor(HARNESS_ADMIN), rehearsal=True, reason="golden drill")

    def _resume(self, run: FullRun, t: float) -> None:
        """Record the release, revert the comfort and resume control."""
        release = run.system.loop.release
        assert release is not None
        self.released = release.last()
        self.notes["release"] = self.released
        _comfort(run, None, "golden drill: comfort reverted")
        run.system.config.resume(Actor(HARNESS_ADMIN))

    def checks(self, run: FullRun) -> list[Check]:
        """Check that the release restores the snapshot and finishes, and control resumes."""
        body = self.released or {}
        restored = [c for c in self.commands if c.detail.startswith(RESTORE_PREFIX)]
        resumed = [d for d in self.decisions if d.ts > self.start + self.resume_after_s]
        self.notes["restore_events"] = len(restored)
        return [
            verdict(
                "the release finishes",
                body.get("done") is True,
                f"outcome {body.get('outcome')}",
            ),
            verdict("the snapshot is restored", bool(restored), f"{len(restored)} events"),
            verdict(
                "control resumes",
                any(d.ladder != "refuse" for d in resumed),
                f"{len(resumed)} decisions after the resume",
            ),
        ]


@dataclass
class GoLiveAfterWarmShadow(Drill):
    """Seven days paused while a warmer controller holds the room, then the go-live.

    The foreign controller writes the board's water setpoint every
    :attr:`foreign_every_s`: ovenbird's curve value plus a PI on the true room against
    the target plus :attr:`warm_k`. ovenbird's integrator stands at :attr:`stale_k` at
    the pause.
    """

    name: str = "go_live_after_warm_shadow"
    shadow_s: float = 7 * 24 * HOUR
    live_s: float = 24 * HOUR
    window_s: float = 8 * 24 * HOUR
    warm_k: float = 0.5
    max_below_k: float = 0.3
    foreign_every_s: float = 600.0
    foreign_kp: float = 2.0
    foreign_ti_s: float = 4 * HOUR
    foreign_i: float = 0.0
    stale_k: float = -1.5
    held_at: float | None = None
    live_at: float | None = None
    integral_paused: float | None = None

    def plan(self, run: FullRun) -> None:
        """Pause control, start the foreign controller, then resume after seven days."""
        run.follow_mode = True
        self.at(0.0, self._stale)
        self.at(2 * TICK_S, self._pause)
        self.at(self.shadow_s, self._resume)

    def _stale(self, run: FullRun, t: float) -> None:
        """Set the integrator learned in other weather (a controlled tick follows)."""
        loop = run.system.loop
        loop.state = replace(loop.state, integral_k=self.stale_k)

    def _pause(self, run: FullRun, t: float) -> None:
        """Pause control and start the foreign controller."""
        run.system.config.pause(Actor(DRILL_ACTOR), "golden drill: another controller")
        self.held_at = t
        self.integral_paused = run.system.loop.state.integral_k
        self.notes["integral_at_pause_k"] = round(self.integral_paused, 6)
        self._foreign(run, t)

    def _foreign(self, run: FullRun, t: float) -> None:
        """Write the foreign controller's setpoint to the board while control is paused.

        Parameters
        ----------
        run
            The full run.
        t
            Simulation time of the call in unix seconds.
        """
        if self.live_at is not None:
            return
        observation = run.board.observation
        terms = {item.get("name"): item.get("value") for item in self.latest.get("terms", [])}
        curve = terms.get("curve")
        if observation is not None and isinstance(curve, int | float):
            target = run.config.profile.comfort_c + self.warm_k
            error = target - observation.room_temp
            self.foreign_i += self.foreign_kp / self.foreign_ti_s * error * self.foreign_every_s
            low, high = run.system.adapter.config.setpoint_range
            value = min(max(round(curve + self.foreign_kp * error + self.foreign_i), low), high)
            if value != run.board.registers.curve_target_high:
                payload = json.dumps({"zone1": {"heat": {"target": {"high": value}}}})
                run.board.receive(f"{run.board.config.base}/commands/SetCurves", payload)
                self.notes["foreign_writes"] = self.notes.get("foreign_writes", 0) + 1
        self.at(t - self.start + self.foreign_every_s, self._foreign)

    def _resume(self, run: FullRun, t: float) -> None:
        """Stop the foreign controller and resume control (the go-live)."""
        self.live_at = t
        self.notes["integral_at_go_live_k"] = round(run.system.loop.state.integral_k, 6)
        run.system.config.resume(Actor(DRILL_ACTOR))

    def checks(self, run: FullRun) -> list[Check]:
        """Check the warm shadow, the held integrator, the reset and the room after go-live."""
        if self.held_at is None or self.live_at is None or self.integral_paused is None:
            return [Check("drill started", "fail", f"paused {self.held_at}, live {self.live_at}")]
        comfort = run.config.profile.comfort_c
        day_s = 24 * HOUR
        last_day = [room for ts, room in self.rooms if self.live_at - day_s <= ts < self.live_at]
        warm = sum(last_day) / len(last_day) - comfort if last_day else math.nan
        shadow = self.between(self.held_at + TICK_S, self.live_at)
        moved = [
            d.ts
            for d in shadow
            if abs(float(d.state.get("integral_k", math.nan)) - self.integral_paused) > 1e-9
        ]
        first = next(
            (
                d
                for d in self.decisions
                if d.ts >= self.live_at and d.ladder != "hold" and "control_gap" not in d.state
            ),
            None,
        )
        reset = None if first is None else first.state.get("integral_reset_k")
        day = [room for ts, room in self.rooms if self.live_at <= ts < self.live_at + self.live_s]
        lowest = min(day) - comfort if day else math.nan
        self.notes |= {
            "shadow_warm_k": round(warm, 3),
            "shadow_decisions": len(shadow),
            "integral_reset_k": reset,
            "lowest_after_go_live_k": round(lowest, 3),
        }
        return [
            verdict(
                WARM_CHECK,
                warm >= self.warm_k - 0.2,
                f"{warm:+.2f} K over the last shadow day",
            ),
            verdict(
                "the integrator holds while paused",
                bool(shadow) and not moved,
                f"{len(moved)} of {len(shadow)} decisions moved it",
            ),
            verdict(
                "the go-live after the long pause resets the integrator",
                first is not None
                and reset is not None
                and abs(reset - self.integral_paused) < 1e-6,
                f"reset from {reset}",
            ),
            verdict(
                f"the room stays within {self.max_below_k} K below the target for 24 h",
                lowest >= -self.max_below_k,
                f"lowest {lowest:+.2f} K",
            ),
        ]


@dataclass
class GoLiveAfterShadowRestart(GoLiveAfterWarmShadow):
    """A restart into configured shadow, five hours of a warmer controller, a restart into auto.

    The harness service always runs with a permitted publish guard, so the restart into
    ``shadow`` sets the new loop's configured mode to ``shadow`` (the controller then
    sees exactly a configured ``shadow`` installation, and nothing is published); the
    restart into ``auto`` builds the service from the run's settings again.
    """

    name: str = "go_live_after_shadow_restart"
    shadow_s: float = 5 * HOUR
    live_s: float = 24 * HOUR
    window_s: float = 29 * HOUR

    def _pause(self, run: FullRun, t: float) -> None:
        """Restart ovenbird in configured shadow and start the foreign controller."""
        self.integral_paused = run.system.loop.state.integral_k
        run.stop_service()
        run.start_service()
        run.system.loop.mode = Mode.SHADOW
        self.held_at = t
        self.notes["integral_at_pause_k"] = round(self.integral_paused, 6)
        self._foreign(run, t)

    def _resume(self, run: FullRun, t: float) -> None:
        """Stop the foreign controller and restart ovenbird in auto (the go-live)."""
        self.live_at = t
        self.notes["integral_at_go_live_k"] = round(run.system.loop.state.integral_k, 6)
        run.stop_service()
        run.start_service()
        self.notes["restored_resets"] = run.system.loop.state.uncontrolled_resets

    def checks(self, run: FullRun) -> list[Check]:
        """Check the held integrator, the unconditional reset and the room after go-live."""
        checks = [check for check in super().checks(run) if check.name != WARM_CHECK]
        after = run.system.loop.controller.config.feedback.go_live_reset_after_s
        return [
            verdict(
                "the configured shadow is shorter than the length-based reset time",
                self.shadow_s < after,
                f"shadow {self.shadow_s / HOUR:g} h, reset after {after / HOUR:g} h",
            ),
            *checks,
        ]


@dataclass
class StuckWarmFlagged(Drill):
    """A stuck warm reading the cross-check flags while the integrator is well positive."""

    name: str = "stuck_warm_flagged"
    window_s: float = 5 * HOUR
    stuck_s: float = 4 * HOUR
    learned_k: float = 2.5
    warm_k: float = 2.5
    rollback_slack_k: float = 0.1

    def plan(self, run: FullRun) -> None:
        """Set the learned integrator and stick the sensor at the warm reading."""
        assert run.feed is not None
        loop = run.system.loop
        loop.state = replace(loop.state, integral_k=self.learned_k)
        value = round(run.config.profile.comfort_c + self.warm_k, 1)
        self.notes["stuck_value_c"] = value
        run.feed.stick(value, self.start, self.start + self.stuck_s)

    def checks(self, run: FullRun) -> list[Check]:
        """Check the flag, the rollback to the learned value and the held offset.

        Parameters
        ----------
        run
            The full run whose settings, board and checker the verdicts read.

        Returns
        -------
        list[Check]
            The verdicts.
        """
        resume = self.start + self.stuck_s
        during = self.between(self.start, resume)
        rolled = [d for d in during if "room_lost_rollback" in str(d.state.get("frozen_by"))]
        lowest = min((float(d.state["integral_k"]) for d in during), default=math.nan)
        flagged = self.raised(AlarmCode.ROOM_IMPLAUSIBLE.value, self.start)
        lost = [d for d in during if d.state.get("room_lost_at") is not None]
        restored = [float(d.state["integral_k"]) for d in rolled]
        floor = self.learned_k - self.rollback_slack_k
        config = run.system.loop.controller.config
        fb = config.feedback
        step = min(fb.held_step_max_k, fb.kp * config.room.quantum_k)
        held = min(fb.output_limit_k, self.learned_k + step)
        off = [d for d in lost if d.feedback is None or d.feedback > held + 1e-6]
        self.notes["integral_low_k"] = lowest
        back = [d for d in self.between(resume, self.end) if d.ladder != "curve_only"]
        return [
            verdict(
                "the integrator winds down on the stuck reading",
                lowest < self.learned_k - 0.1,
                f"lowest {lowest:.3f} K from {self.learned_k:g} K",
            ),
            verdict(
                "the cross-check flags it",
                bool(flagged),
                f"room_implausible raised {[_wall(a.ts).isoformat() for a in flagged]}",
            ),
            verdict(
                "room_lost_rollback restores the integrator at the last proof of life",
                bool(rolled)
                and all(
                    abs(float(d.state["integral_k"]) - self._integral_alive(d)) < 1e-9
                    for d in rolled
                ),
                f"{len(rolled)} decisions",
            ),
            verdict(
                f"the restored integrator is within {self.rollback_slack_k:g} K below the "
                f"learned {self.learned_k:g} K",
                bool(restored) and all(floor <= v <= self.learned_k + 1e-9 for v in restored),
                f"restored {min(restored, default=math.nan):.3f}"
                f" to {max(restored, default=math.nan):.3f} K",
            ),
            verdict(
                f"while lost the feedback is the held offset (at most {held:.2f} K)",
                bool(lost) and not off,
                f"{len(lost)} decisions, {len(off)} above",
            ),
            verdict("feedback resumes after the sensor reports", bool(back), f"{len(back)}"),
        ]

    def _integral_alive(self, rolled: Seen) -> float:
        """Return the integrator of the last decision at or before the last proof of life.

        The proof of life may follow the stuck start by a report, so the integrator then
        can already differ from :attr:`learned_k` by that report's wind-down.
        """
        alive_at = rolled.ts - float(rolled.state["room_alive_s"])
        before = [d for d in self.decisions if d.ts <= alive_at + 1e-6]
        return float(before[-1].state["integral_k"]) if before else self.learned_k


SCHEDULE_ZONE: Final = "Europe/Amsterdam"
SCHEDULE_SETBACK_K: Final = 2.0
WEEKDAYS: Final = ("mon", "tue", "wed", "thu", "fri")
WEEKEND: Final = ("sat", "sun")
SCHEDULE_ENTRIES: Final = (
    (1, WEEKDAYS, "06:30", "room_comfort", None),
    (2, WEEKDAYS, "22:30", "room_setback", None),
    (3, WEEKEND, "08:00", "room_comfort", None),
    (4, WEEKEND, "23:00", "room_setback", None),
    (5, ("sun",), "02:30", "quiet", 1),
    (6, ("sun",), "05:00", "quiet", 0),
)
FOLD_AT: Final = datetime(2025, 10, 26, 0, 30, tzinfo=UTC)


@dataclass
class ScheduleWeek(Drill):
    """A week of weekday and weekend setbacks across the end of daylight saving time."""

    name: str = "schedule_week"
    window_s: float = 7 * 24 * HOUR
    begins: datetime | None = field(default=datetime(2025, 10, 21, 12, 0, tzinfo=UTC))

    def plan(self, run: FullRun) -> None:
        """Switch the schedule on in the Amsterdam zone; off again at the end."""
        self.at(0.0, self._apply(on=True))
        self.at(self.window_s - 120.0, self._apply(on=False))

    def _apply(self, *, on: bool) -> Callable[[FullRun, float], None]:
        """Return an action that applies the schedule (``on``) or resets it."""

        def apply(run: FullRun, t: float) -> None:
            """Apply the change through the configuration store."""
            entries = [
                {"id": i, "days": list(days), "time": at, "action": action, "value": value}
                for i, days, at, action, value in SCHEDULE_ENTRIES
            ]
            changes: dict[str, Any] = {
                "control_timezone": SCHEDULE_ZONE if on else None,
                "control_schedule_enabled": True if on else None,
                "control_schedule_setback_k": SCHEDULE_SETBACK_K if on else None,
                "control_schedule_entries": entries if on else None,
            }
            manager = run.system.config
            warnings = [w.code for w in manager.validate(changes).warnings]
            manager.apply(
                manager.version or 0,
                changes,
                Actor(DRILL_ACTOR),
                comment=f"harness drill schedule {'on' if on else 'off'}",
                acknowledge=warnings,
            )

        return apply

    @staticmethod
    def _local(ts: float) -> datetime:
        """Return ``ts`` as Amsterdam wall-clock time."""
        return datetime.fromtimestamp(ts, UTC).astimezone(ZoneInfo(SCHEDULE_ZONE))

    @staticmethod
    def _window(at: str) -> tuple[str, ...]:
        """Return the clock times from ``at`` to two minutes after it (the next ticks)."""
        start = datetime.strptime(at, "%H:%M")
        return tuple((start + timedelta(minutes=m)).strftime("%H:%M") for m in range(3))

    def checks(self, run: FullRun) -> list[Check]:
        """Check the local times of every change, the Sunday entry and the setback target."""
        events = [
            (a.ts, json.loads(a.detail) if a.detail else {})
            for a in self.alarms
            if a.code == "schedule" and self.start + 120.0 < a.ts < self.end - 300.0
        ]
        expected = {i: at for i, _, at, _, _ in SCHEDULE_ENTRIES}
        late = [
            f"{d.get('entry_id')} at {self._local(ts):%a %H:%M}"
            for ts, d in events
            if d.get("entry_id") not in expected
            or self._local(ts).strftime("%H:%M") not in self._window(expected[d["entry_id"]])
        ]
        setbacks = [ts for ts, d in events if d.get("action") == "room_setback"]
        quiet = [ts for ts, d in events if d.get("entry_id") == 5]
        fold = FOLD_AT.timestamp()
        target = run.system.loop.controller.config.comfort_room_c - SCHEDULE_SETBACK_K
        off = [
            d
            for d in self.decisions
            if d.state.get("schedule_room_entry") in (2, 4)
            and abs(float(d.state.get("schedule_room") or 0.0) - target) > 1e-6
        ]
        weekday = [ts for ts in setbacks if self._local(ts).weekday() < 5]
        before = [ts for ts in weekday if ts < fold]
        after = [ts for ts in weekday if ts > fold]
        hour = (
            None
            if not before or not after
            else (
                datetime.fromtimestamp(before[0], UTC).hour,
                datetime.fromtimestamp(after[-1], UTC).hour,
            )
        )
        self.notes.update(
            {
                "changes": len(events),
                "setbacks": [f"{self._local(ts):%a %d %H:%M %Z}" for ts in setbacks],
                "quiet_sunday": [f"{self._local(ts):%a %d %H:%M %Z}" for ts in quiet],
            }
        )
        return [
            verdict(
                "every change takes effect at its local time",
                bool(events) and not late,
                f"{len(events)} changes, late {late}",
            ),
            verdict("a setback every evening", len(setbacks) == 7, f"{len(setbacks)}"),
            verdict(
                "the weekday setback is an hour later in UTC after the change",
                hour is not None and hour[1] == hour[0] + 1,
                f"UTC hours {hour}",
            ),
            verdict(
                "the Sunday 02:30 entry takes effect once, at its first instance",
                len(quiet) == 1 and 0.0 <= quiet[0] - fold < 120.0,
                f"{self.notes['quiet_sunday']}",
            ),
            verdict(
                f"a setback sets the comfort target minus {SCHEDULE_SETBACK_K:g} K",
                not off,
                f"{len(off)} decisions off",
            ),
        ]


@dataclass
class ForgedTargetHold(Drill):
    """A forged ``Z1_Water_Target_Temp`` above a queued setpoint during a safety hold.

    Parameters
    ----------
    error
        The error code the pump reports (any text but ``No error`` is critical).
    step_k
        How far the manual setpoint lies above ovenbird's verified one, in K.
    forge_k
        How far the forged reading lies above the queued setpoint, in K.
    forge_s
        How long the reading stays forged (and the error reported), in s.
    """

    name: str = "forged_target_hold"
    window_s: float = 3 * HOUR
    max_wait_s: float = HOUR
    hold_s: float = HOUR
    error: str = "H23"
    step_k: int = 3
    forge_k: int = 2
    forge_s: float = 15 * 60.0
    verified: int | None = None
    erred_at: float | None = None
    forged_at: float | None = None
    ended_at: float | None = None

    def plan(self, run: FullRun) -> None:
        """Wait for a verified setpoint, then report the error and request a higher setpoint."""
        self._arm(run, self.start)
        self.at(self.window_s - 2 * CYCLE_S, self._end)

    def _arm(self, run: FullRun, t: float) -> None:
        """Report the pump error once ovenbird has a verified setpoint and nothing queued."""
        verified = _verified_idle(run)
        if verified is None:
            if t - self.start < self.max_wait_s:
                self.retry(t, self._arm)
            return
        run.board.overrides[ERROR_TOPIC] = self.error
        self.verified = verified
        self.erred_at = t
        self.notes["verified"] = verified
        self.retry(t, self._request)

    def _request(self, run: FullRun, t: float) -> None:
        """Request a manual setpoint above the verified one once the safety hold is on."""
        verified = self.verified
        if verified is None or AlarmCode.PUMP_ERROR not in run.system.adapter.safety_hold:
            if t - self.start < self.max_wait_s:
                self.retry(t, self._request)
            return
        low, high = run.system.adapter.config.setpoint_range
        value = min(max(verified + self.step_k, low), high)
        until = _wall(t + self.hold_s)
        request = ManualRequest(True, until, DRILL_ACTOR, _wall(t), OverrideKind.SETPOINT, value)
        run.system.loop.stove_request = request
        self.notes["requested"] = value
        self.retry(t, self._forge)

    def _forge(self, run: FullRun, t: float) -> None:
        """Forge the reading above the queued setpoint once it waits in the safety hold."""
        adapter = run.system.adapter
        queued = adapter.view().queued.get(IntentKind.WATER_SETPOINT)
        verified = self.verified
        held = AlarmCode.PUMP_ERROR in adapter.safety_hold
        if not held or queued is None or verified is None or queued <= verified:
            if t - self.start < self.max_wait_s:
                self.retry(t, self._forge)
            return
        high = adapter.config.setpoint_range[1]
        forged = min(queued + self.forge_k, high)
        run.board.overrides[TARGET_TOPIC] = str(forged)
        self.forged_at = t
        self.notes.update({"queued": queued, "forged": forged})
        self.at(t - self.start + self.forge_s, self._end)

    def _end(self, run: FullRun, t: float) -> None:
        """Stop the forged reading and the error."""
        if self.ended_at is not None:
            return
        run.board.overrides.pop(TARGET_TOPIC, None)
        run.board.overrides.pop(ERROR_TOPIC, None)
        self.ended_at = t

    def checks(self, run: FullRun) -> list[Check]:
        """Check that the forged reading releases nothing and the setpoint goes out later."""
        forged, ended = self.forged_at, self.ended_at
        queued, value = self.notes.get("queued"), self.notes.get("forged")
        if forged is None or ended is None or queued is None or value is None:
            return [Check("drill started", "fail", f"forged {forged}, ended {ended}")]
        kind = IntentKind.WATER_SETPOINT.value
        sent = [c for c in self.commands if c.kind == kind and c.status == "sent"]
        during = [c.value for c in sent if forged <= c.ts < ended]
        after = [c.value for c in sent if c.ts >= ended]
        raised = self.raised("pump_error", self.erred_at or self.start)
        return [
            verdict("the pump error raises a safety hold", bool(raised), f"{len(raised)} raised"),
            verdict(
                "a setpoint above ovenbird's verified value waits in the hold",
                self.verified is not None and queued > self.verified,
                f"verified {self.verified}, queued {queued}",
            ),
            verdict(
                "the forged reading lies above the queued setpoint",
                value > queued,
                f"forged {value}, queued {queued}",
            ),
            verdict(
                "no water setpoint is sent while the reading is forged",
                not during,
                f"sent {during}",
            ),
            verdict(
                "the queued setpoint goes out once the error clears",
                queued in after,
                f"sent {after}",
            ),
        ]


DRILLS: Final[dict[str, Callable[[], Drill]]] = {
    "defrost_hold": DefrostHold,
    "manual_override": ManualOverride,
    "latched_hold": LatchedHold,
    "go_live_restore": GoLiveRestore,
    "stuck_warm_flagged": StuckWarmFlagged,
    "schedule_week": ScheduleWeek,
    "forged_target_hold": ForgedTargetHold,
    "go_live_after_warm_shadow": GoLiveAfterWarmShadow,
    "go_live_after_shadow_restart": GoLiveAfterShadowRestart,
}
