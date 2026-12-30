"""Full-run drills of the restart memory: an ovenbird restart against the simulated board.

Each drill stops ovenbird and starts it again on the same data directory while the
simulated HeishaMon keeps publishing (on change and in a full dump every 300 s) to a
broker with a retained store. The drills are not part of the golden sweep: they check
the bridge's rule, not a byte stream.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Final

import pytest

from ovenbird_capture.heishamon import DUMP_INTERVAL_S
from ovenbird_harness.faults import (
    HOUR,
    SLACK_S,
    Check,
    OvenbirdRestart,
    Scenario,
    verdict,
)
from ovenbird_harness.fullrun import FullRun
from ovenbird_harness.testing import REFERENCE_START, reference_config

BRIDGED: Final = "from before the restart"
WARMUP_S: Final = 2 * HOUR
CONTROL: Final = frozenset({"schedule_curve_feedback", "curve_only", "rule_plan"})


@dataclass
class Restart(Scenario):
    """ovenbird stops for ``down_s`` and starts again; subclasses act on the board meanwhile."""

    name: str = "restart_memory"
    window_s: float = 1.5 * HOUR
    down_s: float = 120.0

    def plan(self, run: FullRun) -> None:
        """Stop, act while down, start."""
        self.at(0.0, lambda r, t: r.stop_service())
        self.while_down()
        self.at(self.down_s, lambda r, t: r.start_service())

    def while_down(self) -> None:
        """Schedule what happens to the board while ovenbird is down (subclasses)."""

    @property
    def back(self) -> float:
        """When ovenbird is running again."""
        return self.start + self.down_s

    def after_restart(self, within: float) -> list[str]:
        """Return ``ladder/reason`` of each decision in the first ``within`` s after the restart."""
        return [f"{d.ladder}/{d.reason}" for d in self.between(self.back, self.back + within)]

    def bridged(self) -> list[float]:
        """Times of the decisions whose note names values from before the restart."""
        return [d.ts for d in self.decisions if d.ts > self.back and BRIDGED in d.note]


def run_drill[S: Scenario](tmp_path: Path, scenario: S) -> S:
    """Run ``scenario`` after a two-hour warm-up and return it with its decisions."""
    start = REFERENCE_START
    at = start.timestamp() + WARMUP_S
    hours = (WARMUP_S + scenario.window_s + HOUR) / HOUR
    run = FullRun(reference_config(tmp_path, hours))
    scenario.start = at
    scenario.attach(run)
    run.on_cycle.append(lambda t: scenario.before(run, t))
    result = run.run()
    assert result.summary["invariants"]["violations"] == 0, result.summary["invariants"]["first"]
    assert scenario.begun
    return scenario


def first_control(scenario: Restart) -> float | None:
    """Seconds from the restart to the first controlling decision."""
    first = next(
        (d for d in scenario.decisions if d.ts > scenario.back and d.ladder in CONTROL), None
    )
    return None if first is None else first.ts - scenario.back


def failed(scenario: Scenario) -> list[Check]:
    """Return the scenario's failing checks."""
    assert scenario.run is not None
    return [c for c in scenario.checks(scenario.run) if c.status == "fail"]


def bridged_names(note: str) -> str:
    """Return the names the note's restart sentence lists (``""`` without one)."""
    if BRIDGED not in note:
        return ""
    return note.split(BRIDGED)[0].rsplit(". ", 1)[-1]


def test_a_short_restart_is_bridged_and_never_refuses_for_the_mode(tmp_path: Path) -> None:
    """Two minutes down: the retained mode is restored at once, no tick refuses mode_unknown."""
    drill = run_drill(tmp_path, Restart())
    seen = drill.after_restart(DUMP_INTERVAL_S)
    assert seen, "no decision after the restart"
    assert not [s for s in seen if s.endswith("/mode_unknown")], seen
    assert drill.bridged()
    late = first_control(drill)
    assert late is not None
    assert late <= DUMP_INTERVAL_S + SLACK_S


@dataclass
class LongRestart(Restart):
    """ovenbird is down for 15 min: the previous run's values are too old to restore."""

    name: str = "restart_memory_stale"
    down_s: float = 900.0


def test_a_long_restart_restores_nothing_and_waits_for_the_dump(tmp_path: Path) -> None:
    """Past the bound nothing is restored: the mode waits for HeishaMon's next dump."""
    drill = run_drill(tmp_path, LongRestart())
    assert drill.bridged() == []
    late = first_control(drill)
    assert late is not None
    assert late <= DUMP_INTERVAL_S + SLACK_S


@dataclass
class HeishaMonRebootWhileDown(Restart):
    """HeishaMon reboots while ovenbird is down: its uptime is shorter than the values' age."""

    name: str = "restart_memory_reboot"
    down_s: float = 180.0

    def while_down(self) -> None:
        """Take HeishaMon off the broker, publish its will, boot it 60 s before ovenbird returns."""
        self.at(20.0, lambda r, t: r.heishamon_offline())
        self.at(40.0, lambda r, t: r.heishamon_will())
        self.at(self.down_s - 60.0, lambda r, t: r.heishamon_boot())


def test_a_heishamon_reboot_while_down_is_not_bridged(tmp_path: Path) -> None:
    """After a HeishaMon reboot nothing is restored; control resumes with its next dump."""
    drill = run_drill(tmp_path, HeishaMonRebootWhileDown())
    assert drill.bridged() == []
    late = first_control(drill)
    assert late is not None
    assert late <= DUMP_INTERVAL_S + SLACK_S


@dataclass
class ModeChangedWhileDown(Restart):
    """The pump goes to compensation mode while ovenbird is down and back 30 min later."""

    name: str = "restart_memory_mode_changed"
    changed_s: float = 1800.0

    def while_down(self) -> None:
        """Switch the heating mode register to compensation while down, back to Direct later."""

        def compensation(r: FullRun, t: float) -> None:
            """Set the heating mode register to compensation (0)."""
            r.board.inject("register/heating_mode", "0")

        def direct(r: FullRun, t: float) -> None:
            """Set the heating mode register back to direct (1)."""
            r.board.inject("register/heating_mode", "1")

        self.at(30.0, compensation)
        self.at(self.changed_s, direct)

    def checks(self, run: FullRun) -> list[Check]:
        """No decision controls while the pump is in compensation mode."""
        during = self.between(self.back, self.start + self.changed_s)
        controlled = [d for d in during if d.ladder != "refuse"]
        return [
            verdict(
                "no decision controls on the mode from before the restart",
                bool(during) and not controlled,
                f"{len(during)} decisions, {len(controlled)} not refusing",
            )
        ]


def test_a_mode_changed_while_down_is_never_bridged(tmp_path: Path) -> None:
    """The retained mode differs from the previous run's: refuse until it is back to Direct."""
    drill = run_drill(tmp_path, ModeChangedWhileDown())
    assert not failed(drill), failed(drill)
    reasons = {d.reason for d in drill.between(drill.back, drill.start + drill.changed_s)}
    assert reasons <= {"mode_unknown", "mode_mismatch", "heishamon_dead"}
    assert "mode_mismatch" in reasons
    assert not [d.ts for d in drill.decisions if "Heating_Mode" in bridged_names(d.note)]


@pytest.mark.parametrize("down_s", [60.0, 300.0])
def test_the_ovenbird_restart_scenario_bridges_the_mode(tmp_path: Path, down_s: float) -> None:
    """The catalogue's restart scenario passes and never refuses for the mode after the restart."""
    scenario = run_drill(tmp_path, OvenbirdRestart(down_s=down_s, window_s=1.5 * HOUR))
    assert not failed(scenario), failed(scenario)
    after = [d.reason for d in scenario.between(scenario.start + down_s, scenario.end)]
    assert after
    assert "mode_unknown" not in after
