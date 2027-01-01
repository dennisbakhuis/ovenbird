# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project aims to follow
[Semantic Versioning](https://semver.org/).

## [0.12.1] - 2027-01-01

### Added

- **Cycling floor: raise late, release in steps** (off by default). The legacy floor keeps
  the setpoint at or above `outlet − 1.5 K` in the minimum-run window and so raises at the
  first outlet reading at which the pump would slow down by itself: after a start or a
  defrost the setpoint climbs up to +3 K, the compressor stays fast, and when the window
  ends the setpoint falls back at once and the pump stops. With `control_cycling_raise`
  `late` the floor is `outlet − control_cycling_late_raise_at_k` (1.75 K), a raise goes back
  into the pump's hold band in one write, a flip from the mild to the cold frequency floor
  during a run opens a new window, and after the window the setpoint comes down at most
  1 K per `ramp_dwell_s`, without a deadband. For `control_cycling_release_max_s` (30 min)
  it stays above the outlet's stop margin unless the room has been above its target (by
  more than one sensor step) during the release, which latches for the rest of it; a raise
  in the release does not undo a step within `ramp_dwell_s` unless the outlet already meets
  the pump's stop rule. Past that bound the steps go
  on without the margin, so the release never drops more than 1 K at once. Only the run's
  first flip to the cold floor opens a window, and while restart memory supplies the inputs
  the release holds. Notes say what it did, e.g. "late raise: outlet 36 ≥ sp 34 + 1.75 →
  keep ≥ 34.50 °C" or "stepped release 37 → 36 °C"; a decision records `cycling_phase` and
  the state `floor_window_at`, `floor_flipped`, `floor_warm` and `floor_step_at`, only in
  `late` mode and only while set. With `late`, `control_cycling_late_raise_at_k` must lie
  below `control_cycling_stop_delta_k` (validation code `late_raise_not_below_stop`).
- **Simulator: the pump's frequency hold band** (`band_hold_k`, off by default): hold up to
  +1.5 K, fall from there and faster from +2 K, on the 0.25 K outlet reading.
- `insight/daily` has `thermostatic_starts`: the compressor starts that do not follow a
  defrost (a start in a minute with `Defrosting_State` on, or within 5 minutes after one, is a
  defrost restart). `compressor_starts` is unchanged. Computed from the 1 min rollups, `null`
  without defrost data; the `daily` table is unchanged. The Energy tab shows it under wear, and
  `get_energy_daily` carries it.
- MCP read tools `get_config` (effective value, source and default; without a filter only
  the fields that differ from their default, with a group or prefix every field they
  match), `get_commands`, `get_runs`, `get_weather` and `get_shadow_divergence`.

### Fixed

- `GET api/v1/insight/daily?days=31..90` answered `500` when the window reached past the
  command journal retention: `writes` is `null` there and the reply model required an integer.

## [0.12.0] - 2026-12-30

### Added

- **Room trend term** (off by default). Underfloor heating answers hours late, so the room
  feedback can also look at how fast the room warms or cools: two filters of the measured
  room give its slope, and `control_feedback_trend_td_s` (seconds of look-ahead) times that
  slope, clamped to `control_feedback_trend_limit_k`, is added to the error before the gain.
  The integrator still sees only the error, and target steps cannot kick the term because it
  reads the measured room. It is frozen when the room is untrusted or on the fall-back
  sensor, in stove mode and its tail, in summer, at go-live and after a gap. The note shows
  the slope and the term, e.g. "trend -0.10 K/h → +0.30 K".
- **Floor stop: no compressor stop by a rounding step** (off by default). At its lowest
  compressor frequency the pump cannot slow down, the outlet runs 1–2 K above the
  setpoint, and a 1 K lower setpoint can make the pump stop itself. The controller now
  knows the frequency regime (`off`, `mild_floor`, `cold_floor`, `modulating`, `unknown`)
  from the compressor frequency and the pump's own outside reading. With
  `control_cycling_floor_stop` `on`, a decrease at a floor that would meet the stop rule is
  held (`floor_hold`) unless the calculated setpoint is at least
  `control_cycling_floor_stop_k` (1.5 K) lower or the room is above its target and still
  rising; such a stop is recorded as `deliberate_stop` with a note, e.g. "lowering to 30 °C
  stops the compressor (20 Hz mild floor, outlet 32.4 °C): room +0.25 K, rising". The
  minimum run and the safety limits still decide first, and stove mode (with its tail) and
  the summer switch are never checked. `shadow` only records
  `would_hold` or `would_stop`. Harness invariant `floor_stop`; the golden streams are
  unchanged.
- **Simulator calibration against the live pump.** The plant model gains three optional
  parts, all off by default so existing runs and the golden streams are unchanged:
  - a wider steady restart margin while the next run would start on the pump's raised
    cold floor (`start_steady_cold_extra_k`);
  - an hourly profile of the internal gains (`q_int_hourly_w`, 24 values, may be
    negative) for what the building network misses at each time of day;
  - a replay of signed residual heat in the closed loop (`LoopOptions.residual_heat_w`),
    with `day_blocks` and `day_block_bootstrap` to draw recorded days.

  `ovenbird_sim.identify.calibrate` holds the generic steps: the true outside temperature,
  the capacity refit on steady running minutes, the start gaps per floor regime, the
  residual heat, its hourly profile and cycling figures per regime. A local-only test checks
  a fitted private plant against the live house when the private files are present.

### Fixed

- **No more `mode_unknown` after a restart.** The broker's retained HeishaMon values are not
  fresh, and HeishaMon confirms unchanged ones only in its full dump every 300 s, so after
  every restart the controller refused for up to 5 min. The service
  now remembers, from the latest journalled decision, what HeishaMon last confirmed and
  when. A retained value that is unchanged since then counts at its real age, up to 660 s,
  while HeishaMon is alive and has not rebooted or dropped out since; a changed value waits
  for HeishaMon. The controller decides and records on these values, but nothing is sent
  while any of them is restored: every write is skipped ("inputs from before the restart")
  until HeishaMon confirms the inputs live, and writes are arbitrated on live values only.
  `control_restart_memory_enabled` (on) switches the memory off. The note says which
  values came from before the restart and how old they are. The golden streams with a
  restart change accordingly.
- **Setpoint page layout shift and two flaky end-to-end tests.** The Setpoint page locked
  its cards with whole-pixel heights while their real heights are fractional, which shifted
  the layout by a fraction of a pixel on the first hover; it now uses the exact height. The
  ⚙ link test pins a normal cycle minute instead of a random one (hold and refusal minutes
  have no terms and so no link), and the crosshair test compares to 0.05 px.

## [0.11.1] - 2026-12-26

### Fixed

- **The start ramp no longer stops the compressor right after a start.** It took its cap
  from the outlet on the first tick after a start, while the outlet still read the cold
  loop; the outlet then surged several kelvin within a minute, the setpoint sat far under
  it and the pump stopped the compressor (live: 9 of 32 starts ran under a minute, and each
  one kept the setpoint low for the 15 min dwell). Now:
  - the ramp waits `control_ramp_settle_s` (120 s of run time) before its first cap;
  - the cap is the outlet rounded up to a whole degree minus 1 K, as HeishaMoNR's soft
    start does, so rounding cannot put the setpoint 1.5 K under the outlet;
  - a compressor stop under the cap restores the setpoint at once, without the dwell.

  In the simulator streams, runs under 30 minutes fell from 42 to 18 and setpoint changes
  from 520 to 484. The golden streams are regenerated for this change.

## [0.11.0] - 2026-12-24

### Added

- **House curve** (off by default). ovenbird learns, nightly from the last 60 days, how much
  heat the house loses per degree, the free heat (with the sun as a regressor) and how much
  the floor gives per degree, plus a cycling calibration for low load. From that it computes
  the water temperature the house asks for at the room target and the expected outside
  temperature. Days in Shadow count.
  - **Modes:** `off`, `advise` (shown next to every decision, no effect) and `on` (the approved
    curve replaces the heating curve's value, within 3 K of it and inside the safety limits).
  - **Learning proposes, you approve:** a candidate is approved, rolled back or refitted
    from Settings → Heating or `POST control/house-curve/approve|rollback|refit`; the approved
    figures are ordinary advanced settings (`control_house_curve_*`, audited, versioned).
  - **Forecast lead** (`control_forecast_lead_*`, off): the outside temperature the curve
    uses blends the measurement with the forecast of the next 6 h, corrected for the
    thermometer's offset, with fallbacks to the measurement.
  - **Insights → House curve:** heat loss over outside temperature, the floor, the water
    needed and the next 48 hours; `GET insight/house-curve` and `/forecast`, the MCP tool
    `get_house_curve`.
  - **Mode `on` is locked** (`house_curve_on_locked`): the simulator evaluation did not
    pass it ([docs/evaluation/house-curve.md](docs/evaluation/house-curve.md)), so a change
    to `on` is refused; an `on` already stored or set in the environment still loads, with a
    warning, and runs as `advise`, so the rest of the configuration stays in force. This
    release ships the house curve as advice only.
  - The sun's gain is learned but its use in control stays locked
    (`house_curve_sun_locked`): its evaluation did not pass either. Switching it on is
    refused; a stored one runs without the sun.
  - Decision records carry `house_curve_*`, `outside_effective_*`, `control_gap` and
    `integral_reset_k`; help in English and Dutch; a decision record in `docs/decisions`.

### Changed

- With the house curve on, the room correction's integral is limited to 1.5 K.
- The table `house_curve_candidate` is added to `config.db` without a schema bump, so an older
  image still starts.

### Fixed

- **The room correction's integral no longer winds up while ovenbird does not control the pump.**
  In Shadow beside a warmer controller the integral kept integrating, concluded that the curve
  was too warm and reached its negative limit; after go-live it unwound slowly and the first
  night was too cold. The integral now holds while ovenbird's setpoint does not reach the pump
  (Shadow, off, paused, released, refused, a command hold, a spent write budget). It starts at
  zero when ovenbird takes control again after a configured Shadow or off, always, or after a
  pause, a foreign-writer hold or a missing publishing adapter that lasted at least 6 hours
  (`control_feedback_go_live_reset_after_s`). A refusal, a failed verification or a spent
  write budget freezes it but never resets it. The record shows `control_gap` and
  `integral_reset_k`.

## [0.10.1] - 2026-12-23

### Fixed

- `GET api/v1/openapi.json` (the API reference on Advanced → Access & API) answered `500` in
  the Docker image: the contract build imported the test helpers, which the package leaves
  out. A test now imports every module without them, and the CI image check calls the API.
- Flaky tests fixed at the root: work and CPU-time budgets instead of wall-clock limits,
  bounded property-test data, and the real-service comparison on a virtual-time event loop.

### Changed

- **CI in two tiers.** Every pull request and push to main runs the fast tier in about five
  minutes: the tests split over three jobs and the Playwright suite over three. The full tier
  (the day shift gate, now one test per scenario over four jobs, and the real-service
  comparison) runs for control-relevant changes, nightly, by hand and with the `full-ci`
  label. One aggregate check, `ci-ok`, gates merging.
- **Faster releases.** The release workflow no longer reruns CI: it checks that CI passed for
  the tagged commit on main, builds amd64 and arm64 natively in parallel and joins them into
  the multi-arch image, in a few minutes instead of about half an hour.
- `make ci-local` and `make ci-local-full` run the CI jobs in Linux containers before a push.

## [0.10.0] - 2026-12-23

Everything ovenbird can do is now visible in the app, with full help.

### Added

- **Access & API** (Advanced → Access & API), in four tabs:
  - **You and the login:** your role and how you got it, whether the login is on, the admin
    user, trusted proxies, and the publish gates. Each environment-only setting names its
    `OVENBIRD_*` variable.
  - **API keys:** named keys with the role read or operate, for scripts or an AI assistant.
    The secret is shown once and only its SHA-256 is stored. A key can be revoked at once,
    which also closes its live connections, and can be given an expiry. "Last used" is
    shown, and the audit log has a row for every key.
  - **API:** the address, examples, and a searchable reference built from the OpenAPI
    document, which the service now serves at `GET api/v1/openapi.json`.
  - **AI assistant (MCP):** the MCP tools, plus "Create a key for the assistant" with
    ready-to-copy commands for Claude Code and Claude Desktop.
- A role badge in the top bar.
- `GET api/v1/system/access` for the login, token and gate overview.
- **ntfy and the watchdog (dead-man) ping** can be set in Settings → Alerts, with a test
  button for every channel. An environment value still locks the field.
- **The data the app did not show yet:**
  - the capture export (input for the replay and simulation tools) and the `carry` option;
  - CSV downloads for a signal and for the decision table;
  - a diagnostics zip;
  - who asked for a boost or away, and until when;
  - installation and environment settings, always visible read-only.
- **Help:**
  - new topics: login and roles, API keys, the API, the AI assistant, the watchdog ping,
    pump power and the wall panel, This device, Sensors, and the installation settings;
  - a section for every go-live check, every pro pump setting and every House card;
  - the thin topics are expanded, and every page and tab opens its own topic;
  - a short "?" on every card, and short help for every setting, including the expert and
    environment-only ones.
  - Tests keep the help complete.

### Security

- **A key always caps, never widens:** with the login off (`OVENBIRD_AUTH=off`), a request
  that presents a key gets exactly that key's role. A wrong, expired or revoked key, or any
  other credential that is not a valid key, gets `401` and counts towards the lockout. A
  request without credentials stays open admin on the LAN.
- **Revocation:** a revoke takes effect before the answer, on HTTP, WebSockets and live
  passes, also when the backup snapshot fails. A pass bought with a key ends at the key's
  expiry.
- **Key names:** unique under Unicode case folding, and never containing " from ", so the
  audit actor `key <name> from <ip>` cannot be read two ways.
- **Audit budget:** the operate-action budget is kept per principal (each key, the operate
  token, open access); the admin login and ingress are never budgeted.
- **ntfy and dead-man secrets** are write-only in the API, the audit log, exports and
  diagnostics. A dead-man URL with credentials in it is refused.
- **MCP:** `ovenbird-mcp` warns when it runs without a key.

### Upgrade

- `config.db` moves to schema 4 (API keys, audit principal). A 0.9.x image refuses it, so
  keep the copy from before the upgrade to go back. After restoring an older snapshot,
  check the API keys (see `docs/deploy.md`).

## [0.9.3] - 2026-12-23

### Security

- **Lockout per IPv6 `/64`**: failed logins of an IPv6 client count for its whole `/64`, so
  guesses spread over one household's addresses share one lockout. When the admin username
  fails from 20 or more sources within an hour the service logs a warning; it never locks
  the username out everywhere, which would let anyone lock the admin out.
- **Audit budget per principal**: the daily cap on rows of operate actions counts the
  operate token (and open access with authentication off) over all its addresses, 500 a
  day each; the admin login and ingress are no longer counted, so a token used from several
  places can no longer push the owner's own pause and boost rows out of the audit.

### Changed

- `ovenbird-mcp`: `get_access` also reports whether the login is on or off. Checked against a
  live service: all read tools answer.

## [0.9.2] - 2026-12-23

The fixes of security audit run 2 (29 findings, none critical or high) and of a live UI audit,
the end of the Shadow page's refetch loop, compressed and cached replies, an option to run
without authentication on a home network, and an MCP server for AI assistants.

### Added

- `ovenbird-mcp` (`packages/mcp`): a stdio MCP server over the HTTP API, so an AI assistant can
  answer questions about the heat pump. Read tools for the status, the latest decision and why,
  decisions and history over a range, alarms, energy and COP per day and per month, year or
  season, the schedule preview, boost, away and features, and the caller's role. The action
  tools (boost, away, pause, wood stove) exist only with `OVENBIRD_MCP_ACTIONS=on` and need the
  operate token. It refuses a token over plain http to a public host. See `docs/mcp.md`.
- **Authentication off for a LAN-only install**: `OVENBIRD_AUTH=off` (environment only) serves
  every client on the local network (loopback, private, link-local and IPv6 ULA addresses) as
  admin and refuses everyone else, a request through a proxy that is not in
  `OVENBIRD_TRUSTED_PROXIES` included. It refuses to start together with an admin password or a
  token, and in Home Assistant app mode. Behind a trusted proxy the request must name its
  client in `X-Forwarded-For`, and the `Host` must be a local name or address. Advanced ›
  Health shows a warning while it is off.
- **`OVENBIRD_TRUSTED_PROXIES`**: the CIDRs of a reverse proxy in front of ovenbird. For those
  peers the client address comes from `X-Forwarded-For`, so the lockout, the audit and the
  WebSocket shares see the real client and not the proxy.

### Performance

- **The Shadow page no longer refetches in a loop**: it fetched its divergence data about 14
  times a second while open (since 0.4.0). An expanded numeric signal row on Activity did the
  same with its hour of history.
- **Compressed replies**: JSON, JS, CSS, HTML and SVG of 1 kB or more are gzipped; the first
  load drops from about 1.6 MB to under half a megabyte. The hashed files under `assets/` are
  cached for a year (`immutable`); `index.html` is never cached.

### Changed

- Insights › Energy: the month charts start at the first month with data and label the highest
  and the latest bar; COP has its own colour. The degree-days chart keeps archive-only months.
- Settings › Sensors: a filter and a "Selected only" toggle for long Home Assistant entity
  lists.
- The schedule editor's headings no longer skip a level; the Weather, Insights and version links
  on Home have a larger touch area.
- Forecast rows are kept for 400 days by default instead of forever.

### Security

- **The Home Assistant token stays with its URL**: a session takes the URL and the token
  together, and when the connection changes or is removed during a slow connect, the old
  endpoint gets no token; the input connects to the new one instead.
- **Bounded HeishaMon input**: a `stats` counter or Wi-Fi value beyond 2^53 is left out of
  the heartbeat, so it can no longer end the MQTT session or break the board rates. At most
  128 distinct board signals (`1wire/*`, `s0/*`, `opentherm/*`) are kept; further ones are
  counted and dropped, also before history, and a parse error of a board signal is kept only
  once the signal is known. An unexpected error while applying one MQTT message is logged and
  no longer ends the session.
- **Bounded history signals**: history keeps at most 4096 signals and refuses samples of new
  ones beyond that; retention removes signals left without samples and rollups.
- **Bounded Home Assistant input**: subscription events are kept only for subscribed entities,
  with at most 128 attributes each (plus the ones ovenbird reads) and none longer than 1024
  characters; a frame nested too deeply to decode, or a timestamp out of range, is dropped as
  malformed instead of crashing the input.
- **HeishaMon `Offline` notices** are counted at most once per 55 s and written to
  `config.db` at most once a minute (and at shutdown).
- **A failing configuration hook** (board alarms, notifier, HA, retention, MQTT, weather) is
  logged and no longer stops the hooks after it or the new configuration version.
- **Admin lockout behind a proxy**: a valid token is never refused because of the lockout; a
  locked Basic login keeps answering 429 even with the right password, so the lockout is no
  password oracle. Locked and pinned keys are no longer evicted early, and the refusal-audit
  quota counts per source and principal.
- **Bounded API work**: at most two streamed exports at once (429 beyond), shared and cached
  `insight/daily` runs (429 beyond eight different requests in flight), a per-principal share of the WebSocket slots with slots kept for
  operate and admin and a lifetime of about an hour (the UI reconnects unnoticed), and a row
  limit on the step-60 query of record-only signals. The audit table caps refused logins and
  operate actions per day.
- **Journal**: the end of a boost or away period names the actor, not the client address.
- **Dead-man URL**: control characters are refused, and its path and query are redacted from
  every notification status.
- **Weather**: the forecast and archive fetch follow no redirect, keep only the requested days
  and hours, refuse oversized replies and turn every decode failure into a normal retry. Weather
  rows have their own journal queue, so they cannot crowd out decisions, commands and alarms.
- **MCP server**: refuses an `OVENBIRD_URL` with a user name or password in it.
- **Notifications**: each channel and the dead-man ping have their own worker, and a send that
  gets no answer is cut off after 15 s.
- **Control**: a held pump switch-off is repeated only when ovenbird actually sent it, so a
  Shadow-only episode handed to Auto during a hold goes through the switch-off checks first.
  During a safety hold a queued water setpoint is released only when it is below both the
  reported and ovenbird's own verified value, so a forged reading cannot release a higher one;
  right after a restart, before a value is verified, only the lowest allowed setpoint goes out.
- **Release and container**: the BuildKit and QEMU images of the release job are pinned by
  digest; the ownership repair skips hard-linked files; a CSV cell is also neutralised when a
  formula character follows leading whitespace.

## [0.9.1] - 2026-12-22

The published image with the 0.9.0 changes. 0.9.0 was tagged, but its image build stopped on
the golden check and three phone page heights.

### Fixed

- The synthetic weather of the simulator is rounded to six decimals, so `math.cos` and `math.sin`
  differing in the last bit between Linux and macOS can no longer move the pump's outdoor reading
  across a rounding step. The golden streams are now the same on both.
- The phone height budgets of the Status sub-pages make room for the HeishaMon card.

## [0.9.0] - 2026-12-19

Parity with the HeishaMoNR flow that ovenbird replaces: ovenbird now knows the pump's power
state and can switch the pump off for a wood stove or the summer, records everything the
HeishaMon publishes, shows degree days and COP per month, year and season, watches the board,
offers pump settings in a pro mode and follows time schedules. Nothing in the control changes
until the matching option is switched on, apart from the wall-panel awareness below.

### Added

- **Pump power.** ovenbird reads `main/Heatpump_State`. A pump switched off at the wall panel
  (not by ovenbird) counts as the whole system being off: no intents, no stove detection, no
  room alarms, the room integrator is frozen, and an info alarm `pump_off_panel` says so. When
  the pump comes back, the start ramp applies and the integrator keeps its earlier value.
- **Optional power-off** for a wood-stove episode and for the summer switch
  (`control_stove_power_off`, `control_summer_power_off`), with hysteresis either absolute
  (off at 23.0 °C, on below 22.5 °C) or relative to the room target in effect (off at
  target + 2.0 K, on below target + 1.5 K), and shortest times off (20 min) and on (30 min).
  Ownership starts only after the pump has reported the off command verified. A wall-panel "on"
  during such an off period holds until the episode ends. Pause, Off and stop leave the pump
  off. Shadow records what it would do. The compressor minimum run and a defrost are respected.
- **Full HeishaMon recording.** All 144 `main/*` topics, text values, the complete `stats`
  message, `1wire/*`, `s0/*` and `opentherm/*` are stored. Only the 56 control signals feed the
  controller. The live snapshot stays small; `GET snapshot?all=true` adds the rest.
- **Daily table.** One row per local day, kept forever, built nightly and on migration from the
  rollups and the monthly archives.
- **Export for a pulling job.** `GET export/capture` streams the capture format (`{"t","k","p"}`
  lines) with a repeat of unchanged values every 300 s, so replay and the simulator work from
  ovenbird data. `export/series` takes `carry=false` so a daily pull has no carried-in first value.
- **Grid and solar inputs** (Settings → Sensors): import and export energy counters (several
  tariffs are summed), grid power or one net-power signal with a sign option, PV power and PV
  energy. Grid import and export, PV, the self-consumption and the share of the heat pump's
  electricity from PV are kept per day. `derived/grid_surplus_w` is available as a signal.
- **Degree days** from the daily table, with the base temperature (default 18 °C) and an option for
  the Dutch weighted variant. Days before ovenbird started are filled from the Open-Meteo
  archive, together with 30-year normals per month.
- **Month, year and season views** under Insights → Energy (`GET insight/periods?by=month|year|season`):
  COP, kWh per degree day, starts, defrosts, grid and PV, the degree days against the normal, a
  scatter with a fit, and the season against the last one. A heating season runs August to July;
  SCOP is season heat divided by season electricity.
- **HeishaMon health card** on Status: Wi-Fi, voltage, free heap, MQTT reconnects, read errors per
  kind, offline notices per day, uptime, firmware and 30-day charts; lifetime counters (starts,
  defrosts, run hours, highest compressor frequency) from the daily table; the board's own
  settings (listen only, 1-wire, S0, OpenTherm) read from `http://<host>/getsettings` when
  `heishamon_host` is set (`GET system/heishamon`, `GET system/heishamon/settings`).
- **Board alarms** for the read-error rate, a reconnect burst, low free heap and a weak Wi-Fi signal,
  each with a threshold, and one switch (`board_alarms_enabled`).
- **Pro mode for pump settings** (`pump_pro_enabled`, administrators only, off by default): quiet
  mode priority, powerful mode, holiday mode and the backup heater's outdoor temperature, delay,
  start delta and stop delta, plus the one-time actions force defrost and reset the pump error
  (`POST pump/actions/{id}`). Out-of-range values are refused, never clamped; writes are
  verified, spaced and journalled like the existing three pump settings.
- **HeishaMoNR control options**, all off by default: an upward room-correction limit of up to
  15 K (above 5 K needs pro mode and a confirmation), a frequency-based soft start (restart the
  hold while the compressor runs above 21 Hz, or 36 Hz for a T-CAP pump below 5 °C, at most 7
  times), the scheduled quiet level during a defrost, and a fall-back to the pump's own room
  thermostat after hours of silence from the room sensor.
- **Schedules** (Settings → Comfort): up to 16 entries with weekdays, a time and optional
  conditions that set the room target, the quiet level, pump power, or switch wood-stove
  detection, the summer switch and the day shift. The latest entry in effect applies, so a
  restart changes nothing. Away and boost win over a schedule, and the plan term stays on top.
  `GET control/schedule/preview` lists the coming changes, and Home shows the next one.
  A schedule that switches the pump off and never on again is applied only after you confirm
  the warning `schedule_power_never_on`.
- `GET api/v1/auth/me` returns the role of the caller; the UI knows it at start.
- `OVENBIRD_READ_TOKEN`: a bearer token of the read role only, for a job that pulls the export
  and insight endpoints. It is an environment variable only (Docker deployment); the Home
  Assistant app has no option for it.
- New validation codes for grid units and signals, schedule entries and the correction limit,
  and new alarm and reason codes; they are listed in `docs/api-v1.md`.

### Changed

- The daily and rollup storage no longer keeps 1 min rollups for record-only and `heishamon/*`
  signals; step 60 is rebuilt from the raw samples.
- The live snapshot no longer carries the record-only signals: about 9.7 kB instead of about 25 kB.
- A pump setting change that cannot go out within 2 minutes is dropped, and a one-time action
  whose publish failed is not retried.
- ovenbird no longer promises never to switch the pump off. It can, only for a wood-stove episode
  or the summer switch (or a schedule) and only when the option is on. The pump keeps its own
  frost protection while it has mains power. `docs/design.md` and `docs/control-interface.md` say so.

### Fixed

- A browser tab that slept for days reconnects and reloads at once when it wakes; it no longer
  shows a stale Service time.
- Gate fixes found while building this release: power ownership is never claimed without a
  verified off; a room dip cannot clear a wall-panel "on"; the UI shows ovenbird's own off also
  while paused, Off or in Shadow; a stale restart does not leave the summer state wrong; a
  counter glitch to 0 or a reset is not read as consumption (and more than 600 kWh a day is
  refused); an unchanged value is not read as a gap; a refill of the archive keeps existing
  values; uptime wrap after a board restart no longer starts a false alarm; the board's host
  is checked when it is fetched.
- Final-gate fixes: an episode that only "would switch the pump off" (Shadow or paused) and is
  then handed to Auto or resumed waits for the compressor minimum run, the minimum on time, a
  defrost and a hot-water run before it switches the pump off; a hold no longer repeats a
  switch-off whose cause was switched off meanwhile (the next tick switches the pump on); a cold
  room while ovenbird has the pump off (schedule, summer switch, wood stove) still raises
  `room_below_floor`, and the alarm now names that cause (message, `detail` `pump_off_by`,
  advice in the notification and the UI).

### Security

- The HeishaMon host is never contacted at a loopback, link-local or multicast address. The check
  covers every address the name resolves to and is made at the time of the request.
- The read token cannot write and cannot fetch the nine admin-only reads (configuration export,
  signals list, audit, diagnostics, archive export, the month, year and season archives and the
  HeishaMon board settings).
- **Bearer lockout per token.** A failing bearer token is locked out under a keyed fingerprint
  of that token (never the token itself), so a job retrying a stale token no longer locks out a
  valid operate or read token from the same address. A valid token is refused only while the
  address has failed with more than 32 different names or tokens (guessing), which locks the
  address's overflow key for up to 300 s. Wrong tokens of one value still lock out that value.
- An operate or read token that starts or ends with whitespace is refused at startup (a header
  value is stripped, so it could never match).
- Pro settings are refused on the server when pro mode is off, whatever the UI shows.

### Upgrade notes

See also [docs/upgrading-0.9.md](docs/upgrading-0.9.md).

- **Database.** Schema versions 7 to 10 run at the first start: text samples and the daily table
  (7), a daily basis and coarser record-only rollups (8), per-day weather and grid columns (9)
  and the weather location (10). Measured at about 1 to 1.5 s on databases of 150 to 400 MB. Make
  a backup first as usual. An older image does not corrupt the migrated database: 0.8.7 keeps
  running on a schema 10 `history.db` with the history off and retries, and drops the
  `control_schedule_*` settings at its next configuration save. To go back, restore the
  pre-upgrade backup (or import the configuration export) and do not save settings on 0.8.7;
  see [docs/upgrading-0.9.md](docs/upgrading-0.9.md#going-back-to-087).
- **More data.** Recording every topic adds samples. Expect the database to grow noticeably
  faster; the "long" retention preset (31 days raw) keeps it bounded.
- **New alarms are on by default.** The board alarms are on; the pump-off alarm `pump_off_panel` is
  info only. Switch the board alarms off with `board_alarms_enabled` (Settings → Alerts).
- **Open-Meteo archive.** With the weather forecast on, ovenbird asks the Open-Meteo archive for
  the days before its first day and for the normals. The first fill is bounded, then one request
  a day. Switch the weather off to avoid them.
- **Control.** Nothing changes unless an option is switched on, except that a pump switched off
  at the wall panel is now recognised and treated as the system being off.
- **First deploy in Shadow.** Check on the decision log that a wall-panel off and on is
  recognised and, on a stove evening, that it says what it would switch off and on, before handing
  control over with the power-off rules on.
- **Prefect.** A pulling job can use `OVENBIRD_READ_TOKEN` instead of the admin login; see
  `docs/data-export.md`.

## [0.8.7] - 2026-12-16

The published image with the 0.8.5 changes. 0.8.6 was tagged, but its image build stopped on
an end-to-end test that depended on timing.

### Fixed

- The lost-connection test holds the mock reconnect instead of racing it, and the Status tests
  each use their own mock state, so the UI tests no longer depend on the runner's speed.

## [0.8.6] - 2026-12-16

The published image with the 0.8.5 changes below. 0.8.5 was tagged, but its image build stopped
on a phone page-height check that had no margin for the CI runner's taller text.

### Fixed

- Every phone page-height check in the UI tests allows the same rendering margin between macOS
  and Linux.

## [0.8.5] - 2026-12-16

### Fixed

- Buttons that open a page (such as **Setup n/8: continue** on Status) were unreadable in the
  installed app: the production build lost the order of its style layers, so link colours won
  over button colours, buttons lost their weight and small buttons their size. Only the built
  app showed it; the development server did not.
- Dark theme: the alarm badge and the solid red buttons have dark text on red (5.6:1).
- The electric power value on Insights → Heat pump is readable (5.3:1).
- Settings → This device no longer redraws itself when the configuration arrives, which lost a
  choice made while it loaded.
- A setting link (⚙) clicked before the settings had loaded now reaches its setting.

### Changed

- The UI end-to-end tests run against the production build, with a text-contrast check on every
  page and on states such as Shadow, holds, alarms and failing notifications.

## [0.8.4] - 2026-12-16

### Added

- A colour scheme switch in the top bar: one tap moves automatic → light → dark.

### Fixed

- Primary buttons that open a page (such as Open on the Setup guide) had text in the button's
  own colour and could not be read; a global link colour overrode them.
- Clicking a row on Insights → Why opened Replay instead of that period.
- Accessibility: the go-live counts reach 4.5:1 contrast; no skipped heading levels; visible
  text is part of every button's name; the top bar is the page header and landmarks are unique;
  scrolling regions take keyboard focus; the Why time links and Replay day cells are at least
  24 px; reduced motion keeps highlights and the busy spinner.

### Changed

- Dutch texts load only when Dutch is used, halving the texts on a first visit in English.
- A clear heading scale (page 24 px, card titles 19.2 px, sub-headings 15 px over 14 px body).
- Severity and state show as tinted grounds instead of side stripes, and boxes inside cards
  lost their frames; the phone control line has room above and below.
- The README has new screenshots and a full list of what ovenbird does.

## [0.8.3] - 2026-12-16

### Changed

- The comfort card on Home follows the clear water style fully: a white card with the cobalt
  line in light, the normal card colour in dark, instead of the apricot and mauve grounds.

## [0.8.2] - 2026-12-16

The first published image with the 0.8.0 changes below. 0.8.0 and 0.8.1 were tagged, but
their image builds stopped on e2e checks that behaved differently on the CI runners.

### Fixed

- The Replay e2e test reads the chosen time in the browser's time zone, and two Status
  tests drop their stand-in responses when they end.

## [0.8.1] - 2026-12-16

Not published as an image; use 0.8.2.

### Fixed

- The phone page-height budgets of Status and the Setup guide in the e2e suite allow for
  the taller font rendering on the CI runners.

## [0.8.0] - 2026-12-16

A reorganised and restyled UI. The service and its API are unchanged. Not published as an
image; use 0.8.2.

### Changed

- **Navigation in five areas**: Home, Insights (Energy, Heat pump, Weather, House, Why),
  Status, Settings and Advanced (Go-live, Shadow, Replay, Signals, Health, Data). The same
  five areas are used on phone and desktop. Advanced is shown in the menu when **Expert view**
  is on (Settings → This device, off by default, remembered per device). Old links
  (`#/setpoint`, `#/pump`, `#/activity/holds`, `#/system/trial`, old settings sections and
  so on) are redirected with their query.
- **Settings in 11 task-based sections**: Comfort & away, Quiet hours, Wood stove, Alerts &
  notifications, My house, Heating, Sensors, Pump protection, Connections, Data & backup
  and This device. The Features page is gone: each feature's switch sits at the top of its
  own section, and the overview lists what is switched on. Every field has exactly one place.
- **Home**: a comfort card that combines the verdict, room temperature and states (stove,
  summer, away, boost, paused), quick actions (comfort −/+, Boost, Away, Stove, Pause; a
  switched-off feature shows "Turn on"), a 24-hour forecast strip, the today chart with
  boost, away and quiet hours shaded, energy today and a folded pump line.
- **Status** replaces Activity and the System overview: one card per problem with what it
  means, what ovenbird does and what you can do (release a hold, pause, undo the last
  settings change, download diagnostics, open the setting involved), a connections line
  and the mode, then the timeline and the alarm, hold, command and audit tabs.
- **Names**: Setpoint is now Why, Pump is Heat pump, System is Advanced, Compare is Shadow,
  Trial is Go-live, Emitter is Heating type, WAR is Weather compensation, Behaviour is Pump
  protection, and "Review" is "Check and apply" (English and Dutch).
- **Look**: a lighter "clear water" style with white cards on a pale blue ground, cobalt
  for everything you can press, a warm comfort card and a softer dark theme. A test checks
  WCAG contrast for the main colour pairs in both themes.

### Added

- **Quick save**: the comfort target, boost and away defaults, summer threshold, quiet
  hours, the wood-stove switch and alert preferences save without the review, with an
  Undo. Changes made within the service's one-change-a-minute limit are combined and saved
  with a countdown; the daily limit of 30 changes still applies. Every save is a new
  settings version, admin only.
- **Settings search** in English and Dutch (labels, config keys and synonyms); a result
  opens and highlights the field, also when it is in a fold or only shown in another state.
- **Setup guide**: eight steps from connecting to HeishaMon to comfort and quiet hours,
  each linking to the setting, then the Watching → Trial run → In control track.
- **Insights → Energy**: today, week and month figures for electricity, heat and
  efficiency, space heating against hot water, and pump wear (starts, run time, defrosts).
- **Links from Why to the setting behind each term and limit**, and "Replay this period"
  on each decision episode and in the review dialog.
- Help topics for Status, Insights, Settings, Boost, Away, Summer mode, Sun day shift, the
  start-count alarm, Data & backup and Advanced; the Start-here guide is rewritten.

### Fixed

- The archive switch on Advanced → Data no longer applies a setting without the review.
- A temperature that rounds to zero shows "0" instead of "−0".

## [0.7.0] - 2026-12-15

### Security

- **Failed-login lockout**: a locked entry is never evicted, a source holds at most 32
  username keys (further usernames share one overflow key), and the configured admin user
  and the operate token are always counted on their own, so a flood of usernames can no
  longer reset or hide a lockout.
- **A short admin password is reported**: below 12 characters the service still starts, but
  it logs a warning and `GET api/v1/system/about` has `admin_password_short` (for the admin
  only), shown on the System page.
- **The 64 kB body limit is enforced while the body streams in**, also for chunked bodies
  without `Content-Length` (`413`).
- **Host check without an admin password**: a loopback-only service answers `400 invalid
  host` (WebSocket: close 1008) when the Host is not localhost, a loopback address or the
  host of an `OVENBIRD_HTTP_ALLOWED_ORIGINS` entry, which closes DNS rebinding. Credentials,
  ingress and the health path are unaffected.
- **The Supervisor token stays with the Supervisor**: in app mode a Home Assistant URL
  change without its own token is refused (`token_required`), and a stored URL to another
  host without a token is ignored.
- **Bounded queries** (`400`): a trial or baseline period of at most 30 days, a history
  request of at most 200,000 points over all signals (raw mode shares the budget), and a
  decision series of at most 1,500 buckets of the step.
- **Peer input no longer stops the service**: a huge integer in HeishaMon `stats` and a
  malformed Home Assistant message are dropped (and logged) instead of ending the ingest.
- **WebSocket limits**: at most 8 live connections per source for the read and operate
  roles, and 4 of the 32 slots are kept for the admin role. Admin connections (also all
  browsers behind ingress or one reverse proxy) are bounded only by the total.
- **Notifications and the dead-man ping have a total deadline** (transport timeout plus
  5 s); a timeout counts as a failed send. Sends run on their own two threads, one at a
  time per channel, so a slow server cannot tie up the threads the rest of the service
  uses. The diagnostics bundle reports the history writer's dropped samples and journal rows.
- **One replay at a time**: a new replay is refused (`409`) while one, also a cancelled
  one, still runs.
- **Journal rows survive a sample flood**: decisions, commands, alarms, state and forecasts
  have their own history queue lane and are never evicted by samples; `dropped_overflow`
  counts samples only.
- **Envelope rule proof needs an admin**: corrections recorded from broker readings stay
  `recorded` until an admin confirms them (`POST api/v1/trial/envelope-proof`); the go-live
  checklist item is ok only when confirmed.
- **Bounded refusal audit**: refused-request rows keep at most 200 characters of path and
  reason, and `auth_refused` rows older than 90 days are pruned daily; every other audit
  row stays append-only.
- **Safe import path in the container**: the image runs from a root-owned working directory
  with `PYTHONSAFEPATH=1`, and the launcher starts the service with `python -P`, so files in
  `/data` are never imported.

### Changed

- A new replay answers `409` while another still runs.
- Out-of-range queries answer `400`: a trial or baseline period over 30 days, a history
  request over 200,000 points, and a decision-series window of more than 1,500 buckets of
  a `step` the caller named (without a `step` a long window still answers, capped at 1,500
  points).
- Recorded envelope rule corrections need an admin's confirmation (Trial page, or
  `POST api/v1/trial/envelope-proof`) before the go-live item turns ok.
- The config store moves to schema 3. A downgrade to 0.6.x needs the backup taken before
  the upgrade; 0.6.x refuses the migrated `config.db`.

## [0.6.6] - 2026-12-12

### Added

- **An on/off switch for ovenbird**, like the on/off switch of another controller. The
  pause and resume of an `auto` installation are now shown as one switch (System → Mode),
  and switching on needs the operate role instead of admin, so the Home Assistant
  integration can offer it as a switch entity. Off keeps ovenbird reading and deciding
  and sends nothing; the pump keeps its values.
- **The first start in auto comes up switched off**: a new installation, one changed
  from Shadow to Auto, and one already in Auto when it is upgraded from an earlier version
  (switch it on once afterwards). So the go-live change can be deployed ahead of the
  switch day and nothing is sent until someone switches ovenbird on. Later starts keep
  the switch where it was. A simulated pump starts on.

## [0.6.5] - 2026-12-11

### Changed

- **Quiet around a start** (Settings → Features, Quiet mode; still off by default) now
  sets quiet mode *before* the start: as soon as a run ends the start level is requested,
  so the next run starts quiet instead of being capped a minute or more into the burst
  of high compressor speed many units run at first. New settings
  `control_quiet_start_arm` (on) to switch that off, and
  `control_quiet_start_min_outside_c` (−5 °C): below it quiet mode is not used around a
  start, so a restart on a cold night keeps full power. The start level now defaults to
  3 (was 2). A hot-water run releases the start level. The decision record carries
  `controller_state.quiet_start_armed`.

### Documentation

- The README describes the project anew: why it exists, how a decision is made, what it
  writes and never writes, how it holds when something is wrong, Shadow and the checked
  hand-over, and a table of the features. New screenshots of the Compare, Trial, Pump,
  House and Weather pages (mock data).
- The deployment guide, README and app documentation say to switch on HeishaMon's
  **Installer settings** topic group: newer firmware leaves it off by default, and it
  carries `Max_Pump_Duty` and `Pump_Flowrate_Mode`. Without `Max_Pump_Duty` ovenbird never
  sends a pump-duty command and the pump snapshot stays incomplete.

### Fixed

- After switching the yearly archive on or off in System → Data, Settings → Data showed
  the old value until the next refresh (up to 15 s). It now shows the new one at once.

## [0.6.4] - 2026-12-09

### Added

- The Home Assistant notification channel also accepts a **notify entity**, the form newer
  integrations such as Telegram use (one entity per recipient, `notify.<name>`). The field
  is the same: before each send ovenbird asks Home Assistant whether the name has a state.
  An entity is called with `notify.send_message` and the name as `entity_id`, a service by
  its own name as before. When Home Assistant cannot answer, the send fails and counts as
  a failed delivery.

## [0.6.3] - 2026-12-09

### Added

- The envelope rule for the HeishaMon as text. The service renders it from the current
  safety limits and setpoint register (`safety_net.rule_text` in `GET api/v1/system/about`)
  and the Safety net card on the System page shows it with a copy button, so the rule on
  the board cannot drift from the band ovenbird clamps with. The rule acts only when the
  setpoint stayed outside the band for three checks, so it does not race ovenbird's own
  correction after the outside temperature moved. Before, the rule was
  described but its text was nowhere to be found. `docs/deploy.md` has a new section
  "Envelope rule": what it does, why it is needed, how to install, declare and prove it.

- The silence that is normal for an on-change room sensor is a setting (Settings, Room:
  "Normal silence" and "Silence that is not normal", stored as
  `control_room_alive_decay_start_s` and `_end_s`, defaults 3 h and 8 h as before). A
  coarse sensor in a steady room stays silent for hours; with the fixed 3 h its cooling
  feedback was reduced and the go-live checklist warned although nothing was wrong. Both
  were display-only expert values.

- Two more channels for alarm notifications next to ntfy, in any combination:
  **Telegram** (a bot token and a chat id; `sendMessage` as plain text) and a **Home
  Assistant notify service** such as `notify.mobile_app_phone`, called through the Home
  Assistant connection ovenbird already has. Both are set in the app with the new
  `PUT api/v1/config/notify` (admin; kept in `config.db` outside the configuration
  versions like the HA connection, the bot token write-only, audited as
  `notify_connection` without secrets) or by `OVENBIRD_NOTIFY_TELEGRAM_TOKEN`,
  `OVENBIRD_NOTIFY_TELEGRAM_CHAT_ID` and `OVENBIRD_NOTIFY_HA_SERVICE`, which lock the field.
  A change takes effect without a restart. `GET api/v1/notifications/status` adds
  `configured` (any channel) and `channels` (per channel: server, a target without
  secrets, sent, last sent, last error, failure streak, failing); `health` adds
  `failing_channels`. The schema has a new group `notify`, the codes a set
  `notify_channel`.

### Changed

- `notify_min_severity`, `notify_events` and `notify_language` are ordinary settings
  (group `notify`, basic) that can be changed in the app with `PUT api/v1/config`; before
  they came from the environment only, which still sets and locks them. A change reaches
  the notifier without a restart.
- A message goes to every configured channel and counts as delivered once every one
  accepted it; a retry goes only to the channels that failed. Failures are counted per
  channel: `notify_failing` is raised when one channel failed 3 sends in a row, names it
  (also while another channel still delivers) and clears once no channel is at that
  streak. The health verdict is `failing` while any configured channel's last send
  failed, and `untested` while a newly configured channel has not sent anything yet.
- `POST api/v1/notifications/test` sends to every configured channel and reports each in
  `test.channels` (also in the `notify_test` audit detail); it answers `409` only when no
  channel is configured. The go-live checklist's notifications item accepts any channel
  and no longer says that only ntfy is missing.
- The dead-man ping is optional: without one the go-live checklist's notifications item
  is `ok` once alerts arrive and says no dead-man ping is set (recommended); one that is
  set but fails or has not succeeded still makes it `warn`.
- The diagnostics leave out the Telegram chat id, the Home Assistant notify service and
  the HA host of the channels.

- The room item of the go-live checklist says how long the sensor has been silent and
  names the setting, instead of "held long; reduced authority".
- `docs/design.md` no longer says a wizard installs the envelope rule: the owner pastes
  the text on the board.

## [0.6.2] - 2026-12-06

### Fixed

- A browser tab that was left open and woke after hours no longer shows a racing clock,
  as if the installation ran a simulation. The page estimates the speed of the service
  clock from the snapshot times; a single jump in that time was taken for a clock running
  up to 3600 times faster. A faster clock is now only accepted when two measurements in a
  row agree.

## [0.6.1] - 2026-11-29

### Fixed

- The first page load after an upgrade no longer comes up with empty charts or missing
  styles behind a reverse proxy with a rate limit. The UI is now built as one stylesheet
  and a few large script files (a cold Home load sends about 37 requests instead of about
  124), and a read that is refused with HTTP 429 is retried up to three times before it
  counts as failed. Stored history was never affected.

## [0.6.0] - 2026-11-28

The house model of 0.5.0 is removed and replaced by a simple heat-loss estimate; the sun
day shift, boost, away, a summer switch and a few smaller features arrive, each with its
own switch. Upgrade notes: [docs/deploy.md](docs/deploy.md#upgrading-from-050).

### Added

- House basics (`GET api/v1/insight/basics`, setting `house_basics_enabled`, on by
  default): the heat loss of the house in W/K with its band, the outside temperature at
  which no heating is needed, the loss now, tonight and on the design day, the heat the
  heat pump delivers now and over 24 h, and the heat the floor can give at each water
  temperature. Pure Python from the 15 min rollups, with no learning step; it shows no
  number until about 10 qualifying heating days are in the history. Days with a
  wood-stove episode or an away period are left out.
- Sun day shift (`control_dayshift_*`, off by default): on a sunny, mild day the room
  target rises a little inside a day window (0.5 K, 09:00 to 17:00) and in the night
  after it drops a little (0.5 K from 23:00), ending 4 h before the comfort time (07:00)
  so the floor heating has the room back by then. The rule needs the sun to be there now
  and not only forecast, needs 2 h at the full boost before a night may set back, ends
  the boost for the day once the room reaches the boosted target (reason `room_warm`)
  and starts a set-back only while the room is at least 0.5 K above comfort. `shadow`
  records what it would do (`derived/dayshift_shadow_k`, journal `dayshift`) without
  changing any decision. `on` applies it, but is experimental: no setting passed the
  simulator evaluation (a house with large sun-facing windows overheats;
  [docs/evaluation/dayshift.md](docs/evaluation/dayshift.md);
  `python -m ovenbird_sim.evaluate dayshift`), so `on` is valid only together with the new
  setting `control_dayshift_experimental_ok` (off by default; `dayshift_on_needs_ack`
  otherwise, also when the acknowledgement is taken back while `on` is set). In
  Settings → Features a checkbox under the switch states the risk, `On` is offered only
  once it is ticked, and an "Experimental" pill marks the feature while it is on.
  `GET api/v1/control/dayshift` and `GET api/v1/control/features` say `experimental` and
  `on_available`. Replay rebuilds the shift of a recorded `on` tick. State in `GET api/v1/control/dayshift`. The bound of every rule plan slice is
  now a setting, `control_plan_rule_max_k`, and a set-back lowers the comfort-floor alarm
  with it.
- Boost (`POST`/`GET`/`DELETE api/v1/control/boost`, operate): a temporary room target,
  -3 to +2 K from comfort or an absolute target, for 15 min to 12 h (defaults
  `control_boost_default_k` 1 K, `control_boost_default_s` 2 h). It replaces a plan slice,
  survives a restart, is journalled (`boost`) and audited; a wood-stove episode or the
  summer switch pauses it, a manual stove start ends it.
- Away (`PUT`/`GET`/`DELETE api/v1/control/away`, operate): the room held at
  `control_away_target_c` (16 °C) until an end time, back to comfort
  `control_away_comfort_lead_s` (6 h) before it. While set, the comfort-floor alarm
  follows the away target, the day shift pauses (guard `away`) and the house basics leave
  the days out (`excluded.away`). Setting away ends a boost; a boost is refused while away.
- Boost and away on the Home page: the controls to start and end them, and a note when
  one is paused.
- Summer switch (`control_summer_*`, off by default): above 18 °C of a 24 h outside mean
  the controller asks for the safety minimum setpoint with the room feedback frozen
  (reason `summer`, journal `summer_mode`); heating resumes 2 K below the limit.
- Quiet mode after a compressor start (`control_quiet_start_*`, off by default, 10 min at
  level 2), and `control_quiet_enabled` to ignore the quiet windows.
- `compressor_starts` warning: more than 4 starts in each of two consecutive hours or
  more than 30 in 24 h (`safety_starts_*`); a defrost's restart is not counted.
- `GET api/v1/control/features`: every switchable feature with `off`, `shadow`, `on` or
  `active_now`. The settings schema gives each field its `feature` and a `read_only` flag
  for the expert tier.
- Settings has a Features section: one switch per feature and a pill that shows what it
  is doing right now; Overview counts the features that are on.
- Retired journal and audit codes of 0.5.0 (`model_plan`, `house_learn_run`) show a
  neutral "Retired" text in the app instead of the raw code.
- The service version is shown next to the logo in the top bar ("v0.6.0") and, on the
  phone, at the top of the More page; both link to System, where the About card is.

### Removed

- The house model of 0.5.0: the three-node model with its eight parameters, the nightly
  learner (a child process of the service, `make learn`, the separate learner container
  and its `Dockerfile` target) and its trust gates, champion and challenger, pins and
  bounds, the insulation score and the curve proposal. What was tried and why it stopped:
  [docs/notes/house-model-attempt.md](docs/notes/house-model-attempt.md) and
  [docs/decisions/2026-11-28-house-model-removed.md](docs/decisions/2026-11-28-house-model-removed.md).
  The code is kept at the git tag `v0.5.0`.
- The planners built on it: the model plan (`control_model_use` and the
  `control_model_*` settings, `derived/model_plan_*`) and the experimental water planner
  in the core package. The generic plan hook stays.
- The endpoints `GET api/v1/insight/house`, `.../house/history`, `.../house/run` (`GET`
  and `POST`), `.../house/whatif`, `.../house/balance`, `.../house/series`,
  `.../house/control` and `POST .../house/proposal/draft`.
- The settings groups of the learner and the model: `house_learn_*`, the pins and limits
  of the heat loss, the time constant, the solar aperture and the internal gains, the
  learning days, tolerance and left-out days. They are ignored on load; the facts about
  the house stay. Model files in `<data_dir>/models` are no longer read.
- The House tabs Model, Control, Learning and What if, the what-if and the model plan
  card. The scientific libraries numpy and scipy left the image.

### Changed

- The House page shows the house basics instead of the model: the heat loss with its
  band, the loss now, tonight and on the design day, the heat from the heat pump and
  what each water temperature gives, the days left out and the heat by outside
  temperature.
- The image is smaller again, from about 356 MB to about 146 MB.
- `control_cycling_max_raise_k` is an advanced setting (was expert).
- Internal: the version has one source, the installed package metadata, and
  `make bump VERSION=x.y.z` sets the remaining places ([docs/releasing.md](docs/releasing.md));
  a check in `make lint` requires numpy docstrings; one polling helper serves the UI;
  several refactors; far fewer sleeps in the tests.

### Fixed

- The "Live connection lost" banner no longer shows on every page load: it waits for the
  first connection attempt to finish.

## [0.5.0] - 2026-11-27

### Added

- House page with five tabs: Overview, Model, Control, Learning and What if. House is in
  the desktop navigation.
- The service runs the house model learner itself, as a low-priority child process that
  refits the model every `house_learn_interval_h` (a week by default) in the night window,
  or at once with Run now (`POST api/v1/insight/house/run`; state in
  `GET api/v1/insight/house/run`). Settings `house_learn_enabled` and
  `house_learn_interval_h`. A run card on the House page shows the state, the next run and
  the last failure, and a timeline shows the models so far. The separate learner container
  stays possible for source builds; a lock file lets it run next to the built-in learner.
- House facts as starting points for the model: build period, occupants, heated volume,
  window area and orientation. The measurements overrule them.
- Pins and limits for what the model learns: a minimum and maximum for the heat loss, the
  time constant, the solar aperture and the internal gains. Equal values pin the quantity.
  A minimum above its maximum is refused (`house_bounds_order`). The next learner run
  applies them. Parameters fitted at a limit are listed (`at_bound`), and when the limits
  cost clearly more than 0.05 K or 15 % of room error the learner flags it
  (`validation.constraint_cost`).
- Learning settings: days to learn from and to test on, the tolerance for a new model and
  the days to leave out. Days can also be left out from the room-error chart. All house
  settings are edited on the House page through the same review-and-apply bar as Settings.
- Three trust checks, one per use (`credibility.gates`): heat loss (the score, the curve
  proposal and the heat balance), room dynamics (the what-if cool-down and the room-target
  plan) and sun response (not used yet; kept for a later version of the model plan). The page says in plain numbers how well the
  model predicts: skill against "the room stays as it is" at 1 to 24 hours, and the typical
  error and bias of the 24-hour prediction on days the model had not seen. It also says
  whether the weather so far was enough to learn from (`excitation`, `credibility.needed`).
- Every learner run re-checks the model in use on the newest data
  (`champion_revalidation`). A model that stops predicting better than "the room stays as
  it is" no longer counts as credible.
- What if: what the house needs to hold a comfort temperature at an outside temperature,
  with sun and a wood stove, from the learned model or, without one, from the house facts
  (`GET api/v1/insight/house/whatif`).
- Heat balance: heat pump, loss, sun, internal gains and what the building stores right
  now (`GET api/v1/insight/house/balance`). It notes the 12 hours after a wood-stove
  episode and shows no storage then.
- The room against what the model predicted 24 hours earlier, for the last 14 days
  (`GET api/v1/insight/house/series`). It marks wood-stove and left-out periods.
- Model plan in shadow (Settings → Model plan, `control_model_use`). The learned model looks
  at the forecast sun and outside temperature over the next hours and computes every quarter
  hour how far the room target should be set back before free heat arrives or raised before
  a loss arrives, at most 0.5 K down and 0.3 K up by default. `off` is the default; `shadow`
  computes and records the plan with no effect on any decision; `on` is locked and refused
  (`model_use_on_locked`). A plan is only made while the model is promoted, credible,
  recently re-validated and accurate enough, the forecast is fresh, the room value is
  trusted and no wood-stove episode runs or ended less than 12 hours ago (the recovery tail survives a
  restart). The Control tab shows the verdict and the blocking guards, and
  `GET api/v1/insight/house/control` the switch, the guards and the computed offsets of the
  last 7 days. New settings
  `control_model_max_setback_k`, `control_model_max_preheat_k`, `control_model_horizon_h`
  and `control_model_max_rmse_k`. The forecast steers only when the model plan is `on`.
- Offline evaluation of the model plan (`python -m ovenbird_sim.evaluate model-plan`):
  8 scenarios with paired weather replicas, sensor noise, wrong models and shifted
  forecasts, and a gate with three outcomes. Neither the target shift nor the experimental
  water planner in the core package passes it, so the service issues only room-target
  slices. See `docs/evaluation/model-plan.md` and
  `docs/decisions/2026-11-28-model-plan-after-evaluation.md`.
- The app names the deice mode of a running defrost when the heat pump model is known:
  "Defrosting · mode 2" on Home and on the Pump page, with what it means for the water
  pump. `api/v1/snapshot` carries the live `defrost`.
- System → About this installation shows the heat pump model and whether ovenbird knows its
  defrost facts.
- A capped wood-stove episode without a recorded end is reported as a warning in the run
  status and the insight.
- The CI workflow builds the container image.

### Changed

- The sensor pickers list Home Assistant entities that only copy the heat pump (such as
  Home Assistant's own HeishaMon integration) last, grouped as "Heat pump, via Home
  Assistant". They stay selectable. `api/v1/config/signals` marks them `pump_mirror`.
- Settings is an icon in the top bar. Settings → Home Assistant says that the heat pump
  itself is read over MQTT.
- The house model is a chain: heat flows from the loop through the emitter (floor, screed,
  radiators) into the building and out. Eight parameters are learned and the rest is held.
  Stored models load unchanged. Internal gains are reported as net free heat that cannot be
  separated from the heat loss.
- The reported heat-loss range is the envelope of the bootstrap interval and the fits on
  earlier training windows (`ua.interval_90`); the insulation score uses it.
- A new model replaces the one in use when it is credible and the old one is not, when it
  is the same house on newer data, or when it is not worse on days the old one had not
  seen. A model that is not credible never replaces a credible one.
- The image carries numpy and scipy for the learner and grows from about 146 MB to about
  356 MB.

### Security

- The learner child process no longer imports from the data directory, so a file planted
  there is never run. It also takes a lock, so two learners never write the models together.

## [0.4.1] - 2026-11-26

### Fixed

- The Home Assistant input never subscribed: the subscription went out with a lower
  request id than the registry reads before it, which Home Assistant rejects
  (`id_reuse`). The link stayed down and the room temperature stayed empty.

### Changed

- Low water flow during a defrost has its own warning, `low_flow_defrost`, instead of the
  critical `low_flow` alarm. Some heat pumps stop their water pump while defrosting by
  design. A model profile, recognised from HeishaMon's `Heat_Pump_Model`, carries the
  deice facts from the service manual: on the WH-MXC12J9E8 deice mode 2 (hot-gas bypass,
  water inlet below 27 °C) runs with the water pump off for up to 30 minutes.
- New setting **No flow during defrost** (Settings → Monitors): Automatic (default) only
  logs a mode 2 event under Activity → Alarms, Log only also logs it for an unknown model,
  Alarm always raises the warning. Low flow in deice mode 1 always raises it.
- `defrost_stuck` allows a mode 2 defrost its full length plus 5 minutes.
- `api/v1/pump/settings` reports the active pump profile.
- The settings group Room monitor is now called Monitors.

## [0.4.0] - 2026-11-25

First public release. ovenbird is a standalone controller for air-to-water heat pumps
behind a HeishaMon board. It is pre-alpha: it runs fully simulated and in shadow, and has
not controlled a real pump yet.

### Control

- The water setpoint is a sum of named terms: the heating curve (weather-dependent control,
  with its own switch and a fixed water temperature when it is off), room correction (a
  separate switch, PI on the room error with stuck-warm protection for send-on-change
  sensors), the start ramp, the cycling floor, quiet mode and wood-stove mode (automatic
  and manual, capped at 8 h). Clamps, rounding with hysteresis, dwell and a daily write
  budget sit on top.
- Safety limits that follow the emitter type and the outside temperature: a safety envelope
  that a HeishaMon rule can also enforce when ovenbird is down, a hard maximum supply,
  foreign-writer detection, holds during defrost and hot-water runs, and alarms.
- Optional pump-duty control (off by default) and an optional outside thermometer for the
  heating curve; the safety envelope keeps the pump's own sensor, and a stale, implausible
  or deviating thermometer falls back to it. Extra MQTT sensors can never stand in for the
  pump's own signals or topics.
- Every decision is recorded with its inputs, terms, binding constraint and a
  plain-language explanation.

### Modes

- **Shadow** (the default for a new installation): ovenbird reads and decides every
  minute but never sends, and System → Compare shows the difference with the pump's
  current controller. The other modes are Auto, Manual (a setpoint override) and Off;
  Auto can be paused. A trial checklist and a release step guard the switch to Auto, and
  nothing is sent unless the deployment enables commands.

### App

- Web UI (EN and NL, light and dark) with Home, Setpoint, Weather, Pump, House, Activity,
  System and Settings, help topics and a glossary.
- Settings are versioned with review, preview and rollback. Home Assistant (address and
  token), the MQTT broker (tested before it is saved, with automatic return to the previous
  broker) and extra MQTT sensors are set in the app; sensors are chosen from a live list.
- Hot water can be hidden when the pump has no tank.
- **System → Replay** replays the stored decisions of a period with the active settings,
  an older version or a draft, and shows where ovenbird would have sent something else.
  No comfort or energy claims: the house followed the recorded control.
- **System → Data**: storage report, retention presets (Short, Standard, Long, Unlimited),
  streamed exports of series and journals, a full archive, and a yearly archive that
  freezes every month and downloads per calendar year or heating season.
- House insight: a house model learned from the history proposes heating-curve changes for
  review, and gives an indicative insulation score.

### Integration and tooling

- Home Assistant app. Read-only MQTT discovery entities and a Home Assistant integration
  for writes are planned.
- Container image, deployment guide (`docs/deploy.md`) and `make shadow-check`.
- Simulated HeishaMon and plant model, a closed-loop harness with fault scenarios, a golden
  decision log that every change must reproduce, the open-loop run over recordings, and a
  converter that turns a recording into a history database for Replay.
