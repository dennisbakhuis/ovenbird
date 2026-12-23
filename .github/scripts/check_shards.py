"""Check that the pytest shards of a selection together are exactly that selection.

``check_shards.py --shards N -m EXPR`` collects ``-m EXPR`` once without sharding and once
per shard (``--num-shards N --shard-id I``, the root ``conftest.py`` option CI uses) and exits
non-zero when a test is in no shard, in more than one, or a shard is empty. The collections
run in parallel.
"""

import argparse
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def collect(marker: str, extra: list[str]) -> set[str]:
    """Return the test ids pytest collects for ``-m marker`` and the extra arguments."""
    command = [sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider"]
    result = subprocess.run(  # noqa: S603
        [*command, "-m", marker, *extra],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode not in (0, 5):
        sys.exit(f"collection failed ({' '.join(extra) or 'unsharded'}):\n{result.stdout}")
    return {line for line in result.stdout.splitlines() if "::" in line}


def check(marker: str, shards: int) -> list[str]:
    """Return the problems of sharding ``-m marker`` over ``shards`` jobs (empty: none)."""
    runs = [[]] + [["--num-shards", str(shards), "--shard-id", str(i)] for i in range(shards)]
    with ThreadPoolExecutor(max_workers=len(runs)) as pool:
        whole, *parts = pool.map(lambda extra: collect(marker, extra), runs)
    problems = []
    seen: set[str] = set()
    for index, part in enumerate(parts):
        if not part and whole:
            problems.append(f"shard {index} is empty")
        twice = seen & part
        if twice:
            problems.append(f"shard {index} repeats {len(twice)} test(s), e.g. {min(twice)}")
        seen |= part
    if seen != whole:
        missing, extra = whole - seen, seen - whole
        problems.append(f"{len(missing)} test(s) in no shard, {len(extra)} not in the selection")
    sizes = ", ".join(str(len(part)) for part in parts)
    print(f"-m {marker!r}: {len(whole)} tests over {shards} shards ({sizes})")
    return problems


def main() -> None:
    """Parse the arguments and check every requested selection."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shards", type=int, required=True, help="number of shards")
    parser.add_argument("-m", dest="marker", required=True, help="pytest marker expression")
    args = parser.parse_args()
    problems = check(args.marker, args.shards)
    for problem in problems:
        print(f"error: {problem}", file=sys.stderr)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
