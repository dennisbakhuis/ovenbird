"""The house-curve evaluation: the arm verdict rule, the runs, the warm-up learner, the CLI."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path

import numpy as np
import pytest

from ovenbird_core.control.housecurve import HouseCurveMode
from ovenbird_harness.housecurve_eval import runs
from ovenbird_harness.housecurve_eval.__main__ import main
from ovenbird_harness.housecurve_eval.evaluate import (
    ArmOutcome,
    Cell,
    CellResult,
    Tier,
    arm_verdict,
    wrong,
)
from ovenbird_harness.housecurve_eval.runs import RunSpec, arm_config, error_model
from ovenbird_harness.housecurve_eval.warmup import warmup
from ovenbird_sim.evaluate import plangate

PARAMS: runs.Params = (
    ("c_cycle_k", 1.5),
    ("c_full_k", -0.5),
    ("flow_lpm", 14.5),
    ("g_w", 400.0),
    ("h_w_per_k", 145.0),
    ("k_w_per_k", 285.0),
    ("q_full_w", 4000.0),
    ("sun_w_per_wm2", 3.5),
)
KPIS = ("below_band_kh", "below_kh", "starts_per_day", "elec_kwh_per_day", "writes_per_day")


def rows(shift: Mapping[str, float], seed: int) -> list[dict[str, float]]:
    """Return 24 replica rows with noise, shifted by ``shift`` per KPI."""
    rng = np.random.default_rng(seed)
    base = {"below_band_kh": 0.0, "below_kh": 1.0, "starts_per_day": 2.0}
    base |= {"elec_kwh_per_day": 20.0, "writes_per_day": 10.0, "above_kh": 0.5}
    out = []
    for _ in range(24):
        row = {k: v + 0.02 * float(rng.standard_normal()) for k, v in base.items()}
        row = {k: max(0.0, v + shift.get(k, 0.0)) for k, v in row.items()}
        out.append(row)
    return out


def result(tier: Tier, shift: Mapping[str, float], label: str) -> CellResult:
    """Return a judged synthetic cell."""
    cell = Cell(runs.B, label, "learned", PARAMS, runs.REALISTIC, tier)
    without, with_arm = rows({}, 1), rows(shift, 1)
    verdict = plangate.judge_cell(without, with_arm, label)
    return CellResult(cell, verdict, tuple(without), tuple(with_arm))


def test_the_verdict_rule() -> None:
    """Harmless cells pass; a stress failure fails the arm but not its credible verdict."""
    clean = [result(Tier.CREDIBLE, {}, "a"), result(Tier.CREDIBLE, {}, "b")]
    assert arm_verdict(runs.B, clean).outcome is ArmOutcome.PASSED
    stressed = [*clean, result(Tier.STRESS, {"below_kh": 3.0}, "c")]
    verdict = arm_verdict(runs.B, stressed)
    assert verdict.outcome is ArmOutcome.FAILED
    assert verdict.credible_outcome is ArmOutcome.PASSED
    assert verdict.failing == ("B | c | learned [below]",)
    cold = [*clean, result(Tier.CREDIBLE, {"below_kh": 3.0}, "d")]
    assert arm_verdict(runs.B, cold).credible_outcome is ArmOutcome.FAILED


def test_the_arms_configure_the_controller() -> None:
    """A is the preset; B the house curve on; C adds the lead; D the sun."""
    assert arm_config(RunSpec("cold", 0)).house_curve.mode is HouseCurveMode.OFF
    b = arm_config(RunSpec("cold", 0, runs.B, PARAMS))
    assert b.house_curve.mode is HouseCurveMode.ON
    assert b.house_curve.params() is not None
    assert not b.forecast_lead.enabled
    c = arm_config(RunSpec("cold", 0, runs.C, PARAMS))
    assert c.forecast_lead.enabled
    assert not c.house_curve.use_sun
    assert arm_config(RunSpec("cold", 0, runs.D, PARAMS)).house_curve.use_sun
    limited = arm_config(RunSpec("cold", 0, runs.B, PARAMS, integral_limit_k=3.0))
    assert limited.house_curve.integral_limit_k == 3.0
    assert dict(wrong(PARAMS, "h_w_per_k", 0.7))["h_w_per_k"] == pytest.approx(101.5)


def test_forecast_variants() -> None:
    """Each forecast variant maps to its error model; the replica seeds the draws."""
    spec = RunSpec("mild", 3, runs.C, PARAMS)
    assert error_model(spec).drift_sd_k > 0.0
    assert error_model(RunSpec("mild", 3, runs.C, PARAMS, runs.PERFECT)).drift_sd_k == 0.0
    assert error_model(RunSpec("mild", 3, runs.C, PARAMS, runs.MISSING)).missing
    assert error_model(RunSpec("mild", 3, runs.C, PARAMS, runs.BIASED)).ahead_bias_k == 3.0
    assert error_model(RunSpec("mild", 3, runs.C, PARAMS, runs.OUTAGE)).outage_from_s is not None
    assert error_model(spec).seed != error_model(RunSpec("mild", 4, runs.C, PARAMS)).seed


@pytest.mark.slow
def test_a_run_with_the_lead_reads_the_forecast() -> None:
    """Arm C drives the curve term with the house curve and the forecast-effective outside."""
    row = runs.run_one(RunSpec("cold_front", 0, runs.C, PARAMS))
    assert row["hc_applied_share"] == 1.0
    assert row["lead_fallback_share"] < 0.2
    missing = runs.run_one(RunSpec("cold_front", 0, runs.C, PARAMS, runs.MISSING))
    assert missing["lead_fallback_share"] == 1.0
    baseline = runs.run_one(RunSpec("cold_front", 0))
    assert baseline["hc_applied_share"] == 0.0


@pytest.mark.slow
def test_the_learner_recovers_the_reference_plant() -> None:
    """The service's learner on a simulated 60-day warm-up finds H and K within their bands."""
    found = warmup(0)
    learned = found.learned
    assert learned.credible, learned.reasons
    assert learned.params is not None
    low, high = learned.bands["h"] or (0.0, 0.0)
    assert low <= found.oracle["h_w_per_k"] <= high
    assert learned.params.k_w_per_k == pytest.approx(found.oracle["k_w_per_k"], rel=0.1)
    assert dict(found.params())["h_w_per_k"] == pytest.approx(learned.params.h_w_per_k)


@pytest.mark.slow
def test_the_quick_run_writes_its_outputs(tmp_path: Path) -> None:
    """The smoke run writes the JSON and the tables with a verdict per arm."""
    assert main(["--quick", "--workers", "1", "--out", str(tmp_path)]) == 0
    document = json.loads((tmp_path / "house_curve.json").read_text())
    assert set(document["verdicts"]) == {"B", "C", "noise"}
    assert document["warmups"][0]["params"]["h_w_per_k"] > 0
    assert "## Verdicts" in (tmp_path / "house_curve_tables.md").read_text()
