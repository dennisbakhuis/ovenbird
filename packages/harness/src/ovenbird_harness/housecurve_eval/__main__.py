"""CLI: ``python -m ovenbird_harness.housecurve_eval --out DIR [--quick]``.

Fits the house-curve learner on simulated warm-ups, runs every cell of the evaluation
(:mod:`ovenbird_harness.housecurve_eval.evaluate`) and writes ``house_curve.json`` and
``house_curve_tables.md`` to ``--out``. ``--quick`` is the smoke run the tests use: four
cells, two replicas, one warm-up.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from ovenbird_harness.housecurve_eval.evaluate import (
    Options,
    evaluate,
    verdict_lines,
    with_options,
    write_outputs,
)

QUICK_REPLICAS = 2


def build_parser() -> argparse.ArgumentParser:
    """Command-line interface definition."""
    parser = argparse.ArgumentParser(prog="python -m ovenbird_harness.housecurve_eval")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--quick", action="store_true", help="four cells, two replicas")
    parser.add_argument("--replicas", type=int, help="replicas of the first look")
    parser.add_argument("--max-replicas", type=int, help="replicas after the starts extension")
    parser.add_argument("--workers", type=int, help="worker processes")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument(
        "--screen-integral-limit",
        type=float,
        help="also screen the wrong-parameter cells with this house-curve integral limit",
    )
    parser.add_argument("--arms", nargs="+", help="only the cells of these arms (e.g. C D)")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the evaluation; the status is 0 once the outputs are written.

    Parameters
    ----------
    argv
        Command-line arguments (``None``: the process's own).
    """
    args = build_parser().parse_args(argv)
    options = Options(seed=args.seed, workers=args.workers, quick=args.quick)
    if args.quick:
        options = Options(QUICK_REPLICAS, QUICK_REPLICAS, args.seed, args.workers, True)
    if args.replicas is not None:
        options = Options(
            args.replicas,
            args.max_replicas or args.replicas,
            args.seed,
            args.workers,
            args.quick,
        )
    if args.screen_integral_limit is not None:
        options = Options(
            options.replicas,
            options.max_replicas,
            options.seed,
            options.workers,
            options.quick,
            args.screen_integral_limit,
        )

    if args.arms:
        options = with_options(options, arms=tuple(args.arms))

    def progress(done: int, total: int) -> None:
        """Print every tenth of the runs of a batch."""
        if done == total or done % max(1, total // 10) == 0:
            print(f"{done}/{total} runs", flush=True)

    ev = evaluate(options, progress)
    document, tables = write_outputs(args.out, ev)
    for v in ev.verdicts.values():
        for line in verdict_lines(v):
            print(line)
    print(f"runtime {ev.runtime_s:.0f} s, {ev.runs_count} runs; wrote {document} and {tables}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
