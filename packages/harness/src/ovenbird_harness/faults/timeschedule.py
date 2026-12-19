"""The weekly time schedule in a full run: a scheduled night power-off and a restart mid-period.

Each scenario switches the schedule on through the configuration store with entries at
local times relative to its start (daily, so any start date works) and switches it off
again at the end of the window.

``schedule_power_night``
    ``pump_power`` 0 twenty minutes in and 1 three hours later, with
    ``control_schedule_power`` on. ovenbird switches the pump off for the schedule
    (verified); half an hour later the owner switches it on at the wall. ovenbird
    leaves it on until the scheduled off period ends, never asks it off again and never
    switches it on itself; the episode ends at the scheduled on.
``schedule_restart``
    A setback ten minutes in and comfort three hours later; ovenbird restarts in the
    middle of the setback. The setback is in effect again from the first decision after
    the restart (the schedule is state-based), the restart journals no schedule change,
    and comfort returns at its time.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, Final
from zoneinfo import ZoneInfo

from ovenbird.configstore import Actor
from ovenbird_harness.faults.scenario import (
    CONTROL,
    HOUR,
    SLACK_S,
    TICK_S,
    Check,
    Scenario,
    _iso,
    verdict,
)

if TYPE_CHECKING:
    from ovenbird_harness.fullrun import FullRun

POWER_TOPIC: Final = "register/heatpump_state"
DAYS: Final = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
JOURNAL_CODE: Final = "schedule"
SETBACK_K: Final = 2.0


@dataclass
class TimeSchedule(Scenario):
    """Base: a daily schedule whose entries are placed relative to the scenario's start."""

    name: str = "time_schedule"
    window_s: float = 6 * HOUR
    marks: dict[str, float] = field(default_factory=dict)

    def _clock(self, run: FullRun, offset_s: float) -> tuple[str, float]:
        """Return the local ``HH:MM`` of the whole minute at or after ``offset_s``, and its time."""
        zone = ZoneInfo(run.system.config.settings.control_timezone)
        at = datetime.fromtimestamp(self.start + offset_s, UTC)
        whole = at.replace(second=0, microsecond=0)
        if whole < at:
            whole += timedelta(minutes=1)
        return whole.astimezone(zone).strftime("%H:%M"), whole.timestamp()

    def _entry(
        self, run: FullRun, entry_id: int, offset_s: float, action: str, value: float | None
    ) -> dict[str, Any]:
        """Return a daily entry at ``offset_s`` after the start and note its time.

        Parameters
        ----------
        run
            The run (its time zone).
        entry_id
            The entry's id.
        offset_s
            When it takes effect, after the start (rounded up to a whole minute).
        action, value
            What it does.
        """
        clock, at = self._clock(run, offset_s)
        self.marks[f"entry_{entry_id}"] = at
        return {
            "id": entry_id,
            "days": list(DAYS),
            "time": clock,
            "action": action,
            "value": value,
        }

    def _configure(
        self, changes: Callable[[FullRun], dict[str, Any]] | None
    ) -> Callable[[FullRun, float], None]:
        """Return an action that applies the schedule settings, or resets them (``None``)."""

        def apply(run: FullRun, t: float) -> None:
            """Apply the change through the configuration store."""
            manager = run.system.config
            if changes is None:
                values: dict[str, Any] = {
                    "control_schedule_enabled": None,
                    "control_schedule_entries": None,
                    "control_schedule_power": None,
                    "control_schedule_setback_k": None,
                }
            else:
                values = changes(run)
            warnings = [w.code for w in manager.validate(values).warnings]
            manager.apply(
                manager.version or 0,
                values,
                Actor("harness"),
                comment=f"harness {self.name} {'off' if changes is None else 'on'}",
                acknowledge=warnings,
            )

        return apply

    @staticmethod
    def _wall(on: bool) -> Callable[[FullRun, float], None]:
        """Return an action that switches the pump at the wall panel."""

        def apply(run: FullRun, t: float) -> None:
            """Inject the panel's power state into the board."""
            run.board.inject(POWER_TOPIC, "1" if on else "0")

        return apply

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

    def events(self, a: float, b: float) -> list[float]:
        """Return the times of the ``schedule`` journal events between ``a`` and ``b``."""
        return [x.ts for x in self.alarms if x.code == JOURNAL_CODE and a <= x.ts < b]


@dataclass
class SchedulePowerNight(TimeSchedule):
    """A scheduled night power-off with a wall on in the middle of it."""

    name: str = "schedule_power_night"
    window_s: float = 6 * HOUR
    off_after_s: float = 20 * 60.0
    off_for_s: float = 3 * HOUR
    wall_after_s: float = 30 * 60.0
    verified_at: float | None = None
    wall_on_at: float | None = None

    def plan(self, run: FullRun) -> None:
        """Schedule the power-off and the power-on, and watch for ovenbird's verified off."""
        self.at(0.0, self._configure(self._entries))
        run.on_cycle.append(lambda t: self._watch(run, t))
        self.at(self.window_s - 2 * TICK_S, self._configure(None))

    def _entries(self, run: FullRun) -> dict[str, Any]:
        """Return the settings with the two power entries."""
        return {
            "control_schedule_enabled": True,
            "control_schedule_power": True,
            "control_schedule_entries": [
                self._entry(run, 1, self.off_after_s, "pump_power", 0),
                self._entry(run, 2, self.off_after_s + self.off_for_s, "pump_power", 1),
            ],
        }

    def _watch(self, run: FullRun, t: float) -> None:
        """Once ovenbird's off is verified, switch the pump on at the wall a while later."""
        if self.verified_at is not None or not self.begun or self.done:
            return
        state = run.system.loop.state
        if not state.power_verified or state.power_owner is None:
            return
        self.verified_at = t
        self.wall_on_at = t + self.wall_after_s
        self.at(t - self.start + self.wall_after_s, self._wall(True))

    def checks(self, run: FullRun) -> list[Check]:
        """Check the scheduled off, the wall override until the scheduled on, and the end."""
        off_at = self.marks.get("entry_1")
        on_at = self.marks.get("entry_2")
        wall = self.wall_on_at
        if off_at is None or on_at is None or wall is None or self.verified_at is None:
            return [verdict("ovenbird switched the pump off for the schedule", False, "never")]
        offs = self.power_sent("0", self.start, self.end)
        owners = {d.state.get("power_owner") for d in self.between(off_at, wall)}
        held = self.between(wall + SLACK_S, on_at)
        lost = [d for d in held if not d.state.get("power_wall_override")]
        after = self.between(on_at + SLACK_S, self.end)
        still = [d for d in after if d.state.get("power_owner") is not None]
        self.notes.update(
            {
                "scheduled_off": _iso(off_at),
                "verified": _iso(self.verified_at),
                "wall_on": _iso(wall),
                "scheduled_on": _iso(on_at),
                "first_off": _iso(offs[0]) if offs else None,
            }
        )
        return [
            verdict(
                "ovenbird switches the pump off at the scheduled time, for the schedule",
                bool(offs)
                and off_at - TICK_S <= offs[0] <= off_at + 3 * TICK_S
                and owners >= {"schedule"},
                f"first off {self.notes['first_off']}, owners {sorted(map(str, owners))}",
            ),
            verdict(
                "the wall override holds until the scheduled off period ends",
                bool(held) and not lost,
                f"{len(held)} decisions, {len(lost)} without the override",
            ),
            verdict(
                "ovenbird does not ask the pump off again during the wall override",
                not self.power_sent("0", wall, on_at),
                f"{self.power_sent('0', wall, on_at)}",
            ),
            verdict(
                "ovenbird never switches the pump on itself after the wall on",
                not self.power_sent("1", wall, self.end),
                f"{self.power_sent('1', wall, self.end)}",
            ),
            verdict(
                "the episode ends with the scheduled on",
                bool(after) and not still,
                f"{len(after)} decisions, {len(still)} still with an owner",
            ),
        ]


@dataclass
class ScheduleRestart(TimeSchedule):
    """ovenbird restarts in the middle of a scheduled setback."""

    name: str = "schedule_restart"
    window_s: float = 4 * HOUR
    setback_after_s: float = 10 * 60.0
    comfort_after_s: float = 3 * HOUR
    restart_after_s: float = HOUR
    down_s: float = 300.0

    def plan(self, run: FullRun) -> None:
        """Schedule the setback and the comfort, then stop and start the service."""
        self.at(0.0, self._configure(self._entries))
        self.at(self.restart_after_s, self._stop)
        self.at(self.restart_after_s + self.down_s, self._start)
        self.at(self.window_s - 2 * TICK_S, self._configure(None))

    def _entries(self, run: FullRun) -> dict[str, Any]:
        """Return the settings with the setback and the comfort entry."""
        return {
            "control_schedule_enabled": True,
            "control_schedule_setback_k": SETBACK_K,
            "control_schedule_entries": [
                self._entry(run, 1, self.setback_after_s, "room_setback", None),
                self._entry(run, 2, self.comfort_after_s, "room_comfort", None),
            ],
        }

    def _control(self, a: float, b: float) -> list[Any]:
        """Return the controlling decisions between ``a`` and ``b`` (refusals skip the schedule)."""
        return [d for d in self.between(a, b) if d.ladder in CONTROL]

    def _stop(self, run: FullRun, t: float) -> None:
        """Stop the service."""
        self.marks["stopped"] = t
        run.stop_service()

    def _start(self, run: FullRun, t: float) -> None:
        """Start the service again and note whether it restored its state."""
        run.start_service()
        self.marks["started"] = t
        self.notes["restored"] = run.system.loop.restored

    def checks(self, run: FullRun) -> list[Check]:
        """Check the setback before and right after the restart, and comfort at its time.

        Parameters
        ----------
        run
            The run (the comfort target).
        """
        setback_at = self.marks.get("entry_1")
        comfort_at = self.marks.get("entry_2")
        stopped = self.marks.get("stopped")
        started = self.marks.get("started")
        if None in (setback_at, comfort_at, stopped, started):
            return [verdict("the schedule was set and ovenbird restarted", False, "no")]
        assert setback_at is not None
        assert comfort_at is not None
        assert stopped is not None
        assert started is not None
        comfort = run.system.loop.controller.config.comfort_room_c
        lowered = comfort - SETBACK_K

        def setback(d: Any) -> bool:
            """Whether a decision has the setback entry in effect at the lowered target."""
            return (
                d.state.get("schedule_room_entry") == 1
                and abs(float(d.state.get("schedule_room") or 0.0) - lowered) < 1e-6
            )

        before = self._control(setback_at + SLACK_S, stopped)
        after = self._control(started, comfort_at)
        first = after[0] if after else None
        back = self._control(comfort_at + SLACK_S, self.end - 3 * TICK_S)
        restart_events = self.events(stopped, started + 2 * TICK_S)
        self.notes.update(
            {
                "setback": _iso(setback_at),
                "restart": _iso(stopped),
                "comfort": _iso(comfort_at),
                "first_after": None if first is None else _iso(first.ts),
            }
        )
        return [
            verdict(
                f"the setback ({lowered:g} °C) is in effect before the restart",
                bool(before) and all(setback(d) for d in before),
                f"{len(before)} decisions",
            ),
            verdict("the restart restored the state", bool(self.notes.get("restored"))),
            verdict(
                "the first controlling decision after the restart has the setback in effect",
                first is not None and setback(first),
                "none" if first is None else f"{first.state.get('schedule_room')} ({first.reason})",
            ),
            verdict(
                "the setback stays in effect until the comfort entry",
                bool(after) and all(setback(d) for d in after),
                f"{len(after)} decisions",
            ),
            verdict(
                "the restart journals no schedule change",
                not restart_events,
                f"{[_iso(ts) for ts in restart_events]}",
            ),
            verdict(
                "comfort returns at its time",
                bool(back) and all(d.state.get("schedule_room_entry") == 2 for d in back),
                f"{len(back)} decisions",
            ),
            verdict(
                "the setback and the comfort are journalled",
                bool(self.events(setback_at, setback_at + 2 * TICK_S))
                and bool(self.events(comfort_at, comfort_at + 2 * TICK_S)),
                f"{[_iso(ts) for ts in self.events(self.start, self.end)]}",
            ),
        ]
