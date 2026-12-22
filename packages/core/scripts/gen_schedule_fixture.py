"""Regenerate ``ui/src/lib/schedule/fixtures/core-changes.json`` from the Python core.

The UI's schedule engine is tested against the changes the controller's own
:func:`ovenbird_core.control.schedule.changes` reports for the entries in
``ui/src/lib/schedule/fixtures.ts`` (``CORE_ENTRIES``); keep the two lists equal.

Run from the repository root::

    uv run python packages/core/scripts/gen_schedule_fixture.py
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, time, timedelta
from pathlib import Path
from typing import Final

from ovenbird_core.control.schedule import (
    ScheduleAction,
    ScheduleConditions,
    ScheduleConfig,
    ScheduleEntry,
    changes,
)

OUTPUT: Final = (
    Path(__file__).resolve().parents[3] / "ui/src/lib/schedule/fixtures/core-changes.json"
)
WORK: Final = frozenset(range(5))
REST: Final = frozenset({5, 6})
EVERY_DAY: Final = frozenset(range(7))
COMFORT_C: Final = 21.0
SETBACK_K: Final = 2.0
WINDOW_DAYS: Final = 14
STARTS: Final = {
    "dst": "2026-03-26T12:00:00Z",
    "winter": "2026-12-14T21:30:00Z",
    "fall": "2026-10-22T12:00:00Z",
}
ENTRIES: Final = (
    ScheduleEntry(1, WORK, time(6, 30), ScheduleAction.ROOM_COMFORT),
    ScheduleEntry(2, WORK, time(23, 0), ScheduleAction.ROOM_SETBACK),
    ScheduleEntry(3, REST, time(8, 0), ScheduleAction.ROOM_COMFORT),
    ScheduleEntry(4, REST, time(23, 30), ScheduleAction.ROOM_SETBACK),
    ScheduleEntry(5, EVERY_DAY, time(22, 0), ScheduleAction.QUIET, 2),
    ScheduleEntry(6, EVERY_DAY, time(6, 0), ScheduleAction.QUIET, 0),
    ScheduleEntry(7, frozenset({6}), time(2, 30), ScheduleAction.ROOM_TARGET, 17.0),
    ScheduleEntry(
        8,
        EVERY_DAY,
        time(1, 0),
        ScheduleAction.ROOM_TARGET,
        16.0,
        ScheduleConditions(outside_below_c=3),
    ),
    ScheduleEntry(9, EVERY_DAY, time(3, 0), ScheduleAction.PUMP_POWER, 0),
)


def _instant(text: str) -> datetime:
    """Return the UTC instant of an ISO text ending in ``Z``."""
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(UTC)


def _iso(moment: datetime) -> str:
    """Return ``moment`` as UTC ISO text ending in ``Z``."""
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def build() -> dict[str, dict[str, object]]:
    """Return the fixture document: the changes of two weeks from each start."""
    config = ScheduleConfig(
        entries=ENTRIES, timezone="Europe/Amsterdam", setback_k=SETBACK_K, power=True
    )
    document: dict[str, dict[str, object]] = {}
    for name, start in STARTS.items():
        begin = _instant(start)
        found = changes(config, begin, begin + timedelta(days=WINDOW_DAYS))
        document[name] = {
            "from": start,
            "changes": [
                {
                    "slot": change.entry.slot.value,
                    "entry_id": change.entry.id,
                    "action": change.entry.action.value,
                    "value": change.entry.value,
                    "target_c": change.entry.target_c(COMFORT_C, SETBACK_K),
                    "conditional": change.conditional,
                    "at": _iso(change.at),
                }
                for change in found
            ],
        }
    return document


def main() -> None:
    """Write the fixture file."""
    OUTPUT.write_text(json.dumps(build(), indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
