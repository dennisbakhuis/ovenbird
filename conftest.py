"""Shared test setup: the capture slices the replay tests run on, and CI sharding.

``synthetic`` is committed (``packages/core/tests/fixtures/synthetic``, written by
``python -m ovenbird_sim.heishamon.fixture``). ``recorded`` is a slice of the live
recording kept with the local captures (``$CAPTURES_DIR``, default
``capture/captures``, under ``fixtures/live``); recorded data is never committed, so
its variants are skipped where the captures are absent, as in CI.

``--num-shards N --shard-id I`` keeps one of N disjoint parts of the selected tests (after
``-m`` and ``-k``) and deselects the rest, so N parallel CI jobs together run exactly the
unsharded selection. ``.github/scripts/check_shards.py`` checks that.
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path
from typing import Final

import pytest

ROOT: Final = Path(__file__).resolve().parent
SYNTHETIC: Final = ROOT / "packages/core/tests/fixtures/synthetic/2026-01-06.jsonl.gz"
RECORDED: Final = Path("fixtures") / "live"


def captures_dir() -> Path:
    """Return the local captures directory (``$CAPTURES_DIR`` or ``capture/captures``)."""
    configured = os.environ.get("CAPTURES_DIR")
    return Path(configured) if configured else ROOT / "capture" / "captures"


def recorded_slice() -> Path:
    """Return the recorded slice: the one day file under ``fixtures/live`` of the captures."""
    folder = captures_dir() / RECORDED
    files = sorted(folder.glob("*.jsonl.gz")) if folder.is_dir() else []
    return files[0] if files else folder / "absent.jsonl.gz"


@pytest.fixture(scope="session", params=("synthetic", "recorded"))
def capture_slice(request: pytest.FixtureRequest) -> Path:
    """Each capture slice in turn; the recorded one is skipped when not present locally."""
    path = SYNTHETIC if request.param == "synthetic" else recorded_slice()
    if not path.is_file():
        pytest.skip(f"recorded slice not present at {path} (local data, never committed)")
    return path


def pytest_addoption(parser: pytest.Parser) -> None:
    """Add ``--num-shards`` and ``--shard-id``."""
    group = parser.getgroup("shard", "split the selected tests over parallel CI jobs")
    group.addoption(
        "--num-shards",
        type=int,
        default=1,
        help="split the selected tests into this many disjoint shards (default 1: no split)",
    )
    group.addoption(
        "--shard-id",
        type=int,
        default=0,
        help="the shard to run, 0 to --num-shards - 1 (default 0)",
    )


def shard_of(nodeids: Sequence[str], num_shards: int) -> dict[str, int]:
    """Return the shard of every test id: dealt round robin in sorted id order.

    Neighbouring tests (the parameters of one slow test, the tests of one slow file) land in
    different shards, so the shards take about the same time. The result depends only on
    the set of ids, so every xdist worker computes the same split.

    Parameters
    ----------
    nodeids
        The selected test ids.
    num_shards
        Number of shards.

    Returns
    -------
    dict[str, int]
        Shard index per test id.
    """
    return {nodeid: index % num_shards for index, nodeid in enumerate(sorted(set(nodeids)))}


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Keep only the tests of ``--shard-id`` when ``--num-shards`` is above one."""
    num_shards: int = config.getoption("num_shards")
    shard_id: int = config.getoption("shard_id")
    if num_shards < 1 or not 0 <= shard_id < num_shards:
        raise pytest.UsageError(f"--shard-id {shard_id} is not in 0..{num_shards - 1}")
    if num_shards == 1:
        return
    shards = shard_of([item.nodeid for item in items], num_shards)
    kept = [item for item in items if shards[item.nodeid] == shard_id]
    dropped = [item for item in items if shards[item.nodeid] != shard_id]
    items[:] = kept
    config.hook.pytest_deselected(items=dropped)
