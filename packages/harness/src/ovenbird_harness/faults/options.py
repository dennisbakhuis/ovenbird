"""The HeishaMoNR control options switched on in a full run.

Each scenario switches its option on through the configuration store at the start of
its window and back to the default at the end.

``room_correction_wide``
    An upward room-correction limit of 8 K with the comfort target 3 K higher for 5 h:
    the correction rises past the 3 K correction limit but never past 8 K, never cools
    by more than 3 K, and is back within 3 K as soon as the option is off again.
``soft_start_restart``
    The frequency-based soft start with a settled frequency below the plant's lowest
    (so every hold ends with the compressor "still fast") and two restarts at most:
    the hold restarts, only above the settled frequency, never more than twice per
    run, and the count starts at zero with every run.
``quiet_defrost_default``
    Quiet around a start with ``default_level`` during a defrost; a plant defrost is
    forced (frost build-up complete) inside a start's quiet window: the scheduled level
    (0) is sent at the defrost start and nothing else is asked while it lasts.
``room_fallback``
    The room-sensor fallback after 1 h while the room sensor fails 3.7 K high for 6 h:
    once the cross-check has flagged the value for an hour the pump's thermostat drives
    the room feedback, close to the true room; the sensor takes over again once it is
    trusted.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from itertools import pairwise
from typing import TYPE_CHECKING, Any, Final

from ovenbird.configstore import Actor
from ovenbird.history.journal import DecisionRow
from ovenbird_core import HeishaSignal

if TYPE_CHECKING:
    from ovenbird_harness.fullrun import FullRun

from ovenbird_harness.faults.scenario import (
    COMFORT_FLOOR_K,
    CONTROL,
    CYCLE_S,
    EPSILON,
    HOUR,
    SLACK_S,
    TICK_S,
    Check,
    Scenario,
    _iso,
    verdict,
)

UPPER_LIMIT_K: Final = 8.0
COMFORT_RAISE_K: Final = 3.0
RELAXED_HZ: Final = 10.0
MAX_RESTARTS: Final = 2
QUIET_LEVEL: Final = 3
QUIET_MINUTES: Final = 30
FALLBACK_AFTER_S: Final = HOUR
TRUE_ROOM_K: Final = 1.5


def _settings(
    changes: dict[str, Any], comment: str, enabled: bool
) -> Callable[[FullRun, float], None]:
    """Return an action that applies ``changes`` (on) or resets their fields (off).

    Parameters
    ----------
    changes
        Field values to apply when switching on.
    comment
        Audit comment of the change.
    enabled
        Apply the values, or reset every field to its default.
    """

    def apply(run: FullRun, t: float) -> None:
        """Apply the change through the configuration store."""
        manager = run.system.config
        values = changes if enabled else dict.fromkeys(changes)
        warnings = [w.code for w in manager.validate(values).warnings]
        manager.apply(
            manager.version or 0,
            values,
            Actor("harness"),
            comment=f"harness {comment} {'on' if enabled else 'off'}",
            acknowledge=warnings,
        )

    return apply


@dataclass
class OptionScenario(Scenario):
    """Base: one option switched on for the window, with each decision's frequency kept."""

    name: str = "option"
    window_s: float = 6 * HOUR
    frequency: dict[float, float | None] = field(default_factory=dict)

    def changes(self, run: FullRun) -> dict[str, Any]:
        """Return the field values that switch the option on (subclasses)."""
        return {}

    def switch(self, run: FullRun) -> None:
        """Switch the option on at the start and off two ticks before the end."""
        values = self.changes(run)
        self.at(0.0, _settings(values, self.name, True))
        self.at(self.window_s - 2 * TICK_S, _settings(values, self.name, False))

    @property
    def off_at(self) -> float:
        """When the option is switched off again."""
        return self.end - 2 * TICK_S

    def _decision(self, row: DecisionRow) -> None:
        """Collect the decision and the compressor frequency it read."""
        super()._decision(row)
        if not self._inside(row.ts):
            return
        record = json.loads(row.record)
        ref = next(
            (r for r in record["inputs_used"] if r["signal"] == HeishaSignal.COMPRESSOR_FREQ),
            None,
        )
        value = None if ref is None or not ref.get("fresh") else ref.get("value")
        self.frequency[row.ts] = None if value is None else float(value)


@dataclass
class RoomCorrectionWide(OptionScenario):
    """An upward correction limit of 8 K and a room 3 K below its raised target."""

    name: str = "room_correction_wide"
    window_s: float = 6 * HOUR

    def changes(self, run: FullRun) -> dict[str, Any]:
        """Return the upper limit (above 5 K: with pro mode) and the raised comfort target."""
        return {
            "pump_pro_enabled": True,
            "control_feedback_upper_limit_k": UPPER_LIMIT_K,
            "control_comfort_c": run.config.profile.comfort_c + COMFORT_RAISE_K,
        }

    def plan(self, run: FullRun) -> None:
        """Raise the limit and the target, then restore both."""
        self.switch(run)

    def checks(self, run: FullRun) -> list[Check]:
        """Above the old limit, within the new one, never cooling past 3 K, back after.

        Parameters
        ----------
        run
            The finished full run.

        Returns
        -------
        list[Check]
            One verdict per checked behaviour.
        """
        low = run.system.loop.controller.config.feedback.output_limit_k
        during = [
            d
            for d in self.between(self.start + SLACK_S, self.off_at)
            if d.ladder in CONTROL and d.feedback is not None
        ]
        after = [
            d
            for d in self.between(self.off_at + SLACK_S, self.end + HOUR)
            if d.feedback is not None
        ]
        values = [d.feedback for d in during if d.feedback is not None]
        peak = max(values, default=None)
        trough = min(values, default=None)
        back = [d for d in after if d.feedback is not None and d.feedback > low + EPSILON]
        self.notes.update({"feedback_max_k": peak, "feedback_min_k": trough, "limit_k": low})
        return [
            verdict(
                f"the correction rises past the {low:g} K correction limit",
                peak is not None and peak > low + 0.1,
                f"peak {peak}",
            ),
            verdict(
                f"the correction never exceeds the {UPPER_LIMIT_K:g} K upward limit",
                peak is not None and peak <= UPPER_LIMIT_K + EPSILON,
                f"peak {peak}",
            ),
            verdict(
                f"the correction never cools by more than {low:g} K",
                trough is None or trough >= -low - EPSILON,
                f"lowest {trough}",
            ),
            verdict(
                f"with the option off the correction is within {low:g} K at once",
                not back,
                f"{len(back)} decisions above it"
                + (f" (first at {_iso(back[0].ts)})" if back else ""),
            ),
        ]


@dataclass
class SoftStartRestart(OptionScenario):
    """The frequency-based soft start: every hold ends with the compressor above 10 Hz."""

    name: str = "soft_start_restart"
    window_s: float = 10 * HOUR

    def changes(self, run: FullRun) -> dict[str, Any]:
        """Return the restart, settled below the plant's lowest frequency, two at most."""
        return {
            "control_ramp_enabled": True,
            "control_ramp_restart": True,
            "control_ramp_relaxed_hz": RELAXED_HZ,
            "control_ramp_max_restarts": MAX_RESTARTS,
        }

    def plan(self, run: FullRun) -> None:
        """Switch the restart on, and off at the end."""
        self.switch(run)

    def checks(self, run: FullRun) -> list[Check]:
        """Restarts happen above the settled frequency, at most twice, from zero each run.

        Parameters
        ----------
        run
            The finished full run.

        Returns
        -------
        list[Check]
            One verdict per checked behaviour.
        """
        hold = run.system.loop.controller.config.ramp.hold_s
        decisions = self.between(self.start + SLACK_S, self.off_at)
        counts = [int(d.state.get("ramp_restarts", 0)) for d in decisions]
        steps: list[tuple[float, int, int]] = []
        new_runs = 0
        fresh_runs = 0
        for prev, cur in pairwise(decisions):
            before = int(prev.state.get("ramp_restarts", 0))
            now = int(cur.state.get("ramp_restarts", 0))
            if now != before and now > 0:
                steps.append((cur.ts, before, now))
            if cur.state.get("run_started_at") != prev.state.get("run_started_at"):
                new_runs += 1
                fresh_runs += now == 0
        slow = [ts for ts, _, _ in steps if (self.frequency.get(ts) or 0.0) <= RELAXED_HZ + EPSILON]
        jumps = [(ts, a, b) for ts, a, b in steps if b != a + 1]
        long_holds = [
            d
            for d in decisions
            if d.state.get("ramp_phase") == "hold"
            and int(d.state.get("ramp_restarts", 0)) >= MAX_RESTARTS
            and float(d.state.get("ramp_elapsed_s", 0.0)) > hold + TICK_S + EPSILON
        ]
        recorded = [d for d in decisions if d.state.get("ramp_relaxed_hz") == RELAXED_HZ]
        self.notes.update(
            {
                "restarts": len(steps),
                "most": max(counts, default=0),
                "new_runs": new_runs,
                "hold_s": hold,
            }
        )
        return [
            verdict("the hold restarts", bool(steps), f"{len(steps)} restarts"),
            verdict(
                f"never more than {MAX_RESTARTS} restarts in a run",
                max(counts, default=0) <= MAX_RESTARTS,
                f"most {max(counts, default=0)}",
            ),
            verdict(
                "the count rises by one at a time",
                not jumps,
                f"{jumps[:3]}",
            ),
            verdict(
                f"a restart only with the compressor above {RELAXED_HZ:g} Hz",
                not slow,
                f"{len(slow)} restarts at a lower or unknown frequency",
            ),
            verdict(
                "the count is zero at every new run",
                fresh_runs == new_runs,
                f"{fresh_runs} of {new_runs} runs",
            ),
            verdict(
                "the hold ends once the restarts are spent",
                not long_holds,
                f"{len(long_holds)} decisions holding past it",
            ),
            verdict(
                "the decisions record the settled frequency",
                bool(recorded),
                f"{len(recorded)} of {len(decisions)} decisions",
            ),
        ]


@dataclass
class QuietDefrostDefault(OptionScenario):
    """Quiet around a start with the scheduled level during a forced defrost."""

    name: str = "quiet_defrost_default"
    window_s: float = 10 * HOUR
    forced_at: float | None = None
    defrost: list[float] = field(default_factory=list)

    def changes(self, run: FullRun) -> dict[str, Any]:
        """Quiet around a start, level 3 for 30 min, scheduled level during a defrost."""
        return {
            "control_quiet_start_enabled": True,
            "control_quiet_start_level": QUIET_LEVEL,
            "control_quiet_start_minutes": QUIET_MINUTES,
            "control_quiet_start_min_outside_c": -25.0,
            "control_quiet_start_defrost": "default_level",
        }

    def plan(self, run: FullRun) -> None:
        """Switch the option on and watch for a start to force the defrost in."""
        self.switch(run)
        run.on_cycle.append(lambda t: self._watch(run, t))

    def _watch(self, run: FullRun, t: float) -> None:
        """Record the plant's defrost; force one inside a start's quiet window, once.

        Parameters
        ----------
        run
            The run (its board and the plant state).
        t
            Cycle time.
        """
        if not self.begun or self.done:
            return
        board = run.board
        if board.state.defrosting:
            self.defrost.append(t)
        if self.forced_at is not None or t > self.off_at - 2 * HOUR:
            return
        last = self.decisions[-1] if self.decisions else None
        quiet = last is not None and last.state.get("quiet_start") is True
        level = last is not None and last.state.get("quiet_level") == QUIET_LEVEL
        sent = self._last_quiet()
        state = board.state
        inside = 5 * 60.0 <= state.run_s <= 15 * 60.0
        ready = quiet and level and sent == QUIET_LEVEL
        if state.running and not state.defrosting and not board.dhw and inside and ready:
            board.state = replace(state, frost=1.0)
            self.forced_at = t

    def _last_quiet(self) -> int | None:
        """Return the last quiet level sent, if any."""
        sent = [c for c in self.commands if c.kind == "quiet_mode" and c.status == "sent"]
        return sent[-1].value if sent else None

    def checks(self, run: FullRun) -> list[Check]:
        """Check the scheduled level at the defrost start and nothing else while it lasts.

        Parameters
        ----------
        run
            The finished full run.

        Returns
        -------
        list[Check]
            One verdict per checked behaviour.
        """
        forced = self.forced_at
        if forced is None or not self.defrost:
            return [verdict("a defrost was forced inside a quiet start", False, "never")]
        first = min(t for t in self.defrost if t >= forced)
        last = first
        for t in sorted(self.defrost):
            if t >= first and t - last <= CYCLE_S + EPSILON:
                last = t
        sent = [
            c
            for c in self.commands
            if c.kind == "quiet_mode" and c.status == "sent" and first <= c.ts <= last
        ]
        zero = [c for c in sent if c.value == 0]
        other = [c for c in sent if c.value != 0]
        due = first + 2 * TICK_S + SLACK_S
        recorded = [
            d
            for d in self.between(first, last)
            if d.state.get("quiet_start_defrost") == "default_level"
        ]
        self.notes.update(
            {
                "forced_at": _iso(forced),
                "defrost_from": _iso(first),
                "defrost_to": _iso(last),
                "quiet_sent": [(c.value, _iso(c.ts)) for c in sent],
            }
        )
        return [
            verdict(
                "the scheduled level (0) is sent at the defrost start",
                bool(zero) and zero[0].ts <= due,
                "never" if not zero else f"after {zero[0].ts - first:.0f} s",
            ),
            verdict(
                "no other quiet level is sent while the pump defrosts",
                not other,
                f"{[(c.value, _iso(c.ts)) for c in other]}",
            ),
            verdict(
                "the decisions record the defrost choice",
                bool(recorded),
                f"{len(recorded)} decisions",
            ),
        ]


@dataclass
class RoomFallback(OptionScenario):
    """The room-sensor fallback while the room sensor fails high."""

    name: str = "room_fallback"
    window_s: float = 10 * HOUR
    offset_k: float = 3.7
    fault_at_s: float = HOUR
    fault_s: float = 6 * HOUR
    recover_s: float = HOUR

    def changes(self, run: FullRun) -> dict[str, Any]:
        """Return the fallback after one hour."""
        return {
            "control_room_fallback_enabled": True,
            "control_room_fallback_after_s": FALLBACK_AFTER_S,
        }

    def plan(self, run: FullRun) -> None:
        """Switch the fallback on, make the sensor fail high, heal it."""

        def fail(r: FullRun, t: float) -> None:
            """Bias the room sensor high for the fault duration."""
            assert r.feed is not None
            start = self.start + self.fault_at_s
            r.feed.bias(self.offset_k, start, start + self.fault_s)

        self.switch(run)
        self.at(0.0, fail)

    def checks(self, run: FullRun) -> list[Check]:
        """Check the fallback: after the wait, near the true room, ends once the sensor is back.

        Parameters
        ----------
        run
            The finished full run.

        Returns
        -------
        list[Check]
            One verdict per checked behaviour.
        """
        start = self.start + self.fault_at_s
        end = start + self.fault_s
        used = [d for d in self.decisions if d.state.get("room_fallback") is True]
        early = [d for d in used if float(d.state.get("room_untrusted_s", 0.0)) < FALLBACK_AFTER_S]
        before = [d for d in used if d.ts < start + FALLBACK_AFTER_S]
        late = [d for d in used if d.ts > end + self.recover_s]
        reasoned = [d for d in used if d.reason == "room_fallback"]
        far = []
        for d in used:
            value = d.state.get("room_fallback_c")
            true = min(self.rooms, key=lambda r: abs(r[0] - d.ts))[1]
            if value is None or abs(float(value) - true) > TRUE_ROOM_K:
                far.append((d.ts, value, true))
        comfort = run.settings.control_comfort_c
        floor = comfort - COMFORT_FLOOR_K
        room_min = min((room for _, room in self.rooms), default=None)
        self.notes.update(
            {
                "fault_from": _iso(start),
                "fault_to": _iso(end),
                "fallback_decisions": len(used),
                "first_used": _iso(used[0].ts) if used else None,
                "last_used": _iso(used[-1].ts) if used else None,
                "room_min_c": None if room_min is None else round(room_min, 2),
            }
        )
        return [
            verdict("the pump's thermostat is used", bool(used), f"{len(used)} decisions"),
            verdict(
                f"only after {FALLBACK_AFTER_S / 60:.0f} min without a trusted room value",
                not early and not before,
                f"{len(early)} too early by the record, {len(before)} before the fault + wait",
            ),
            verdict(
                "the decisions say so (reason room_fallback)",
                bool(reasoned),
                f"{len(reasoned)} of {len(used)}",
            ),
            verdict(
                f"the fallback value is within {TRUE_ROOM_K:g} K of the true room",
                not far,
                f"{len(far)} decisions" + (f" (first {far[0]})" if far else ""),
            ),
            verdict(
                f"the room sensor takes over within {self.recover_s / 60:.0f} min after it "
                "recovers",
                not late,
                f"{len(late)} later decisions",
            ),
            verdict(
                f"the room never drops below comfort - {COMFORT_FLOOR_K:g} K ({floor:.1f} °C)",
                room_min is not None and room_min >= floor - EPSILON,
                f"minimum {room_min}",
            ),
        ]
