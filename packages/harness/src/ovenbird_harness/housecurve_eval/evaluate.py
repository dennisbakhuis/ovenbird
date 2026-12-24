"""The house-curve evaluation: cells, paired runs, the three-valued gate and the verdicts.

**Design.** A cell is an arm on one weather scenario with one parameter set and one
forecast; it is simulated on :data:`BASE_REPLICAS` weather replicas, each paired with the
baseline (arm A) on the same replica. The gate is the model-plan evaluation's
(:mod:`ovenbird_sim.evaluate.plangate`): per criterion and cell the expanded percentile
bootstrap interval of the paired difference against its margin gives PASS, FAIL or
INCONCLUSIVE; a cell whose starts criterion is inconclusive after 24 replicas gets the
replicas 24 to 47 once (Pocock level on both looks).

**Tiers.** Credible cells are what an approved candidate meets in normal use: the
learned parameters (and the plant's own, the oracle) on the core weather, with the
realistic and the perfect forecast, and the go-live after a warm shadow. Stress cells are
the robustness list: single wrong parameters (H ±30 %, K ±30 %, c_cycle ±50 %), a
missing, interrupted or biased forecast, and weather the forecast gets wrong.

**Verdict per arm** (fixed before the runs):

- FAIL: a cell (credible or stress) fails a criterion, or a cost criterion fails on the
  mean over the credible cells;
- PASS: no FAIL, every credible cell passes both comfort criteria and the cost criteria
  pass on the mean over the credible cells;
- INCONCLUSIVE otherwise.

The verdict on the credible cells alone and the benefit (``delta above + 2 delta below``
on the credible cells; negative is better) are reported next to it; the benefit does not
decide.
"""

from __future__ import annotations

import json
import math
import os
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field, replace
from enum import StrEnum
from pathlib import Path
from typing import Any, Final

from ovenbird_harness.housecurve_eval import runs
from ovenbird_harness.housecurve_eval import weather as wx
from ovenbird_harness.housecurve_eval.runs import Params, RunSpec
from ovenbird_harness.housecurve_eval.warmup import Warmup, warmup
from ovenbird_sim.evaluate import plangate
from ovenbird_sim.evaluate.plangate import CRITERIA, CellVerdict, Check, Interval, Outcome

BASE_REPLICAS: Final = plangate.BASE_REPLICAS
MAX_REPLICAS: Final = plangate.MAX_REPLICAS
WARMUP_SEEDS: Final = (0, 1, 2)
WRONG: Final[Mapping[str, tuple[str, float]]] = {
    "H x0.7": ("h_w_per_k", 0.7),
    "H x1.3": ("h_w_per_k", 1.3),
    "K x0.7": ("k_w_per_k", 0.7),
    "K x1.3": ("k_w_per_k", 1.3),
    "c_cycle x0.5": ("c_cycle_k", 0.5),
    "c_cycle x1.5": ("c_cycle_k", 1.5),
}
WRONG_SCENARIOS: Final = ("cold", "mild")
FAULT_SCENARIOS: Final = ("cold_front", "mild")
COMFORT: Final = frozenset({"below_band", "below"})


class Tier(StrEnum):
    """Whether a cell is normal use or a robustness check."""

    CREDIBLE = "credible"
    STRESS = "stress"


@dataclass(frozen=True, slots=True)
class Cell:
    """One arm on one scenario with one parameter set and forecast.

    Parameters
    ----------
    arm
        The arm.
    scenario
        Weather scenario (or the go-live drill).
    params_label
        ``learned``, ``oracle`` or a wrong-parameter label.
    params
        The house-curve parameters.
    forecast
        The forecast variant.
    tier
        Credible or stress.
    integral_limit_k
        The house curve's integral limit (``None``: the default).
    """

    arm: str
    scenario: str
    params_label: str
    params: Params
    forecast: str
    tier: Tier
    integral_limit_k: float | None = None

    @property
    def label(self) -> str:
        """``C | cold | learned | realistic``."""
        parts = [self.arm, self.scenario, self.params_label]
        if self.arm in (runs.C, runs.D):
            parts.append(self.forecast)
        if self.integral_limit_k is not None:
            parts.append(f"integral {self.integral_limit_k:g} K")
        return " | ".join(parts)

    def spec(self, replica: int, seed: int) -> RunSpec:
        """Return the run of a replica."""
        return RunSpec(
            self.scenario,
            replica,
            self.arm,
            self.params,
            self.forecast,
            seed,
            self.integral_limit_k,
        )


def wrong(params: Params, name: str, factor: float) -> Params:
    """Return ``params`` with one parameter multiplied by ``factor``."""
    return tuple((k, v * factor if k == name else v) for k, v in params)


def cells(found: Warmup, quick: bool = False) -> list[Cell]:
    """Return every cell of the evaluation (the module docstring's tiers).

    Parameters
    ----------
    found
        The warm-up with the learned and the oracle parameters.
    quick
        Only a few cells (the smoke run of the tests).

    Returns
    -------
    list of Cell
        Calibration (``noise``), B, C and D cells.
    """
    learned, oracle = found.params(), found.oracle_params()
    learned_sun, oracle_sun = found.params(sun=True), found.oracle_params(sun=True)
    cr, st = Tier.CREDIBLE, Tier.STRESS
    real, perfect = runs.REALISTIC, runs.PERFECT
    if quick:
        return [
            Cell(runs.NOISE, "cold", "-", (), real, cr),
            Cell(runs.B, "cold", "learned", learned, real, cr),
            Cell(runs.C, "cold_front", "learned", learned, real, cr),
            Cell(runs.C, "mild", "learned", learned, runs.BIASED, st),
        ]
    out = [Cell(runs.NOISE, s, "-", (), real, cr) for s in wx.CORE]
    for s in wx.CORE:
        out += [
            Cell(runs.B, s, "learned", learned, real, cr),
            Cell(runs.B, s, "oracle", oracle, real, cr),
        ]
    out.append(Cell(runs.B, runs.GO_LIVE, "learned", learned, real, cr))
    for s in wx.CORE:
        out += [
            Cell(runs.C, s, "learned", learned, real, cr),
            Cell(runs.C, s, "learned", learned, perfect, cr),
        ]
    out.append(Cell(runs.C, runs.GO_LIVE, "learned", learned, real, cr))
    out += [Cell(runs.C, s, "learned", learned, real, st) for s in wx.FORECAST_STRESS]
    for s in FAULT_SCENARIOS:
        out += [
            Cell(runs.C, s, "learned", learned, f, st)
            for f in (runs.MISSING, runs.OUTAGE, runs.BIASED)
        ]
    for arm in (runs.B, runs.C):
        for s in WRONG_SCENARIOS:
            out += [
                Cell(arm, s, label, wrong(learned, name, factor), real, st)
                for label, (name, factor) in WRONG.items()
            ]
    for s in wx.CORE:
        out += [
            Cell(runs.D, s, "learned", learned_sun, real, cr),
            Cell(runs.D, s, "oracle", oracle_sun, real, cr),
        ]
    out += [Cell(runs.D, s, "learned", learned_sun, real, st) for s in wx.FORECAST_STRESS]
    return out


def screening(found: Warmup, limit_k: float) -> list[Cell]:
    """Return the wrong-parameter cells of B and C with another integral limit (screening).

    Parameters
    ----------
    found
        The warm-up.
    limit_k
        The house curve's integral limit to try.
    """
    learned = found.params()
    return [
        Cell(arm, s, label, wrong(learned, name, factor), runs.REALISTIC, Tier.STRESS, limit_k)
        for arm in (runs.B, runs.C)
        for s in WRONG_SCENARIOS
        for label, (name, factor) in WRONG.items()
    ] + [
        Cell(arm, s, "learned", learned, runs.REALISTIC, Tier.CREDIBLE, limit_k)
        for arm in (runs.B, runs.C)
        for s in wx.CORE
    ]


def available_workers() -> int:
    """Return the default number of worker processes (all cores but one)."""
    return max(1, (os.cpu_count() or 2) - 1)


def run_all(
    specs: Iterable[RunSpec],
    workers: int | None = None,
    progress: Callable[[int, int], None] | None = None,
) -> dict[RunSpec, dict[str, float]]:
    """Run every distinct spec once, in parallel, and return the KPIs by spec."""
    unique = list(dict.fromkeys(specs))
    count = workers if workers is not None else available_workers()
    results: dict[RunSpec, dict[str, float]] = {}
    if count <= 1 or len(unique) <= 1:
        for done, spec in enumerate(unique, start=1):
            results[spec] = runs.run_one(spec)
            if progress is not None:
                progress(done, len(unique))
        return results
    with ProcessPoolExecutor(max_workers=count) as pool:
        for done, (spec, row) in enumerate(
            zip(unique, pool.map(runs.run_one, unique, chunksize=2), strict=True), start=1
        ):
            results[spec] = row
            if progress is not None:
                progress(done, len(unique))
    return results


@dataclass(frozen=True, slots=True)
class CellResult:
    """The gate's checks of a cell and its rows.

    Parameters
    ----------
    cell
        The cell.
    verdict
        One check per criterion.
    without, with_arm
        The rows per replica, paired by position.
    """

    cell: Cell
    verdict: CellVerdict
    without: tuple[Mapping[str, float], ...]
    with_arm: tuple[Mapping[str, float], ...]

    def mean(self, kpi: str, arm: bool = True) -> float:
        """Return the mean of a KPI over the first look's replicas."""
        rows = (self.with_arm if arm else self.without)[:BASE_REPLICAS]
        values = [r[kpi] for r in rows if not math.isnan(r[kpi])]
        return sum(values) / len(values) if values else math.nan

    def diff(self, kpi: str) -> Interval:
        """Return the paired difference of a KPI with its 95 % interval (first look)."""
        criterion = plangate.Criterion(kpi, kpi, 0.0)
        return plangate.bootstrap(
            criterion,
            [r[kpi] for r in self.without[:BASE_REPLICAS]],
            [r[kpi] for r in self.with_arm[:BASE_REPLICAS]],
            label=self.cell.label,
        )


class ArmOutcome(StrEnum):
    """The verdict of an arm."""

    PASSED = "PASS"
    INCONCLUSIVE = "INCONCLUSIVE"
    FAILED = "FAIL"


@dataclass(frozen=True, slots=True)
class ArmVerdict:
    """The verdict of an arm over its cells (rule in the module docstring).

    Parameters
    ----------
    arm
        The arm.
    outcome
        Over every cell.
    credible_outcome
        Over the credible cells only.
    failing, inconclusive
        Cells with a failing check, and credible cells inconclusive on comfort.
    stress_inconclusive
        Stress cells with an inconclusive check (reported only).
    pooled
        Every criterion on the mean over the credible cells.
    benefit
        The benefit on the credible cells.
    """

    arm: str
    outcome: ArmOutcome
    credible_outcome: ArmOutcome
    failing: tuple[str, ...]
    inconclusive: tuple[str, ...]
    stress_inconclusive: tuple[str, ...]
    pooled: tuple[Check, ...]
    benefit: Interval


def _named(result: CellResult, outcome: Outcome, comfort: bool | None = None) -> str:
    """Return ``label [criteria]`` of a cell's checks with an outcome (empty: none)."""
    names = [
        c.criterion
        for c in result.verdict.checks
        if c.outcome is outcome and (comfort is None or (c.criterion in COMFORT) is comfort)
    ]
    return f"{result.cell.label} [{', '.join(names)}]" if names else ""


def _outcome(fail: bool, passed: bool) -> ArmOutcome:
    """Return FAIL, PASS or INCONCLUSIVE."""
    if fail:
        return ArmOutcome.FAILED
    return ArmOutcome.PASSED if passed else ArmOutcome.INCONCLUSIVE


def arm_verdict(arm: str, results: Sequence[CellResult]) -> ArmVerdict:
    """Return the verdict of an arm (module docstring).

    Parameters
    ----------
    arm
        The arm.
    results
        Its cells.

    Returns
    -------
    ArmVerdict
        Over every cell and over the credible ones.
    """
    credible = [r for r in results if r.cell.tier is Tier.CREDIBLE]
    stress = [r for r in results if r.cell.tier is Tier.STRESS]
    pairs = [(list(r.without), list(r.with_arm)) for r in credible]
    pooled = tuple(
        plangate.pooled_check(c, pairs, BASE_REPLICAS, f"{arm} pooled") for c in CRITERIA
    )
    cost_fail = any(k.outcome is Outcome.FAILED and CRITERIA_BY[k.criterion].cost for k in pooled)
    cost_pass = all(k.outcome is Outcome.PASSED for k in pooled if CRITERIA_BY[k.criterion].cost)
    failing_credible = [t for r in credible if (t := _named(r, Outcome.FAILED))]
    failing_stress = [t for r in stress if (t := _named(r, Outcome.FAILED))]
    comfort_open = [t for r in credible if (t := _named(r, Outcome.INCONCLUSIVE, comfort=True))]
    stress_open = [t for r in stress if (t := _named(r, Outcome.INCONCLUSIVE))]
    credible_fail = bool(failing_credible) or cost_fail
    credible_pass = not comfort_open and cost_pass
    return ArmVerdict(
        arm,
        _outcome(credible_fail or bool(failing_stress), credible_pass),
        _outcome(credible_fail, credible_pass),
        tuple(failing_credible + failing_stress),
        tuple(comfort_open),
        tuple(stress_open),
        pooled,
        plangate.benefit(pairs, BASE_REPLICAS, f"{arm} benefit"),
    )


CRITERIA_BY: Final = {c.name: c for c in CRITERIA}


@dataclass(frozen=True, slots=True)
class Options:
    """What to evaluate.

    Parameters
    ----------
    replicas, max_replicas
        Replicas of the first look and after the starts extension.
    seed
        Base seed.
    workers
        Worker processes (``None``: all cores but one).
    quick
        The smoke run.
    screen_limit_k
        Also screen the wrong-parameter cells with this integral limit (``None``: no).
    arms
        Only the cells of these arms (``None``: every arm).
    """

    replicas: int = BASE_REPLICAS
    max_replicas: int = MAX_REPLICAS
    seed: int = 0
    workers: int | None = None
    quick: bool = False
    screen_limit_k: float | None = None
    arms: tuple[str, ...] | None = None


@dataclass(frozen=True, slots=True)
class Evaluation:
    """Everything an evaluation produced.

    Parameters
    ----------
    options
        What was evaluated.
    warmups
        The learner on each warm-up seed (the first one's parameters drive the arms).
    results
        Every cell's checks and rows.
    verdicts
        Per arm.
    runtime_s
        Wall time of the simulations.
    runs_count
        Number of simulations.
    """

    options: Options
    warmups: tuple[Warmup, ...]
    results: tuple[CellResult, ...]
    verdicts: Mapping[str, ArmVerdict]
    runtime_s: float
    runs_count: int
    screened: tuple[CellResult, ...] = field(default=())


def _judge(
    cell: Cell, rows: Mapping[RunSpec, Mapping[str, float]], n: int, seed: int
) -> CellResult:
    """Return the gate's checks of a cell on its first ``n`` replicas.

    Parameters
    ----------
    cell
        The cell.
    rows
        KPI rows of every run so far.
    n
        Replicas to judge.
    seed
        Base seed.
    """
    planned = [cell.spec(r, seed) for r in range(n)]
    with_arm = tuple(rows[s] for s in planned)
    without = tuple(rows[s.baseline] for s in planned)
    verdict = plangate.judge_cell(list(without), list(with_arm), cell.label, BASE_REPLICAS)
    return CellResult(cell, verdict, without, with_arm)


def _simulate(
    chosen: Sequence[Cell],
    options: Options,
    progress: Callable[[int, int], None] | None,
    done: dict[RunSpec, dict[str, float]],
) -> list[CellResult]:
    """Run and judge cells, with the one starts extension.

    Parameters
    ----------
    chosen
        The cells.
    options
        Replicas, seed and workers.
    progress
        Called with ``(done, total)`` runs of each batch.
    done
        KPI rows of the runs so far; the new ones are added.
    """
    first = [s for c in chosen for r in range(options.replicas) for s in (c.spec(r, options.seed),)]
    specs = first + [s.baseline for s in first]
    done |= run_all([s for s in specs if s not in done], options.workers, progress)
    judged = [_judge(c, done, options.replicas, options.seed) for c in chosen]
    extend = [
        c
        for c, r in zip(chosen, judged, strict=True)
        if plangate.wants_extension(r.verdict, options.replicas, options.max_replicas)
    ]
    if extend:
        more = [
            c.spec(r, options.seed)
            for c in extend
            for r in range(options.replicas, options.max_replicas)
        ]
        more += [s.baseline for s in more]
        done |= run_all([s for s in more if s not in done], options.workers, progress)
        again = {c: _judge(c, done, options.max_replicas, options.seed) for c in extend}
        judged = [again.get(r.cell, r) for r in judged]
    return judged


def _wanted(cell: Cell, options: Options) -> bool:
    """Whether the options select the cell's arm."""
    return options.arms is None or cell.arm in options.arms


def evaluate(options: Options, progress: Callable[[int, int], None] | None = None) -> Evaluation:
    """Fit the learner on the warm-ups, then simulate and judge every cell.

    Parameters
    ----------
    options
        What to evaluate.
    progress
        Called with ``(done, total)`` runs of each batch.

    Returns
    -------
    Evaluation
        The warm-ups, every cell's result and the verdict per arm.
    """
    seeds = WARMUP_SEEDS[:1] if options.quick else WARMUP_SEEDS
    with ProcessPoolExecutor(max_workers=len(seeds)) as pool:
        found = tuple(pool.map(warmup, seeds))
    chosen = [c for c in cells(found[0], options.quick) if _wanted(c, options)]
    started = time.perf_counter()
    done: dict[RunSpec, dict[str, float]] = {}
    results = _simulate(chosen, options, progress, done)
    screened: list[CellResult] = []
    if options.screen_limit_k is not None:
        screening_cells = [
            c for c in screening(found[0], options.screen_limit_k) if _wanted(c, options)
        ]
        screened = _simulate(screening_cells, options, progress, done)
    runtime = time.perf_counter() - started
    arms = sorted({c.arm for c in chosen if c.arm != runs.A})
    verdicts = {arm: arm_verdict(arm, [r for r in results if r.cell.arm == arm]) for arm in arms}
    return Evaluation(options, found, tuple(results), verdicts, runtime, len(done), tuple(screened))


def _iv(iv: Interval, digits: int = 2) -> str:
    """Return ``+0.12 [-0.03, +0.27]``."""
    if math.isnan(iv.estimate):
        return "n/a"
    return f"{iv.estimate:+.{digits}f} [{iv.low:+.{digits}f}, {iv.high:+.{digits}f}]"


def _share(iv: Interval) -> str:
    """Return a relative interval in percent."""
    if math.isnan(iv.estimate):
        return "n/a"
    return f"{100 * iv.estimate:+.1f} % [{100 * iv.low:+.1f}, {100 * iv.high:+.1f}]"


def _short(outcome: Outcome) -> str:
    """Return ``P``, ``F`` or ``I``."""
    return {Outcome.PASSED: "P", Outcome.FAILED: "F", Outcome.INCONCLUSIVE: "I"}[outcome]


def cell_table(results: Sequence[CellResult]) -> list[str]:
    """Return one line per cell: the paired differences per day and the gate."""
    lines = [
        "| cell | tier | n | Δ below (Kh/d) | Δ below -0.5 K (Kh/d) | Δ above +0.5 K (Kh/d) | "
        "Δ starts/d | Δ electricity | Δ writes | max below (K) A / arm | gate | "
        "checks | hc dist. (K) | clamp / beyond-measured | lead fallback |",
        "|" + " --- |" * 15,
    ]
    for r in results:
        v = r.verdict
        checks = {c.criterion: c for c in v.checks}
        lines.append(
            f"| {r.cell.label} | {r.cell.tier.value} | {checks['starts'].interval.n} | "
            f"{_iv(checks['below'].interval)} | {_iv(checks['below_band'].interval)} | "
            f"{_iv(r.diff('above_kh'))} | {_iv(checks['starts'].interval)} | "
            f"{_share(checks['elec'].interval)} | {_share(checks['writes'].interval)} | "
            f"{r.mean('max_below_k', False):.2f} / {r.mean('max_below_k'):.2f} | "
            f"{v.outcome.value} | {''.join(_short(c.outcome) for c in v.checks)} | "
            f"{r.mean('hc_distance_mean_k'):+.2f} | "
            f"{r.mean('hc_clamped_share'):.3f} / {r.mean('hc_beyond_measured_share'):.3f} | "
            f"{r.mean('lead_fallback_share'):.2f} |"
        )
    return lines


def baseline_table(results: Sequence[CellResult]) -> list[str]:
    """Return the baseline's mean KPIs per scenario (per day)."""
    lines = [
        "| scenario | below (Kh) | above +0.5 K (Kh) | starts | electricity (kWh) | writes | "
        "room mean (°C) | max below (K) | setpoint mean (°C) |",
        "|" + " --- |" * 9,
    ]
    seen: set[str] = set()
    for r in results:
        if r.cell.scenario in seen:
            continue
        seen.add(r.cell.scenario)
        m = {k: r.mean(k, False) for k in r.without[0]}
        lines.append(
            f"| {r.cell.scenario} | {m['below_kh']:.2f} | {m['above_kh']:.2f} | "
            f"{m['starts_per_day']:.1f} | {m['elec_kwh_per_day']:.1f} | "
            f"{m['writes_per_day']:.1f} | {m['room_mean_c']:.2f} | {m['max_below_k']:.2f} | "
            f"{m['setpoint_mean_c']:.1f} |"
        )
    return lines


def _pooled(check: Check) -> str:
    """Return a pooled check's interval, in percent when the criterion is relative."""
    if CRITERIA_BY[check.criterion].relative:
        return _share(check.interval)
    return _iv(check.interval)


def verdict_lines(v: ArmVerdict) -> list[str]:
    """Return an arm's verdict in plain lines."""
    out = [
        f"- **{v.arm}** ({runs.ARMS[v.arm]}): **{v.outcome.value}**; on the credible cells "
        f"alone {v.credible_outcome.value}.",
    ]
    out += [f"  - credible mean {k.criterion}: {_pooled(k)} {k.outcome.value}" for k in v.pooled]
    out.append(f"  - benefit (Δ above + 2 Δ below, Kh/day, credible): {_iv(v.benefit, 3)}")
    if v.failing:
        out.append(f"  - failing: {'; '.join(v.failing)}")
    if v.inconclusive:
        out.append(f"  - credible, inconclusive on comfort: {'; '.join(v.inconclusive)}")
    if v.stress_inconclusive:
        out.append(f"  - stress, inconclusive: {'; '.join(v.stress_inconclusive)}")
    return out


def warmup_lines(found: Sequence[Warmup]) -> list[str]:
    """Return the learner's parameters per warm-up seed and the oracle."""
    lines = [
        "| warm-up | credible | H (W/K) [band] | G (W) | G0 (W) | sun (W per W/m²) | K (W/K) | "
        "c_full (K) | c_cycle (K) | priors | days | span (K) |",
        "|" + " --- |" * 12,
    ]
    for seed, w in zip(WARMUP_SEEDS, found, strict=False):
        p, learned = w.learned.params, w.learned
        band = learned.bands.get("h")
        if p is None:
            lines.append(f"| seed {seed} | no | {', '.join(learned.reasons)} |" + " |" * 9)
            continue
        hb = f"[{band[0]:.0f}, {band[1]:.0f}]" if band else ""
        lines.append(
            f"| seed {seed} | {'yes' if learned.credible else 'no'} | {p.h_w_per_k:.0f} {hb} | "
            f"{p.g_w:.0f} | {learned.g0_w or math.nan:.0f} | {p.sun_w_per_wm2:.1f} | "
            f"{p.k_w_per_k:.0f} | {p.c_full_k:+.2f} | {p.c_cycle_k:.2f} | "
            f"{', '.join(learned.priors)} | {learned.days_used} | "
            f"{learned.span_k or math.nan:.1f} |"
        )
    o = found[0].oracle
    lines.append(
        f"| oracle (plant) | - | {o['h_w_per_k']:.0f} | {o['g_w']:.0f} | {o['g0_w']:.0f} | "
        f"{o['sun_w_per_wm2']:.1f} | {o['k_w_per_k']:.0f} | {o['c_full_k']:+.2f} | "
        f"{o['c_cycle_k']:.2f} | - | - | - |"
    )
    return lines


def render(ev: Evaluation) -> str:
    """Return the Markdown tables of an evaluation."""
    o = ev.options
    lines = [
        "# House curve: evaluation tables",
        "",
        f"Replicas {o.replicas} (starts extension to {o.max_replicas}), seed {o.seed}, "
        f"{ev.runs_count} runs in {ev.runtime_s:.0f} s. Differences are arm minus baseline (A) "
        "per day, mean over replicas with a 95 % expanded bootstrap interval; electricity and "
        "writes relative. Checks in order: below -0.5 K, below, starts, electricity, writes.",
        "",
        "## Learner on the warm-ups",
        "",
        *warmup_lines(ev.warmups),
        "",
        "## Verdicts",
        "",
    ]
    for v in ev.verdicts.values():
        lines += verdict_lines(v)
    lines += ["", "## Every cell", "", *cell_table(ev.results)]
    if ev.screened:
        lines += ["", "## Screening: another integral limit", "", *cell_table(ev.screened)]
    lines += ["", "## Baseline per scenario (means per day)", "", *baseline_table(ev.results)]
    return "\n".join(lines) + "\n"


def _ivj(iv: Interval) -> dict[str, float]:
    """Return an interval as JSON."""
    return {"estimate": iv.estimate, "low": iv.low, "high": iv.high, "n": iv.n}


def _cell_json(r: CellResult) -> dict[str, Any]:
    """Return a cell's result as JSON."""
    return {
        "label": r.cell.label,
        "arm": r.cell.arm,
        "scenario": r.cell.scenario,
        "params_label": r.cell.params_label,
        "params": dict(r.cell.params),
        "forecast": r.cell.forecast,
        "tier": r.cell.tier.value,
        "integral_limit_k": r.cell.integral_limit_k,
        "outcome": r.verdict.outcome.value,
        "checks": {
            c.criterion: {"outcome": c.outcome.value, **_ivj(c.interval)} for c in r.verdict.checks
        },
        "means": {k: r.mean(k) for k in r.with_arm[0]},
        "baseline_means": {k: r.mean(k, False) for k in r.without[0]},
    }


def as_json(ev: Evaluation) -> dict[str, Any]:
    """Return the evaluation as a JSON document."""
    return {
        "options": {
            "replicas": ev.options.replicas,
            "max_replicas": ev.options.max_replicas,
            "seed": ev.options.seed,
            "quick": ev.options.quick,
            "arms": None if ev.options.arms is None else list(ev.options.arms),
        },
        "runtime_s": ev.runtime_s,
        "runs": ev.runs_count,
        "margins": {c.name: c.margin for c in CRITERIA},
        "warmups": [
            {
                "params": dict(w.params()) if w.learned.params is not None else None,
                "params_sun": dict(w.params(sun=True))
                if w.learned_sun.params is not None
                else None,
                "reasons": list(w.learned.reasons),
                "priors": list(w.learned.priors),
                "oracle": w.oracle,
            }
            for w in ev.warmups
        ],
        "verdicts": {
            arm: {
                "outcome": v.outcome.value,
                "credible_outcome": v.credible_outcome.value,
                "failing": list(v.failing),
                "inconclusive": list(v.inconclusive),
                "stress_inconclusive": list(v.stress_inconclusive),
                "pooled": {
                    k.criterion: {"outcome": k.outcome.value, **_ivj(k.interval)} for k in v.pooled
                },
                "benefit": _ivj(v.benefit),
            }
            for arm, v in ev.verdicts.items()
        },
        "cells": [_cell_json(r) for r in ev.results],
        "screened": [_cell_json(r) for r in ev.screened],
    }


def write_outputs(out: Path, ev: Evaluation) -> tuple[Path, Path]:
    """Write ``house_curve.json`` and ``house_curve_tables.md`` and return their paths."""
    out.mkdir(parents=True, exist_ok=True)
    document = out / "house_curve.json"
    tables = out / "house_curve_tables.md"
    document.write_text(json.dumps(as_json(ev), indent=1, default=str))
    tables.write_text(render(ev))
    return document, tables


def with_options(options: Options, **changes: Any) -> Options:
    """Return ``options`` with some fields changed."""
    return replace(options, **changes)
