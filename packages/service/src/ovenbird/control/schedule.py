"""The time schedule in the service: status, preview, journal events and the comfort floor.

The controller applies the schedule (:mod:`ovenbird_core.control.schedule`); this module
reads it for the API (``status.schedule`` and ``GET api/v1/control/schedule/preview``),
journals an entry that takes effect (informational ``schedule`` events) and gives the
room-floor alarm the lowest scheduled target of the last hours, so a setback does not
raise ``room_below_floor``.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Final

from ovenbird.clock import iso_z
from ovenbird_core.control import OvenbirdConfig, OvenbirdState
from ovenbird_core.control.record import StateValue
from ovenbird_core.control.schedule import (
    Change,
    ScheduleConfig,
    ScheduleEntry,
    ScheduleSlot,
    changes,
    in_effect,
    local_text,
    lowest_target_c,
)

SCHEDULE_JOURNAL_CODE: Final = "schedule"
FLOOR_GRACE_S: Final = 6 * 3600.0
PREVIEW_DAYS_MAX: Final = 14
NEXT_SEARCH_DAYS: Final = 8


def _met(config: ScheduleConfig, state: OvenbirdState) -> int:
    """Return the latched verdicts that belong to ``config`` (none for another schedule)."""
    return state.schedule_met if state.schedule_sig == config.signature else 0


def _entry_json(entry: ScheduleEntry, comfort_c: float, config: ScheduleConfig) -> dict[str, Any]:
    """Return what an entry sets, for the API."""
    return {
        "slot": entry.slot.value,
        "entry_id": entry.id,
        "action": entry.action.value,
        "value": entry.value,
        "target_c": entry.target_c(comfort_c, config.setback_k),
        "conditional": not entry.conditions.empty,
    }


def _change_json(
    change: Change, now: datetime, comfort_c: float, config: ScheduleConfig
) -> dict[str, Any]:
    """Return a coming change for the API (``at`` UTC, ``local`` the zone's clock).

    Parameters
    ----------
    change
        The change.
    now
        The current time (``local`` names the weekday when it is not today).
    comfort_c
        The comfort target.
    config
        The schedule.
    """
    return {
        "at": iso_z(change.at),
        "local": local_text(change.at, now, config.zone),
        **_entry_json(change.entry, comfort_c, config),
    }


def schedule_status(
    config: OvenbirdConfig,
    state: OvenbirdState,
    latest: dict[str, StateValue] | None,
    now: datetime,
    *,
    power_rule: bool,
) -> dict[str, Any]:
    """Return the API form of the time schedule: what is in effect and the next change.

    Parameters
    ----------
    config
        Controller configuration (its ``schedule``, ``None`` while off).
    state
        Controller state (the latched condition verdicts).
    latest
        Controller state of the latest decision (why a room entry is paused).
    now
        Current wall-clock time.
    power_rule
        The power-off rule lets the schedule switch the pump.

    Returns
    -------
    dict
        ``enabled``, ``power``, ``setback_k``, ``timezone``, ``active`` (one item per slot
        with an entry in effect: ``slot``, ``entry_id``, ``action``, ``value``,
        ``target_c``, ``conditional``, ``since``, ``paused``) and ``next`` (the next
        change, ``null`` within the coming week without one).
    """
    sc = config.schedule
    if sc is None:
        return {
            "enabled": False,
            "power": False,
            "setback_k": None,
            "timezone": None,
            "active": [],
            "next": None,
        }
    comfort = config.comfort_room_c
    met = _met(sc, state)
    paused = (latest or {}).get("schedule_room_paused")
    active = [
        {
            **_entry_json(item.entry, comfort, sc),
            "since": iso_z(item.since),
            "paused": paused if slot is ScheduleSlot.ROOM else None,
        }
        for slot, item in sorted(in_effect(sc, now, met).items(), key=lambda pair: pair[0].value)
    ]
    coming = changes(sc, now, now + timedelta(days=NEXT_SEARCH_DAYS), met)
    return {
        "enabled": True,
        "power": sc.power and power_rule,
        "setback_k": sc.setback_k,
        "timezone": sc.timezone,
        "active": active,
        "next": _change_json(coming[0], now, comfort, sc) if coming else None,
    }


def schedule_preview(
    config: OvenbirdConfig, state: OvenbirdState, now: datetime, days: int
) -> dict[str, Any]:
    """Return the schedule's changes over the coming ``days`` days.

    Parameters
    ----------
    config
        Controller configuration.
    state
        Controller state (which conditional entry is in effect now).
    now
        Start of the preview.
    days
        Length of the preview, 1 to :data:`PREVIEW_DAYS_MAX`.

    Returns
    -------
    dict
        ``from``, ``to``, ``timezone`` and ``changes`` in order (empty while the
        schedule is off): ``at``, ``local``, ``slot``, ``entry_id``, ``action``,
        ``value``, ``target_c``, ``conditional``.
    """
    until = now + timedelta(days=days)
    sc = config.schedule
    found = [] if sc is None else changes(sc, now, until, _met(sc, state))
    return {
        "from": iso_z(now),
        "to": iso_z(until),
        "timezone": None if sc is None else sc.timezone,
        "changes": []
        if sc is None
        else [_change_json(change, now, config.comfort_room_c, sc) for change in found],
    }


def scheduled_floor_c(config: OvenbirdConfig, state: OvenbirdState, now: datetime) -> float | None:
    """Return the lowest scheduled room target below comfort of the last 6 h (``None``: none).

    The room-floor alarm measures from it, so a setback, and the hours the house needs
    to warm up after it, do not count as a room below its floor.
    """
    sc = config.schedule
    if sc is None:
        return None
    comfort = config.comfort_room_c
    lowest = lowest_target_c(sc, now, FLOOR_GRACE_S, comfort, _met(sc, state))
    return None if lowest is None or lowest >= comfort else lowest


def schedule_entries(latest: dict[str, StateValue] | None) -> dict[str, StateValue]:
    """Return the schedule's entry id per slot recorded in a decision's controller state."""
    if not latest:
        return {}
    return {
        slot.value: latest[key]
        for slot in ScheduleSlot
        if (key := f"schedule_{slot.value}_entry") in latest
    }


def schedule_events(
    config: OvenbirdConfig,
    before: dict[str, StateValue] | None,
    after: dict[str, StateValue],
    now: datetime,
) -> list[tuple[str, dict[str, Any]]]:
    """Return the journal messages of entries that took effect between two decisions.

    Nothing without a previous decision (``before`` is ``None``: the first one after a
    start, which resumes the schedule's state without a change) and nothing without a
    schedule; a slot whose entry ended without a successor is reported too.

    Parameters
    ----------
    config
        Controller configuration.
    before, after
        The entry id per slot of the previous and of this decision
        (:func:`schedule_entries`).
    now
        Time of this decision.

    Returns
    -------
    list
        ``(message, detail)`` per slot that changed.
    """
    sc = config.schedule
    if sc is None or before is None:
        return []
    old, new = before, after
    entries = {entry.id: entry for entry in sc.entries}
    events: list[tuple[str, dict[str, Any]]] = []
    for slot in ScheduleSlot:
        was, now_id = old.get(slot.value), new.get(slot.value)
        if was == now_id:
            continue
        entry = entries.get(now_id) if isinstance(now_id, int) else None
        if entry is None:
            message = f"schedule: no {slot.value} entry in effect any more"
            detail: dict[str, Any] = {"slot": slot.value, "entry_id": None}
        else:
            described = entry.describe(config.comfort_room_c, sc.setback_k)
            message = (
                f"schedule: {described} from {local_text(now, now, sc.zone)} ({entry.label()})"
            )
            detail = _entry_json(entry, config.comfort_room_c, sc)
        events.append((message, detail))
    return events
