"""Full runs with the house curve on: right and wrong parameters, a target step."""

from __future__ import annotations

import json
from dataclasses import replace
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest

from ovenbird_harness.fullrun import FullRun
from ovenbird_harness.golden import ADVISE_SETTINGS, attach_drill, drill_config, without_house_curve
from ovenbird_harness.testing import RecordedRun, recorded_run, reference_config

pytestmark = pytest.mark.slow


@pytest.fixture(autouse=True)
def on_unlocked(monkeypatch: pytest.MonkeyPatch) -> None:
    """Unlock mode ``on``, which the release keeps locked after its evaluation."""
    monkeypatch.setattr("ovenbird.config.validation.housecurve.HOUSE_CURVE_ON_LOCKED", False)


APPROVED: dict[str, Any] = dict(ADVISE_SETTINGS) | {"control_house_curve_mode": "on"}
DRILLS: dict[str, dict[str, Any]] = {
    "approved": {},
    "loss_high": {"control_house_curve_h_w_per_k": 350.0 * 1.3},
    "loss_low": {"control_house_curve_h_w_per_k": 350.0 * 0.7},
    "floor_high": {"control_house_curve_k_w_per_k": 700.0 * 1.3},
    "floor_low": {"control_house_curve_k_w_per_k": 700.0 * 0.7},
    "flow_low": {"control_house_curve_flow_lpm": 24.0 * 0.7},
}


def settings(**changes: Any) -> tuple[tuple[str, Any], ...]:
    """Return the approved house curve's settings changed by ``changes``."""
    return tuple((APPROVED | changes).items())


def states(run: RecordedRun) -> list[dict[str, Any]]:
    """Return the controller state of every decision of ``run``."""
    return [json.loads(row.record)["controller_state"] for row in run.decisions]


@pytest.mark.parametrize("drill", list(DRILLS))
def test_on_passes_every_invariant(tmp_path: Path, drill: str) -> None:
    """Right or 30 % wrong parameters: the run passes and the curve stays within ±3 K."""
    config = reference_config(tmp_path, 12.0, settings=settings(**DRILLS[drill]))
    run = recorded_run(config)
    assert run.result.passed, run.result.summary["invariants"]
    applied = [s for s in states(run) if s.get("house_curve_applied")]
    assert len(applied) > 600
    for state in applied:
        assert abs(state["house_curve_c"] - state["house_curve_configured_c"]) <= 3.0 + 1e-6
    by_rule = run.result.summary["invariants"]["by_rule"]
    assert "house_curve_within_deviation" not in by_rule
    assert "integrator_clamp" not in by_rule
    assert max(abs(s["integral_k"]) for s in applied) <= 1.5 + 1e-6


def test_a_target_step_passes_and_is_rate_limited(tmp_path: Path) -> None:
    """The schedule week (room set-backs) passes; the house curve's target moves at 1 K/h."""
    run = FullRun(replace(drill_config(tmp_path, "schedule_week"), settings=settings()))
    rows: list[tuple[float, dict[str, Any]]] = []
    run.on_decision.append(
        lambda row: rows.append((row.ts, json.loads(row.record)["controller_state"]))
    )
    attach_drill(run, "schedule_week")
    result = run.run()
    assert result.passed, result.summary["invariants"]
    seen = [
        (ts, s["house_curve_target_c"], s["house_curve_room_target_c"])
        for ts, s in rows
        if s.get("house_curve_applied")
    ]
    assert any(abs(target - room) > 0.1 for _, target, room in seen)
    for (t0, a, _), (t1, b, _) in pairwise(seen):
        assert abs(b - a) <= (t1 - t0) / 3600.0 + 1e-6


def test_without_house_curve_strips_only_its_parts() -> None:
    """The golden advise comparison drops the house curve's keys, the flow ref and the clause."""
    line = {
        "controller_state": {"integral_k": 1.0, "house_curve_c": 30.0, "house_flow_lpm": 20.0},
        "inputs_used": [{"signal": "main/Pump_Flow"}, {"signal": "main/Outside_Temp"}],
        "terms": [{"name": "curve", "note": "curve at 4.00 °C; house curve would ask 31 °C"}],
    }
    assert without_house_curve(line) == {
        "controller_state": {"integral_k": 1.0},
        "inputs_used": [{"signal": "main/Outside_Temp"}],
        "terms": [{"name": "curve", "note": "curve at 4.00 °C"}],
    }


def test_without_house_curve_drops_the_flow_from_the_restart_clause() -> None:
    """The flow the house curve remembers across a restart is not part of the comparison."""
    note = (
        "Room on target. Heating_Mode, Max_Pump_Duty and Pump_Flow from before the restart "
        "(up to 10 min old; the broker's retained values, unchanged since, HeishaMon not rebooted)."
    )
    expected = (
        "Room on target. Heating_Mode and Max_Pump_Duty from before the restart "
        "(up to 10 min old; the broker's retained values, unchanged since, HeishaMon not rebooted)."
    )
    assert without_house_curve({"note": note}) == {"note": expected}
    assert without_house_curve({"note": expected}) == {"note": expected}
