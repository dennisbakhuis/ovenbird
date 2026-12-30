<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="ui/src/assets/brand/logo-dark.svg">
    <img src="ui/src/assets/brand/logo-light.svg" alt="ovenbird" height="72">
  </picture>
</p>

# ovenbird

**A standalone smart controller for air-to-water heat pumps, in plain language.**

ovenbird decides, once a minute, which water temperature the heat pump should run on, and
tells you why. It starts from a heating curve, corrects it with the room temperature, and
keeps the result inside safety limits that follow the outside temperature. The first target
is Panasonic Aquarea units behind a [HeishaMon](https://github.com/heishamon/HeishaMon)
board, over MQTT.

It runs as its own container next to Home Assistant, not inside it, so it keeps heating the
house when Home Assistant restarts. A Home Assistant integration adds entities, actions and
a dashboard card.

Built by Dennis Bakhuis at [DinkelLabs](https://dinkellabs.com).

![The ovenbird Home page: room temperature, heat pump status and the last 24 hours](docs/images/home.png)

## Why

A heat pump on its own curve heats by the outside temperature only: too warm on a sunny
day, too cold when the wind picks up, and often with more compressor starts than needed.
Tuning it from outside the unit works, but the usual tools are flows that are hard to read
and harder to trust. ovenbird aims to be the controller you can follow: every decision is
recorded with its inputs and a sentence that explains it, every decision can be replayed,
and nothing is sent to the pump until you have watched it decide for a while.

## How it works

- **Setpoint.** Heating curve + room feedback (a slow PI correction on the difference
  between room and target, optionally with a trend term for how fast the room is moving),
  rounded, with a dead band and a wait time so the pump is not pushed around by every
  tenth of a degree. Insights → Why shows each step as a bar.
- **Safety limits.** The setpoint always stays inside an envelope around the curve that
  follows the outside temperature, and inside hard minimum and maximum water temperatures.
- **What it writes.** Only the water setpoint, and with their features on, the maximum
  pump duty and the quiet-mode level. Pump settings on Insights → Heat pump are written only when
  you ask. ovenbird switches the pump off only when you turn that on for the wood stove or
  the summer switch, and never changes the heating mode or hot water. A pump switched off
  at its wall panel always wins: ovenbird then sends nothing until it is switched on.
- **What it reads.** HeishaMon's MQTT topics, a room temperature (Home Assistant or MQTT),
  and a weather forecast.
- **When something is wrong** it holds instead of guessing: inputs missing → keep the last
  values; no HeishaMon heartbeat → send nothing; someone else changes the pump → wait,
  until a time or until an administrator releases it. A fallback rule on the HeishaMon
  itself takes over if ovenbird stops altogether. Alarms go to ntfy, Telegram or a Home
  Assistant notify service.

## Shadow first, then a checked hand-over

A new installation starts in **Shadow**: ovenbird reads and decides, but sends nothing,
while your current controller (the pump's own curve, Node-RED, an automation) keeps
running. **Advanced → Shadow** shows what ovenbird asks against what the pump uses,
minute by minute, and lists the longer differences for you to review and explain.

**Advanced → Go-live** holds the checklist: days in Shadow, the differences reviewed,
the HeishaMon fallback rule installed and seen acting, notifications tested, the pump state
recorded and a hand-back rehearsed. **Release control** hands the pump back to the other
controller in one step and writes back what the pump had before.

| Shadow: ovenbird asks against pump uses | Go-live: the checklist and the hand-back |
| --- | --- |
| ![The Shadow tab with the agreement figures and the ovenbird-asks and pump-uses lines](docs/images/shadow.png) | ![The Go-live tab with the checklist and the release-control card](docs/images/trial.png) |

## Features

Each feature has one switch in its own Settings section, listed under **What’s switched on** on the Settings overview, and everything new arrives off or
acts only on request (see the [changelog](CHANGELOG.md)).

| Feature | What it does |
| --- | --- |
| Weather compensation | Water temperature from the outside temperature along your heating curve, edited as a picture and reviewed before it applies |
| Room feedback | Nudges the water temperature until the room reaches its target; a stale or doubtful sensor counts for less |
| Slow start | Holds the water a little below the curve after a start and lets it rise slowly, so it does not overshoot |
| Room trend | Looks at how fast the room warms or cools, not only how far it is from its target, because underfloor heating answers hours late; off by default |
| Minimum run | Keeps the compressor from stopping early after a start: fewer, longer, steadier runs |
| Floor stop | Off, Shadow or On. At the pump's minimum speed a lower setpoint stops the compressor, so ovenbird lowers it there only when it means to stop |
| Pump duty | Sets the speed of the water pump: faster while heating, slower when idle |
| Quiet mode | Quiet windows by time of day, and quiet around a compressor start |
| Wood stove | Backs the heating off while a wood stove warms the room, and picks up again when it is out; optionally switches the pump off while the stove burns |
| Warmer for a while, Away | A temporary room target for a few hours, or a lower one while you are away, from the Home page |
| Summer switch | Space heating off when it has been warm outside for a while, back on when it cools down; optionally switches the pump off as well |
| Schedules | Up to 16 entries per week that set the room target, the quiet level or the pump power, or switch the stove detection, the summer switch and the day shift |
| HeishaMoNR options | Upward correction limit of up to 15 K, a soft start that waits for the compressor, the scheduled quiet level during a defrost, and a fall-back to the pump's own room thermostat; all off by default |
| Board alarms | Warnings for failed reads, MQTT reconnects, low free memory and a weak Wi-Fi signal of the HeishaMon; on by default |
| Sun day shift | Experimental: a little warmer on sunny days, a little cooler the night after; records only unless you accept that it has not passed its simulator evaluation |
| Starts alarm | An alarm when the compressor starts too often; it only watches |
| House basics | Heat loss of the house and heat from the heat pump, estimated from the daily figures; it only watches |
| House curve | The water temperature the house asks for, learned nightly from its own days (heat loss, floor, cycling) and the forecast; it proposes, you approve, and it is off until you choose Advise. Advice only in 0.11.0: On stays locked until a later evaluation passes |

![Settings, what’s switched on, with a switch per feature](docs/images/features.png)

## A tour

The screenshots come from the author's own installation: ovenbird 0.11.1 controlling a 12 kW
Panasonic Aquarea T-CAP with underfloor heating, in December 2026. The interface has five areas: **Home**, **Insights**, **Status**, **Settings** and, for
experts, **Advanced**.

| Insights → Energy: electricity, heat, COP and hot water per day | Insights → Why: how the water temperature is built, and what would change it |
| --- | --- |
| ![Insights → Energy with the period totals and the daily figures](docs/images/energy.png) | ![Insights → Why with the setpoint built step by step and the explanation](docs/images/setpoint.png) |

| Insights → Heat pump: the water loop, the last 24 hours and today's figures | Insights → House: heat loss now, and which water temperature balances it |
| --- | --- |
| ![Insights → Heat pump with the water loop, the timeline and today's starts, runs and COP](docs/images/pump.png) | ![Insights → House with the heat loss and the heat from the heat pump](docs/images/house.png) |

| Insights → House curve: what the house needs, learned from its own days | Insights → Weather: outside temperature, forecast and the curve water ahead |
| --- | --- |
| ![Insights → House curve with the heat loss per degree and the water temperature it asks for, part by part](docs/images/house-curve.png) | ![Insights → Weather with measured and forecast temperature, sun and cloud](docs/images/weather.png) |

| Status: the HeishaMon board and a timeline of alarms, holds, changes and commands | Advanced → Replay: what ovenbird would have sent with another configuration |
| --- | --- |
| ![Status with the HeishaMon board health, the timeline and the active alarms](docs/images/status.png) | ![Advanced → Replay with the period picker and the stored decisions per day](docs/images/replay.png) |

Light, dark or automatic, from the top bar:

![The Home page in the dark theme](docs/images/home-dark.png)

<p align="center"><img src="docs/images/home-phone.png" alt="The Home page at phone width, with the bottom navigation" width="300"></p>

The interface speaks English and Dutch, works on a phone, and has a help drawer on every
page that explains the terms it uses.

## Everything it does

### Control

- Decides the water setpoint once a minute: heating curve (or a fixed water temperature),
  room feedback (optionally with a room trend term), slow start, smoothing, rounding, a
  dead band and a wait time.
- Optional room trend term (off by default): the room feedback also looks at how fast the
  room warms or cools, because underfloor heating answers hours late. It reads the
  measured room, so a new target does not kick it, and it stands still when the room
  reading is doubtful, in stove mode and in summer.
- Optional floor stop (off, Shadow or On): knows when the pump runs at its minimum speed,
  where a lower setpoint stops the compressor, and lowers it there only when it means to
  stop. Shadow records what it would have done.
- Remembers the heating mode across a restart: values HeishaMon has not changed since the
  last run count again at their real age, so the controller does not wait for the next full
  dump before it decides. It sends nothing to the pump until HeishaMon confirms the values.
- Keeps every setpoint inside a safety envelope that follows the outside temperature, and
  inside hard minimum and maximum water temperatures.
- Writes only the water setpoint, and with their features on the maximum pump duty and the
  quiet-mode level; pump settings on Insights → Heat pump only when you ask.
- Pro mode (off by default, admin only, shown in expert view): seven more pump settings
  (quiet priority, powerful and holiday mode, the backup heater's outdoor temperature,
  delay and start/stop deltas) and two confirmed one-shot actions, force defrost and error
  reset. They go through the same checks as every command: a fixed allowlist, refused
  outside their range, never during a defrost or hot-water run, verified on the pump's
  read-back and counted in the daily budget.
- Checks every command it sends, keeps a daily write budget, and holds its commands when
  someone else changes the pump, when HeishaMon stops answering or inputs go missing.
- Knows when the pump is switched off at its wall panel: ovenbird then counts the whole
  system as off and sends nothing, with no alarms for a cold room, until the pump is on again.
- Optionally switches the pump off itself, only for a wood-stove episode or the summer switch,
  with hysteresis (absolute, or relative to the room target) and shortest times. It switches
  on again when the episode ends or the room cools, leaves the pump off when it pauses or
  stops, and waits for a switch-on at the wall if that was done during the off period. The
  pump keeps its own frost protection while it has mains power.
- Time schedules for the room target, quiet level, pump power and feature switches; the
  latest entry in effect applies, so a restart changes nothing.
- Options borrowed from HeishaMoNR, all off by default: a larger upward room correction
  (pro mode above 5 K), a soft start that restarts while the compressor is still fast, the
  scheduled quiet level during a defrost and a room-sensor fall-back to the pump thermostat.
- Modes: Shadow (decide, send nothing), Auto, and Pause/Resume from the top bar or Home.
- Release control: hands the pump back to the previous controller in one step and writes
  back the pump state recorded at go-live.

### Home

- The room temperature against the comfort band, with one sentence on how the house is
  doing and what the night brings.
- Quick actions: comfort −/+, Boost, Away, Stove and Pause. A switched-off feature shows
  greyed with **Turn on**.
- The next 24 hours of weather, and the temperatures of the last 6 hours, 24 hours or 7 days
  with boost, away and quiet periods shaded.
- Energy today against the last days, and the pump line (power, heat, COP, today's runs).

### Insights

- **Energy:** electricity, heat delivered, COP and hot-water electricity for today, a week
  or a month, with daily bars and the time spent below the comfort band. Below them the
  months, years and heating seasons: COP and seasonal COP, kWh per degree day, degree days
  against the 30-year normal, and, with grid and solar signals set, the grid import and
  export and how much of the electricity came from the sun.
- **Heat pump:** the water loop live, the last 24 hours, starts and run lengths, COP against
  outside temperature, the pump settings you can change, and the read-only details.
- **Weather:** measured and forecast outside temperature, the coming days, the expected curve
  water temperature, and how good the forecast was per lead time.
- **House:** heat loss of the house and heat from the heat pump, estimated from the daily
  figures, and heat production by outside temperature.
- **House curve:** the learned house curve part by part: heat loss over outside temperature, the floor, the water needed, and the next 48 hours with the expected setpoint.
- **Why:** the current setpoint built step by step, the inputs and controller state, what
  went to the pump, what would change it, the history of each term, recent decisions and
  what happened in a period; each period opens in Replay.

### Status

- Problem cards for alarms, command holds, connections (MQTT, HeishaMon, Home Assistant,
  history), alerts that do not arrive and unfinished setup. Each says what it means, what
  ovenbird is doing and what you can do: release a hold, pause, undo the last settings
  change, download diagnostics or open help.
- Tabs for the alarm journal and safety monitors, hold history, and, in expert view, the
  command journal with the daily command budget and the audit trail.
- A HeishaMon card: Wi-Fi, voltage, free memory, MQTT reconnects, failed reads per kind,
  offline notices, 30-day charts, lifetime counters of starts, defrosts and run hours, and
  (with its address set) the board's own settings.
- Alarms for about 25 conditions, among them a foreign writer, an unconfirmed command, low
  flow, an outlet that is too hot, a defrost that takes too long, the backup heater, a room
  that is too cold and a room sensor that went silent.

### Settings

- Eleven sections: Comfort & away, Quiet hours, Wood stove, Alerts & notifications, My
  house, Heating, Sensors, Pump protection, Connections, Data & backup and This device.
- Search over every setting in English and Dutch, by name, synonym or configuration key.
- The heating curve edited as a picture or as numbers, with the last week's setpoints and the
  forecast drawn on it, and heating-type presets that show what they change.
- Changes are drafts, checked against the configuration and previewed before they apply;
  comfort, away, boost, quiet hours, stove and alert preferences save straight away with an
  undo. Every change is a version you can compare, export, import or roll back to.
- Grid and solar inputs (import and export counters or power, PV power and energy) for the
  per-day grid and PV figures.
- Room sensor from Home Assistant or MQTT, extra MQTT sensors, the MQTT broker and Home
  Assistant connection tested before they are saved.
- Notifications through ntfy, Telegram or a Home Assistant notify service, with a test
  button, and a watchdog ping that notices when ovenbird stops.
- Expert view: the advanced fields, each field's configuration key and default, and the
  options that only the options file or the environment can set.
- Language (English or Dutch) and colour scheme (automatic, light or dark) per device.

### Setup guide

- Steps from connections, room sensor, heating type, curve, weather and notifications to
  comfort, each done when the configuration and health say so, and the way from watching
  through the trial run to ovenbird in control.

### Advanced (expert view)

- **Go-live:** the checklist, the trial against the controller before, run lengths, the pump
  state recorded at go-live, a rehearsal of the hand-back and Release control.
- **Shadow:** what ovenbird asks against what the pump uses, per day and per episode, with the
  longer differences to review.
- **Replay:** what ovenbird would have sent over a stored period with a stored version or
  your unsaved changes, next to what it recorded and what the pump ran on.
- **Signals:** every input and its age, with a search and a filter for held or stale ones.
- **Health:** the service, MQTT, HeishaMon, Home Assistant, history, alarms and weather,
  notifications, and the safety net with the fallback rule for the HeishaMon.
- **Data:** what the history takes on disk, export, and a yearly archive of the history.
  Everything the HeishaMon publishes is recorded, with a daily table kept forever. A job
  that pulls the data (such as a Prefect flow) can use a read-only token; see
  [docs/data-export.md](docs/data-export.md).

### Around it

- A REST and WebSocket API (v1), documented in [docs/api-v1.md](docs/api-v1.md), with API keys and
  a browsable reference in the app (Advanced → Access & API).
- Weather forecasts from Open-Meteo for the location you set.
- A Home Assistant integration with entities, actions and a dashboard card, and an optional
  Home Assistant app wrapper.
- A simulated heat pump and HeishaMon for development, and a stack that runs without a pump.

## Hot water

Domestic hot water (DHW) is not used on the author's own installation, so ovenbird does not
control it. It does monitor hot-water runs: while the three-way valve is on hot water, control
is frozen and the energy is accounted separately from space heating. The hot-water parts are
deliberately kept open, and pull requests from people who do use hot water are very welcome.

## Status

Early, but in daily use. The whole system runs closed loop on a simulated plant fitted to
recorded heat pump traffic. On a real installation it ran in Shadow next to HeishaMoNR from
27 November 2026, and since 23 December 2026 it controls that heat pump itself, after the
go-live checklist above. Expect changes between versions, and read the
[changelog](CHANGELOG.md) before upgrading.

## What's next

Planned, not in a release yet. Each part arrives switched off, and runs in Shadow or passes
a simulator evaluation before it can act.

- **0.12, room control** (built, in the next release, off by default):
  - A trend term in the room feedback. Underfloor heating answers hours late, so the
    controller also looks at how fast the room warms or cools, not only how far it is
    from its target.
  - The simulator learns that an inverter pump has a higher minimum speed in cold
    weather, so it reproduces the real starts and stops.
  - A floor stop: ovenbird knows when the pump runs at its minimum speed. There, a lower
    setpoint stops the compressor, so ovenbird lowers it only when it means to stop.
  - The heating mode is remembered across a restart.
- **0.13, price and solar planner** (planned):
  - Day-ahead prices and a tariff model: fixed, day/night or dynamic, with net
    metering, a feed-in price or no export value.
  - Hours to avoid; the default is 17:00 to 20:00.
  - The house's floor and walls as a heat store: warm up in cheap or sunny hours and coast
    through the expensive ones, within a comfort band you set (default +1.0 / −0.5 K).
  - On cold nights, when the pump's minimum output is more than the house needs, ovenbird
    decides when each run starts and how much heat it delivers.

## Getting started

To run it, see [docs/deploy.md](docs/deploy.md): the container, its settings, and how to
keep it in shadow until you are ready. On a home network that is never reachable from the
internet you can switch the login off with `OVENBIRD_AUTH=off`
([when that is acceptable](docs/deploy.md#authentication-off-lan-only)); behind a reverse
proxy set `OVENBIRD_TRUSTED_PROXIES`. With newer HeishaMon firmware, switch on the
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

## Ask an AI assistant

`ovenbird-mcp` is an [MCP](https://modelcontextprotocol.io) server that lets Claude Code,
Claude Desktop or another MCP client read your heat pump through the HTTP API: the current
state, why the setpoint is what it is, history, alarms, energy and COP. Give it a key of its
own from **Advanced → Access & API → AI assistant**: a read key for questions, or an operate
key with its action tools (boost, away, pause, wood stove) switched on. The page shows the
ready-to-copy setup for Claude Code and Claude Desktop. See [docs/mcp.md](docs/mcp.md).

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
| `packages/mcp` | `ovenbird-mcp`: a stdio MCP server over the HTTP API, so an AI assistant can answer questions about the heat pump |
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
- [docs/upgrading-0.9.md](docs/upgrading-0.9.md): what changes when upgrading to 0.9
- [docs/mcp.md](docs/mcp.md): the MCP server for AI assistants
- [docs/data-export.md](docs/data-export.md): exports and pulling the data
- [docs/room-sensors.md](docs/room-sensors.md): room sensors, such as the Sonoff SNZB-02D, and how to set them up
- [docs/control-interface.md](docs/control-interface.md): the interface between the control algorithm and the service
- [docs/decisions/](docs/decisions/): owner decisions
- [ui/README.md](ui/README.md): UI primitives, tokens, tests
- [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), [CHANGELOG.md](CHANGELOG.md)

## Credits

ovenbird stands on the shoulders of fantastic open-source work, and would not exist
without it. Thank you to everyone behind these projects:

- [HeishaMon](https://github.com/heishamon/HeishaMon): the open-source board and firmware
  that connects Panasonic Aquarea heat pumps to MQTT. Its contributors decoded the pump's
  protocol and documented every topic; ovenbird talks to the pump only through it.
- [HeishaMoNR](https://github.com/edterbak/HeishaMoNR) by Ed ter Bak: a great effort that
  brings smart heat pump control to HeishaMon, built entirely in Node-RED.
- [Open-Meteo](https://open-meteo.com) ([GitHub](https://github.com/open-meteo/open-meteo)):
  the free weather API behind the forecasts and the historical weather (weather data by
  Open-Meteo.com, CC BY 4.0).
- [Home Assistant](https://www.home-assistant.io) ([GitHub](https://github.com/home-assistant/core)):
  the room sensors, the notifications and the integration with its dashboard card.

## License

Apache License 2.0, see [LICENSE](LICENSE).

---

<p align="center"><sub>Made by <a href="https://dinkellabs.com">DinkelLabs</a></sub></p>
