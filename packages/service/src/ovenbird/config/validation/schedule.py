"""Rules of the time schedule settings (``control_schedule_*``).

Per entry the value must fit the action (``schedule_value``) and a pair of conditions on
one value must leave a band (``schedule_condition``); these come from
:class:`~ovenbird.config.values.ScheduleEntrySetting`. Across the entries:

- ids are unique (``schedule_id_repeated``);
- two enabled entries of one slot never share a time on a common weekday
  (``schedule_clash``: which one wins would only follow from the list order);
- an enabled ``pump_power`` entry needs ``control_schedule_power``
  (``schedule_power_off``), so an entry never sits there looking active while it is
  ignored; switching the schedule off (``control_schedule_enabled``) needs no change;
- a room condition needs a room sensor (``room_signal_required``).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from ovenbird.config.values import Issue
from ovenbird_core.control.schedule import ACTION_SLOT, ScheduleAction

if TYPE_CHECKING:
    from ovenbird.config.settings import Settings

FIELD: Final = "control_schedule_entries"


def schedule_issues(settings: Settings) -> list[Issue]:
    """Return the violated cross-entry rules of the time schedule (none while it is off).

    Parameters
    ----------
    settings
        Field-validated settings.
    """
    if not settings.control_schedule_enabled:
        return []
    entries = settings.control_schedule_entries
    issues: list[Issue] = []
    seen: dict[int, int] = {}
    for index, entry in enumerate(entries):
        if entry.id in seen:
            issues.append(
                Issue(
                    FIELD,
                    "schedule_id_repeated",
                    f"schedule entry id {entry.id} is used twice",
                    {"id": entry.id, "path": str(index)},
                )
            )
        seen.setdefault(entry.id, index)
    enabled = [(index, entry) for index, entry in enumerate(entries) if entry.enabled]
    for position, (index, entry) in enumerate(enabled):
        slot = ACTION_SLOT[ScheduleAction(entry.action)]
        for _, other in enabled[:position]:
            if (
                ACTION_SLOT[ScheduleAction(other.action)] is slot
                and other.time == entry.time
                and set(other.days) & set(entry.days)
            ):
                issues.append(
                    Issue(
                        FIELD,
                        "schedule_clash",
                        f"schedule entries {other.id} and {entry.id} both set the {slot.value} "
                        f"at {entry.time} on a common day",
                        {"id": entry.id, "other": other.id, "path": str(index)},
                    )
                )
                break
        pump = ScheduleAction(entry.action) is ScheduleAction.PUMP_POWER
        if pump and not settings.control_schedule_power:
            issues.append(
                Issue(
                    FIELD,
                    "schedule_power_off",
                    f"schedule entry {entry.id} switches the pump: that needs "
                    "control_schedule_power",
                    {"id": entry.id, "path": str(index)},
                )
            )
        needs_room = entry.room_above_c is not None or entry.room_below_c is not None
        if needs_room and settings.control_room_signal is None:
            issues.append(
                Issue(
                    FIELD,
                    "room_signal_required",
                    f"schedule entry {entry.id} has a room condition: that needs "
                    "control_room_signal",
                )
            )
    return issues
