"""Bridge the gap after a service restart with the pump values the previous run confirmed.

After a restart the broker replays HeishaMon's retained ``main/*`` topics at once, but
a retained delivery never confirms a value (:mod:`ovenbird_core.store`): its age is
unknown, so it is not fresh. HeishaMon publishes on change and in a full dump every
300 s, so the topics that did not change (``Heating_Mode``, ``Operating_Mode_State``,
``Outside_Temp``, ``Defrosting_State``, ...) stay stale until the next dump and the
controller refuses (``mode_unknown``) or holds (``inputs_missing``) for up to 5 min.

The previous run's last decision recorded every input it used with its age, so the
service knows what HeishaMon last confirmed and when (``T``). A :class:`RestartMemory`
built from that decision lets a replayed value count as confirmed at ``T`` (its real
age ``now - T``, never younger) when all of this holds:

1. the value is the one the previous run used fresh, and since this run started the
   signal had only the retained replay: no live delivery (which takes over, with
   whatever value it brings) and no invalid payload; a replayed value that differs is
   a newer value, so the signal waits for HeishaMon;
2. ``now - T`` is at most :data:`RESTORE_MAX_AGE_S`, twice HeishaMon's freshness limit:
   a restart can miss at most one full dump before the next one confirms the value;
3. HeishaMon is alive, its last ``LWT`` is not ``Offline`` and its uptime is at least
   ``now - T``: it has not rebooted since ``T`` (a reboot, or the 49.7-day wrap of its
   uptime, drops the signal);
4. HeishaMon has not dropped out since this run first saw it alive: after a reconnect
   it does not republish (only its first connect after a boot sends a dump), so a
   change made while it was away could be missing from the broker.

A signal leaves the memory once it is delivered live, invalidated, contradicted or
older than the bound; without signals left the memory ends. Restored values reach the
controller only: it decides on them and the decision is recorded, but the service
writes nothing while any input is restored (every ``send`` of the arbiter becomes a
``skip``, "inputs from before the restart"), so a write waits until HeishaMon has
confirmed all the inputs live. HeishaMon applies a mode command (another writer's
included) at its next 5 s query and publishes the change live, which replaces the
restored value at once.

Known limit: rule 4 only covers what this run sees. A HeishaMon dropout and reconnect,
or a broker restarted from older persistence, between the previous run's last decision
and this run's start leaves no trace in the uptime or the ``LWT``, so a value changed
then can be bridged with the old one until HeishaMon's next dump. Because nothing is
written while a value is restored, that can only colour the recorded decision, never a
command.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from types import MappingProxyType
from typing import Final

from ovenbird_core.catalogue import MAIN_PREFIX
from ovenbird_core.control.record import DecisionRecord, InputRef
from ovenbird_core.control.types import RestoredInput
from ovenbird_core.readings import SignalId, Value
from ovenbird_core.store import HEISHAMON_MAX_AGE_S, SignalView, Snapshot

RESTORE_MAX_AGE_S: Final = 2 * HEISHAMON_MAX_AGE_S
PUMP_SOURCES: Final = frozenset({"heishamon", "actual"})


@dataclass(frozen=True, slots=True)
class Remembered:
    """A value the previous run used fresh.

    Parameters
    ----------
    value
        The value.
    confirmed
        When HeishaMon last confirmed it (wall clock, the decision's time minus the
        recorded age).
    """

    value: Value
    confirmed: datetime


@dataclass(frozen=True, slots=True)
class Bridged:
    """What :meth:`RestartMemory.apply` made of one snapshot.

    Parameters
    ----------
    snapshot
        The snapshot with the restored signals fresh at their real age.
    restored
        The restored signals with their ages.
    memory
        The memory for the next tick (``None`` once nothing is left to restore).
    """

    snapshot: Snapshot
    restored: tuple[RestoredInput, ...]
    memory: RestartMemory | None


def _replayed(view: SignalView) -> bool:
    """Whether ``view`` holds only the retained replay: never confirmed, never invalidated."""
    return view.retained and view.age is None and view.reason is None


def _same(a: Value, b: Value) -> bool:
    """Whether two recorded values are equal (numbers by value, booleans never as numbers)."""
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, int | float) and isinstance(b, int | float):
        return float(a) == float(b)
    return a == b


@dataclass(frozen=True, slots=True)
class RestartMemory:
    """The pump values the previous run confirmed, for the first ticks after a restart.

    Parameters
    ----------
    values
        Remembered value per HeishaMon signal.
    max_age_s
        Oldest confirmation a restored value may have, in s.
    seen_alive
        HeishaMon was alive at a tick of this run.
    """

    values: Mapping[SignalId, Remembered] = field(default_factory=dict)
    max_age_s: float = RESTORE_MAX_AGE_S
    seen_alive: bool = False

    @classmethod
    def from_refs(
        cls, at: datetime, refs: Iterable[InputRef], max_age_s: float = RESTORE_MAX_AGE_S
    ) -> RestartMemory | None:
        """Return the memory of the HeishaMon values a decision at ``at`` used fresh.

        Parameters
        ----------
        at
            Wall-clock time of the decision.
        refs
            Its inputs (``inputs_used``); only fresh ``main/*`` values with a known age
            from HeishaMon or the pump's reported settings count.
        max_age_s
            Oldest confirmation a restored value may have, in s.

        Returns
        -------
        RestartMemory or None
            ``None`` when the decision used no such value.
        """
        values = {
            ref.signal: Remembered(ref.value, at - timedelta(seconds=ref.age))
            for ref in refs
            if ref.fresh
            and ref.age is not None
            and ref.value is not None
            and ref.source in PUMP_SOURCES
            and ref.signal.startswith(MAIN_PREFIX)
        }
        if not values:
            return None
        return cls(MappingProxyType(values), max_age_s)

    @classmethod
    def from_record(
        cls, record: DecisionRecord, max_age_s: float = RESTORE_MAX_AGE_S
    ) -> RestartMemory | None:
        """Return the memory of the previous run's last decision (see :meth:`from_refs`)."""
        return cls.from_refs(record.at.wall, record.inputs_used, max_age_s)

    def apply(self, snapshot: Snapshot) -> Bridged:
        """Restore what the rule allows in ``snapshot`` (see the module docstring).

        Parameters
        ----------
        snapshot
            This tick's snapshot of the store.

        Returns
        -------
        Bridged
            The snapshot to control with, what was restored and the memory left.
        """
        status = snapshot.heishamon
        if not status.alive:
            if self.seen_alive:
                return Bridged(snapshot, (), None)
            return Bridged(snapshot, (), self._unexpired(snapshot))
        usable = status.lwt_online is not False
        uptime = status.uptime_s
        now = snapshot.now.wall
        kept: dict[SignalId, Remembered] = {}
        views = dict(snapshot.signals)
        restored: list[RestoredInput] = []
        for signal, item in self.values.items():
            age = (now - item.confirmed).total_seconds()
            view = snapshot.get(signal)
            if age < 0.0 or age > self.max_age_s or uptime is None or uptime < age:
                continue
            if view is None:
                kept[signal] = item
                continue
            if not _replayed(view) or not _same(view.value, item.value):
                continue
            kept[signal] = item
            if usable:
                views[signal] = replace(view, age=age, fresh=True, max_age=self.max_age_s)
                restored.append(RestoredInput(signal, age))
        bridged = replace(snapshot, signals=MappingProxyType(views)) if restored else snapshot
        memory = replace(self, values=MappingProxyType(kept), seen_alive=True) if kept else None
        return Bridged(bridged, tuple(restored), memory)

    def _unexpired(self, snapshot: Snapshot) -> RestartMemory | None:
        """Return the memory without the signals already past the bound at ``snapshot``."""
        now = snapshot.now.wall
        kept = {
            signal: item
            for signal, item in self.values.items()
            if 0.0 <= (now - item.confirmed).total_seconds() <= self.max_age_s
        }
        return replace(self, values=MappingProxyType(kept)) if kept else None


def restored_clause(restored: Iterable[RestoredInput]) -> str:
    """Return the note's sentence naming the values taken from before the restart.

    Parameters
    ----------
    restored
        The restored signals of the tick.

    Returns
    -------
    str
        ``""`` without restored signals, else e.g. "Heating_Mode and Operating_Mode_State
        from before the restart (up to 6 min old; the broker's retained values, unchanged
        since, HeishaMon not rebooted)."
    """
    items = list(restored)
    if not items:
        return ""
    names = [item.signal.removeprefix(MAIN_PREFIX) for item in items]
    listed = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    oldest = max(item.age_s for item in items)
    minutes = max(1, round(oldest / 60.0))
    span = f"{minutes} min old" if len(items) == 1 else f"up to {minutes} min old"
    return (
        f"{listed} from before the restart ({span}; the broker's retained values, "
        "unchanged since, HeishaMon not rebooted)."
    )
