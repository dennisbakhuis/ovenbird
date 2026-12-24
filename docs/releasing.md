# Releasing

The version has one source per ecosystem. Python code never spells it out: `ovenbird.__version__`
and `ovenbird_core.__version__` read the installed package metadata, and tests and snapshots
compare against that value.

## Where the literal remains

`.github/scripts/check_version.py` lists every place: the four `pyproject.toml` files, the
sim package's own `__init__.py` and smoke test, `app/ovenbird/config.yaml`,
`dev/config-seed.json`, `ui/package.json`, both lockfiles (`uv.lock`,
`ui/package-lock.json`) and three example bodies in `docs/api-v1.md`. The UI mock and the
Playwright suite import `ui/package.json`.

## CI: a fast tier and a full tier

`.github/workflows/ci.yml` runs in two tiers. Branch protection requires one check, `ci-ok`,
which passes when every job passed or was skipped (the full tier is skipped when it is not
needed).

**Fast tier**, on every pull request and every push to main, about 5 minutes wall clock (the
jobs run in parallel):

| Job | What it runs |
|---|---|
| `version` | `check_version.py`: every version literal agrees |
| `lint` | ruff, the docstring check, ruff format, and `check_shards.py` (the test shards together are exactly the unsharded selection) |
| `typecheck` | mypy strict on `packages` and `capture/src` |
| `golden` | `make golden-check` |
| `ui` | `api-types:check`, the MCP tool catalogue check, svelte-check, eslint and prettier, vitest, the production build |
| `test (0/3)` to `test (2/3)` | `pytest -n auto -m "not gate and not full"`, split over three jobs with `--num-shards 3 --shard-id N`, with a Mosquitto broker |
| `ui-e2e (1/3)` to `ui-e2e (3/3)` | the Playwright suite against the production bundle, `--shard=N/3`, in the `mcr.microsoft.com/playwright` image of the version in `ui/package.json` |
| `image` | builds the amd64 runtime image (GHA cache); `.github/scripts/image_smoke.sh` runs `--version`, starts it with the login off and requires 200 from `api/v1/openapi.json`, `api/v1/system/access`, `api/v1/auth/me`, `api/v1/auth/keys`, `api/v1/config/schema` and the UI index through the real HTTP stack |

**Full tier**, `full (0/4)` to `full (3/4)`: `pytest -m "gate or full"` over four jobs, about
5 minutes. It holds the day shift gate (`-m gate`, one test per scenario plus the defaults
check) and the real-service comparison (`packages/harness/tests/test_compare.py`, `-m full`).
`full (0/4)` also runs `make golden-advise-check`: every synthetic golden stream with the house
curve in `advise` must give byte-identical decisions (about 2 minutes). `make ci-local-full`
runs it next to the full-tier tests.

The full tier runs:

- on a pull request or push to main that changes a control-relevant path: `packages/core/`,
  `packages/harness/`, `packages/sim/`, `packages/service/src/ovenbird/control/`, `capture/`,
  `pyproject.toml`, `uv.lock`, the root `conftest.py` or `ci.yml` itself (the `changes` job
  compares a pull request with its base and a push with the previous main);
- nightly on main (03:23 UTC);
- on demand: run the CI workflow by hand (Actions → CI → Run workflow, or
  `gh workflow run ci.yml --ref <branch>`), or add the label `full-ci` to the pull request.
  Adding the label starts a new run with the full tier; later pushes keep it while the label
  is on.

Sharding is the root `conftest.py` option `--num-shards N --shard-id I`: the selected tests
(after `-m`) in sorted id order, dealt round robin, the rest deselected. To repeat one CI shard
locally: `uv run pytest -n auto -m "not gate and not full" --num-shards 3 --shard-id 1`.

## Before every push: make ci-local

`make ci-local` runs the fast tier in Linux containers on your machine (Docker): a Python job
in `python:3.14-slim` with uv and Mosquitto (version, lint, typecheck, golden, the MCP
catalogue, the shard check, the tests), a UI job in the Playwright image (check, lint, vitest,
build, the whole e2e suite against the production bundle) and the image smoke test, all in
parallel (the image smoke test is the same script as in CI). `make ci-local-full` adds the full tier. Run it before every push: it fails where CI
would, including Linux-only differences such as the phone page heights in the e2e budgets.

The jobs get a snapshot of the working tree (tracked and untracked files, not ignored ones such
as local captures), so your `.venv`, `ui/node_modules` and build output are not touched.
Dependencies and caches stay in Docker volumes named `ovenbird-ci-*`: the first run downloads
them, later runs take about the time of the slowest job. The containers run on the machine's
own architecture (arm64 on Apple silicon), whatever `DOCKER_DEFAULT_PLATFORM` says, because an
emulated amd64 Chromium is about ten times slower; `CI_LOCAL_PLATFORM=linux/amd64 make
ci-local` forces CI's architecture. The summary lists every step with its
result and time, the log directory and the end of the log of a failed job; the exit code is
non-zero on any failure. `docker volume rm` the `ovenbird-ci-*` volumes to start clean.

## Procedure

1. `make bump VERSION=x.y.z` rewrites all places, then refreshes `uv.lock` and
   `ui/package-lock.json` offline.
2. Add the changelog entries (`CHANGELOG.md`, `app/ovenbird/CHANGELOG.md`).
3. `make ci-local` (with a control change, `make ci-local-full`), then commit and merge to
   main through a pull request.
4. Wait for CI on main to pass for the merge commit, then tag that commit and push the tag:
   `git tag vx.y.z && git push origin vx.y.z`.

CI runs `check_version.py` first and fails when any place disagrees with
`packages/service/pyproject.toml`.

## The release workflow

`.github/workflows/release.yml` runs on a `v*` tag (and by hand with workflow_dispatch, which
publishes a `sha-<commit>` tag). It does not rerun CI; a release takes about 3 to 5 minutes:

1. `verify`: the versions agree, the tag matches the version, the commit is on main, and the
   CI workflow passed for that exact commit on its push to main. When that CI run is still
   going, it waits for it (up to 20 minutes); it fails when there is no successful run, for
   example for a commit that was never the head of a push to main.
2. `build (amd64)` on `ubuntu-latest` and `build (arm64)` on `ubuntu-24.04-arm`, natively (no
   QEMU), each with its own GHA cache (`release-amd64`, `release-arm64`; amd64 also reads the
   CI image cache). Each pushes its image by digest with provenance (`mode=max`) and an SBOM.
3. `merge` joins the two digests into the multi-arch image with
   `docker buildx imagetools create` and the tags: the version, `latest` for a release without
   a pre-release suffix, `sha-<commit>` for a manual run.
