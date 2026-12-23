# Contributing

Thanks for helping with ovenbird. The design and phase plan live in [docs/design.md](docs/design.md).

## Development setup

Requires [uv](https://docs.astral.sh/uv/) and, for the dev stack, Docker.

```fish
make sync
make install-hooks
make test
```

`make sync` runs `uv sync --all-packages`; the workspace members (`packages/*`, `capture`)
are only installed with `--all-packages`, so use that when you call uv directly.

Other useful targets: `make lint`, `make format`, `make typecheck`, `make dev-up`,
`make image-check`. Run `make help` for the full list.

## Before you push

Run `make ci-local`. It runs the CI fast tier in Linux containers (Docker): lint, typecheck,
the golden check, the tests, the UI checks, the whole Playwright suite against the production
bundle and the image smoke test, so a push is green on the first try. When you change control
code (`packages/core`, `packages/sim`, `packages/harness`, the service's `control` package,
`capture`, the lockfile), run `make ci-local-full`, which adds the day shift gate and the
real-service comparison.

CI itself has the same fast tier on every pull request and a full tier that runs for
control-relevant changes, nightly, and on demand with the `full-ci` label. See
[docs/releasing.md](docs/releasing.md).

## Conventions

- Python 3.14, managed with uv; run everything through `uv run`.
- ruff (lint and format), mypy strict and pytest must pass; CI enforces them.
- numpy-style docstrings on all functions, classes and methods.
- No inline comments in Python; use clear names and structure. Comment only genuinely
  non-obvious algorithmic reasoning.
- Pin third-party GitHub Actions to full commit SHAs.
- Keep `packages/core` free of I/O.
- Add a `CHANGELOG.md` entry under Unreleased for user-visible changes.

## Commits and pull requests

- Small, focused commits with imperative messages.
- No AI-attribution trailers (such as `Co-Authored-By`) are required or expected.
- Fill in the pull request template.

## Hot water

Domestic hot water (DHW) control is an open area for contributions: the author does not use
hot water, so ovenbird only monitors it today. If you do, a pull request is very welcome. Start
with the DHW notes under "Supported configurations (v1)" in [docs/design.md](docs/design.md),
and open an issue first to agree the scope.

## Safety

This software controls physical equipment. Changes to anything that writes to the heat pump
must come with tests covering clamps, allowlists and failure paths.
