from __future__ import annotations

from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

from ovenbird_core import Instant
from ovenbird_core.control.schedule import (
    CONDITION_HYSTERESIS_K,
    ScheduleAction,
    ScheduleConditions,
    ScheduleConfig,
    ScheduleEntry,
    ScheduleSlot,
    advance,
    changes,
    days_text,
    in_effect,
    latest,
    local_text,
    lowest_target_c,
    occurrence,
    occurrences,
    recheck_due,
)

ZONE = "Europe/Amsterdam"
AMS = ZoneInfo(ZONE)
WEEKDAYS = frozenset(range(5))
DAILY = frozenset(range(7))


def local(year: int, month: int, day: int, hour: int, minute: int = 0) -> datetime:
    """Return the UTC instant of an Amsterdam wall time."""
    return datetime(year, month, day, hour, minute, tzinfo=AMS).astimezone(UTC)


def entry(
    id: int,
    at: str,
    action: ScheduleAction,
    value: float | None = None,
    days: frozenset[int] = DAILY,
    **conditions: float,
) -> ScheduleEntry:
    """Return a schedule entry at local ``HH:MM``."""
    return ScheduleEntry(
        id, days, time.fromisoformat(at), action, value, ScheduleConditions(**conditions)
    )


def setback_week() -> ScheduleConfig:
    """Return Mon-Fri 07:00 comfort and 22:30 setback, weekend 08:30 comfort and 23:30 setback."""
    weekend = frozenset({5, 6})
    return ScheduleConfig(
        (
            entry(1, "07:00", ScheduleAction.ROOM_COMFORT, days=WEEKDAYS),
            entry(2, "22:30", ScheduleAction.ROOM_SETBACK, days=WEEKDAYS),
            entry(3, "08:30", ScheduleAction.ROOM_COMFORT, days=weekend),
            entry(4, "23:30", ScheduleAction.ROOM_SETBACK, days=weekend),
        ),
        ZONE,
    )


def room(cfg: ScheduleConfig, at: datetime, met: int = 0) -> int | None:
    """Return the id of the room entry in effect at ``at``."""
    item = in_effect(cfg, at, met).get(ScheduleSlot.ROOM)
    return None if item is None else item.entry.id


def test_the_entry_in_effect_is_the_latest_that_has_occurred() -> None:
    """State-based: the latest occurrence wins, also looking back across days."""
    cfg = setback_week()
    assert room(cfg, local(2026, 12, 14, 6, 59)) == 4
    assert room(cfg, local(2026, 12, 14, 7, 0)) == 1
    assert room(cfg, local(2026, 12, 14, 22, 29)) == 1
    assert room(cfg, local(2026, 12, 14, 22, 30)) == 2
    assert room(cfg, local(2026, 12, 19, 8, 0)) == 2
    assert room(cfg, local(2026, 12, 19, 8, 30)) == 3
    assert room(cfg, local(2026, 12, 21, 3, 0)) == 4


def test_a_single_weekly_entry_is_found_a_week_back() -> None:
    """A Monday-only entry is in effect all week until the next Monday."""
    cfg = ScheduleConfig((entry(1, "12:00", ScheduleAction.QUIET, 2, frozenset({0})),), ZONE)
    at = in_effect(cfg, local(2026, 12, 21, 11, 59))[ScheduleSlot.QUIET]
    assert at.since == local(2026, 12, 14, 12, 0)


def test_no_entry_before_the_first_occurrence_leaves_the_slot_empty() -> None:
    """Without an occurrence in the look-back the slot has no entry."""
    cfg = ScheduleConfig((), ZONE)
    assert in_effect(cfg, local(2026, 12, 14, 12, 0)) == {}


def test_slots_are_independent() -> None:
    """A quiet entry does not end a room entry."""
    cfg = ScheduleConfig(
        (
            entry(1, "22:00", ScheduleAction.ROOM_SETBACK),
            entry(2, "23:00", ScheduleAction.QUIET, 2),
        ),
        ZONE,
    )
    active = in_effect(cfg, local(2026, 12, 14, 23, 30))
    assert active[ScheduleSlot.ROOM].entry.id == 1
    assert active[ScheduleSlot.QUIET].entry.id == 2


def test_a_disabled_entry_and_a_power_entry_without_power_are_ignored() -> None:
    """Disabled entries never apply; pump power needs the power switch."""
    off = ScheduleEntry(2, DAILY, time(23), ScheduleAction.PUMP_POWER, 0)
    disabled = ScheduleEntry(1, DAILY, time(22), ScheduleAction.QUIET, 3, enabled=False)
    cfg = ScheduleConfig((disabled, off), ZONE)
    assert in_effect(cfg, local(2026, 12, 14, 23, 30)) == {}
    powered = ScheduleConfig((disabled, off), ZONE, power=True)
    assert in_effect(powered, local(2026, 12, 14, 23, 30))[ScheduleSlot.POWER].entry.id == 2


def test_spring_forward_fires_a_missing_time_at_the_next_valid_minute() -> None:
    """02:30 does not exist on 29 March 2026 in Amsterdam: it occurs at 03:00 CEST."""
    at = occurrence(datetime(2026, 3, 29).date(), time(2, 30), AMS)
    assert at == datetime(2026, 3, 29, 1, 0, tzinfo=UTC)
    assert at.astimezone(AMS).strftime("%H:%M") == "03:00"


def test_fall_back_fires_a_repeated_time_once() -> None:
    """02:30 exists twice on 25 October 2026: it occurs at its first instance only."""
    cfg = ScheduleConfig((entry(1, "02:30", ScheduleAction.QUIET, 1),), ZONE)
    start = datetime(2026, 10, 24, 22, 0, tzinfo=UTC)
    found = list(occurrences(cfg.entries[0], start, start + timedelta(hours=6), AMS))
    assert found == [datetime(2026, 10, 25, 0, 30, tzinfo=UTC)]
    second = datetime(2026, 10, 25, 1, 45, tzinfo=UTC)
    assert latest(cfg.entries[0], second, AMS) == datetime(2026, 10, 25, 0, 30, tzinfo=UTC)


def test_a_week_with_a_dst_change_keeps_local_times() -> None:
    """Across the change the setback stays at 22:30 local, an hour later in UTC."""
    cfg = setback_week()
    start = local(2026, 10, 22, 12, 0)
    setbacks = [
        c.at.astimezone(AMS).strftime("%a %H:%M")
        for c in changes(cfg, start, start + timedelta(days=7))
        if c.entry.action is ScheduleAction.ROOM_SETBACK
    ]
    assert setbacks == [
        "Thu 22:30",
        "Fri 22:30",
        "Sat 23:30",
        "Sun 23:30",
        "Mon 22:30",
        "Tue 22:30",
        "Wed 22:30",
    ]
    before = local(2026, 10, 23, 22, 30)
    after = local(2026, 10, 26, 22, 30)
    assert before.hour == 20
    assert after.hour == 21


def test_two_entries_at_one_instant_take_the_later_clock_time() -> None:
    """On the spring-forward day 02:30 and 03:00 both occur at 03:00: the 03:00 one wins."""
    cfg = ScheduleConfig(
        (
            entry(2, "03:00", ScheduleAction.QUIET, 1),
            entry(1, "02:30", ScheduleAction.QUIET, 3),
        ),
        ZONE,
    )
    at = in_effect(cfg, datetime(2026, 3, 29, 1, 5, tzinfo=UTC))[ScheduleSlot.QUIET]
    assert at.entry.id == 2


def test_conditions_with_hysteresis() -> None:
    """A condition holds strictly at first and within the hysteresis once it held."""
    cond = ScheduleConditions(outside_above_c=5.0, room_below_c=21.0)
    assert cond.met(5.2, 20.0, held=False) is True
    assert cond.met(5.0, 20.0, held=False) is False
    assert cond.met(5.0 - CONDITION_HYSTERESIS_K + 0.1, 20.0, held=True) is True
    assert cond.met(4.0, 20.0, held=True) is False
    assert cond.met(None, 20.0, held=True) is None
    assert cond.text() == "outside above 5 °C and room below 21 °C"
    with pytest.raises(ValueError, match="above"):
        ScheduleConditions(outside_above_c=5.0, outside_below_c=4.0)


def test_a_skipped_entry_falls_back_to_the_one_before() -> None:
    """An entry whose condition failed is skipped: the previous entry stays in effect."""
    cfg = ScheduleConfig(
        (
            entry(1, "07:00", ScheduleAction.ROOM_COMFORT),
            entry(2, "22:00", ScheduleAction.ROOM_SETBACK, outside_above_c=5.0),
        ),
        ZONE,
    )
    at = local(2026, 12, 14, 23, 0)
    assert room(cfg, at, met=0) == 1
    assert room(cfg, at, met=0b10) == 2


def test_conditions_are_latched_and_rechecked() -> None:
    """Checked when an entry takes effect and at most every recheck_s."""
    cfg = ScheduleConfig(
        (
            entry(1, "07:00", ScheduleAction.ROOM_COMFORT),
            entry(2, "22:00", ScheduleAction.ROOM_SETBACK, outside_above_c=5.0),
        ),
        ZONE,
        recheck_s=1800.0,
    )
    t0 = local(2026, 12, 14, 21, 0)
    first = advance(
        cfg, met=0, checked_at=None, signature=None, now=Instant(0.0, t0), outside=3.0, room=None
    )
    assert first.checked
    assert first.met == 0
    warm = Instant(600.0, t0 + timedelta(seconds=600))
    kept = advance(
        cfg,
        met=first.met,
        checked_at=first.checked_at,
        signature=first.signature,
        now=warm,
        outside=8.0,
        room=None,
    )
    assert not kept.checked
    assert kept.met == 0
    at_entry = Instant(3600.0, local(2026, 12, 14, 22, 0))
    taken = advance(
        cfg,
        met=kept.met,
        checked_at=kept.checked_at,
        signature=kept.signature,
        now=at_entry,
        outside=8.0,
        room=None,
    )
    assert taken.checked
    assert taken.met == 0b10
    assert taken.entry(ScheduleSlot.ROOM) == cfg.entries[1]
    cold = Instant(3700.0, at_entry.wall + timedelta(seconds=100))
    latched = advance(
        cfg,
        met=taken.met,
        checked_at=taken.checked_at,
        signature=taken.signature,
        now=cold,
        outside=-2.0,
        room=None,
    )
    assert not latched.checked
    assert latched.entry(ScheduleSlot.ROOM) == cfg.entries[1]
    later = Instant(3600.0 + 1800.0, at_entry.wall + timedelta(seconds=1800))
    dropped = advance(
        cfg,
        met=latched.met,
        checked_at=latched.checked_at,
        signature=latched.signature,
        now=later,
        outside=-2.0,
        room=None,
    )
    assert dropped.checked
    assert dropped.entry(ScheduleSlot.ROOM) == cfg.entries[0]


def test_an_unknown_value_keeps_the_verdict_and_a_new_schedule_drops_it() -> None:
    """A missing room value keeps the latched verdict; another signature starts afresh."""
    cfg = ScheduleConfig((entry(1, "22:00", ScheduleAction.QUIET, 2, room_above_c=20.0),), ZONE)
    now = Instant(0.0, local(2026, 12, 14, 23, 0))
    kept = advance(
        cfg, met=1, checked_at=None, signature=cfg.signature, now=now, outside=None, room=None
    )
    assert kept.met == 1
    assert kept.quiet_level == 2
    fresh = advance(cfg, met=1, checked_at=0.0, signature=123, now=now, outside=None, room=None)
    assert fresh.met == 0
    assert fresh.quiet_level is None


def test_recheck_due_when_a_conditional_entry_occurred_since() -> None:
    """A conditional entry passing since the last check makes a check due."""
    cfg = ScheduleConfig((entry(1, "22:00", ScheduleAction.QUIET, 2, outside_below_c=0.0),), ZONE)
    before = local(2026, 12, 14, 21, 58)
    assert not recheck_due(cfg, 0.0, Instant(60.0, before + timedelta(seconds=60)))
    assert recheck_due(cfg, 0.0, Instant(120.0, before + timedelta(seconds=120)))


def test_without_conditions_nothing_is_latched() -> None:
    """An unconditional schedule keeps no verdicts and no check time."""
    cfg = setback_week()
    step = advance(
        cfg,
        met=5,
        checked_at=10.0,
        signature=cfg.signature,
        now=Instant(20.0, local(2026, 12, 14, 23, 0)),
        outside=1.0,
        room=20.0,
    )
    assert (step.met, step.checked_at) == (0, None)
    assert step.entry(ScheduleSlot.ROOM) == cfg.entries[1]


def test_switch_slots() -> None:
    """Switch entries say on or off; a slot without an entry allows its feature."""
    cfg = ScheduleConfig(
        (
            entry(1, "06:00", ScheduleAction.PUMP_POWER, 1),
            entry(2, "23:00", ScheduleAction.PUMP_POWER, 0),
            entry(3, "10:00", ScheduleAction.DAY_SHIFT, 0),
        ),
        ZONE,
        power=True,
    )
    step = advance(
        cfg,
        met=0,
        checked_at=None,
        signature=None,
        now=Instant(0.0, local(2026, 12, 14, 23, 30)),
        outside=None,
        room=None,
    )
    assert step.power_off
    assert not step.allows(ScheduleSlot.DAY_SHIFT)
    assert step.allows(ScheduleSlot.STOVE)
    assert step.switch(ScheduleSlot.STOVE) is None


def test_changes_skip_repeats_and_flag_conditions() -> None:
    """A daily comfort entry while comfort is in effect is no change; conditions are flagged."""
    cfg = ScheduleConfig(
        (
            entry(1, "07:00", ScheduleAction.ROOM_COMFORT),
            entry(2, "12:00", ScheduleAction.ROOM_COMFORT),
            entry(3, "22:00", ScheduleAction.ROOM_SETBACK, outside_above_c=0.0),
        ),
        ZONE,
    )
    start = local(2026, 12, 14, 8, 0)
    found = [(c.entry.id, c.conditional) for c in changes(cfg, start, start + timedelta(days=1))]
    assert found == [(3, True), (1, False)]


def test_lowest_target_looks_back_over_the_window() -> None:
    """The floor follows the lowest scheduled target of the last hours."""
    cfg = setback_week()
    morning = local(2026, 12, 15, 9, 0)
    assert lowest_target_c(cfg, morning, 6 * 3600.0, 21.0) == pytest.approx(19.0)
    assert lowest_target_c(cfg, local(2026, 12, 15, 20, 0), 6 * 3600.0, 21.0) == 21.0


def test_entry_validation() -> None:
    """Values follow the action."""
    with pytest.raises(ValueError, match="no value"):
        ScheduleEntry(1, DAILY, time(7), ScheduleAction.ROOM_COMFORT, 20.0)
    with pytest.raises(ValueError, match="room target"):
        ScheduleEntry(1, DAILY, time(7), ScheduleAction.ROOM_TARGET, 30.0)
    with pytest.raises(ValueError, match="quiet"):
        ScheduleEntry(1, DAILY, time(7), ScheduleAction.QUIET, 1.5)
    with pytest.raises(ValueError, match="0 \\(off\\)"):
        ScheduleEntry(1, DAILY, time(7), ScheduleAction.DAY_SHIFT, 2)
    with pytest.raises(ValueError, match="weekday"):
        ScheduleEntry(1, frozenset(), time(7), ScheduleAction.ROOM_COMFORT)
    with pytest.raises(ValueError, match="unique"):
        ScheduleConfig(
            (
                entry(1, "07:00", ScheduleAction.ROOM_COMFORT),
                entry(1, "08:00", ScheduleAction.ROOM_SETBACK),
            )
        )


def test_texts() -> None:
    """Days, entries and local times read naturally."""
    assert days_text(WEEKDAYS) == "Mon-Fri"
    assert days_text(DAILY) == "daily"
    assert days_text(frozenset({5, 6})) == "Sat, Sun"
    assert days_text(frozenset({0, 2, 3, 4})) == "Mon, Wed-Fri"
    setback = entry(3, "23:00", ScheduleAction.ROOM_SETBACK, days=WEEKDAYS)
    assert setback.label() == "Mon-Fri entry 3"
    assert setback.describe(21.0, 3.0) == "setback 18.0 °C"
    switch = entry(4, "23:00", ScheduleAction.STOVE_DETECTION, 0)
    assert switch.describe(21.0, 3.0) == "wood-stove detection off"
    now = local(2026, 12, 15, 1, 0)
    assert local_text(local(2026, 12, 15, 0, 30), now, AMS) == "00:30"
    assert local_text(local(2026, 12, 14, 23, 0), now, AMS) == "Mon 23:00"
