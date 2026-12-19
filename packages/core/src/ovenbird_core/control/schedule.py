"""Time schedules: weekly entries that set the room target, quiet level, pump power or a switch.

**Entries.** A :class:`ScheduleConfig` holds up to :data:`MAX_ENTRIES` entries. An entry
(:class:`ScheduleEntry`) has an id, weekdays, a local time ``HH:MM`` in the schedule's zone
(``control_timezone``), an action with its value and optional conditions; a disabled entry
is ignored. Every action belongs to one *slot*; the slots are independent:

================== =========== =============================================================
action             slot        value
================== =========== =============================================================
``room_comfort``   ``room``    none: the comfort target (``control_comfort_c``)
``room_setback``   ``room``    none: comfort minus ``setback_k``
``room_target``    ``room``    °C, :data:`ROOM_TARGET_MIN_C` to :data:`ROOM_TARGET_MAX_C`
``quiet``          ``quiet``   quiet level 0 to 3 (0: no scheduled quiet level)
``pump_power``     ``power``   0 off, 1 on (only with ``power``, ``control_schedule_power``)
``stove_detection``  ``stove``   0 off, 1 on: the automatic wood-stove detection
``summer_switch``  ``summer``  0 off, 1 on: the summer switch may act
``day_shift``      ``day_shift`` 0 off, 1 on: the sun day shift may act
================== =========== =============================================================

**State-based.** For every slot the entry *in effect* is the one whose latest occurrence
(looking back up to :data:`LOOKBACK_DAYS` days, so across a week) is the most recent at or
before now. Nothing is triggered on an edge: a restart, a configuration change or a long
outage lands in the state the schedule describes for that moment (unlike HeishaMoNR's
scheduler, which acts once at the minute and remembers ``last_run``). A slot without an
entry in effect leaves its feature as configured.

**Clock.** Times are local to the zone. A time that does not exist on a day (the hour
skipped when daylight saving time starts) occurs at the next valid minute (02:30 becomes
03:00); a time that exists twice (the hour repeated when it ends) occurs once, at its
first instance. Two entries of one slot at the same instant: the one with the later clock
time wins, then the later one in the list.

**Conditions** (:class:`ScheduleConditions`): an entry applies only while each condition
it has holds: outside above or below a temperature (the outside value the heating curve
uses), room above or below a temperature (the trusted room value). An entry whose
conditions do not hold is skipped: the slot falls back to the entry that was in effect
before it (or to no entry). Conditions are **latched**: an entry's verdict is taken when
the entry takes effect (its occurrence passes, or the first tick after a start or a
schedule change) and re-checked at most every ``recheck_s`` (30 min by default), with
:data:`CONDITION_HYSTERESIS_K` of hysteresis once it holds. A value that is unknown at a
check keeps the previous verdict (not met when there is none). Why latched and not
continuous: a room or outside value hovering around the threshold would otherwise flip
the room target (and with it the setpoint), the quiet level or even the pump's power on
every tick; why not latched for good: after a restart the verdict at the entry's time is
gone, and a condition that really changed for hours (a mild night turning frosty) should
be followed. The latched verdicts are part of the controller state
(:attr:`~ovenbird_core.control.state.OvenbirdState.schedule_met`, keyed by the schedule's
signature so an edited schedule starts afresh).
"""

from __future__ import annotations

import zlib
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from enum import StrEnum
from typing import Final
from zoneinfo import ZoneInfo

from ovenbird_core.instant import Instant
from ovenbird_core.setting import check_settings, setting

MAX_ENTRIES: Final = 16
MAX_ENTRY_ID: Final = 99
LOOKBACK_DAYS: Final = 8
CONDITION_HYSTERESIS_K: Final = 0.5
ROOM_TARGET_MIN_C: Final = 10.0
ROOM_TARGET_MAX_C: Final = 25.0
OUTSIDE_MIN_C: Final = -30.0
OUTSIDE_MAX_C: Final = 40.0
ROOM_MIN_C: Final = 5.0
ROOM_MAX_C: Final = 35.0
MAX_QUIET_LEVEL: Final = 3
GAP_SEARCH_MINUTES: Final = 180
WEEKDAYS: Final = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
DAY_NAMES: Final = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


class ScheduleAction(StrEnum):
    """What a schedule entry does (see the module docstring for the values)."""

    ROOM_COMFORT = "room_comfort"
    ROOM_SETBACK = "room_setback"
    ROOM_TARGET = "room_target"
    QUIET = "quiet"
    PUMP_POWER = "pump_power"
    STOVE_DETECTION = "stove_detection"
    SUMMER_SWITCH = "summer_switch"
    DAY_SHIFT = "day_shift"


class ScheduleSlot(StrEnum):
    """What an action sets; every slot has at most one entry in effect."""

    ROOM = "room"
    QUIET = "quiet"
    POWER = "power"
    STOVE = "stove"
    SUMMER = "summer"
    DAY_SHIFT = "day_shift"


ACTION_SLOT: Final = {
    ScheduleAction.ROOM_COMFORT: ScheduleSlot.ROOM,
    ScheduleAction.ROOM_SETBACK: ScheduleSlot.ROOM,
    ScheduleAction.ROOM_TARGET: ScheduleSlot.ROOM,
    ScheduleAction.QUIET: ScheduleSlot.QUIET,
    ScheduleAction.PUMP_POWER: ScheduleSlot.POWER,
    ScheduleAction.STOVE_DETECTION: ScheduleSlot.STOVE,
    ScheduleAction.SUMMER_SWITCH: ScheduleSlot.SUMMER,
    ScheduleAction.DAY_SHIFT: ScheduleSlot.DAY_SHIFT,
}
SWITCHES: Final = frozenset(
    {
        ScheduleAction.PUMP_POWER,
        ScheduleAction.STOVE_DETECTION,
        ScheduleAction.SUMMER_SWITCH,
        ScheduleAction.DAY_SHIFT,
    }
)
SWITCH_TEXT: Final = {
    ScheduleAction.PUMP_POWER: "pump power",
    ScheduleAction.STOVE_DETECTION: "wood-stove detection",
    ScheduleAction.SUMMER_SWITCH: "summer switch",
    ScheduleAction.DAY_SHIFT: "day shift",
}


def _check(condition: bool, message: str) -> None:
    """Raise ``ValueError`` with ``message`` unless ``condition`` holds."""
    if not condition:
        raise ValueError(message)


def _in(value: float | None, low: float, high: float, name: str) -> None:
    """Raise ``ValueError`` unless ``value`` is ``None`` or lies in ``[low, high]``.

    Parameters
    ----------
    value
        The value to check.
    low, high
        The inclusive range.
    name
        What the message calls it.
    """
    _check(value is None or low <= value <= high, f"{name} must lie in {low:g} to {high:g}")


@dataclass(frozen=True, slots=True)
class ScheduleConditions:
    """When a schedule entry applies (every condition it has must hold).

    Parameters
    ----------
    outside_above_c, outside_below_c
        The curve's outside temperature must be above / below this, °C.
    room_above_c, room_below_c
        The trusted room temperature must be above / below this, °C.
    """

    outside_above_c: float | None = None
    outside_below_c: float | None = None
    room_above_c: float | None = None
    room_below_c: float | None = None

    def __post_init__(self) -> None:
        """Validate the ranges and that a band is not empty."""
        _in(self.outside_above_c, OUTSIDE_MIN_C, OUTSIDE_MAX_C, "outside_above_c")
        _in(self.outside_below_c, OUTSIDE_MIN_C, OUTSIDE_MAX_C, "outside_below_c")
        _in(self.room_above_c, ROOM_MIN_C, ROOM_MAX_C, "room_above_c")
        _in(self.room_below_c, ROOM_MIN_C, ROOM_MAX_C, "room_below_c")
        for low, high in (
            (self.outside_above_c, self.outside_below_c),
            (self.room_above_c, self.room_below_c),
        ):
            _check(
                low is None or high is None or low < high,
                "an 'above' condition must lie below the 'below' condition of the same value",
            )

    @property
    def empty(self) -> bool:
        """Whether the entry has no condition."""
        return all(
            item is None
            for item in (
                self.outside_above_c,
                self.outside_below_c,
                self.room_above_c,
                self.room_below_c,
            )
        )

    @property
    def needs_room(self) -> bool:
        """Whether a condition reads the room temperature."""
        return self.room_above_c is not None or self.room_below_c is not None

    def met(self, outside: float | None, room: float | None, held: bool) -> bool | None:
        """Return whether every condition holds (``None`` when a needed value is unknown).

        Parameters
        ----------
        outside
            The outside temperature, °C (``None``: unknown).
        room
            The trusted room temperature, °C (``None``: unknown).
        held
            The conditions held at the previous check: each limit is relaxed by
            :data:`CONDITION_HYSTERESIS_K`.
        """
        slack = CONDITION_HYSTERESIS_K if held else 0.0
        checks = (
            (outside, self.outside_above_c, 1.0),
            (outside, self.outside_below_c, -1.0),
            (room, self.room_above_c, 1.0),
            (room, self.room_below_c, -1.0),
        )
        verdict = True
        for value, limit, sign in checks:
            if limit is None:
                continue
            if value is None:
                return None
            if not sign * (value - limit) > -slack:
                verdict = False
        return verdict

    def text(self) -> str:
        """Return the conditions as a clause (``outside above 5 °C and room below 20 °C``)."""
        parts = []
        for name, value, word in (
            ("outside", self.outside_above_c, "above"),
            ("outside", self.outside_below_c, "below"),
            ("room", self.room_above_c, "above"),
            ("room", self.room_below_c, "below"),
        ):
            if value is not None:
                parts.append(f"{name} {word} {value:g} °C")
        return " and ".join(parts)


def days_text(days: frozenset[int]) -> str:
    """Return weekdays as text: ``daily``, ``Mon-Fri``, ``Sat, Sun``."""
    ordered = sorted(days)
    if len(ordered) == len(WEEKDAYS):
        return "daily"
    runs: list[list[int]] = []
    for day in ordered:
        if runs and day == runs[-1][-1] + 1:
            runs[-1].append(day)
        else:
            runs.append([day])
    parts = []
    for run in runs:
        if len(run) >= 3:
            parts.append(f"{DAY_NAMES[run[0]]}-{DAY_NAMES[run[-1]]}")
        else:
            parts.extend(DAY_NAMES[day] for day in run)
    return ", ".join(parts)


@dataclass(frozen=True, slots=True)
class ScheduleEntry:
    """One weekly schedule entry.

    Parameters
    ----------
    id
        Its id, 1 to :data:`MAX_ENTRY_ID`, unique in the schedule.
    days
        Weekdays it occurs on, 0 (Monday) to 6 (Sunday).
    at
        Local time it takes effect (whole minutes).
    action
        What it does.
    value
        The action's value (see the module docstring); ``None`` for ``room_comfort`` and
        ``room_setback``.
    conditions
        When it applies.
    enabled
        A disabled entry is ignored.
    """

    id: int
    days: frozenset[int]
    at: time
    action: ScheduleAction
    value: float | None = None
    conditions: ScheduleConditions = field(default_factory=ScheduleConditions)
    enabled: bool = True

    def __post_init__(self) -> None:
        """Normalise the action and check the id, days, time and value."""
        object.__setattr__(self, "action", ScheduleAction(self.action))
        object.__setattr__(self, "days", frozenset(self.days))
        _check(1 <= self.id <= MAX_ENTRY_ID, f"an entry id must lie in 1 to {MAX_ENTRY_ID}")
        _check(bool(self.days), "an entry needs at least one weekday")
        _check(all(0 <= day <= 6 for day in self.days), "weekdays are 0 (Monday) to 6 (Sunday)")
        _check(
            self.at.second == 0 and self.at.microsecond == 0 and self.at.tzinfo is None,
            "an entry's time is a local time in whole minutes",
        )
        action, value = self.action, self.value
        if action in (ScheduleAction.ROOM_COMFORT, ScheduleAction.ROOM_SETBACK):
            _check(value is None, f"{action.value} takes no value")
        elif action is ScheduleAction.ROOM_TARGET:
            _check(value is not None, "room_target needs a temperature")
            _in(value, ROOM_TARGET_MIN_C, ROOM_TARGET_MAX_C, "a room target")
        elif action is ScheduleAction.QUIET:
            _check(
                value is not None and value in range(MAX_QUIET_LEVEL + 1),
                f"quiet needs a level 0 to {MAX_QUIET_LEVEL}",
            )
        else:
            _check(value in (0, 1), f"{action.value} needs 0 (off) or 1 (on)")

    @property
    def slot(self) -> ScheduleSlot:
        """The slot the entry sets."""
        return ACTION_SLOT[self.action]

    @property
    def on(self) -> bool:
        """For a switch: whether it switches on."""
        return self.value == 1

    def label(self) -> str:
        """Return how a note names the entry (``Mon-Fri entry 3``)."""
        return f"{days_text(self.days)} entry {self.id}"

    def target_c(self, comfort_c: float, setback_k: float) -> float | None:
        """Return the room target a room entry sets (``None`` for another slot)."""
        match self.action:
            case ScheduleAction.ROOM_COMFORT:
                return comfort_c
            case ScheduleAction.ROOM_SETBACK:
                return comfort_c - setback_k
            case ScheduleAction.ROOM_TARGET:
                return self.value
            case _:
                return None

    def describe(self, comfort_c: float, setback_k: float) -> str:
        """Return what the entry sets (``setback 18.0 °C``, ``quiet level 2``, ``day shift on``)."""
        target = self.target_c(comfort_c, setback_k)
        match self.action:
            case ScheduleAction.ROOM_COMFORT:
                return f"comfort {target:.1f} °C"
            case ScheduleAction.ROOM_SETBACK:
                return f"setback {target:.1f} °C"
            case ScheduleAction.ROOM_TARGET:
                return f"room target {target:.1f} °C"
            case ScheduleAction.QUIET:
                return f"quiet level {int(self.value or 0)}"
            case _:
                return f"{SWITCH_TEXT[self.action]} {'on' if self.on else 'off'}"


@dataclass(frozen=True, slots=True)
class ScheduleConfig:
    """The weekly schedule (off unless configured).

    Parameters
    ----------
    entries
        Up to :data:`MAX_ENTRIES` entries with unique ids.
    timezone
        IANA zone the entries' times are local to (``control_timezone``).
    setback_k, power, recheck_s
        Settings, described on the fields.
    """

    entries: tuple[ScheduleEntry, ...] = ()
    timezone: str = "UTC"
    setback_k: float = setting(
        2.0,
        ge=0.5,
        le=6.0,
        unit="K",
        doc="How far below the comfort target a scheduled setback lowers the room target.",
    )
    power: bool = setting(
        False,
        doc="Let schedule entries switch the pump off and on (``pump_power`` entries).",
    )
    recheck_s: float = setting(
        1800.0,
        ge=300.0,
        le=7200.0,
        unit="s",
        doc="How often the conditions of the schedule's entries are checked again.",
    )

    def __post_init__(self) -> None:
        """Validate the settings, the entries and the zone."""
        check_settings(self)
        object.__setattr__(self, "entries", tuple(self.entries))
        _check(len(self.entries) <= MAX_ENTRIES, f"a schedule holds at most {MAX_ENTRIES} entries")
        ids = [entry.id for entry in self.entries]
        _check(len(ids) == len(set(ids)), "schedule entry ids must be unique")
        ZoneInfo(self.timezone)

    @property
    def zone(self) -> ZoneInfo:
        """The zone the entries' times are local to."""
        return ZoneInfo(self.timezone)

    def usable(self, entry: ScheduleEntry) -> bool:
        """Whether ``entry`` takes part: enabled, and a power entry only with ``power``."""
        return entry.enabled and (entry.slot is not ScheduleSlot.POWER or self.power)

    @property
    def signature(self) -> int:
        """A stable checksum of the entries and the zone (keys the latched verdicts)."""
        text = repr(
            (
                self.timezone,
                [
                    (
                        e.id,
                        sorted(e.days),
                        e.at.isoformat(),
                        e.action.value,
                        e.value,
                        e.conditions,
                        e.enabled,
                    )
                    for e in self.entries
                ],
            )
        )
        return zlib.crc32(text.encode())

    @property
    def conditional(self) -> bool:
        """Whether any usable entry has conditions."""
        return any(self.usable(e) and not e.conditions.empty for e in self.entries)

    @property
    def slots(self) -> frozenset[ScheduleSlot]:
        """The slots that have a usable entry."""
        return frozenset(e.slot for e in self.entries if self.usable(e))


def occurrence(day: date, at: time, zone: ZoneInfo) -> datetime:
    """Return the instant (UTC) of local time ``at`` on ``day`` in ``zone``.

    A local time that does not exist (skipped when daylight saving time starts) occurs at
    the next valid minute; one that exists twice occurs at its first instance.

    Parameters
    ----------
    day
        The local date.
    at
        The local time.
    zone
        The zone.
    """
    naive = datetime.combine(day, at)
    for minute in range(GAP_SEARCH_MINUTES + 1):
        candidate = naive + timedelta(minutes=minute)
        local = candidate.replace(tzinfo=zone)
        if local.astimezone(UTC).astimezone(zone).replace(tzinfo=None) == candidate:
            return local.astimezone(UTC)
    raise ValueError(f"no valid local time near {naive} in {zone}")


def latest(entry: ScheduleEntry, now: datetime, zone: ZoneInfo) -> datetime | None:
    """Return the latest occurrence (UTC) of ``entry`` at or before ``now``.

    Looks back :data:`LOOKBACK_DAYS` local days (``None`` when none lies in them).
    """
    today = now.astimezone(zone).date()
    for back in range(LOOKBACK_DAYS + 1):
        day = today - timedelta(days=back)
        if day.weekday() not in entry.days:
            continue
        at = occurrence(day, entry.at, zone)
        if at <= now:
            return at
    return None


def occurrences(
    entry: ScheduleEntry, start: datetime, end: datetime, zone: ZoneInfo
) -> Iterator[datetime]:
    """Yield the occurrences (UTC) of ``entry`` in ``(start, end]``, in order.

    Parameters
    ----------
    entry
        The entry.
    start, end
        The window (aware).
    zone
        The zone the entry's time is local to.
    """
    day = start.astimezone(zone).date() - timedelta(days=1)
    last = end.astimezone(zone).date() + timedelta(days=1)
    while day <= last:
        if day.weekday() in entry.days:
            at = occurrence(day, entry.at, zone)
            if start < at <= end:
                yield at
        day += timedelta(days=1)


@dataclass(frozen=True, slots=True)
class Active:
    """The entry in effect for one slot.

    Parameters
    ----------
    entry
        The entry.
    since
        Its occurrence (UTC) that is in effect.
    """

    entry: ScheduleEntry
    since: datetime


def _order(entries: tuple[ScheduleEntry, ...]) -> dict[int, int]:
    """Return each entry's position in the list, by id."""
    return {entry.id: index for index, entry in enumerate(entries)}


def _met(cfg: ScheduleConfig, entry: ScheduleEntry, met: int) -> bool:
    """Whether ``entry`` applies under the latched verdicts ``met``."""
    if entry.conditions.empty:
        return True
    return bool(met >> _order(cfg.entries)[entry.id] & 1)


def in_effect(cfg: ScheduleConfig, now: datetime, met: int = 0) -> dict[ScheduleSlot, Active]:
    """Return the entry in effect for every slot that has one at ``now``.

    Parameters
    ----------
    cfg
        The schedule.
    now
        The moment (aware).
    met
        The latched condition verdicts (bit ``i``: entry ``i`` of the list holds).

    Returns
    -------
    dict
        Per slot, the applying entry with the latest occurrence at or before ``now``.
    """
    zone = cfg.zone
    position = _order(cfg.entries)
    best: dict[ScheduleSlot, tuple[tuple[datetime, time, int], Active]] = {}
    for entry in cfg.entries:
        if not cfg.usable(entry) or not _met(cfg, entry, met):
            continue
        at = latest(entry, now, zone)
        if at is None:
            continue
        key = (at, entry.at, position[entry.id])
        held = best.get(entry.slot)
        if held is None or key > held[0]:
            best[entry.slot] = (key, Active(entry, at))
    return {slot: item for slot, (_, item) in best.items()}


def recheck_due(cfg: ScheduleConfig, checked_at: float | None, now: Instant) -> bool:
    """Whether the conditions are due for a check at ``now``.

    Due without a previous check, ``recheck_s`` after it, and as soon as a conditional
    entry has occurred since it (its verdict is taken as it takes effect).

    Parameters
    ----------
    cfg
        The schedule.
    checked_at
        Monotonic time of the previous check (``None``: none).
    now
        The tick.
    """
    if checked_at is None:
        return True
    elapsed = now.monotonic - checked_at
    if elapsed >= cfg.recheck_s:
        return True
    last = now.wall - timedelta(seconds=max(0.0, elapsed))
    zone = cfg.zone
    for entry in cfg.entries:
        if not cfg.usable(entry) or entry.conditions.empty:
            continue
        at = latest(entry, now.wall, zone)
        if at is not None and at > last:
            return True
    return False


def verdicts(cfg: ScheduleConfig, met: int, outside: float | None, room: float | None) -> int:
    """Return the condition verdicts of every conditional entry for this check.

    Parameters
    ----------
    cfg
        The schedule.
    met
        The verdicts of the previous check (an unknown value keeps its entry's verdict).
    outside, room
        The outside and the trusted room temperature, °C (``None``: unknown).
    """
    result = 0
    for index, entry in enumerate(cfg.entries):
        if entry.conditions.empty:
            continue
        held = bool(met >> index & 1)
        verdict = entry.conditions.met(outside, room, held)
        if verdict if verdict is not None else held:
            result |= 1 << index
    return result


@dataclass(frozen=True, slots=True)
class ScheduleStep:
    """The schedule at one tick.

    Parameters
    ----------
    active
        The entry in effect per slot.
    met
        The latched condition verdicts after this tick.
    checked_at
        Monotonic time of the latest condition check (``None``: none needed).
    signature
        The schedule's signature the verdicts belong to.
    checked
        The conditions were checked at this tick.
    """

    active: Mapping[ScheduleSlot, Active]
    met: int = 0
    checked_at: float | None = None
    signature: int | None = None
    checked: bool = False

    def entry(self, slot: ScheduleSlot) -> ScheduleEntry | None:
        """Return the entry in effect for ``slot`` (``None``: none)."""
        item = self.active.get(slot)
        return None if item is None else item.entry

    def switch(self, slot: ScheduleSlot) -> bool | None:
        """Return the scheduled state of a switch slot (``None``: no entry in effect)."""
        entry = self.entry(slot)
        return None if entry is None else entry.on

    def allows(self, slot: ScheduleSlot) -> bool:
        """Whether a switch slot lets its feature act (no entry, or an entry switching on)."""
        return self.switch(slot) is not False

    @property
    def quiet_level(self) -> int | None:
        """The scheduled quiet level (``None``: no quiet entry in effect)."""
        entry = self.entry(ScheduleSlot.QUIET)
        return None if entry is None else int(entry.value or 0)

    @property
    def power_off(self) -> bool:
        """Whether a ``pump_power`` entry asks the pump off."""
        return self.switch(ScheduleSlot.POWER) is False


def advance(
    cfg: ScheduleConfig,
    *,
    met: int,
    checked_at: float | None,
    signature: int | None,
    now: Instant,
    outside: float | None,
    room: float | None,
) -> ScheduleStep:
    """Advance the schedule by one tick: re-check the conditions when due, find what is in effect.

    Parameters
    ----------
    cfg
        The schedule.
    met, checked_at, signature
        The latched verdicts, the time of their check and the signature they belong to
        (another signature: the schedule changed, so they are dropped).
    now
        The tick.
    outside, room
        The outside and the trusted room temperature, °C (``None``: unknown).

    Returns
    -------
    ScheduleStep
        What is in effect and the verdicts to keep.
    """
    current = cfg.signature
    if signature != current:
        met, checked_at = 0, None
    checked = False
    if cfg.conditional and recheck_due(cfg, checked_at, now):
        met = verdicts(cfg, met, outside, room)
        checked_at, checked = now.monotonic, True
    elif not cfg.conditional:
        met, checked_at = 0, None
    return ScheduleStep(in_effect(cfg, now.wall, met), met, checked_at, current, checked)


@dataclass(frozen=True, slots=True)
class Change:
    """A coming change of the schedule.

    Parameters
    ----------
    at
        When it takes effect (UTC).
    entry
        The entry that takes effect.
    conditional
        It applies only if its conditions hold then.
    """

    at: datetime
    entry: ScheduleEntry
    conditional: bool


def _setting(entry: ScheduleEntry | None) -> tuple[str, float | None] | None:
    """Return what an entry sets, to compare two entries of one slot."""
    return None if entry is None else (entry.action.value, entry.value)


def changes(cfg: ScheduleConfig, now: datetime, until: datetime, met: int = 0) -> list[Change]:
    """Return the coming changes in ``(now, until]``, in order.

    An occurrence counts as a change when it sets its slot to something else than the
    entry in effect just before it (a daily comfort entry while comfort is in effect is
    no change); a conditional entry always counts and is assumed to apply.

    Parameters
    ----------
    cfg
        The schedule.
    now
        Start of the window (exclusive).
    until
        End of the window (inclusive).
    met
        The latched verdicts (which entry is in effect at ``now``).
    """
    zone = cfg.zone
    position = _order(cfg.entries)
    current = {slot: item.entry for slot, item in in_effect(cfg, now, met).items()}
    found = sorted(
        (
            (at, entry.at, position[entry.id], entry)
            for entry in cfg.entries
            if cfg.usable(entry)
            for at in occurrences(entry, now, until, zone)
        ),
        key=lambda item: item[:3],
    )
    result = []
    for at, _, _, entry in found:
        conditional = not entry.conditions.empty
        if conditional or _setting(current.get(entry.slot)) != _setting(entry):
            result.append(Change(at, entry, conditional))
        current[entry.slot] = entry
    return result


def lowest_target_c(
    cfg: ScheduleConfig, now: datetime, since_s: float, comfort_c: float, met: int = 0
) -> float | None:
    """Return the lowest scheduled room target in effect during the last ``since_s`` seconds.

    The room entry in effect at the start of the window and every room entry occurring in
    it count (conditional ones as if they applied); ``None`` without a room entry.

    Parameters
    ----------
    cfg
        The schedule.
    now
        The moment (aware).
    since_s
        Length of the window back from ``now``.
    comfort_c
        The comfort target.
    met
        The latched verdicts.
    """
    start = now - timedelta(seconds=since_s)
    entries = [c.entry for c in changes(cfg, start, now, met)]
    first = in_effect(cfg, start, met).get(ScheduleSlot.ROOM)
    if first is not None:
        entries.append(first.entry)
    targets = [
        target
        for entry in entries
        if entry.slot is ScheduleSlot.ROOM
        and (target := entry.target_c(comfort_c, cfg.setback_k)) is not None
    ]
    return min(targets) if targets else None


def local_text(at: datetime, now: datetime, zone: ZoneInfo) -> str:
    """Return ``at`` as a local clock time, with the weekday when it is not on ``now``'s day."""
    local = at.astimezone(zone)
    if local.date() == now.astimezone(zone).date():
        return local.strftime("%H:%M")
    return f"{DAY_NAMES[local.weekday()]} {local.strftime('%H:%M')}"
