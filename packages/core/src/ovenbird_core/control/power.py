"""Pump power: the wall panel as the general override and ovenbird's own power-off rule.

**The wall panel** (always on). ``main/Heatpump_State`` 0 that ovenbird did not cause
means the pump was switched off at the panel (or by another controller): the whole
system counts as off. The controller refuses (``pump_off_panel``): no intents of any
kind, the integrator and the wood-stove detection held where they are, and an episode
of ovenbird's that had not switched the pump off yet is dropped. When the pump reports
on again, control resumes; the start ramp applies to the first compressor start as
always.

**The power-off rule** (:class:`PowerConfig`, opt-in per cause). ovenbird asks the pump
off (intent ``pump_power`` 0, HeishaMon ``SetHeatpump``) during a wood-stove episode with
a trusted room at or above the off threshold, while the summer switch is on (the
summer switch needs no room value), or while a ``pump_power`` 0 entry of the time
schedule is in effect (:mod:`ovenbird_core.control.schedule`, with ``schedule``; no room
value either). The thresholds are absolute (off at ``off_c``, on
below ``on_c``) or relative to the room target in effect (comfort plus a manual room
target: off at target + ``off_k``, on below target + ``on_k``). Once ovenbird has
switched the pump off, it asks it on again (intent ``pump_power`` 1) when the episode
or the summer switch ends, when the room drops below the on threshold or loses its
trust, when the cause is no longer configured, or in ``manual`` mode; every switch
waits for its dwell (``min_on_s`` after the pump last came on, ``min_off_s`` after the
pump confirmed ovenbird's off; a configuration change or ``manual`` mode switches on at
once). No switch-off during a defrost or a hot-water run, while the compressor is
inside its minimum-run window (``CyclingConfig.min_run_s``) or while the pump's power
state is unknown. After a restart that reset the summer switch's slow mean, a summer
off stays until the warmed-up mean says that summer is over (or the young mean already
lies below the switch's on threshold).

**Ownership** follows the command adapter (:class:`~ovenbird_core.control.types.PowerCommand`,
``ControlInputs.power_command``). Asking the pump off claims nothing: the off is
ovenbird's only once the adapter has *verified* its own ``SetHeatpump 0`` (the pump read
back 0 after ovenbird published it), recorded as ``power_verified`` in
:class:`~ovenbird_core.control.state.OvenbirdState` (persisted by the service, so after
a restart ovenbird still knows that the off is its own). While the switch-off is in
flight (``sent``) a pump reporting off counts as ovenbird's pending verification; any
other off - before the command went out, while it waits in the queue, during an adapter
hold, after it was refused, dropped or failed - is the panel's. Residual race: a wall
"off" in the same seconds as ovenbird's own published switch-off cannot be told apart
from it and counts as ovenbird's. When the episode ends before the switch-off was
verified, ovenbird drops it without switching anything on (a switch-off still in flight
is awaited first: verified, it is switched on again as usual).

**One owner at a time.** The causes rank schedule, summer, wood stove. A new episode
takes the highest cause that asks the pump off. During an episode the owner passes to a
higher cause as soon as it asks the pump off, and to a lower one that still asks when the
owner's own cause ends, without switching the pump on in between: the off stays
ovenbird's (verified), its minimum off time keeps counting from the first switch-off, a
wall override stays, and the episode ends only when no cause holds it any more (once
ovenbird asks the pump on again, the episode is over: a cause that asks the pump off
then starts a new one after the minimum on time). A
``pump_power`` 1 entry ends only the schedule's own off; it never switches on a pump that
the summer switch, the wood stove or the panel switched off.

**The panel stays in charge.** A wall "on" during ovenbird's own off sets
``power_wall_override``: ovenbird leaves the pump on until that episode ends (the
wood-stove episode or the summer switch is over, or the cause is no longer configured);
the room's threshold or trust no longer matter for it. A wall "off" afterwards is the
panel's off again.

**Modes**. ``shadow`` decides as ``auto`` (the arbiter does not send), so a shadow
decision records "would switch off/on" but never claims the pump's off as its own. In
``off`` mode, a pause (the service runs ``auto`` as ``shadow``) or with the service
stopped no power intent goes out, so a pump ovenbird switched off stays off. A "would
switch off" episode that is handed to a sending mode (shadow to auto, a resume) goes
through the same checks as a new switch-off first (defrost, hot water, the compressor's
minimum run, the minimum on time): until they pass, the note says "not yet" and no
intent goes out. A holding tick repeats a switch-off only after a controlled tick in a
sending mode asked it, and only while the rule still allows its cause: a handed-over
episode is never switched off by a hold.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Final

from ovenbird_core.control.state import OvenbirdState, PowerCause
from ovenbird_core.control.types import (
    CommandIntent,
    IntentKind,
    Mode,
    PowerCommand,
    ReasonCode,
    RoomInput,
)
from ovenbird_core.setting import check_settings, setting

POWER_MAX_DWELL_S: Final = 4 * 3600.0
CAUSE_TEXT: Final = {
    PowerCause.STOVE: "the wood stove",
    PowerCause.SUMMER: "the summer switch",
    PowerCause.SCHEDULE: "the schedule",
}
CAUSE_REASON: Final = {
    PowerCause.STOVE: ReasonCode.STOVE,
    PowerCause.SUMMER: ReasonCode.SUMMER,
    PowerCause.SCHEDULE: ReasonCode.SCHEDULE,
}
PRIORITY: Final = (PowerCause.SCHEDULE, PowerCause.SUMMER, PowerCause.STOVE)


class PowerMode(StrEnum):
    """How the room thresholds of the power-off rule are given."""

    ABSOLUTE = "absolute"
    RELATIVE = "relative"


@dataclass(frozen=True, slots=True)
class PowerConfig:
    """ovenbird's own power-off rule (off unless a cause is switched on).

    The settings are described on the fields; see the module docstring.
    """

    stove: bool = setting(
        False,
        doc="Switch the pump off during a wood-stove episode while the room is above the "
        "off threshold.",
    )
    summer: bool = setting(False, doc="Switch the pump off while the summer switch is on.")
    schedule: bool = setting(
        False,
        doc="Switch the pump off while a ``pump_power`` 0 entry of the schedule is in effect.",
    )
    mode: PowerMode = setting(
        PowerMode.ABSOLUTE,
        doc="``absolute``: fixed room temperatures; ``relative``: kelvin above the room "
        "target in effect.",
    )
    off_c: float = setting(
        23.0,
        ge=15.0,
        le=30.0,
        unit="°C",
        doc="Room temperature at or above which the pump is switched off (absolute mode).",
    )
    on_c: float = setting(
        22.5,
        ge=15.0,
        le=30.0,
        unit="°C",
        doc="Room temperature below which the pump is switched on again (absolute mode).",
    )
    off_k: float = setting(
        2.0,
        ge=0.5,
        le=8.0,
        unit="K",
        doc="Room above the target by at least this much switches the pump off (relative mode).",
    )
    on_k: float = setting(
        1.5,
        ge=0.0,
        le=8.0,
        unit="K",
        doc="Room above the target by less than this switches the pump on again (relative mode).",
    )
    min_off_s: float = setting(
        1200.0,
        ge=0.0,
        le=POWER_MAX_DWELL_S,
        unit="s",
        doc="Shortest time the pump stays off once ovenbird switched it off.",
    )
    min_on_s: float = setting(
        1800.0,
        ge=0.0,
        le=POWER_MAX_DWELL_S,
        unit="s",
        doc="Shortest time the pump stays on before ovenbird switches it off.",
    )

    def __post_init__(self) -> None:
        """Validate the thresholds."""
        object.__setattr__(self, "mode", PowerMode(self.mode))
        check_settings(self)
        if not self.on_c < self.off_c:
            raise ValueError("the power-on temperature must lie below the power-off temperature")
        if not self.on_k < self.off_k:
            raise ValueError("the power-on margin must lie below the power-off margin")

    @property
    def enabled(self) -> bool:
        """Whether any cause may switch the pump off."""
        return self.stove or self.summer or self.schedule

    def allows(self, cause: PowerCause) -> bool:
        """Whether ``cause`` may switch the pump off."""
        match cause:
            case PowerCause.STOVE:
                return self.stove
            case PowerCause.SUMMER:
                return self.summer
            case PowerCause.SCHEDULE:
                return self.schedule

    def thresholds(self, target_c: float) -> tuple[float, float]:
        """Return the off and on room temperatures at the room target ``target_c``."""
        if self.mode is PowerMode.RELATIVE:
            return target_c + self.off_k, target_c + self.on_k
        return self.off_c, self.on_c


class PumpPower(StrEnum):
    """The pump's power as the controller sees it this tick."""

    ON = "on"
    OFF_OVENBIRD = "off_ovenbird"
    OFF_PANEL = "off_panel"
    UNKNOWN = "unknown"


IN_FLIGHT: Final = frozenset({PowerCommand.SENT, PowerCommand.VERIFIED})


def own_off(
    state: OvenbirdState, pump: bool | None, command: PowerCommand = PowerCommand.NONE
) -> bool:
    """Whether the pump is off because ovenbird switched it off.

    Parameters
    ----------
    state
        Controller state after this tick's tracking.
    pump
        The pump reports on (``True``), off (``False``) or nothing fresh (``None``).
    command
        What became of ovenbird's switch-off command (an off while it is in flight
        counts as ovenbird's, pending the adapter's verification).
    """
    if pump is not False or state.power_owner is None or state.power_wall_override:
        return False
    return state.power_verified or (state.power_sent and command in IN_FLIGHT)


def pump_power(
    state: OvenbirdState, pump: bool | None, command: PowerCommand = PowerCommand.NONE
) -> PumpPower:
    """Return the pump's power this tick: on, off by ovenbird, off at the panel, unknown."""
    if pump is None:
        return PumpPower.UNKNOWN
    if pump:
        return PumpPower.ON
    return PumpPower.OFF_OVENBIRD if own_off(state, pump, command) else PumpPower.OFF_PANEL


def _cleared(state: OvenbirdState) -> OvenbirdState:
    """Return ``state`` without a power-off episode (the dwell times kept)."""
    return replace(
        state,
        power_owner=None,
        power_sent=False,
        power_verified=False,
        power_off_seen=False,
        power_wall_override=False,
        power_on_wanted=False,
    )


def track(
    state: OvenbirdState,
    pump: bool | None,
    now: float,
    *,
    command: PowerCommand = PowerCommand.NONE,
    dwell: bool = True,
) -> OvenbirdState:
    """Follow the pump's reported power: verification, the wall override, power-on times.

    Runs on every tick, also while refusing. A verified switch-off makes the episode's
    off ovenbird's (its minimum off time counts from here); a pump that reports off
    while ovenbird's switch-off is neither verified nor in flight is the panel's, and an
    episode of ovenbird's that had not switched the pump off is dropped.

    Parameters
    ----------
    state
        Controller state before this tick's power tracking.
    pump
        The pump reports on (``True``), off (``False``) or nothing fresh (``None``).
    now
        Monotonic time of this tick, in s.
    command
        What became of ovenbird's switch-off command of the episode.
    dwell
        Record when the pump came on (for the minimum on time); off without the
        power-off rule, so the state keeps its defaults.

    Returns
    -------
    OvenbirdState
        The state with the power entries updated.
    """
    owner = state.power_owner
    if (
        owner is not None
        and state.power_sent
        and not state.power_verified
        and not state.power_on_wanted
        and command is PowerCommand.VERIFIED
    ):
        state = replace(state, power_verified=True, power_off_at=now)
    if pump is None:
        return state
    came_on = False
    if owner is not None and pump:
        if state.power_on_wanted:
            state = _cleared(state)
            came_on = True
        elif state.power_verified and not state.power_wall_override:
            state = replace(state, power_wall_override=True)
            came_on = True
    elif owner is not None and not state.power_wall_override:
        if own_off(state, pump, command):
            state = replace(state, power_off_seen=True)
        elif not state.power_verified:
            state = _cleared(state)
    if pump and state.power_panel_off:
        came_on = True
    state = replace(state, power_panel_off=pump_power(state, pump, command) is PumpPower.OFF_PANEL)
    if came_on and dwell:
        state = replace(state, power_on_at=now)
    return state


@dataclass(frozen=True, slots=True)
class PowerStep:
    """The power decision of one tick.

    Parameters
    ----------
    state
        Controller state with the power entries after the decision.
    intent
        The power intent (``None``: none this tick).
    sentence
        What the decision note says about the pump's power (``None``: nothing).
    off_c, on_c
        Room thresholds in effect (``None`` without the rule).
    """

    state: OvenbirdState
    intent: CommandIntent | None = None
    sentence: str | None = None
    off_c: float | None = None
    on_c: float | None = None


@dataclass(frozen=True, slots=True)
class PowerInputs:
    """What the power decision sees on one tick.

    Parameters
    ----------
    pump
        The pump reports on, off or nothing fresh.
    mode
        Operating mode.
    stove
        A wood-stove episode is active.
    summer
        The summer switch is on.
    room
        The trusted room value (fresh and plausible), ``None`` without one.
    target_c
        The room target in effect (comfort plus a manual room target).
    defrost, dhw
        A defrost or a hot-water run is in progress.
    now
        Monotonic time of the tick, in s.
    command
        What became of ovenbird's switch-off command of the episode.
    run_for_s
        How long the compressor has been running, in s (``None``: stopped, or running
        since before ovenbird saw it start).
    min_run_s
        The compressor's minimum-run window (``CyclingConfig.min_run_s``), in s.
    summer_settling
        The summer switch's slow mean is still warming up after a reset (a restart)
        and does not lie below the switch's on threshold: it cannot tell yet that
        summer is over.
    scheduled_off
        A ``pump_power`` 0 entry of the time schedule is in effect.
    """

    pump: bool | None
    mode: Mode
    stove: bool
    summer: bool
    room: RoomInput | None
    target_c: float
    defrost: bool
    dhw: bool
    now: float
    command: PowerCommand = PowerCommand.NONE
    run_for_s: float | None = None
    min_run_s: float = 0.0
    summer_settling: bool = False
    scheduled_off: bool = False


def _wanted_cause(cfg: PowerConfig, seen: PowerInputs, off_c: float) -> PowerCause | None:
    """Return the highest cause that asks the pump off now (``None``: none)."""
    if cfg.schedule and seen.scheduled_off:
        return PowerCause.SCHEDULE
    if cfg.summer and seen.summer:
        return PowerCause.SUMMER
    if cfg.stove and seen.stove and seen.room is not None and seen.room.value >= off_c:
        return PowerCause.STOVE
    return None


@dataclass(frozen=True, slots=True)
class _Ended:
    """Why ovenbird's off episode is over, and whether the pump comes on without waiting."""

    why: str
    at_once: bool = False


def _cause_end(cfg: PowerConfig | None, owner: PowerCause, seen: PowerInputs) -> _Ended | None:
    """Return why the episode's cause is over (``None``: it goes on).

    The rule no longer configured for the cause, the end of the wood-stove episode or
    the end of the summer switch (not while its mean is still settling after a reset).
    These alone end a wall override.
    """
    if cfg is None or not cfg.allows(owner):
        return _Ended("pump power-off is no longer configured", at_once=True)
    if owner is PowerCause.SCHEDULE:
        return None if seen.scheduled_off else _Ended("the schedule's power-off period ended")
    if owner is PowerCause.SUMMER:
        if seen.summer or seen.summer_settling:
            return None
        return _Ended("the summer switch ended")
    if not seen.stove:
        return _Ended("the wood-stove episode ended")
    return None


def _end(
    cfg: PowerConfig | None, owner: PowerCause, seen: PowerInputs, on_c: float
) -> _Ended | None:
    """Return why ovenbird's off episode is over (``None``: it goes on).

    A configuration without the cause and ``manual`` mode switch the pump on at once;
    the other ends wait for the minimum off time.

    Parameters
    ----------
    cfg
        The power-off rule (``None``: switched off since).
    owner
        Cause of the episode.
    seen
        This tick's inputs.
    on_c
        Room temperature below which the pump comes on again.
    """
    ended = _cause_end(cfg, owner, seen)
    if ended is not None:
        return ended
    if seen.mode is Mode.MANUAL:
        return _Ended("manual mode", at_once=True)
    if owner is not PowerCause.STOVE:
        return None
    if seen.room is None:
        return _Ended("the room value is not trusted")
    if seen.room.value < on_c:
        return _Ended(f"the room is {seen.room.value:.1f} °C, below {on_c:.1f} °C")
    return None


def _since(now: float, at: float | None) -> float | None:
    """Return the seconds from ``at`` to ``now`` (``None`` when ``at`` is unknown)."""
    return None if at is None else now - at


def decide(cfg: PowerConfig | None, state: OvenbirdState, seen: PowerInputs) -> PowerStep:
    """Decide the pump's power for one controlled tick (see the module docstring).

    Parameters
    ----------
    cfg
        The power-off rule (``None``: not configured; an episode of ovenbird still
        switches the pump on again).
    state
        Controller state after this tick's tracking.
    seen
        This tick's inputs.

    Returns
    -------
    PowerStep
        The new state, the intent and the note's sentence.
    """
    off_c, on_c = cfg.thresholds(seen.target_c) if cfg is not None else (None, None)
    owner = state.power_owner
    if owner is None:
        if cfg is None or not cfg.enabled or off_c is None:
            return PowerStep(state, off_c=off_c, on_c=on_c)
        return _maybe_off(cfg, state, seen, off_c, on_c)
    return _episode(cfg, state, seen, owner, off_c, on_c)


def _not_yet(cfg: PowerConfig, state: OvenbirdState, seen: PowerInputs) -> str | None:
    """Return why the pump may not be switched off this tick (``None``: it may)."""
    if seen.pump is not True:
        return "its power state is not freshly reported"
    if seen.defrost:
        return "a defrost runs"
    if seen.dhw:
        return "a hot-water run is active"
    ran = seen.run_for_s
    if ran is not None and ran < seen.min_run_s:
        left = (seen.min_run_s - ran) / 60.0
        return (
            f"the compressor started less than {seen.min_run_s / 60:.0f} min ago "
            f"({left:.0f} min left)"
        )
    on_for = _since(seen.now, state.power_on_at)
    if on_for is not None and on_for < cfg.min_on_s:
        left = (cfg.min_on_s - on_for) / 60.0
        return f"it has been on for less than {cfg.min_on_s / 60:.0f} min ({left:.0f} min left)"
    return None


def _maybe_off(
    cfg: PowerConfig, state: OvenbirdState, seen: PowerInputs, off_c: float, on_c: float | None
) -> PowerStep:
    """Start ovenbird's off episode when a cause asks for it and nothing stands in the way.

    Parameters
    ----------
    cfg
        Power-off rule.
    state
        Controller state before this tick.
    seen
        What this tick knows about the pump, the room and the causes.
    off_c, on_c
        Switch-off and switch-on room temperatures in effect, in °C.
    """
    cause = _wanted_cause(cfg, seen, off_c)
    if cause is None or seen.mode is Mode.MANUAL:
        return PowerStep(state, off_c=off_c, on_c=on_c)
    text = CAUSE_TEXT[cause]
    wait = _not_yet(cfg, state, seen)
    if wait is not None:
        sentence = f"Pump power: {text} asks the pump off, but not yet: {wait}"
        return PowerStep(state, sentence=sentence, off_c=off_c, on_c=on_c)
    sending = seen.mode is not Mode.SHADOW
    new = replace(
        _cleared(state),
        power_owner=cause,
        power_sent=sending,
        power_off_at=seen.now,
    )
    verb = "asking the pump off" if sending else "would switch the pump off (shadow)"
    sentence = f"Pump power: {verb} for {text}{_room_clause(cause, seen, off_c)}"
    intent = CommandIntent(IntentKind.PUMP_POWER, 0, CAUSE_REASON[cause])
    return PowerStep(new, intent, sentence, off_c, on_c)


def _room_clause(cause: PowerCause, seen: PowerInputs, threshold: float) -> str:
    """Return the room comparison of a stove switch-off (empty for other causes)."""
    if cause is not PowerCause.STOVE or seen.room is None:
        return ""
    return f" (room {seen.room.value:.1f} °C, at or above {threshold:.1f} °C)"


def _holds(cfg: PowerConfig | None, cause: PowerCause, seen: PowerInputs) -> bool:
    """Whether ``cause`` asks the pump off now, to take over an episode of another cause.

    The schedule and the summer switch while they are on (not while the summer mean is
    only settling), the wood stove while its episode lasts (its own room thresholds then
    decide).
    """
    if cfg is None or not cfg.allows(cause):
        return False
    match cause:
        case PowerCause.SCHEDULE:
            return seen.scheduled_off
        case PowerCause.SUMMER:
            return seen.summer
        case PowerCause.STOVE:
            return seen.stove


def _successor(cfg: PowerConfig | None, owner: PowerCause, seen: PowerInputs) -> PowerCause:
    """Return the episode's owner this tick (see "One owner at a time" in the module docstring).

    A higher cause that asks the pump off takes over; when the owner's own cause has
    ended, a lower one that still asks does; otherwise the owner stays.
    """
    for cause in PRIORITY:
        if cause is owner:
            if _cause_end(cfg, owner, seen) is None:
                return owner
            continue
        if _holds(cfg, cause, seen):
            return cause
    return owner


def _episode(
    cfg: PowerConfig | None,
    state: OvenbirdState,
    seen: PowerInputs,
    owner: PowerCause,
    off_c: float | None,
    on_c: float | None,
) -> PowerStep:
    """Continue ovenbird's off episode: keep the pump off, leave it to the wall, or end it.

    Parameters
    ----------
    cfg
        Power-off rule, ``None`` once it was removed.
    state
        Controller state before this tick.
    seen
        What this tick knows about the pump, the room and the causes.
    owner
        Cause the pump was switched off for.
    off_c, on_c
        Switch-off and switch-on room temperatures in effect, in °C.
    """
    successor = owner if state.power_on_wanted else _successor(cfg, owner, seen)
    if successor is not owner:
        state = replace(state, power_owner=successor)
        owner = successor
    text = CAUSE_TEXT[owner]
    if state.power_wall_override:
        if _cause_end(cfg, owner, seen) is None:
            sentence = (
                f"Pump power: switched on at the panel while off for {text}; ovenbird leaves "
                "it on until that ends"
            )
            return PowerStep(state, sentence=sentence, off_c=off_c, on_c=on_c)
        return PowerStep(_cleared(state), off_c=off_c, on_c=on_c)
    ended = _end(cfg, owner, seen, on_c if on_c is not None else float("inf"))
    if not state.power_sent and seen.mode is not Mode.SHADOW and not state.power_on_wanted:
        wait = None if ended is not None or cfg is None else _not_yet(cfg, state, seen)
        if wait is not None:
            sentence = f"Pump power: {text} asks the pump off, but not yet: {wait}"
            return PowerStep(state, sentence=sentence, off_c=off_c, on_c=on_c)
        state = replace(state, power_sent=True)
    if state.power_sent and not state.power_verified:
        return _asking(state, seen, owner, ended, off_c, on_c)
    if state.power_on_wanted or ended is not None:
        return _switch_on(cfg, state, seen, owner, ended, off_c, on_c)
    if state.power_off_seen:
        sentence = f"Pump power: off by ovenbird for {text}"
    elif state.power_sent:
        sentence = f"Pump power: switched off by ovenbird for {text}"
    else:
        sentence = f"Pump power: would switch the pump off for {text} (shadow)"
    if owner is PowerCause.STOVE and on_c is not None:
        sentence += f"; on again below {on_c:.1f} °C"
    intent = CommandIntent(IntentKind.PUMP_POWER, 0, CAUSE_REASON[owner])
    return PowerStep(state, intent, sentence, off_c, on_c)


ASKING_TEXT: Final = {
    PowerCommand.NONE: "nothing sent yet",
    PowerCommand.QUEUED: "the command waits in the queue",
    PowerCommand.SENT: "sent, waiting for the pump to confirm",
    PowerCommand.VERIFIED: "confirmed",
}


def _asking(
    state: OvenbirdState,
    seen: PowerInputs,
    owner: PowerCause,
    ended: _Ended | None,
    off_c: float | None,
    on_c: float | None,
) -> PowerStep:
    """Keep asking the pump off until the adapter verifies it, or drop the request.

    ovenbird has not switched the pump off yet, so an end of the episode switches
    nothing on: the request is dropped (a switch-off still in flight is awaited first).

    Parameters
    ----------
    state
        Controller state after this tick's tracking.
    seen
        What this tick knows about the pump, the room, the causes and the command.
    owner
        Cause the pump is asked off for.
    ended
        Why the episode ended, ``None`` while it goes on.
    off_c, on_c
        Switch-off and switch-on room temperatures in effect, in °C.
    """
    text = CAUSE_TEXT[owner]
    if ended is not None:
        if seen.command is PowerCommand.SENT:
            sentence = (
                f"Pump power: {ended.why}; the switch-off for {text} is in flight, waiting "
                "for its outcome"
            )
            return PowerStep(state, sentence=sentence, off_c=off_c, on_c=on_c)
        sentence = f"Pump power: no longer asks the pump off for {text} ({ended.why})"
        return PowerStep(_cleared(state), sentence=sentence, off_c=off_c, on_c=on_c)
    sentence = f"Pump power: switching the pump off for {text}: {ASKING_TEXT[seen.command]}"
    if seen.mode is Mode.SHADOW:
        sentence = f"Pump power: would switch the pump off for {text} (shadow); nothing sent"
    intent = CommandIntent(IntentKind.PUMP_POWER, 0, CAUSE_REASON[owner])
    return PowerStep(state, intent, sentence, off_c, on_c)


def _switch_on(
    cfg: PowerConfig | None,
    state: OvenbirdState,
    seen: PowerInputs,
    owner: PowerCause,
    ended: _Ended | None,
    off_c: float | None,
    on_c: float | None,
) -> PowerStep:
    """Ask the pump on again once the episode is over and its minimum off time has passed.

    Parameters
    ----------
    cfg
        Power-off rule, ``None`` once it was removed.
    state
        Controller state before this tick.
    seen
        What this tick knows about the pump, the room and the causes.
    owner
        Cause the pump was switched off for.
    ended
        Why the episode ended, ``None`` when it was already asked on.
    off_c, on_c
        Switch-off and switch-on room temperatures in effect, in °C.
    """
    text = CAUSE_TEXT[owner]
    intent_off = CommandIntent(IntentKind.PUMP_POWER, 0, CAUSE_REASON[owner])
    if not state.power_on_wanted:
        off_for = _since(seen.now, state.power_off_at)
        minimum = cfg.min_off_s if cfg is not None else 0.0
        reason = "the episode ended" if ended is None else ended.why
        at_once = ended is not None and ended.at_once
        if not at_once and off_for is not None and off_for < minimum:
            left = (minimum - off_for) / 60.0
            sentence = (
                f"Pump power: off for {text}; {reason}, on again after the minimum off time "
                f"({left:.0f} min left)"
            )
            return PowerStep(state, intent_off, sentence, off_c, on_c)
        if not state.power_sent:
            sentence = f"Pump power: would switch the pump on again (shadow): {reason}"
            intent = CommandIntent(IntentKind.PUMP_POWER, 1, ReasonCode.PUMP_POWER_ON)
            return PowerStep(_cleared(state), intent, sentence, off_c, on_c)
        state = replace(state, power_on_wanted=True)
        sentence = f"Pump power: switching the pump on again: {reason}"
        if seen.mode is Mode.SHADOW:
            sentence = (
                f"Pump power: would switch the pump on again (shadow): {reason}; it stays off "
                "meanwhile"
            )
    elif seen.mode is Mode.SHADOW:
        sentence = "Pump power: would switch the pump on again (shadow); it stays off meanwhile"
    else:
        sentence = "Pump power: switching the pump on again"
    intent = CommandIntent(IntentKind.PUMP_POWER, 1, ReasonCode.PUMP_POWER_ON)
    return PowerStep(state, intent, sentence, off_c, on_c)


def held_intent(state: OvenbirdState, cfg: PowerConfig | None) -> CommandIntent | None:
    """Return the power intent a holding tick repeats (``None`` outside an episode).

    A switch-on is repeated only after ovenbird's own verified switch-off. A switch-off
    is repeated only after a controlled tick in a sending mode asked it
    (``power_sent``), and only while the rule still allows the episode's cause. A
    "would switch off" episode of shadow or a pause, handed to a sending mode, is never
    switched off by a hold: its first switch-off passes the checks of a controlled
    tick (defrost, hot water, the compressor's minimum run, the minimum on time). Once
    the cause was switched off (or the rule removed) the hold repeats nothing, and the
    next controlled tick switches the pump on at once (or hands the off to another
    cause).

    Parameters
    ----------
    state
        Controller state of the holding tick.
    cfg
        The power-off rule in effect (``None``: not configured).
    """
    owner = state.power_owner
    if owner is None or state.power_wall_override:
        return None
    if state.power_on_wanted:
        if not state.power_verified:
            return None
        return CommandIntent(IntentKind.PUMP_POWER, 1, ReasonCode.PUMP_POWER_ON)
    if not state.power_sent or cfg is None or not cfg.allows(owner):
        return None
    return CommandIntent(IntentKind.PUMP_POWER, 0, CAUSE_REASON[owner])


def target_c(comfort_c: float, shift_k: float | None) -> float:
    """Return the room target in effect: comfort plus a manual room target's shift."""
    return comfort_c + (shift_k or 0.0)
