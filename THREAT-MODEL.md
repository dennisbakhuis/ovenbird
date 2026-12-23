# Threat model: ovenbird
<!-- threat-model-format: 1 -->

## System
ovenbird is a standalone controller for an air-to-water heat pump behind a HeishaMon board. It
runs as one container (`python -m ovenbird.launcher`, port 8099) next to Home Assistant, or as
a Home Assistant app behind the Supervisor's ingress proxy. It reads HeishaMon over MQTT, a room
temperature from Home Assistant or MQTT, and a weather forecast; it decides a water setpoint
once a minute and, only when every publish gate holds, writes it to the pump over MQTT. One
installation serves one home: single-tenant. What ships: `packages/core`, `packages/service`,
`ui/`, `Dockerfile`, `app/`. What does not ship: `packages/sim`, `packages/harness`, `capture/`
(an owner-only recorder), `dev/`, `ui/mock/`, tests and docs.

Deployment facts:
- Standalone: the service refuses a non-loopback bind without an admin password, unless the
  operator switched authentication off (`OVENBIRD_AUTH=off`, environment only, LAN only:
  local-network clients act as admin, others get 403, and so does a forwarded request from a
  proxy outside `OVENBIRD_TRUSTED_PROXIES`). It is reached on the LAN, or through a reverse proxy; it
  trusts `X-Forwarded-For` only from the addresses in `OVENBIRD_TRUSTED_PROXIES` (empty by
  default) and never `X-Forwarded-Host`/`-Proto` outside ingress. Direct internet exposure
  without a proxy is not a supported setup (assumed), and never with authentication off.
  With authentication off a presented API key caps the caller to its role; a wrong, expired
  or revoked key gets 401, never the open admin.
- App mode: ingress from `172.30.32.2` is served as admin; the direct port 8099 needs the
  admin password. Only Home Assistant admins open the panel (`panel_admin: true`).
- The MQTT broker is shared with other devices of the home (assumed); its ACLs are a
  deployment control outside this repository.
- A new installation is in shadow: commands need `control_mode=auto`,
  `OVENBIRD_ALLOW_COMMANDS=true` and the broker in `OVENBIRD_COMMAND_BROKERS`.

## Principals
- P1 Network neighbour: anything that reaches port 8099 without credentials (LAN device,
  or the internet through a proxy). Controls: HTTP requests, WebSocket handshakes, headers,
  source address. Trusted for: nothing; `read` only on a loopback bind with no password.
- P2 Foreign web page: a site open in the admin's browser. Controls: cross-site requests that
  the browser sends with stored Basic credentials or an HA session. Trusted for: nothing.
- P3 Broker client: any device or account that can publish on the MQTT broker. Controls:
  payloads and retain flags on `panasonic_heat_pump/#` and the configured MQTT input topics.
  Trusted for: values within the plausibility ranges, as readings only.
- P4 Home Assistant: the instance that ovenbird connects to with a long-lived token, and its
  users who change entity states. Controls: entity states, attributes, units, config replies.
  Trusted for: readings only; ovenbird sends it read commands only.
- P5 External services: Open-Meteo, ntfy, the Telegram Bot API, the dead-man URL. Controls:
  response status and bodies. Trusted for: nothing beyond the forecast values.
- P6 Operate token holder: the Home Assistant integration (`Authorization: Bearer`). Controls:
  pause, resume, temporary room targets, notification tests, replays. Trusted for: the
  `operate` role.
- P6b Read token holder: a scheduled data pull (`Authorization: Bearer <OVENBIRD_READ_TOKEN>`).
  Controls: nothing; it can read what the `read` role reads. Trusted for: the `read` role.
- P6c API key holder: a script or an AI assistant (the MCP server) with a key an admin made in
  the app (`Authorization: Bearer ovb_...`). Controls: what its role (`read` or `operate`,
  never `admin`) allows; an assistant's requests can be steered by untrusted text it reads
  (entity names, alarm texts). Trusted for: its key's role, until the key expires or is
  revoked.
- P7 Admin: HTTP Basic admin, or a Home Assistant admin through ingress. Controls: the whole
  configuration, release of holds, pump settings writes, archives. Trusted for: everything
  inside the publish gates and clamps.
- P8 Operator: whoever sets the container environment and volumes. Controls: environment
  variables, `/data`, the image. Trusted for: everything, including the publish gates.
- P9 Maintainers and CI: push to `main`, tags `v*`. Trusted for: releases.

## Assets
- A1 Command authority over the heat pump: setpoint, pump duty, quiet level, pump settings.
  Loss means discomfort, equipment wear or damage (`SECURITY.md`).
- A2 Stored secrets: admin password, operate token, MQTT password, the Home Assistant token
  (which can control the rest of the home), notification tokens, ntfy topic, dead-man URL,
  API key secrets (stored only as SHA-256; the secret exists once, in the create answer).
- A3 Home data: room temperatures, away periods, history and archives; they show when the
  house is empty.
- A4 The safety state: holds, latches, the pause, shadow mode, the audit and decision journal.
- A5 The release image on `ghcr.io/dennisbakhuis/ovenbird`.

## Wanted
- W1 P1 or P2 makes the service publish a command, leave shadow, release a hold, or change a
  setting that shapes commands. Where: S1, S2, S3. Why: `SECURITY.md` names authentication as
  high severity.
- W2 A command reaches the broker on a topic outside the allowlist, with a value outside its
  clamp, or while a publish gate does not hold. Where: S3. Why: `SECURITY.md` names topic
  allowlists and value clamps.
- W3 A `read` or `operate` principal performs an admin action, or an API key gets more than
  its role (also with authentication off). Where: S1, S2, S7.
- W4 A stored secret (A2) leaves the service through an API response, the WebSocket, the
  diagnostics bundle, an export, an archive or a log line. Where: S1, S2, S7. (assumed)
- W5 Forged input from P3, P4 or P5 drives the setpoint outside the safety envelope, defeats a
  hold or the foreign-writer detection, or stops the controller. Where: S3, S4, S5, S6.
  (assumed)
- W6 P1 reads home data (A3) or the configuration. Where: S1, S7. (assumed)
- W7 The container keeps root, or a link planted in `/data` redirects a privileged file
  operation. Where: S8. (assumed)

## Not wanted
(none stated yet; owners add the classes that they close as not actionable)

## Validation
- V1 A finding names the principal, the exact request, MQTT message or HA event, and the code
  path from the entry point to the sink (publish, store write, response body).
- V2 A finding on S3 names the publish gate, allowlist entry or clamp that is bypassed, and
  the config under which the path is reached (shadow or auto, env gates).
- V3 A denial of service counts when one principal below admin causes it (assumed).
- V4 Local checks: `uv run pytest packages/service/tests packages/core/tests` and the fault
  scenarios of `make fullrun-faults`; both run offline on the simulated plant.

## Surfaces
### S1 HTTP API, WebSocket and authentication
- paths: `packages/service/src/ovenbird/api/**`
- reached by: P1, P2, P6, P6b, P6c, P7
- input: method, path, query, headers (`Authorization`, `Origin`, `Sec-Fetch-Site`,
  `X-Remote-User-Name`), JSON bodies, WebSocket handshakes and `?ticket=`.
- invariants:
  - I1 Every route that changes state calls `require_role` with its role before it acts, and
    every non-GET request passes the request rules: body at most 64 kB (also while it streams
    in), `Sec-Fetch-Site` same-origin when sent, an allowed `Origin`, `Content-Type:
    application/json` and `X-Ovenbird-Request: 1`. Enforced: `api/deps.py` `require_role`,
    `check_request_rules`, `read_json`.
  - I2 Credentials are compared in constant time, and failed logins lock out the `(source,
    username)` key without blocking the configured user; a locked entry is never evicted, a
    source holds at most 32 username keys, the admin and bearer keys are pinned. Enforced:
    `api/auth.py` `credentials_match`, `bearer_matches`, `FailedAuthLimiter`.
  - I3 Only `172.30.32.2`, and only in app mode, is served as admin without credentials;
    `X-Remote-User-Name` is read only from that source. Enforced: `config/settings.py`
    `Settings.trusted_sources`, `api/auth.py` `BasicAuthMiddleware`, `api/deps.py` `principal`.
  - I4 A non-loopback bind without an admin password is refused outside app mode. Enforced:
    `config/validation/access.py` `check_bind`.
  - I5 A WebSocket handshake comes from an allowed origin or redeems a single-use pass that
    lives 30 s. Enforced: `api/auth.py` `OriginCheckMiddleware`, `LiveTickets`.
  - I6 A UI path resolves inside the UI directory. Enforced: `api/app.py` `static_file`.
  - I28 Without an admin password only localhost, loopback and allowed-origin hosts are served
    (`400`): no DNS rebinding. Enforced: `api/auth.py` `BasicAuthMiddleware._host_allowed`.
  - I29 At most 8 WebSockets per source below admin, 4 of 32 slots kept for admin. Enforced: `api/ws.py`
    `MAX_CLIENTS_PER_SOURCE`, `ADMIN_RESERVED_SLOTS`.
  - I37 An API key grants at most its own role (`read` or `operate`; an admin key cannot be
    made), with authentication on or off: with it off, a request without credentials (or
    with a blank `Authorization` header) stays open admin, a valid key is served with
    exactly its role, and a wrong, expired or revoked key, or any other non-blank
    `Authorization` value that is not a well-formed Basic login (another scheme, a malformed
    `Bearer`, a bare `ovb_…`), gets 401 and counts toward the lockout like a wrong token,
    never a fallback to admin. A well-formed Basic header is ignored with authentication off
    (there is no password). A WebSocket pass carries the key it was bought with, so a
    connection opened with it has the key's role and ends at the key's expiry. A request
    whose peer is the trusted ingress source is admin whatever key it presents: the ingress
    check comes first (unchanged behaviour; the Supervisor proxy sends no key, so this is
    not reachable in practice). Enforced: `api/auth.py` `BasicAuthMiddleware._bearer_role`,
    `_serve_open`, `_serve_open_bearer`, `presents_credential`, `_serve_pass`,
    `LiveTickets`/`LivePass`; `configstore/keys.py` `KeyRequest.parse`; the `api_key` role
    check; `api/ws.py` `Broadcaster.serve` (lifetime capped at the key's expiry).
  - I38 Revoking a key takes effect before the answer: the in-memory lookup drops it, its live
    connections close with 4001 and its WebSocket passes are dropped, and the `key_revoke`
    row is written; an expired key is refused at lookup. A failure to write
    `config.snapshot.db` afterwards is logged and stops none of this (nor a new key's answer
    and `key_create` row). A restore of an older `config.db` or `config.snapshot.db` brings
    back the keys as they were then, including one revoked later: after a restore the admin
    checks Advanced → Access & API → API keys (`docs/deploy.md` Upgrade). Enforced:
    `configstore/keys.py` `ApiKeys.revoke`, `ApiKeys.lookup`, `ApiKeys._snapshot`;
    `api/keys_api.py` `revoke_key`; `api/ws.py` `Broadcaster.close_principal`;
    `api/auth.py` `LiveTickets.revoke`.
- sinks: config store writes, control mode and holds, pump settings writes, archive delete,
  file responses.

### S2 Configuration store and secrets
- paths: `packages/service/src/ovenbird/configstore/**`, `packages/service/src/ovenbird/config/**`,
  `packages/service/src/ovenbird/system/**`
- reached by: P7 (writes), P1 to P7 (reads through S1), P8 (environment)
- input: JSON settings, options file, environment variables.
- invariants:
  - I7 The publish gates (`OVENBIRD_ALLOW_COMMANDS`, `OVENBIRD_COMMAND_BROKERS`,
    `OVENBIRD_SIMULATION`) come from the environment only, never from the store or the options
    file. Enforced: `configstore/fields.py` `NEVER_IN_STORE`, `control/guard.py`.
  - I8 A secret field is reported as `set`/`unset`, never by value. Enforced:
    `configstore/effective.py` `SECRET_FIELDS`.
  - I9 The diagnostics bundle has no secret field, and any configured secret value inside it
    is replaced by `[redacted]`. Enforced: `system/diagnostics.py`.
  - I10 The operate token has a minimum length. Enforced: `config/validation/access.py`
    `check_operate_token`. The read token has the same minimum (`check_read_token`) and must
    differ from the operate token and the admin password (`check_distinct_credentials`).
  - I30 A token never follows a Home Assistant URL change (`token_required`); an HA session
    sends only the token taken with the URL it dialed, and none once the connection changed.
    Enforced: `configstore/effective.py` `_token_follows_url`, `_base_token_elsewhere`,
    `ha.py` `HaInput._authenticate`.
  - I31 Refused-request audit rows hold at most 200 characters; only they are pruned (90 days).
    Enforced: `api/deps.py` `AUDIT_FIELD_CHARS`, `configstore/store.py` `prune_refusals`.
  - I39 An API key's secret is never stored, logged, audited, exported or returned after its
    creation: `config.db` (and so `config.snapshot.db` and backups) holds its SHA-256 and the
    first 8 characters; the list, `auth/me`, the audit (`key_create`, `key_revoke`), the
    configuration export, seeds and the diagnostics bundle carry neither secret nor hash.
    Authentication hashes the presented token and compares digests in constant time; it never
    reads SQLite. Rows are never deleted and a revocation cannot be undone (triggers). At most
    32 keys are not revoked; creating and revoking need admin and pass the request rules.
    Enforced: `configstore/keys.py` `ApiKeys`, `configstore/migrations/0004_api_keys.sql`,
    `api/keys_api.py` `key_entry`, `audit_detail`.
  - I40 Each API key is its own audit principal (`key <name> from <ip>`) with its own daily
    budget of operate rows, so one key cannot use up another's or the operate token's. The
    budget is the principal that authenticated the request (an API key by its id, the
    operate token, open access), stored with the row (`audit.principal`) and never parsed
    from the actor text, so an admin or ingress user named like a key is never budgeted
    and never uses up a key's budget. A key name cannot contain ` from ` (any case), so the
    actor reads one way, and names are unique after NFKC normalisation and case folding.
    Enforced: `api/deps.py` `principal`, `configstore/apply.py` `Actor.budget`,
    `configstore/store.py` `ConfigStore.audit`, `_count_since`, `insert_api_key`,
    `name_key`; `configstore/keys.py` `KeyRequest.parse`.
- sinks: `config.db`, settings that set clamps, safety limits and command timing.

### S3 Command path to the heat pump
- paths: `packages/service/src/ovenbird/control/**`, `packages/service/src/ovenbird/pump/**`,
  `packages/service/src/ovenbird/pumpsettings.py`, `packages/core/src/ovenbird_core/control/**`
- reached by: P3, P4, P5 (as inputs to the decision), P6 and P7 (through S1)
- input: readings, settings, operator actions.
- invariants:
  - I11 `CommandLink` in `control/adapter/publish.py` is the only code that publishes, and it
    publishes only to `<base>/commands/<name>` for the names in its allowlist. Enforced:
    `control/adapter/publish.py` `SETPOINT_COMMANDS`, `CommandLink`.
  - I12 No command is published unless the mode is `auto`, no mode hold applies, commands are
    allowed, the broker is listed, and the clock is real or the simulation checks hold; the
    guard runs at build, before release and before publish. Enforced: `control/guard.py`
    `PublishGuard`.
  - I13 Every value is clamped to its range before it is published (setpoint to the safety
    limits, pump duty and quiet level to theirs). Enforced: `control/adapter/publish.py`
    `AdapterConfig`.
  - I14 Commands respect the minimum spacing, the daily budget and the hold escalation.
    Enforced: `control/adapter/publish.py` `AdapterConfig`, `control/adapter/holds.py`.
  - I32 Recorded envelope corrections prove nothing until an admin confirms. Enforced:
    `control/envelope.py` `EnvelopeWatch.confirm`, `api/trial_api.py` `envelope_proof`.
- sinks: MQTT publish on the broker.

### S4 MQTT ingest
- paths: `packages/service/src/ovenbird/mqtt.py`, `packages/service/src/ovenbird/mqttcheck.py`,
  `packages/service/src/ovenbird/mqttsetup.py`, `packages/service/src/ovenbird/discovery.py`,
  `packages/core/src/ovenbird_core/heishamon.py`, `packages/core/src/ovenbird_core/inputs.py`
- reached by: P3
- input: topic, payload bytes, retain flag of every subscribed message.
- invariants:
  - I15 The ingest client never publishes and connects without a last will. Enforced:
    `mqtt.py` `ReadOnlyMqttClient`.
  - I16 The inbound queue is bounded, and so are the distinct board signals kept and the
    signals in history. Enforced: `mqtt.py` `MAX_QUEUED_INCOMING`, `ovenbird_core/store.py`
    `MAX_BOARD_SIGNALS`, `history/database.py` `MAX_SIGNALS`.
  - I17 An MQTT input outside its plausibility range is refused, not used. Enforced:
    `ovenbird_core/inputs.py` `MqttSignal`.
  - I18 A malformed HeishaMon payload becomes a `ParseError`, not an exception; a `stats`
    counter beyond `MAX_COUNTER` is left out, and an unexpected error while applying one
    message is logged, not raised. Enforced: `ovenbird_core/heishamon.py` `HeishaMonParser`,
    `mqtt.py` `MqttIngest.ingest`.
- sinks: readings that feed the decision, history rows.

### S5 Home Assistant input
- paths: `packages/service/src/ovenbird/ha.py`, `packages/service/src/ovenbird/hacheck.py`
- reached by: P4
- input: WebSocket messages, entity states and attributes, unit system.
- invariants:
  - I19 The client sends only read commands (`auth`, `get_config`, registry lists,
    `subscribe_entities`, `get_states`). Enforced: `ha.py`.
  - I20 A temperature without a known unit is used only when HA's unit system is metric.
    Enforced: `ha.py`, `ovenbird_core` `ha_reading`.
  - I33 A malformed HA message (also one nested too deeply to decode) is dropped, and only
    subscribed entities with bounded attributes are kept. Enforced: `ha.py` `_handle_safely`,
    `_messages`, `_merge_attributes`.
- sinks: readings that feed the decision; the HA token sent at `auth`.

### S6 Outbound integrations
- paths: `packages/service/src/ovenbird/notify/**`, `packages/service/src/ovenbird/weather/**`
- reached by: P5 (responses), P7 (URLs and tokens)
- input: admin-set URLs and tokens, response bodies.
- invariants:
  - I21 Notification HTTP uses only `http` and `https` and never follows a redirect.
    Enforced: `notify/transport.py` `urllib_transport`, `_NoRedirect`.
  - I34 A notification or dead-man send has a total deadline and runs on its own two threads,
    one at a time per channel. Enforced: `notify/transport.py` `SEND_DEADLINE_S`, `RequestRunner`.
  - I41 The notification secrets set in the app (bot token, ntfy topic and token, dead-man URL)
    are write-only: `GET config`, the audit, exports and diagnostics show `set`/`unset`; only an
    admin sets them, an environment value locks the field, and a dead-man URL with a user name
    or password, or plain http without `notify_deadman_allow_http`, is refused. The dead-man
    URL is an admin-set GET target with no host restriction on purpose (a Home Assistant
    webhook on the LAN must be reachable): only GET, no redirects, and only the status or a
    redacted error comes back, never the response body. With authentication off every LAN
    client is admin and can set it. A test (operate) reaches only the configured channels
    and URL, with its own limit. A stored notification group the environment makes invalid
    (an http dead-man URL once `notify_deadman_allow_http` is off) is dropped at start on its
    own, so the stored broker login and Home Assistant connection stay. Enforced:
    `configstore/effective.py` `validate_notify`, `field_views`, `configstore/apply.py`
    `set_notify`, `_stored_connection`, `config/validation/notify.py` `check_deadman_url`,
    `api/notify_api.py`, `notify/deadman.py`, `notify/transport.py` `urllib_transport`.
- sinks: outbound requests carrying tokens, forecast values that feed the decision.

### S7 History, export and archive
- paths: `packages/service/src/ovenbird/history/**`, `packages/service/src/ovenbird/insight/**`,
  `packages/service/src/ovenbird/replay/**`, `packages/service/src/ovenbird/trial/**`
- reached by: P1 to P7 through S1
- input: time windows, month, year and season names, export formats.
- invariants:
  - I22 Archive download and delete need the admin role. Enforced: `api/archive_api.py`
    `download_month`, `download_year`, `download_season`, `delete_archive`.
  - I23 A file name in `Content-Disposition` has only letters, digits, `-` and `_` from the
    request. Enforced: `api/export.py`.
  - I35 Journal rows have their own queue lane. Enforced: `history/writer.py` `HistoryQueue`.
- sinks: SQLite files in `/data`, zip files, CSV streams.

### S8 Container and launcher
- paths: `packages/service/src/ovenbird/launcher.py`, `Dockerfile`, `app/ovenbird/**`
- reached by: P8
- input: the ownership of `/data` entries, environment.
- invariants:
  - I24 The service never runs as root: the launcher fixes ownership, drops to
    `OVENBIRD_UID`/`OVENBIRD_GID` without supplementary groups and checks that root cannot
    be regained. Enforced: `launcher.py`.
  - I36 `/data` is never imported (root-owned workdir, `-P`). Enforced: `Dockerfile`, `launcher.py`.
  - I25 The ownership walk uses directory descriptors and never follows a link. Enforced:
    `launcher.py`.
- sinks: `chown` as root.

### S9 Web UI
- paths: `ui/src/**`
- reached by: P1 to P7 (rendered data), P3, P4 (values shown)
- input: API and WebSocket data, including entity names and MQTT topic names.
- invariants:
  - I26 Data is rendered through Svelte's escaping; no raw HTML sink. Enforced: `ui/src`
    (no `{@html}`).
- sinks: the DOM of the admin's browser.

### S10 Build and release
- paths: `.github/workflows/**`, `Dockerfile`, `ui/package-lock.json`, `uv.lock`
- reached by: P9, and the authors of pull requests (CI only)
- input: workflow triggers, dependencies.
- invariants:
  - I27 Actions are pinned by commit SHA and base images by digest; `npm ci --ignore-scripts`.
    Enforced: `.github/workflows/release.yml`, `Dockerfile`.
- sinks: the image pushed to `ghcr.io`.

## Global invariants
- G1 The service writes to the heat pump only through S3; Home Assistant and the ingest
  broker connection are read-only. Enforced: `control/adapter/publish.py`, `mqtt.py`, `ha.py`.
- G2 A missing or doubtful input holds the last command instead of guessing. Enforced:
  `control/guard.py`, `control/adapter/holds.py`.
