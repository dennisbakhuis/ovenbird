<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="ui/src/assets/brand/logo-dark.svg">
    <img src="ui/src/assets/brand/logo-light.svg" alt="ovenbird" height="72">
  </picture>
</p>

# ovenbird

An open-source, standalone smart controller for air-to-water heat pumps. The first target is
Panasonic units behind a HeishaMon board, over MQTT. It runs next to Home Assistant rather than
inside it, and keeps running when Home Assistant restarts.

It sets the water target of the heat pump from a heating curve and a room-temperature
feedback term, inside safety limits that follow the outside temperature. It shows the
weather forecast and daily figures for energy, COP, compressor starts and comfort. Every
decision carries a plain-language explanation, and every decision can be replayed on recorded
data.

![The ovenbird Home page: room temperature, heat pump status and the last 24 hours](docs/images/home.png)

## What it does

- Sets the water target from a heating curve plus room feedback, inside limits that follow
  the outside temperature.
- Starts in shadow mode: it reads and decides but sends nothing, until you switch it on.
- Explains every decision in plain language, and can replay decisions on recorded data.
- Offers a safety net rule for the HeishaMon, shown on the System page with a copy button.
- Has features with their own switches: a wood-stove mode, a slow start, a minimum run time,
  quiet mode (also around a compressor start), a summer switch, boost and away for a
  temporary room target, and a sun day shift (experimental: it records only, unless you
  accept that it did not pass its simulator evaluation and switch it on).
- Sends alarm notifications through ntfy, Telegram or a Home Assistant notify service.
- Shows the heat loss of the house and the heat the pump puts in, estimated from the daily
  figures (the House page).
- Speaks English and Dutch.

Everything new is off or acts only on request; see the [changelog](CHANGELOG.md).

## Screenshots

All screenshots come from the built-in mock server with invented data, not from a real house.

| Setpoint: the curve, the room feedback and the explanation | System: health, notifications and the safety net |
| --- | --- |
| ![The Setpoint page with the heating curve and the explanation of the decision](docs/images/setpoint.png) | ![The System page with health, notifications and the safety net](docs/images/system.png) |

| Settings → Features: every feature has its own switch |
| --- |
| ![Settings, Features, with a switch per feature](docs/images/features.png) |

| Home in the dark theme | Home on a phone |
| --- | --- |
| ![The Home page in the dark theme](docs/images/home-dark.png) | ![The Home page at phone width](docs/images/home-phone.png) |

## Status

Pre-alpha. The whole system runs fully simulated, on a plant model fitted to recorded heat
pump traffic, and a new installation starts in shadow: it reads and decides but sends
nothing. It has not controlled a real pump yet; trials against a real pump come next.

## Getting started

To run it, see [docs/deploy.md](docs/deploy.md): the container, its settings, and how to
keep it in shadow until you are ready. With newer HeishaMon firmware, switch on the
**Installer settings** topic group in HeishaMon's settings: it is off by default and
carries `Max_Pump_Duty`, which ovenbird needs (see
[HeishaMon settings](docs/deploy.md#heishamon-settings)).

To develop on it, the quickstart below starts a simulated stack. It requires
[uv](https://docs.astral.sh/uv/) and Docker.

```fish
make sync       # uv sync --all-packages
make test       # full test suite
make dev-up     # simulated stack: mosquitto :1884, heishamon-sim, ovenbird :8099
make dev-check  # check the running stack through the API
make dev-down
```

The preview UI is served on `http://127.0.0.1:8099` with Basic auth `admin` / `ovenbird-dev`.
Home Assistant (:8123) is optional and only starts with `COMPOSE_PROFILES=ha make dev-up`.
UI development without a backend: `make ui-dev` (mock data).

## Home Assistant

The Home Assistant integration (watchdog, entities, actions and a dashboard card, installed
through HACS) lives in its own repository with its own version:
[ovenbird-ha-integration](https://github.com/dennisbakhuis/ovenbird-ha-integration).

## Repository layout

| Path | Purpose |
| --- | --- |
| `packages/core` | `ovenbird-core`: pure domain logic and the control algorithm, no I/O |
| `packages/service` | `ovenbird`: asyncio service (MQTT, storage, REST and WebSocket API), one package per feature |
| `packages/sim` | `ovenbird-sim`: the simulated plant and HeishaMon, open-loop and closed-loop runs, the paired-replica gate |
| `packages/harness` | `ovenbird-harness`: stepped closed-loop runs of the whole service on the simulated plant, invariants, fault scenarios, the golden decision log |
| `ui/` | Web UI (Svelte 5, TypeScript, Vite) |
| `capture/` | Live MQTT recorder, replayer and overview tooling |
| `app/` | Optional Home Assistant app wrapper |
| `dev/` | Docker compose dev stack |
| `docs/` | Documentation |

Dependency direction: `core` is imported by `service` and `sim`; `harness` uses all of them.
See [docs/architecture.md](docs/architecture.md).

## Main make targets

Run `make help` for all of them.

| Target | What it does |
| --- | --- |
| `test`, `test-fast` | Python tests; `test-fast` skips the slow ones |
| `lint`, `typecheck`, `format` | ruff and mypy strict |
| `ui-check`, `ui-e2e`, `ui-fixtures` | UI type check, lint and unit tests; Playwright; fixture sync |
| `fullrun`, `fullrun-faults`, `fullrun-replay` | Closed-loop harness runs over the recorded span |
| `golden`, `golden-check` | Write or verify the golden decision log |
| `test-fixture`, `ui-sim-fixtures` | Regenerate the synthetic capture slice and the simulated UI responses |
| `evaluate-open-loop` | Run ovenbird open loop over the recording |
| `image-check` | Build the container image and smoke-test it |
| `shadow-check` | Read-only check of a deployed instance in shadow (`URL=`, password in `OVENBIRD_ADMIN_PASSWORD`) |

## Recorded data stays local

Tests, fixtures and the committed golden streams are synthetic: the simulated board on the
built-in example house and a synthetic cold week. Recordings of a real house (the MQTT
capture, Home Assistant states, weather, fitted models, and what is derived from them per
timestamp) live only in `capture/captures` (git-ignored; `CAPTURES_DIR` points elsewhere).
Where they are present, the extra real-data checks run as well: the replay tests' `recorded`
variants on `fixtures/live/`, and the real-data golden streams in `golden-real/`. Without
them (CI, a fresh clone) those checks are skipped and say so.

## Documentation

- [docs/README.md](docs/README.md): index of all documentation
- [docs/architecture.md](docs/architecture.md): packages, features, safety nets
- [docs/design.md](docs/design.md): the approved design
- [docs/api-v1.md](docs/api-v1.md): the HTTP and WebSocket contract
- [docs/deploy.md](docs/deploy.md): deploying the container, shadow first
- [docs/decisions/](docs/decisions/): owner decisions
- [ui/README.md](ui/README.md): UI primitives, tokens, tests
- [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), [CHANGELOG.md](CHANGELOG.md)

## Credits

ovenbird builds on the work of others:

- [HeishaMon](https://github.com/heishamon/HeishaMon): the open-source board and firmware
  that connects Panasonic Aquarea heat pumps to MQTT. ovenbird talks to the pump through it.
- [HeishaMoNR](https://github.com/edterbak/HeishaMoNR) by Ed ter Bak: a Node-RED flow for
  HeishaMon that showed how far a heat pump can be tuned from outside the unit.

## License

Apache License 2.0, see [LICENSE](LICENSE).
