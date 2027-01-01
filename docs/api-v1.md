# ovenbird HTTP API v1

All paths are relative (`api/v1/...`) so the UI works behind a path prefix such as Home
Assistant ingress. JSON everywhere; timestamps are ISO 8601 UTC strings; ages are seconds.
The only API paths to the pump are an admin's write of one of three pump settings
(`POST pump/settings/{id}`; seven more in pro mode) and, in pro mode, a confirmed
one-shot action (`POST pump/actions/{id}`), which go through the command adapter like
every controller command. State-changing endpoints: the configuration (`config/validate`,
`config/preview`, `PUT config`, `config/rollback`, `config/reset-ack`), the mode
(`control/pause`, `control/resume`), wood-stove mode (`control/stove`), boost and away
(`control/boost`, `control/away`), `control/release-hold`, `pump/settings/{id}`, `pump/actions/{id}`, release control (`control/release`,
`control/snapshot`), `shadow/episodes/explain`, `notifications/test`, starting or
cancelling a replay (`replay`, `replay/{id}/cancel`) and making or revoking an API key
(`POST auth/keys`, `DELETE auth/keys/{id}`).
The response bodies are also described in `docs/openapi.json`, generated from the
service's response models (`make api-schema`); the UI's TypeScript types are generated
from it (`npm --prefix ui run api-types`), and `make api-check` fails when either is stale.
The running service serves the same document at `GET api/v1/openapi.json` (read).
Default time windows end at the service clock's "now" (the simulated time when the dev
stack runs a scaled clock) and are `[from, to)`.

## Roles and request rules

| Role | How | May |
|---|---|---|
| read | any authenticated request, or `Authorization: Bearer <OVENBIRD_READ_TOKEN>` (environment only, at least 32 characters, different from the operate token and the admin password, constant-time compare, same lockout as Basic; reads only, for a data-pulling job), or `Authorization: Bearer <read API key>` (made in the app, see [API keys](#api-keys)); without `OVENBIRD_ADMIN_PASSWORD` a loopback-only service serves requests without credentials as read | every `GET` except the ten admin-only ones: `auth/keys`, `config/export`, `config/signals`, `audit`, `diagnostics`, `export/archive`, `archive/months/{month}`, `archive/years/{year}`, `archive/seasons/{season}` and `system/heishamon/settings` |
| operate | `Authorization: Bearer <OVENBIRD_OPERATE_TOKEN>` (environment only, at least 32 characters, constant-time compare, same lockout as Basic), or `Authorization: Bearer <operate API key>` | read + `POST config/validate`, `POST config/preview`, `POST replay`, `POST replay/{id}/cancel`, `POST control/pause`, `POST control/resume`, `POST control/stove`, `POST`/`DELETE control/boost`, `PUT`/`DELETE control/away`, `POST notifications/test` |
| admin | HTTP Basic admin credentials, or a request from the Home Assistant ingress proxy (the app panel is admin-only), or with `OVENBIRD_AUTH=off` any request from a local-network client | everything |

With `OVENBIRD_AUTH=off` (a LAN-only install, never port-forwarded; see `docs/deploy.md`)
there are no credentials: a request from a loopback, RFC 1918, link-local or IPv6 ULA
client is served as admin (`via` `open`) and any other client gets `403` (a WebSocket is
closed with `1008`). Its `Host` must be an IP address, a single-label or local-only name
(`.local`, `.lan`, `.home.arpa`, `.internal`, `.localdomain`) or the host of an
`OVENBIRD_HTTP_ALLOWED_ORIGINS` entry (`400` `invalid host`). A request with a forwarding
header (`X-Forwarded-For`, `Forwarded`, `X-Real-IP`, `X-Forwarded-Host`) from a peer outside
`OVENBIRD_TRUSTED_PROXIES` gets `403` (the detail names the setting), since a proxy's own
private address would otherwise make a public route local. The request rules, the Origin
check and the security headers below still apply.

With authentication off an API key only ever **caps** the role, never widens it. These
network checks come first; then:

| The request carries | It is served as |
|---|---|
| no `Authorization` header | admin (`via` `open`), as above |
| `Bearer <valid API key>` | exactly the key's role (`read` or `operate`, `via` `key`); an admin action gets `403` |
| `Bearer <wrong, expired or revoked key>` | `401` with `WWW-Authenticate: Bearer realm="ovenbird", error="invalid_token"`, counted toward the lockout like a wrong token (`429` once locked); never a fallback to admin |
| a well-formed `Basic <base64 user:password>` | the header is ignored, as before: admin (`via` `open`). There is no admin password with authentication off, so there is nothing to check it against |
| anything else that is not blank (another scheme, a malformed `Bearer`, a bare `ovb_…` without a scheme, a malformed `Basic`) | `401` with the same `Bearer` challenge, counted toward the lockout; never a fallback to admin. A blank header is the same as none |

The environment tokens cannot be set with authentication off (the service refuses to
start), so the only bearer credentials there are API keys. A WebSocket pass bought with a key
(`POST live/ticket` with the key) keeps the key's role, ends at the key's expiry like a
connection opened with the key, and dies with the key; any other pass is ignored and the
handshake is served as open admin.

The client address is the connection's peer. Only for a peer in `OVENBIRD_TRUSTED_PROXIES`
(CIDRs, empty by default) it is the right-most `X-Forwarded-For` hop that is not itself a
trusted proxy (`unknown` for a malformed hop). This address is used for the lockout, the
refusal audit, the audit names, the live-connection limits and the local-network check.

A service without an admin password (loopback only) also checks the `Host` header: only
`localhost`, a loopback address and the host of an `OVENBIRD_HTTP_ALLOWED_ORIGINS` entry
are served; any other `Host` gets `400` `invalid host` (a WebSocket is closed with `1008`).
That stops a foreign web page from reaching the service through DNS rebinding. Requests
with credentials, ingress requests and `health` are not checked.

The lockout (`429`) counts failures per source and username, an IPv6 client by its `/64`
(one household gets a whole `/64`, so single addresses would give five free tries each): a
source holds at most 32
username keys and further usernames share one overflow key. When the table is full a key
that is locked, is the configured admin username or has used up its free attempts is kept
until its failures lapse (15 minutes); a new unprotected key is then not tracked. The
configured admin username is always counted on its own. A locked Basic login gets `429`
even with the right password, so the lockout never tells a right password from a wrong one.
A valid bearer token (operate or read) or API key is always served; wrong tokens and keys
are counted by their keyed fingerprint and, past 32 per source, under the overflow key
(one shared counter for tokens and keys: a guess is a guess, whatever it guesses). A username is never
locked out across sources (anyone could then lock the admin out); instead, when the admin
username fails from 20 or more sources within an hour, the service logs one warning per
hour that someone may be guessing the password.

Wrong credentials or a wrong token get `401` (`429` while locked out, see the service
README); a role that is too low gets `403` (for admin actions without a configured admin
password outside ingress, with authentication on: `403` "this action requires
OVENBIRD_ADMIN_PASSWORD").

The `401` carries the Basic challenge (`WWW-Authenticate`) except for background loads a
browser makes on its own (`Sec-Fetch-Dest` `image`, `font`, `manifest`, `websocket`, `audio`,
`video`, `track`): Safari sends those without the login and would otherwise ask for it again
over a page that is already open. The tab icons (`/favicon.svg`, `/favicon.ico`,
`/apple-touch-icon.png`) and `health` need no login.

Safari never sends the login on a WebSocket, so the UI opens the live connection with a
pass: `POST api/v1/live/ticket` (any role, the request rules below apply, body `{}`)
returns `{"ticket": "<random>", "expires_in": 30}` with `Cache-Control: no-store`, and
`WS api/v1/ws?ticket=<ticket>` is then served with the role of the request that got the
pass. A pass works for one handshake within 30 s; an unknown, used or expired pass falls
back to the normal login check. The Origin check applies as well. At most 32 live
connections are served in all: 4 slots are kept for the admin role and 4 more for operate,
so the read role gets at most 24. Below admin (and with authentication off) one source and
one principal hold at most 8 each; a bearer token, and each API key, is one principal
wherever it connects from, a pass counts under the principal that fetched it. A handshake
over a limit is closed with `1013`. Revoking an API key closes the live connections opened
with it (or with a pass it fetched) with `4001` ("access revoked") and drops its
outstanding passes. Every connection is closed with `4000` ("connection lifetime reached") after
at most an hour (a little less, at random); the UI reconnects at once.

Every non-`GET` request must pass, in this order (also behind ingress):

1. a body of at most 64 kB (`413`), enforced while the body streams in, so a chunked body
   without `Content-Length` is refused as soon as it passes the limit;
2. `Sec-Fetch-Site`, when sent, is `same-origin` (`403`);
3. `Origin`, when sent, is the service's own origin or one in
   `OVENBIRD_HTTP_ALLOWED_ORIGINS` (`403`). Behind ingress the own origin is Home
   Assistant's, taken from `X-Forwarded-Host`/`X-Forwarded-Proto`, which are honoured
   only from the ingress source;
4. `Content-Type: application/json` (`415`), body a JSON object (`400`);
5. the header `X-Ovenbird-Request: 1` (`403`). It forces a CORS preflight that is never
   granted: no CORS headers are sent at all.

Refused state-changing requests are audited (`auth_refused`, at most 5 per source and
principal a minute and 1000 a day in total). Rows of the actions the operate role can
trigger (pause, resume, stove, boost, away, notification test) are kept to 500 a day for the
operate token, 500 a day for open access and 500 a day for each API key, each counted over
every address it uses; the admin login and ingress have no budget. The budget follows what
authenticated the request (an API key by its id), never the text of the audit actor, so an
admin user name that reads like a key never counts against one. Rows over a budget are
dropped (the action still runs). The audit actor is `admin from <ip>`,
`operate token from <ip>`, `read token from <ip>`, `key <name> from <ip>` (an API key),
`open access from <ip>` (authentication off), or under
ingress `<X-Remote-User-Name> (Home Assistant via ingress)` (the header is trusted only
from the ingress source; without it `ingress (Home Assistant admin)`).

Every response carries `Content-Security-Policy: default-src 'self'; connect-src 'self';
img-src 'self' data:; style-src 'self' 'unsafe-inline'` (plus `; frame-ancestors 'self'`
outside ingress) and `X-Content-Type-Options: nosniff`.

## `GET api/v1/auth/me` (read)

```json
{"role": "operate", "via": "token", "admin_configured": true, "auth": "on"}
```

A caller with an API key also gets `key` (absent for every other caller):

```json
{"role": "read", "via": "key", "admin_configured": true, "auth": "off",
 "key": {"id": "Xb3k...", "name": "MCP laptop", "role": "read", "purpose": "mcp",
         "expires_at": "2027-03-23T10:00:00Z"}}
```

The role of the caller (`read`, `operate`, `admin`) and how it was granted (`ingress`,
`basic`, `token` for either environment token, `key` for an API key, `anonymous` for a
loopback service without a password, `open` with authentication off); `admin_configured` is whether an admin login
exists (or ingress, or authentication is off); `auth` is `on`, or `off` with
`OVENBIRD_AUTH=off` (the UI then warns that anyone on the network can control the pump). No secret
is returned; sent with `Cache-Control: no-store`. The UI loads it at start and after a
login to show or hide the controls a role cannot use; the service still decides every
request.

## `POST api/v1/live/ticket` (read)

```json
{"ticket": "<random>", "expires_in": 30.0}
```

A single-use pass for `WS api/v1/ws` (see Roles and request rules); sent with
`Cache-Control: no-store`.

## API keys

Named bearer keys made and revoked in the app (Advanced → Access & API), next to the two
environment tokens. A key has the role `read` or `operate`, never `admin`; a purpose `api` or
`mcp` (for an AI assistant through [the MCP server](mcp.md); the purpose only changes the help
the app shows); and an optional expiry in whole days (1 to 3650). It is sent like a token:
`Authorization: Bearer ovb_...`.

- **The secret** is `ovb_` and 43 URL-safe characters (256 random bits). It is in the answer
  to `POST auth/keys` and nowhere else, ever: `config.db` keeps only its SHA-256 and its first
  8 characters (`prefix`, to recognise it). It is never logged, never in an audit row, the
  configuration export, a seed, the diagnostics bundle or any `GET`.
- **Checking a key** never reads the database: the service hashes the presented token and
  looks the digest up in memory (constant-time compare of the digest). A key that has expired
  or is revoked is refused (`401`).
- **Revoking** takes effect before `DELETE` answers: the next request with the key gets `401`,
  its live connections close with `4001`, its WebSocket passes are dropped. The row stays,
  listed as `revoked` (the newest 100 revoked keys are listed); a revocation cannot be undone.
- **At most 32 keys** are not revoked at a time (an expired key keeps its slot and its name
  until it is revoked). The name is 1 to 64 printable characters without leading or trailing
  spaces and without ` from ` (any case), so the audit actor `key <name> from <ip>` reads one
  way; it is unique among the keys that are not revoked, compared after Unicode
  normalisation (NFKC) and case folding (`Straße` and `STRASSE` are the same name).
- **Last used** (time and client address) is written at most once a minute per key.
- Making and revoking a key need **admin** and are audited (`key_create`, `key_revoke`, with
  the id, name, role, purpose, prefix and expiry). What a key does is audited as
  `key <name> from <ip>`, and each operate key has its own daily budget of audit rows.

Refusals answer `{"detail": {"code": "<code>", "message": "<text>"}}`:

| Status | `code` | When |
|---|---|---|
| 422 | `unknown_field` | a field other than `name`, `role`, `purpose`, `expires_in_days` |
| 422 | `name_invalid` | name empty, longer than 64, padded with spaces, not printable, or containing ` from ` |
| 422 | `role_invalid` | role not `read` or `operate` (there are no admin keys) |
| 422 | `purpose_invalid` | purpose not `api` or `mcp` |
| 422 | `expiry_invalid` | `expires_in_days` not a whole number from 1 to 3650 or `null` |
| 409 | `name_taken` | a key that is not revoked has this name (ignoring case and Unicode composition) |
| 409 | `key_limit` | 32 keys are not revoked |
| 404 | `not_found` | no key with this id |
| 409 | `revoked` | the key is already revoked |

### `GET api/v1/auth/keys` (admin)

```json
{
  "keys": [
    {"id": "Xb3kq0Jm9sT1aZ7c", "name": "MCP laptop", "role": "read", "purpose": "mcp",
     "prefix": "ovb_Q2xa", "state": "active",
     "created_at": "2026-12-23T10:00:00Z", "created_by": "open access from 192.168.1.20",
     "expires_at": "2027-03-23T10:00:00Z",
     "last_used_at": "2026-12-23T10:05:12Z", "last_used_from": "192.168.1.31",
     "revoked_at": null, "revoked_by": null}
  ],
  "environment": [
    {"source": "environment", "role": "operate", "variable": "OVENBIRD_OPERATE_TOKEN", "set": true},
    {"source": "environment", "role": "read", "variable": "OVENBIRD_READ_TOKEN", "set": false}
  ],
  "active": 1,
  "max_active": 32
}
```

The keys newest first; `state` is `active`, `expired` or `revoked`; `active` counts the keys
that are not revoked (expired ones included). `environment` lists the two environment tokens
(set or not); they are changed in the service's environment only. No secret and no hash is
ever part of the answer; sent with `Cache-Control: no-store`.

### `POST api/v1/auth/keys` (admin)

```json
{"name": "MCP laptop", "role": "read", "purpose": "mcp", "expires_in_days": 90}
```

`purpose` defaults to `api`, `expires_in_days` to `null` (never). Answers `201`, with
`Cache-Control: no-store`:

```json
{"key": {"id": "Xb3kq0Jm9sT1aZ7c", "name": "MCP laptop", "role": "read", "purpose": "mcp",
         "prefix": "ovb_Q2xa", "state": "active", "...": "as listed"},
 "secret": "ovb_Q2xa..."}
```

Store the secret now: it is never shown again. A lost secret cannot be recovered; revoke the
key and make a new one.

### `DELETE api/v1/auth/keys/{id}` (admin)

Body `{}` (the request rules apply). Revokes the key at once (see above) and answers
`{"key": {..., "state": "revoked", "revoked_at": "...", "revoked_by": "admin from 192.168.1.20"}}`.

## `GET api/v1/health`

```json
{"live": true, "ready": true, "version": "0.12.0", "api_version": 1,
 "checks": {"mqtt": "connected", "heishamon": "alive", "ha": "disabled", "history": "ok",
            "alarms": "ok", "weather": "disabled"}}
```

`live` is false only when the process is broken (used by the container health check);
`ready` is false while any required dependency (MQTT, HeishaMon liveness) is down or a
critical alarm is active.
`checks` values: `connected` / `disconnected` / `alive` / `dead` / `disabled` / `ok` /
`starting` / `error`; `checks.alarms` is the highest active alarm severity (`ok`, `info`,
`warning`, `critical`), `starting` before the first safety evaluation or `disabled`
without a control loop. `checks.history` is `ok` while history is being written, `starting` until
the history writer has opened the database (normally about a second after start), or `error`;
`ready` is unaffected by `starting`. `checks.weather` is the forecast: `disabled` (not
opted in or no location), `starting` (no issue yet), `ok` or `stale` (the newest issue
is older than 3 h); it never affects `ready`.

## `GET api/v1/snapshot`

Query `all` (`false` by default): the snapshot holds every signal except the record-only
HeishaMon signals (the catalogued topics the controller never reads, all `extra/*` and
`optional/*`, and the board's own `1wire/*`, `s0/*` and `opentherm/*` sensors; a plain MQTT
input keeps its signal whatever its id). `all=true` adds them, for a page that lists every
signal (the UI's Signals page polls it). The WebSocket snapshot is the default one: with a
full HeishaMon board it is about 10 kB instead of 25 kB every 5 s. History, the monitors and
the control read every signal regardless.

```json
{
  "at": "2026-01-14T18:00:00Z",
  "heishamon": {"alive": true, "last_heartbeat_age": 3.2, "lwt": "Online"},
  "links": {"ha": true, "mqtt": true},
  "signals": {
    "main/Outside_Temp": {"value": 3, "unit": "°C", "label": null, "age": 12.0,
                          "held": 3600.4, "max_age": 330.0, "alive_by": null,
                          "fresh": true, "source": "heishamon", "retained": false,
                          "reason": null},
    "main/Operating_Mode_State": {"value": 0, "unit": null, "label": "heat",
                                  "age": 40.1, "held": 86400.0, "max_age": 330.0,
                                  "alive_by": null, "fresh": true, "source": "heishamon",
                                  "retained": false, "reason": null},
    "ha/sensor.living_room_temperature": {
        "value": 21.9, "unit": "°C", "label": null, "age": 240.0, "held": 7800.0,
        "max_age": 86400.0, "alive_by": "ha/sensor.living_room_humidity",
        "fresh": true, "source": "ha", "retained": false, "reason": null}
  },
  "derived": {
    "compressor_running": {"value": true, "reason": null},
    "defrost_active": {"value": false, "reason": null},
    "dhw_active": {"value": false, "reason": null},
    "heat_delivered_w": {"value": 8400.0, "reason": null}
  },
  "defrost": {"active": true, "mode": 2, "since": "2026-01-14T17:56:40Z",
              "inlet_at_start_c": 25.5, "outside_at_start_c": -2.0, "max_s": 2100.0}
}
```

`age` is the time since the last proof of life of a signal: its own last report, or a
report of one of its liveness signals (`alive_by` names that signal, null when the signal
confirmed itself). `held` is the time since the value last changed (seeded from HA's
`last_changed` after a restart; null when only a retained delivery was seen). `max_age` is
the limit in effect: for a room sensor with the `on_change` profile it is the silence
limit while the source link is up and the source default (1800 s) otherwise. `links`
reports whether each source link is up: `ha` while connected and a `get_states` re-read
succeeded within 900 s, `mqtt` while the broker is connected.

`defrost` is the current defrost as the safety monitor latched it when
`Defrosting_State` turned on: `active` follows `Defrosting_State` in the same snapshot;
`mode` is the deice mode the unit picks by its model profile (`1`: reverse cycle with the
water pump running, `2`: hot-gas defrost with the water pump off by design; `null` for a
model without a profile, see `profile` in `GET api/v1/pump/settings`); `since` is when
the monitor saw the defrost start, `inlet_at_start_c` and `outside_at_start_c` are
`Main_Inlet_Temp` and `Outside_Temp` at that moment and `max_s` is the `defrost_stuck`
limit in effect (in mode 2 at least the profile's longest mode 2 defrost + 300 s).
Until the monitor's next evaluation (every 5 s) latched a new defrost, `active` is
already true while the rest is `null`; outside a defrost everything but `active` is
`null`.

Home Assistant temperatures in °F or K are converted to °C when they arrive: `unit` is
then `°C` and `source_unit` (present only for a converted value) the unit HA reported.
A temperature input (room, cross-check, wood-stove reference or outside thermometer)
without a known temperature unit is accepted only when HA's unit system is metric;
otherwise it is refused with `reason` `unit: no temperature unit ... ; ha/<entity_id> is
not used as a temperature` (naming the refused signal), the controller treats it as
missing and `room_unit_refused` is raised for the room signal.

`label` is the enum meaning for enum signals, otherwise null. A signal's `reason` is null unless
a later live delivery made its value unusable (for example HA `unavailable`, a HeishaMon `-1`
enum, or an out-of-range payload); the last value then stays visible but `fresh` is false. A
missing or stale input makes a derived `value` null with a human-readable `reason`.

`heat_delivered_w` is space-heating power from flow × (outlet − inlet): 0 W while the
compressor is off, null (with a reason) during domestic hot water runs, negative during defrost.

## `GET api/v1/history?signals=<id>,<id>&from=<iso>&to=<iso>&step=<seconds>`

Returns aligned series; `step` is one of 0 (raw), 60, 900, 3600. Default window: last 24 h,
step chosen so a series has at most ~1,500 points. `400` when the request would return more
than 200,000 points over all signals together (raw series share that budget) or the window
is too long for the step; a signal that does not exist gets an empty series.

```json
{"from": "...", "to": "...", "step": 60,
 "series": {"main/Outside_Temp": {"unit": "°C", "points": [["2026-01-14T17:00:00Z", 3.0], ...]}}}
```

Numeric signals are averaged per step; enum/boolean signals take the last value per step.

The record-only HeishaMon signals (catalogued topics the controller never reads, `extra/*`,
`optional/*`, `1wire/*`, `s0/*`, `opentherm/*`) and the `heishamon/*` stats have no 1 min
rollups, only 15 min and 1 h ones. Their `step` 60 series is rebuilt from their raw samples
(the value held since the last change, time-weighted per minute) in the quarter hours that
have a 15 min rollup, up to the signal's staleness limit after the quarter's last reading.
At the edges of an outage such a minute can show a value a real 1 min rollup would not
have; minutes older than the raw retention are empty.

## `GET api/v1/decisions?from=<iso>&to=<iso>&limit=<n>`

The decision log: one entry per controller tick (every 60 s), whatever the mode. Default
window: the last 24 h; `limit` 1..5000 (default 500) keeps the newest entries, returned
oldest first. Retention: `history_decision_days` (30 days; Settings → Data & backup or
`OVENBIRD_HISTORY_DECISION_DAYS`). The whole journal, without the 5,000 cap, comes from
`GET api/v1/export/journal/decisions`.

```json
{"from": "...", "to": "...", "limit": 500,
 "decisions": [
  {"at": "2026-01-07T06:00:00Z", "controller": "ovenbird", "mode": "auto",
   "ladder": "schedule_curve_feedback", "reason": "room_feedback", "setpoint": 31,
   "note": "Room 0.4 K below target; PI adds +1.2 K to the curve's 31.0 °C ...",
   "arbiter": [{"kind": "water_setpoint", "intent": 31, "actual": 30, "action": "send",
                "reason": "pump reports 30"}],
   "commands": [{"at": "...", "kind": "water_setpoint", "value": 31, "status": "queued",
                 "attempt": 0, "detail": "queued",
                 "topic": "panasonic_heat_pump/commands/SetCurves",
                 "payload": "{\"zone1\":{\"heat\":{\"target\":{\"high\":31}}}}"}],
   "config_version": 12,
   "record": {"schema": 1, "...": "DecisionRecord.to_json_dict(), see control-interface.md"}}
 ]}
```

`config_version` is the configuration version the tick ran with (`null` for ticks made
before the configuration store existed, or with an empty store). `record.inputs_used`
holds everything a replay needs (`config/preview`): the snapshot signals, the pump's
reported settings (also `Max_Pump_Duty`), the heartbeat, the room input and the
cross-check signal when one is configured.

`arbiter` holds one entry per controller intent: `action` is `none` (already applied, in
flight or queued), `skip` (pump value unknown or stale, or the adapter holds after an
alarm) or `send`. In `shadow` mode `send` records what *would* have been sent and
`commands` is always empty; in `auto` mode `commands` holds the adapter's `queued` or
`refused` events of that tick.

## `GET api/v1/decisions/latest`

```json
{"decision": <latest decision as above, or null>,
 "control": {"mode": "auto", "configured_mode": "auto", "paused": false,
             "releasing": false, "reset_pending": false, "config_version": 12,
             "controller": "ovenbird", "interval_s": 60.0, "ticks": 312,
             "restored_state": true, "publishing": true, "refusals": [],
             "alarms": [{"code": "foreign_writer", "severity": "warning",
                         "message": "...", "since": "...", "detail": {"...": "..."}}],
             "safety": {"level": "warning", "interval_s": 5.0,
                        "monitors": [{"code": "low_flow", "severity": "critical",
                                      "status": "ok", "message": "...", "value": 25.9,
                                      "since": null, "limit": 8.0, "unit": "l/min",
                                      "direction": "below"}]},
             "adapter": {"setpoint_register": "setcurves_target_high",
                         "hold": "foreign writer", "hold_until": "2026-01-07T07:00:00Z",
                         "hold_latched": false, "hold_incidents": 1, "safety_hold": [],
                         "corrections": {"recent": 0, "limit": 3, "window_s": 3600.0},
                         "in_flight": null, "queued": {},
                         "verified": {"water_setpoint": 31, "max_pump_duty": 102},
                         "budget": {"day": "2026-01-07", "used": 12, "limit": 150,
                                    "safety_reserve": 10},
                         "counters": {"sent": 12, "verified": 12, "retried": 0, "failed": 0,
                                      "refused": 0, "clamped": 0, "foreign": 1,
                                      "superseded": 0, "corrections": 0, "restarts": 0,
                                      "envelope_corrections": 0}},
             "room": {"signal": "ha/sensor.living_room_temperature",
                      "profile": "on_change", "step_k": 0.1, "max_age_s": 86400.0,
                      "report_interval_s": 300.0, "silence_limit_s": 86400.0,
                      "liveness": ["ha/sensor.living_room_humidity"],
                      "crosscheck": null, "value": 21.9, "fresh": true, "held_s": 7800.0,
                      "alive_s": 240.0, "alive_by": "ha/sensor.living_room_humidity",
                      "link_up": true, "authority": 1.0, "plausible": null},
             "stove": {"enabled": true, "auto": true, "active": true, "source": "auto",
                       "trigger": "level", "since": "2026-01-14T16:40:00Z",
                       "entry_c": 23.3, "integral_k": -0.4, "blocked": false,
                       "level_blocked": false, "reentry_wait": false,
                       "backoff_k": 3.0, "enter_c": 23.3, "exit_c": 22.3,
                       "reference_c": 19.6, "request": null}}}
```

`control.mode` is the effective mode: `shadow` while an `auto` installation is
paused or waits for a configuration-reset acknowledgement; `configured_mode` is
`OVENBIRD_CONTROL_MODE` (the ceiling). `config_version` is the configuration the loop
runs. `control.publishing` is true only when all four publish conditions hold and no
shadow hold applies (see the service README); `refusals` lists the unmet ones (for a
pause: `control is paused`). `adapter` is null when the installation does not
permit publishing (it stays present, idle, during a pause).
`restored_state` is true when the controller state was restored after a restart.
`adapter.hold` is why the controller's values are not published (simulation board check,
mode problem, or a foreign-writer/verification hold); `hold_until` is the wall-clock end
of a timed hold (service clock), null when latched or without a hold; `hold_incidents`
counts the holds within the escalation window; `safety_hold` lists the critical alarms
that restrict releases to water setpoint decreases. `counters.envelope_corrections`
counts (since start) the read-back differences of the water setpoint recognised as the
HeishaMon envelope rule's correction and adopted instead of a foreign-writer hold (only
with `OVENBIRD_ENVELOPE_RULE_INSTALLED=true`): ovenbird's value lay outside the
envelope band at the current `Outside_Temp` and the pump now reports what the rule
writes there (the envelope curve at that temperature within the band, rounded either
way). Any other difference stays a foreign writer.
`safety.monitors` has one entry per monitor with `status` `ok`, `pending` (condition seen,
not sustained yet), `active` or `unknown` (inputs missing or stale).
Each monitor also carries `limit` (the threshold it compares against, null for state
monitors and while a threshold read from the pump is unknown), the `unit` of `limit` and
`direction` (`above`: exceeding the limit is the condition; `below`: falling under it;
null for state monitors): `setpoint_above_max` (maximum setpoint, °C, above),
`outlet_overshoot` (maximum supply + margin, °C, above), `low_flow` and
`low_flow_defrost` (minimum flow, l/min, below), `heating_off_outdoor` (the pump's `Heating_Off_Outdoor_Temp`, °C,
above), `defrost_stuck` (longest defrost, s, above; it applies to the time since
`since`, not to `value`; in a profile's deice mode 2 at least its longest mode 2
defrost plus 5 min, 2100 s for the WH-MXC12J9E8), `room_below_floor` (comfort floor, °C, below),
`room_sensor_silent` and `room_report_overdue` (s, above, against `value` = the report
age), `compressor_starts` (`safety_starts_per_hour_max`, starts/h, above, against `value`
= the starts in the last hour); `pump_error`, `backup_heater`, `backup_heater_allowed`, `ha_link_down` and
`room_unit_refused` have none.
`room` is the room input under its sensor profile (null without a room signal): the
profile and its limits, the value, `fresh`, `held_s` (since the value changed),
`alive_s` and `alive_by` (last proof of life), `link_up` (the source link the hold
depends on), and from the latest decision `authority` (share of cooling feedback left
for a long-held `on_change` value) and `plausible` (cross-check verdict; null without a
cross-check signal).
Alarm codes and severities: `setpoint_above_max`, `outlet_overshoot`, `low_flow`,
`pump_error`, `correction_failed` (critical); `mode_mismatch`, `verification_failed`,
`write_budget`, `foreign_writer`, `hold_latched`, `backup_heater`, `defrost_stuck`,
`low_flow_defrost` (`Pump_Flow` below the minimum during a defrost while the compressor
runs, for the flow sustain time; `low_flow` is suspended during a defrost and starts its
sustain time again when it ends. For a model with a profile (`profile` of
`GET api/v1/pump/settings`) the deice mode is judged from `Main_Inlet_Temp` and
`Outside_Temp` when the defrost starts: for the WH-MXC12J9E8 (Panasonic service manual
PAPAMY2110029CE, 14.2.2) mode 2, a hot-gas defrost with the water pump off by design,
when the inlet is below 27 °C, or below 60 °C with the outdoor air below −10 °C; mode 1,
with the pump running, otherwise. An unknown model gets a message that only describes
what was seen. `safety_defrost_low_flow`: `auto` (default) only journals it in mode 2
and raises it otherwise, `log` only journals it in mode 2 and for an unknown model,
`alarm` always raises it; in mode 1 it is always raised. Journalled, it is never active
and never notified: the journal gets a `started` and a `cleared` event with severity
`info` and `detail` `logged_only` = true, `profile`, `deice_mode`, `inlet_at_start_c`
and `outside_at_start_c`),
`room_below_floor` (while ovenbird itself has the pump switched off it is still raised:
the message ends with the cause and `detail` `pump_off_by` is `schedule`, `summer` or
`stove`), `room_sensor_quiet` (an `on_change` room sensor without any proof of
life for 8 h; cooling learned since then is undone; clears on the next report),
`room_sensor_silent` (an `on_change` room sensor without any proof of
life beyond the silence limit), `room_unit_refused` (the HA room temperature has no
temperature unit and HA's unit system is not metric, so its value is not used; clears
when a value with a unit arrives or HA reports a metric system), `room_report_overdue` (a `periodic` room sensor without a
report for 3 x its interval), `room_implausible` (the room value disagrees with the
cross-check signal; during a wood-stove episode with a threshold widened by 4 K, and a
manual stove request never clears it), `stove_reference_missing` (a wood-stove episode
runs with a reference room configured but the reference has no fresh temperature in °C:
the back-off is halved until it reports again or the episode ends),
`outside_sensor_stale` (the outside sensor chosen for the heating curve,
`control_outside_signal`, has no usable value or none younger than
`control_outside_max_age_s`: the curve uses the pump's `main/Outside_Temp` until it
reports again), `outside_sensor_implausible` (its value is no finite number, lies outside
`control_outside_plausible_min_c` … `control_outside_plausible_max_c`, default −40 … 50 °C,
or is more than `control_outside_max_deviation_k`, default 10 K, from the pump's own
reading: the curve uses the pump's sensor meanwhile; at most one of the two outside alarms
is active, and both carry `detail` `signal` and `reason`, the decision's `outside_reason`), `ha_link_down` (HA configured but not connected or no successful
re-read for 5 min), `config_reset` (the configuration store was lost or invalid; shadow
until an admin acknowledges it with `POST api/v1/config/reset-ack`), `envelope_mismatch`
(the envelope rule corrected a water setpoint of ovenbird's that already lay outside the
envelope band when ovenbird set it: the controller did not clamp to the envelope the
rule enforces; raised once, clears when ovenbird's next own value is inside the band),
`archive_failing`, `archive_rebuilt` (the yearly archive; see Yearly archive),
`compressor_starts` (more than `safety_starts_per_hour_max`, default 4, compressor starts
in the last hour and in the hour before it, or more than `safety_starts_per_day_max`,
default 30, in 24 h; counted from `Compressor_Freq`, a restart after a defrost is no
start; the start times survive a restart; off with `safety_starts_alarm_enabled`)
(warning);
`heishamon_restarted`, `backup_heater_allowed`, `heating_off_outdoor`,
the board alarms `heishamon_read_errors` (more than `board_read_error_pct_max`, default
5 %, of the pump reads failed in the last hour; `detail` has the rate per kind),
`heishamon_reconnects` (`board_reconnects_per_hour_max`, default 6, MQTT reconnects in
the last hour) and `heishamon_low_heap` (free heap below `board_free_heap_min_bytes`,
default 6000 since 0.8.8 so a healthy ESP8266 board, which reports roughly 10 to 25 kB,
does not alarm; raised after three counter samples in a row below it) (warning), and `heishamon_weak_wifi` (Wi-Fi signal below
`board_wifi_min_pct`, default 25 %; never on a board without Wi-Fi) (info); they clear
once the number is well inside its limit, when the board has been silent for 3 minutes, and
at once when `board_alarms_enabled` is switched off or a limit changes; see `system/heishamon`,
`pump_setting_changed` (a writable pump setting changed without ovenbird, e.g. on the
Panasonic remote; clears 24 h after the last such change), `pump_off_panel` (the pump
reports `Heatpump_State` 0 without ovenbird having switched it off: switched off at the
wall panel; the whole system counts as off, nothing is sent and `room_below_floor` stays
ok; clears when the pump reports 1; within 30 min after an error reset was sent the
message adds that cause and `detail` `after_error_reset` holds the seconds since, as
`SetReset` restarts the pump's controller, which can come back switched off: still a
panel off, ovenbird does not switch it on) (info). An alarm clears only
when its condition is gone. `verification_failed` is also raised when an operator's
pump-setting write is not confirmed after its retries ("not supported by this
model?"); that does not hold setpoint control and clears once the pump reports the
value (a later verified write, or the remote).
`stove` is wood-stove mode (see `POST control/stove`): `enabled` / `auto` from the
configuration; `active`, `source` (`auto` or `manual`), `trigger` (`level`, `rise`,
`manual`, `handover`: a manual episode continued by the detection), `since` and
`entry_c` (the room value at entry) of the current episode; `integral_k` the room
feedback integrator held through it; `blocked` true after a manual stop until the room
has cooled below `exit_c`; `level_blocked` true after an episode reached the 8 h cap
(`control_stove_max_active_s`) until the room has been below `exit_c` (only a new fast
rise enters meanwhile); `reentry_wait` true after an episode ended on an untrusted room
value until the value has been trusted for `control_stove_reentry_hold_s` (15 min);
`backoff_k` the applied back-off
(after the reference-room guard: halved while a configured reference has no fresh
temperature); `enter_c` / `exit_c` the thresholds (comfort +
`enter_above_k`, minus the hysteresis); `reference_c` the reference room (null without
one or when stale); `request` the stored manual request (as in `POST control/stove`).
The decision record carries the same as `controller_state.stove_*` plus
`stove_event` (`entered` / `exited`, on the transition tick), `stove_exit`
(`cooled`, `max_active`, `room_untrusted`, `room_jump`, `reference_warm`, `manual_stop`,
`manual_ended`, `auto_off`, `disabled`), `stove_fault` (a rise of 2 K within 10 min was
taken for a sensor fault: no automatic detection until the room has cooled below
`exit_c`) with `stove_jump_k`, `stove_reference_gap_k` (room minus reference; an
automatic entry needs 1 K) and `stove_reference_share`; reason `stove` while the
back-off shapes the setpoint, and the `stove` term (K). `room_plausible` stays the
cross-check's verdict during an episode (`room_crosscheck_threshold_k` its threshold).
`boost` and `away` are as in `GET control/boost` and `GET control/away`. `summer` is the
summer switch (`control_summer_*`): `enabled`, `active` (no space heating), `mean_c` the
slow outside mean (an exponential mean of the curve's outside value with time constant
`mean_tau_s`, 24 h by default), `off_c` / `on_c` the limits (heating stops above `off_c`,
resumes below `on_c` = `off_c` - `control_summer_hysteresis_k`), `warming_up` true until
the mean has one time constant of samples (it does not switch before). The decision
record carries `controller_state.summer_*`, the `summer` term (K, the cut to the
safety minimum) and reason `summer` while it holds the water at the minimum; with the
switch off none of it is present. `power` is the pump's power: `enabled` (the power-off
rule is configured), `stove` / `summer` / `schedule` (which causes may switch the pump
off), `mode`
(`absolute` or `relative`), `off_c` / `on_c` (absolute thresholds), `off_k` / `on_k`
(margins above the room target in effect), `min_off_s` / `min_on_s`, `pump` (`on`,
`off_ovenbird`, `off_panel` or `unknown`), `owner` (`stove`, `summer`, `schedule` or
null: ovenbird's own off episode), `shadow` (the episode is only a shadow decision),
`wall_override` (switched on at the panel during ovenbird's episode: ovenbird leaves it
on until the episode ends), `switching` (`off`, `on` or null: asked, not yet reported)
and `since` (when ovenbird switched it off). A pump switched off at the panel refuses
every decision with reason `pump_off_panel` (no intents); with the rule, decisions carry
the `pump_power` intent (0 with reason `stove`, `summer` or `schedule`, 1 with
`pump_power_on`),
`controller_state.pump_power`, `power_mode`, `power_off_c`, `power_on_c` and the
`power_*` ownership keys (see `docs/control-interface.md`, Pump power). A boost or away carries `room_override`
(`room_target` or `away`), `room_override_k` and `room_override_paused` (`stove`,
`summer` or null), the `room_target` term and reasons `room_target` / `away`.
`schedule` is the weekly time schedule (`control_schedule_*`, see the `schedule` group of
`GET config/schema` and `docs/control-interface.md`, Time schedules):

```json
{"enabled": true, "power": false, "setback_k": 2.0, "timezone": "Europe/Amsterdam",
 "active": [{"slot": "room", "entry_id": 3, "action": "room_setback", "value": null,
             "target_c": 19.0, "conditional": false, "since": "2026-12-14T22:00:00Z",
             "paused": null},
            {"slot": "quiet", "entry_id": 5, "action": "quiet", "value": 2,
             "target_c": null, "conditional": false, "since": "2026-12-14T21:00:00Z",
             "paused": null}],
 "next": {"slot": "room", "entry_id": 1, "action": "room_comfort", "value": null,
          "target_c": 21.0, "conditional": false, "at": "2026-12-15T06:00:00Z",
          "local": "Tue 07:00"}}
```

`enabled` is false (with `setback_k` and `timezone` null, `active` empty, `next` null)
while the schedule is off or has no entries. `power`: `pump_power` entries act (needs
`control_schedule_power` and the power rule). `active` has one item per slot (`room`,
`quiet`, `power`, `stove`, `summer`, `day_shift`) with an entry in effect, in slot-name
order: the entry's `entry_id`, `action` and `value`, `target_c` (the room target a room
entry sets, null for the other slots), `conditional` (it has conditions; it is in effect
because they held at the last check), `since` (its occurrence in effect, UTC) and `paused`
(a room entry without effect at the latest tick: `stove`, `summer` or `room_target` for
a boost or away; null otherwise). `next` is the next change within 8 days (a conditional
entry counts as if its conditions will hold), with `at` (UTC) and `local` (the zone's
clock time, with the weekday when it is not today). The decision record carries
`controller_state.schedule_<slot>_entry` and `schedule_<slot>` (the room target in °C,
the quiet level, 0 or 1 for a switch) per slot in effect, `schedule_room_paused`, the
latched `schedule_met` / `schedule_checked_at` / `schedule_sig`, the `schedule` term (K:
without a trusted room value the scheduled shift mapped to water) and reason `schedule`
while a room target other than comfort applies; without a schedule none of it is present.
An entry that takes effect is journalled as an informational `schedule` event in
`GET alarms` (`started`, `detail` as an item of `active` without `since` and `paused`).
`controller_state.quiet_start` is true inside the quiet window after a start and
`controller_state.quiet_start_armed` while the start level is requested ahead of the next
start (`control_quiet_start_*`; reason `quiet_start` on the quiet-mode intent in both);
`quiet_start_defrost` is `default_level` when that choice is set (the note then says
"defrost: quiet level 0 (the scheduled level)" during a defrost). With the
frequency-based soft start (`control_ramp_restart`) decisions carry `ramp_relaxed_hz` (the
frequency in force) and, while above zero, `ramp_restarts`; the `start_ramp` note says
"hold restarted 1 of 7 times". With the room-sensor fallback
(`control_room_fallback_enabled`) decisions carry `room_fallback` (true while the pump's
thermostat drives the room feedback), `room_fallback_signal`, `room_fallback_c`,
`room_untrusted_s`, `room_fallback_reason`, `room_fallback_held_s`,
`room_fallback_offset_k` and `room_untrusted_since`; while it is used the reason is
`room_fallback` (see `docs/control-interface.md`, HeishaMoNR control options).
`control` is null when the service runs without a control loop.

## CSV exports (`?format=csv`)

`history`, `decisions`, `commands`, `alarms` and `audit` take `format=csv` (default
`json`; anything else `422`) with the same window, limit and role rules. The answer is
a download (`text/csv; charset=utf-8`, `Content-Disposition: attachment;
filename="ovenbird-<name>-<from>.csv"`) with a header row:

| Export | Columns |
|---|---|
| `history` | `signal,unit,at,value` (one row per point and signal) |
| `decisions` | `at,controller,mode,ladder,reason,setpoint,config_version,note,arbiter,commands` |
| `commands` | `at,kind,value,status,attempt,topic,payload,detail` |
| `alarms` | `at,code,severity,event,message,detail` (the journal; not `active`) |
| `audit` | `at,actor,source_ip,action,detail` |

Nested values are compact JSON text. A text cell starting with `=`, `+`, `-`, `@`, a
tab or a carriage return gets a leading `'` so a spreadsheet never evaluates it.

These per-page downloads keep the endpoints' caps (5,000 rows, 50 signals, 100,000
points); for everything use the streamed exports under `export/` (see Data).

## `GET api/v1/commands?from=<iso>&to=<iso>&limit=<n>`

The command journal (audit trail), same window and limit rules as `decisions`.

```json
{"from": "...", "to": "...", "limit": 500,
 "commands": [{"at": "...", "kind": "water_setpoint", "value": 31, "status": "verified",
               "attempt": 1, "topic": "panasonic_heat_pump/commands/SetCurves",
               "payload": "...", "detail": "applied in 12 s"}]}
```

`status`: `queued`, `sent`, `verified`, `retry`, `failed`, `refused` (publish guard,
allowlist, hold or mode) or `dropped` (queue cleared by a hold or a mode change, a value
the controller no longer wants, pre-empted by a safety correction, an operator's
write that a defrost, DHW run or hold overtook, or an operator's request not sent within
2 min of the request, `detail` `expired: ...`). Safety corrections are ordinary events
whose `detail` starts with `safety correction`. `kind` is a controller intent
(`water_setpoint`, `max_pump_duty`, `quiet_mode`, `pump_power`), an operator's pump
setting (`heat_delta`, `pump_flowrate_mode`, `heating_off_outdoor`, and in pro mode
`quiet_mode_priority`, `powerful_mode_time`, `holiday_mode`, `heater_on_outdoor`,
`heater_delay_time`, `heater_start_delta`, `heater_stop_delta`) or a pro one-shot action
(`force_defrost`, `error_reset`, value `1`); every event of an operator's request has a
`detail` starting with `operator: <actor>: ` and counts against the same daily budget.
An action's `verified` or `failed` arrives when its effect is seen or its timeout passes
(see `POST api/v1/pump/actions/{id}`), possibly after other commands were sent.

## `GET api/v1/alarms?from=<iso>&to=<iso>&limit=<n>`

Active alarms plus the journal of alarm and hold transitions, same window and limit rules
as `decisions` (retention `OVENBIRD_HISTORY_DECISION_DAYS`).

```json
{"from": "...", "to": "...", "limit": 500,
 "active": [{"code": "low_flow", "severity": "critical", "message": "...", "since": "..."}],
 "events": [{"at": "...", "code": "low_flow", "severity": "critical", "event": "raised",
             "message": "Pump_Flow 3.0 l/min with the compressor running (minimum 8.0 l/min)",
             "detail": {}},
            {"at": "...", "code": "command_hold", "severity": "warning", "event": "started",
             "message": "hold 3 within 12 h (foreign writer), latched until an operator releases it",
             "detail": {"reason": "foreign writer", "until": null, "latched": true,
                        "incident": 3}}]}
```

`foreign_writer` alarms and the `command_hold` they start carry the forensics in
`detail`: `setting` (the intent kind), `signal`, `register` (the setpoint register),
`ovenbird_value` (what ovenbird last verified, null when unknown), `seen_value`,
`seen_since` (when the pump started reporting it), `pump_keeps` (the value left in
place during the hold; null for a safety correction, which writes `correction`
instead), `hold_until` (ISO, null when latched), `latched`, `incident` (within the
escalation window), `at_hold_end` (`write_again`: ovenbird writes its own value again
when the hold ends; `await_release`: latched until `control/release-hold`) and
`controller_wants`.

`event`: `raised` / `cleared` for alarms; `started` / `expired` / `released` for
`command_hold` (`detail.until` is unix seconds, null when latched) and for the
informational `stove_mode` journal entries (wood-stove mode on; off by a manual stop;
off for any other reason, `detail.exit` says which; not alarms, never in `active`). A
history written by 0.5 may also hold informational `model_plan` entries (the retired model
plan's guard verdicts); they are returned as stored. The sun day shift journals
informational `dayshift` entries (`started` for the start of a boost or set-back,
`released` for its end and for a cancel; `detail`: `use` (`shadow` or `on`), `event`
(`boost_start`, `boost_end`, `setback_start`, `setback_end`, `cancel`), `phase`,
`offset_k` and `reasons` as in `control/dayshift`; never in `active`, never notified).
Boost and away journal informational `boost` and `away_mode` entries (`started`;
`expired` when it ran out; `released` when ended early, by `DELETE`, by away (for a
boost), a manual wood-stove start (for a boost) or switching the feature off; `detail`
the request). The summer switch journals informational `summer_mode` entries (`started`
when space heating stops, `expired` when it resumes; `detail`: `mean_c`, `setpoint`).
The power-off rule journals informational `pump_power` entries (`started` when ovenbird
switches the pump off, `recognised` when it is switched on at the panel during that
episode, `expired` when the episode is over; `detail`: `owner`).
`recognised` for the informational `envelope_correction` entries (the HeishaMon envelope
rule corrected ovenbird's water setpoint and ovenbird adopted it; `detail`: `setting`,
`signal`, `ovenbird_value`, `seen_value`, `outside_c`, `low_c`, `high_c` (the band),
`rule_c` (the envelope curve value the rule writes) and `set_outside_band` (ovenbird's
value already lay outside the band when it was set: `envelope_mismatch`); never in
`active`).

## `POST api/v1/control/release-hold` (admin)

Ends the current foreign-writer or verification hold, timed or latched, and restarts the
escalation count. The operator action for a latched hold.

Request: body `{}` or `{"reason": "<at most 200 characters>"}`, under the request rules
above (`X-Ovenbird-Request: 1` included). The release is audited (`hold_release`).

Responses: `200` with

```json
{"released": {"reason": "foreign writer", "until": null, "latched": true, "incident": 3},
 "by": "admin from 192.168.1.20: checked the remote", "hold": null, "safety_hold": [],
 "control": <control status as in decisions/latest>}
```

(`hold` / `safety_hold` show what still restricts publishing: mode or simulation problems
and safety holds are not released by this call); `409` when publishing is not enabled or
no such hold is active; `400` for a bad body. The release is journalled (`command_hold`
`released`, with `by`).

## `POST api/v1/control/stove` (operate)

Manual wood-stove mode (needs `control_stove_enabled`). Body `{"on": true}`,
`{"on": true, "until": "<iso>"}` or `{"on": false}` / `{"on": false, "until": "<iso>"}`,
under the request rules above. `on` starts wood-stove mode at the next control tick (or
takes over an automatic episode) until `until`, default now + 8 h (at most
`control_stove_max_active_s`);
`until` at most 24 h ahead. `on: false` ends the episode; without `until` the stop is
one-shot and the detection stays blocked until the room has cooled below the exit
threshold, with `until` the detection is suppressed until then. A new request replaces
the previous one. When a manual episode ends while the room is still above the exit
threshold, the automatic detection takes it over (trigger `handover`). The request is
stored and survives a restart; it is audited (`stove_request`, detail the request).
`actor` is the role or user label only, without the client address (the request is
visible to the read role and goes into the decision records; the audit row keeps who
asked from where).

`200`:

```json
{"request": {"on": true, "until": "2026-01-14T23:00:00Z", "actor": "operator",
             "at": "2026-01-14T17:00:00Z"},
 "stove": <stove status as in decisions/latest>}
```

`400` for a bad body, an `until` in the past or more than 24 h ahead; `409` when
wood-stove mode is not enabled or the service has no control loop.

## `GET api/v1/control/boost` (read)

The boost in force and its settings:

```json
{"enabled": true, "active": true, "paused": null, "shift_k": 1.0, "target_c": 22.0,
 "remaining_s": 5400.0, "default_s": 7200.0, "default_k": 1.0,
 "request": {"offset_k": 1.0, "target_c": null, "until": "2026-01-14T19:00:00Z",
             "actor": "operator", "at": "2026-01-14T17:00:00Z"}}
```

`paused` is `stove` (a wood-stove episode) or `summer` (the summer switch) when the
controller holds the boost at the latest tick; its clock keeps running. `409` without a
control loop.

## `POST api/v1/control/boost` (operate)

A temporary room target (needs `control_boost_enabled`, on by default). Body: at most one
of `offset_k` (K from comfort, -3 to +2, not 0; negative is "cooler") and `target_c`
(°C, within the same offsets of `control_comfort_c`), neither takes
`control_boost_default_k` (1 K); at most one of `duration_s` (900 to 43200 s) and
`until` (ISO), neither takes `control_boost_default_s` (2 h). The controller shifts the
room target by the offset through the room feedback (without a trusted room value it
maps the offset to water via the curve slope, at most the controller's 5 K water clamp
of a plan, `plan_max_water_k`); the boost replaces a plan slice (the day shift) while it
runs and stays inside every safety limit. It takes effect at the next tick, ends by
itself at `until`, is stored and survives a restart, replaces an earlier boost and is
journalled (informational `boost`: `started`; `expired` at the end; `released` when it
was ended early) and audited (`boost`). A wood-stove episode or the summer switch pauses
it; a manual wood-stove start (`POST control/stove` with `on: true`) ends it.

`200`: `{"request": <the request>, "boost": <as GET control/boost>}`. `400` for a bad
body or a value out of range; `409` when boost is off, while away is set (end away
first) or without a control loop.

## `DELETE api/v1/control/boost` (operate)

Ends the boost now (journalled `released`, audited `boost_end`); body `{}` under the
request rules above. `200`:
`{"request": <the ended request or null>, "boost": <as GET control/boost>}`.

## `GET api/v1/control/away` (read)

The away period and its settings:

```json
{"enabled": true, "active": true, "phase": "away", "paused": null, "target_c": 16.0,
 "until": "2026-01-20T18:00:00Z", "comfort_from": "2026-01-20T12:00:00Z",
 "default_target_c": 16.0, "default_lead_s": 21600.0,
 "request": {"target_c": 16.0, "until": "2026-01-20T18:00:00Z",
             "comfort_lead_s": 21600.0, "comfort_from": "2026-01-20T12:00:00Z",
             "actor": "operator", "at": "2026-01-14T17:00:00Z"}}
```

`phase`: `away` (the room target is the away target) or `returning` (from
`comfort_from`, the comfort target again so the house is warm at `until`). `paused` as
for the boost. `409` without a control loop.

## `PUT api/v1/control/away` (operate)

Sets an away period (needs `control_away_enabled`, on by default). Body
`{"until": "<iso>"}`, optionally `target_c` (10 to 20 °C and below comfort, default
`control_away_target_c` 16 °C) and `comfort_lead_s` (0 to 86400 s, default
`control_away_comfort_lead_s` 6 h). `until` must lie more than the lead and at most 60
days ahead. Setting away ends a running boost (journalled). Until `until` (the return
phase included): the `room_below_floor` floor follows the away target (target minus
`safety_room_floor_k`), the day shift pauses (guard `away`) and the house basics leave the
days out (`excluded.away`). Stored, survives a restart, replaces an earlier period,
journalled (informational `away_mode`: `started`, `expired`, `released`) and audited
(`away`). A wood-stove episode or the summer switch pauses the away target as they pause a
boost.

`200`: `{"request": <the request>, "away": <as GET control/away>}`. `400` for a bad
body or value; `409` when away is off or without a control loop.

## `DELETE api/v1/control/away` (operate)

Ends the away period now; comfort applies at the next tick (journalled `released`,
audited `away_end`); body `{}` under the request rules above. `200`: `{"request": <the ended request or null>, "away": <as GET
control/away>}`.

## `GET api/v1/control/features` (read)

Every switchable feature with its state, in a fixed order; the ids are the `feature` of
the settings fields in `GET config/schema`:

```json
{"mode": "shadow",
 "features": [{"id": "weather_compensation", "state": "shadow", "enabled": true,
               "active": true, "experimental": false, "on_available": true}, ...]}
```

`id`: `weather_compensation`, `room_feedback`, `slow_start`, `minimum_run`, `pump_duty`,
`quiet`, `stove`, `dayshift`, `summer`, `away`, `boost`, `house_basics`,
`starts_alarm`. `state`: `off` (switched off, or room feedback without a room signal),
`shadow` (on, but not applied: the controller is not in `auto`, or the day shift is set
to `shadow`; `house_basics` and `starts_alarm` only observe and are never `shadow`),
`active_now` (on, applied and acting at the latest tick) or `on`. `active` is whether
it acts at the latest tick whatever the mode. `experimental` (since 0.6.0) marks a
feature shipped as an opt-in although its simulator evaluation did not pass (only
`dayshift`); `on_available` says whether it may be switched fully on: always true for the
others, for `dayshift` only while `control_dayshift_experimental_ok` is set. `409`
without a control loop.

## `GET api/v1/control/schedule/preview?days=7` (read)

The time schedule's coming changes, `days` 1 to 14 (7 by default; `422` outside):

```json
{"from": "2026-12-14T21:30:00Z", "to": "2026-12-21T21:30:00Z", "timezone": "Europe/Amsterdam",
 "changes": [{"slot": "room", "entry_id": 3, "action": "room_setback", "value": null,
              "target_c": 19.0, "conditional": false, "at": "2026-12-14T22:00:00Z",
              "local": "23:00"}]}
```

`changes` is in time order, each as `status.schedule.next`. An occurrence counts only
when it changes its slot (a daily comfort entry while comfort is in effect is left out);
a conditional entry always counts, as if its conditions will hold. Times follow the
zone: an entry at a time that does not exist on a day (daylight saving time starts)
occurs at the next valid minute, one at a time that exists twice occurs once, at the
first instance. Empty `changes` (and `timezone` null) while the schedule is off. `409`
without a control loop.

## `GET api/v1/control/dayshift` (read)

The sun day shift (`control_dayshift_*`): on a sunny, mild day the room target rises a
little inside the day window, and in the night after such a day it drops a little, so
the house stores the day's heat and the heat pump runs less at night. The rule is
evaluated every quarter hour (`ovenbird.control.dayshift`); in `on` its offset reaches
the controller as a rule plan slice valid for 20 minutes (see the plan-slice contract in
`docs/control-interface.md`), in `shadow` it is only recorded, in `off` nothing runs.

```json
{"mode": "shadow", "configured": "shadow", "on_available": false, "experimental": true,
 "phase": "boost",
 "offset_k": 0.25, "desired_k": 0.5, "applied_k": 0.0,
 "reasons": ["sun_forecast", "outside_mild"], "guards": [],
 "evaluated_at": "2026-03-10T09:00:00Z", "valid_until": null,
 "next_change": {"at": "2026-03-10T17:00:00Z", "phase": "idle"}, "boosted_today": true,
 "windows": {"day_start": "09:00", "day_end": "17:00", "night_start": "23:00",
             "night_end": "05:00", "comfort_at": "07:00",
             "setback_end": "2026-03-11T03:00:00Z", "timezone": "UTC"},
 "forecast": {"issued_at": "2026-03-10T08:00:00Z", "hours": 54, "sun_wm2": 310.4,
              "sun_limit_wm2": 150.0, "outside_c": 8.2, "outside_min_c": 7.5,
              "outside_limit_c": 5.0, "night_min_c": 3.1, "night_limit_c": 5.0}}
```

- `mode` is the switch in effect and `configured` the setting; they are the same since
  0.6.0 (`on` is no longer run as `shadow`).
- `experimental` is true: the day shift did not pass its simulator evaluation
  (`docs/evaluation/dayshift.md`). `on_available` says whether `on` may be chosen, that
  is whether `control_dayshift_experimental_ok` is set. Both replace `locked` (0.5.x).
- `phase`: `idle`, `boost` (inside the day window, also while the offset ramps back
  after it), `setback`, `recovery` (from the end of a set-back to `comfort_at`: the room
  returns to comfort) or `blocked` (a guard, or the room cancelled this night's
  set-back).
- `offset_k` is the step-limited offset of the latest evaluation (what `on` hands to the
  controller, within `control_plan_rule_max_k`), `desired_k` the one it moves to in steps
  of at most 0.25 K per quarter hour, `applied_k` the room-target shift the controller
  applied at the latest tick (always 0 in `shadow`).
- `reasons`: `sun_forecast` and `outside_mild` (a boost); `sun_low` (the forecast mean
  irradiance over the rest of the day window, or over the hour either side of now, is
  below `sun_limit_wm2`), `room_warm` (the room reached the boosted target: no more boost
  that day, the day still counts as sunny), `outside_cold`
  (the filtered outside temperature or the forecast minimum over the rest of the window
  is below `outside_limit_c`), `outside_unknown` (no filtered outside temperature yet),
  `forecast_missing` (no forecast hours for the span); `night_after_boost` (a set-back),
  `no_boost_today` (the night after a day that did not hold the full boost for 2 h),
  `night_cold` (the forecast night minimum is below `night_limit_c`), `recovery_lead`
  (the set-back has ended so the
  room is back at comfort at `comfort_at`); `room_below_target` (before a set-back starts:
  the room is less than 0.5 K above comfort; during one: the room fell more than 0.3 K
  below the lowered target, no more set-back this night); `outside_windows`
  (neither window); `off`; and the guards.
- `guards` (also in `reasons`, and the phase is `blocked`): `forecast_stale` (no stored
  forecast issue younger than 3 h), `room_untrusted`, `stove_active`, `stove_tail` (12 h
  after a wood-stove episode), `away` (an away period is set, its return included). A guard ends a boost or set-back at once (offset 0).
- The limits relax while the shift runs: the outside limits by 1 K, the sun limit to half.
- `next_change`: the next boundary of the schedule that leads to another phase (the day
  window, its end, and for a sunny day the night's set-back, its end and
  `comfort_at`); whether it happens still depends on the forecast and the guards then;
  `null` while blocked or `off`.
- `windows`: the local times in `timezone` (`control_timezone`) and `setback_end`, the
  end of the set-back of the current or coming night (`night_end` or
  `control_dayshift_recovery_s` before `comfort_at`, the earlier).
- `forecast`: what the latest evaluation read (`null` before it and in `off`): the issue
  time of the newest stored forecast, the hours read, the mean irradiance and minimum
  temperature over the rest of today's day window (all of it once it is over), the
  filtered outside temperature, the minimum of the current or coming night, and the
  limits in force.

Recorded while not `off`: `derived/dayshift_offset_k` (the offset the controller got: 0
in `shadow` and without a slice) and `derived/dayshift_shadow_k` (the offset the rule
computed, handed over or not), both at every tick, in K. `409` without a control loop.

## `POST api/v1/control/pause` and `POST api/v1/control/resume` (operate)

The on/off switch: switched off (paused) ↔ auto, with the environment's mode as the
ceiling. Pause: body `{}` or
`{"reason": "<at most 200 characters>"}`; resume: `{}`. While paused the loop decides as
`shadow` (reads and decides, never sends): nothing is queued or published, not
even a safety correction; the pause is stored and survives restarts. Resume returns to
`auto` (a pending configuration reset still holds shadow). Idempotent; audited as
`mode_pause` / `mode_resume` when the state changes.

**The first start in auto comes up switched off.** The mode of every start is kept in
`config.db`; a start in `auto` after a start in another mode, or without a recorded mode
(a new installation, or one last started by a version before 0.6.6), stores a pause first
(reason `first start in auto: off until switched on`, audited as `mode_pause` by
`ovenbird`), so setting `OVENBIRD_CONTROL_MODE=auto` sends nothing until someone resumes.
Later starts in `auto` keep the switch where it was; a pause stored before keeps its
reason. With a simulated pump (`OVENBIRD_SIMULATION=true`) the rule does not apply.

`200`:

```json
{"mode": {"configured": "auto", "effective": "shadow", "paused": true, "reset_pending": false},
 "control": <control status as in decisions/latest>}
```

`409` (with `mode`) when `OVENBIRD_CONTROL_MODE` is not `auto`; resume also `409` while
release control is still restoring the go-live snapshot.

## `GET api/v1/decisions/series?from=<iso>&to=<iso>&step=<seconds>`

Columnar decision terms for the history chart. `step` is 0 (every tick, at most the
newest 5,000) or 300, 900, 3600 (the last tick of each bucket); default: the finest
step with at most 1,500 points. `400` `window too long for this step: at most 1500 buckets` when the window has more
than 1,500 buckets of the step and the caller named the `step`; without a `step` a long
window is answered with at most 1,500 points.

```json
{"from": "...", "to": "...", "step": 0,
 "at": ["..."], "setpoint": [34], "pre_round": [33.69], "curve": [34.13],
 "room_feedback": [-0.44], "plan": [0], "start_ramp": [0], "cycling_floor": [0],
 "stove": [0], "other": [0], "safety_delta": [0], "safety_low": [26.8], "safety_high": [37.8],
 "reason": ["room_feedback"], "binding": [null], "ladder": ["schedule_curve_feedback"],
 "config_version": [12]}
```

Terms are the values after their own clamp (K; `curve` in °C); `stove` is the wood-stove
back-off (0 when wood-stove mode is not configured or not active); `other` = `boost` +
`override`; `safety_delta` = `safety.value − safety.raw` (the clamp); `safety_low/high`
the allowed band. Refusals and holds have `null` terms. `400` for another step.

## `GET api/v1/audit?from=<iso>&to=<iso>&limit=<n>` (admin)

Default window the last 24 h, `limit` 1..5000 (default 500, newest kept, oldest first).

```json
{"from": "...", "to": "...", "limit": 500,
 "events": [{"at": "...", "actor": "admin from 192.168.1.20", "source_ip": "192.168.1.20",
             "action": "config_apply",
             "detail": {"version": 13, "changed": [{"field": "control_comfort_c",
                        "from": 21.5, "to": 21.3}], "comment": "a bit cooler"}}]}
```

`action`: `config_apply`, `config_rollback` (detail `rollback_to`), `config_reset`
(system, at start: detail `loss` `missing`/`corrupt`/`invalid`), `config_reset_ack`,
`mode_pause` (detail `reason`, omitted without one), `mode_resume`, `hold_release`,
`pump_setting` (detail `setting`, `from`, `to`, and `comment` when given),
`stove_request` (detail `on`, `until`, `actor`, `at`),
`control_release` (twice: detail `phase: started` with `rehearsal` and `reason`, then
`phase: finished` with the run as in `control/release`; the release also writes a
`mode_pause` with reason `release control`; a dry rehearsal writes one `phase: planned`
with the plan), `snapshot_capture` (detail `items`, `outside_c`), `divergence_explain`
(detail `start`, `note`; `note` null removes the mark), `envelope_proof_confirm` and
`envelope_proof_clear` (detail `count`: the recorded corrections confirmed or removed),
`notify_test` (detail `ok`, `error`,
`channels`: per configured channel `true`/`false`),
`auth_refused` (detail `status`, `reason`, `path`), `ha_connection` (detail `changed`,
`url`, `token` `set`/`unset`; never the token), `notify_connection` (detail `changed`: the
changed fields of `notify_telegram_token`, `notify_telegram_chat_id`,
`notify_ha_service`; `telegram_token` `set`/`unset`; `telegram_chat_id` its last three
characters as `"…321"` or null; `ha_service` the service or null; never the token).
Append-only.

## Configuration

Control settings are stored in `config.db` (versions, audit, runtime flags) and merged
under the installation's settings. Precedence, highest first: environment, options
file, store, emitter preset / default. A field set by the environment or the options
file is **locked** (read-only, with its variable name); a stored value under it is kept
but inactive. The publish gates, secrets, connections, bind addresses, the mode
(`OVENBIRD_CONTROL_MODE`, the ceiling) and the expert constants can never be stored.
Drafts live in the browser; the server only validates and applies.

### `GET api/v1/config/schema` (read)

Every settings field with its bounds and UI metadata; `Cache-Control: no-cache` (the
dynamic bounds follow the current emitter and limits).

```json
{"schema": 1,
 "groups": [{"id": "curve", "fields": ["control_curve", "control_outside_filter_s"]}],
 "fields": {"control_dwell_s": {"type": "number", "nullable": true, "min": 300, "max": 7200,
            "exclusive_min": false, "exclusive_max": false, "step": 60,
            "soft_min": 600, "soft_max": null, "unit": "s", "display": "min",
            "tier": "advanced", "group": "behaviour", "editable": true,
            "env": "OVENBIRD_CONTROL_DWELL_S", "preset_default": true}},
 "presets": {"mixed": {"control_dwell_s": 900, "control_curve": [[-10, 39], [0, 34], [15, 25]]}},
 "envelope": {"curve": [[-10, 39], [0, 34], [15, 25]], "below_k": 6, "above_k": 5}}
```

- `type`: `number`, `integer`, `boolean`, `string`, `enum` (with `options`), `list`,
  `secret`, `curve` (list of `[outside_c, water_c]`, with `min_points` 2, `max_points` /
  `max_items` 6, `outside_min`/`outside_max` −30/30 and `min`/`max` = the water range,
  minimum setpoint / maximum supply), `signal`, `signal_list`, `windows` (the quiet
  windows: list of `{"start": "HH:MM", "end": "HH:MM", "level": 1-3}`, `max_items` 4,
  `level_min`/`level_max`, `end` before `start` wraps midnight), `retention` (days of
  history to keep, unit `d`; `0` keeps it forever, `null` returns to the default),
  `mqtt_inputs` (extra MQTT topics read as signals: a list of `{"topic", "signal",
  "unit", "minimum", "maximum"}`, at most 32 inputs (`max_items` 32), topic, signal and unit at most 256
  characters, the topic without wildcards and each once, each signal id once, finite
  bounds with the minimum not above the maximum; an input never reads the board's own
  topics (`<base>/main`, `<base>/commands`, `<base>/stats`, `<base>/LWT`) nor produces a
  reserved signal id (`input_topic_reserved`, `input_signal_reserved`); the core router
  enforces the same at runtime; the signals appear in the signal picker next to the HA
  entities).
- The `grid` group holds the optional grid and solar inputs, all unset by default (basic
  fields, shown under Settings → Sensors → Grid & solar). Each is an `ha/<entity_id>` signal
  (or an MQTT input's signal); they are subscribed, stored in history like any HA signal and
  not used by the control yet. `grid_import_energy_signals` and `grid_export_energy_signals`
  (signal lists; several counters, such as tariff 1 and 2, are added up by the consumer);
  `grid_import_power_signal` and `grid_export_power_signal` (a pair; one without the other is
  `grid_power_incomplete`), or instead `grid_net_power_signal` (together with the pair:
  `grid_power_ambiguous`) with `grid_net_positive` (`import`, default, or `export`: the
  direction a positive net value stands for); `pv_power_signal` and `pv_energy_signal`.
  Values of these signals are converted when they arrive, from Home Assistant and from an
  MQTT input alike: kW and MW to W, Wh and MWh to kWh (`source_unit` keeps the reported
  unit); W and kWh pass unchanged. A value in any other unit, or without a unit, is refused
  (a `unit` parse error, shown as the signal's reason and not stored); an MQTT input used
  here must be configured with a fitting unit (`grid_unit`). With a configured grid
  power the service stores `derived/grid_surplus_w` (W; export minus import, a gap while an
  input is missing or stale) in history whenever one of its inputs reports.
- `tier`: `basic`, `advanced` (both `editable`) or `expert` (displayed only, "fixed by
  installation"). `groups` are ordered: `curve`, `room`, `grid`, `feedback`, `limits`,
  `behaviour`, `ramp`, `cycling`, `pump_duty`, `pump` (`hot_water`), `stove`, `dayshift`,
  `summer`, `manual`, `quiet`, `emitter`,
  `monitors`, `weather`, `house` (the facts the owner states about the house, for a rough
  heat-loss estimate: `house_floor_area_m2`, the heated floor area in m²; `house_volume_m3`
  50 to 5000; `house_build_period`, one of `before_1945`, `1945_1974`, `1975_1991`,
  `1992_2005`, `2006_2014`, `2015_later`; `house_window_area_m2` 0 to 200;
  `house_window_orientation`, one of `north`, `east`, `south`, `west`, `mixed`;
  `house_occupants` 0 to 12; all unset by default; `house_basics_enabled`, on by
  default, which switches `insight/basics` on or off; and the degree day settings
  `insight_hdd_base_c` (5 to 25, default 18 °C) and `insight_hdd_weighted` (default off, the
  Dutch weighting 0.8 from April to September, 1.0 in March and October, 1.1 from November to
  February) of `insight/periods`; the settings of the retired house model,
  `house_ua_*`, `house_time_constant_*`, `house_solar_aperture_*`, `house_internal_gain_*`,
  `house_learn_*` and `control_model_*`, and the older `house_floor_heating_share` are
  gone: a stored value is ignored with a warning in the log, a change that sets one is
  `unknown_field`), `ha`, `mqtt` (the broker
  connection of `config/mqtt` and `mqtt_inputs`), `notify` (the notification channels of
  `config/notify`: `notify_ntfy_url`, `notify_ntfy_topic` and `notify_ntfy_token` (both type
  `secret`), `notify_telegram_token` (type `secret`), `notify_telegram_chat_id`,
  `notify_ha_service`, and the dead-man ping `notify_deadman_url` (type `secret`),
  `notify_deadman_interval_s` (60 to 3600 s, default 300, unit `s`, shown in `min`) and
  `notify_deadman_allow_http` (boolean, default `false`); and three ordinary fields set
  with `PUT config`:
  `notify_min_severity` (`info`, `warning`, `critical`; default `warning`),
  `notify_events` (boolean, default `false`) and `notify_language` (`en`, `nl`; default
  `en`); all basic), `controller`, `commands`, `safety`,
  `history` (the advanced retention fields `history_raw_days`, `history_1m_days`,
  `history_15m_days`, `history_1h_days`, `history_decision_days`; the rest of the group
  is expert) and `installation`. `dayshift` (after `stove`) holds the sun day shift (see
  `GET api/v1/control/dayshift`): `control_dayshift_use` `off` (default), `shadow` or
  `on` (experimental: valid only with `control_dayshift_experimental_ok`, a basic boolean
  defaulting to `false`, otherwise `dayshift_on_needs_ack`);
  `control_dayshift_day_start` / `_day_end` (local `HH:MM`, 09:00 and 17:00),
  `control_dayshift_boost_k` and `control_dayshift_setback_k` (0 to 1 K, 0.5 K each),
  `control_dayshift_min_outside_c` (-10 to 15 °C, 5 °C), `control_dayshift_min_sun_wm2`
  (0 to 600 W/m², 150 W/m²), `control_dayshift_night_start` / `_night_end` (23:00 and
  05:00), `control_dayshift_comfort_at` (07:00), `control_dayshift_recovery_s` (0 to 8 h,
  4 h) and `control_plan_rule_max_k` (0 to 1.5 K, 1 K: the bound of every rule plan
  slice, which also limits how far a set-back lowers the `room_below_floor` alarm). The
  times are strings of type `string`, refused with `clock_time` when not `HH:MM`. A changed retention reaches the history writer with the
  configuration (at the next controller tick) and is applied at once, no restart.
  `house_curve` holds the house curve (see `GET api/v1/insight/house-curve`):
  `control_house_curve_mode` (`off`, default, `advise` or `on`, basic), the approved
  parameters `control_house_curve_h_w_per_k` (20 to 2000), `_g_w` (-2000 to 5000),
  `_k_w_per_k` (50 to 5000), `_flow_lpm` (3 to 60), `_c_full_k`, `_c_cycle_k` (-5 to 10),
  `_q_full_w` (500 to 20000, default 4000), `_sun_w_per_wm2` (0 to 100) and
  `_candidate_id`, the limits `_max_deviation_k` (0 to 10 K, 3 K), `_integral_limit_k`
  (0 to 5 K, 1.5 K), `_target_rate_k_per_h` (1 K/h), `_flow_min_lpm` and `_flow_max_lpm`
  (10 and 40), and `control_house_curve_use_sun` (`house_curve_sun_locked` while on).
  All except the mode are advanced: the parameters are written by approve and rollback
  through the normal configuration apply, and an admin may edit them by hand. The
  forecast lead's `control_forecast_lead_*` settings (`enabled`, `lead_h`, `weight_now`,
  `max_disagreement_k`, `max_age_s`, `bias_window_h`, `max_bias_k`) sit in the `weather`
  group and the integrator's `control_feedback_go_live_reset_after_s` (6 h, 0 to 30 days;
  0 turns off the length-based reset only) in `feedback`, with the advanced room trend
  settings `control_feedback_trend_td_s` (0 to 8 h, 0: off), `_trend_fast_s` (1800 s),
  `_trend_slow_s` (5400 s; `trend_fast_not_below_slow` unless the fast one is shorter) and
  `_trend_limit_k` (0 to 1 K, 0.3 K; soft maximum 0.5 K).
  `summer` (after `dayshift`) holds the summer switch: `control_summer_enabled` (off by
  default), `control_summer_off_c` (10 to 25 °C, 18 °C: no space heating while the slow
  outside mean is above it), `control_summer_hysteresis_k` (0.5 to 5 K, 2 K: heating
  resumes below `off_c` minus it) and `control_summer_mean_s` (6 h to 3 d, 24 h: the
  time constant of the slow mean; a full day and night, so one warm afternoon does not
  stop heating). While it holds, the controller asks for the safety minimum setpoint with
  the room feedback frozen; no other command. `control_summer_power_off` (off by
  default) also switches the pump off while the switch is on (`SetHeatpump` 0, on again
  when it ends; the dwell times are the stove's). `stove` holds the power-off rule of
  wood-stove mode: `control_stove_power_off` (off by default), `control_stove_power_mode`
  (`absolute` default, or `relative` to the room target in effect),
  `control_stove_power_off_c` / `_on_c` (15 to 30 °C, 23.0 and 22.5 °C),
  `control_stove_power_off_k` / `_on_k` (0.5 to 8 K, 2.0 K; 0 to 8 K, 1.5 K) and the
  advanced `control_stove_power_min_off_s` / `_min_on_s` (0 to 4 h, 20 and 30 min);
  the on value must lie below the off value (`power_hysteresis`).
  `schedule` (after `manual`) holds the weekly time schedule: `control_schedule_enabled`
  (off by default), `control_schedule_entries` (type `schedule`, `max_items` 16; JSON
  list, see below), `control_schedule_power` (off: `pump_power` entries are refused,
  `schedule_power_off`), `control_schedule_setback_k` (0.5 to 6 K, 2 K: how far
  `room_setback` lowers the comfort target) and the advanced
  `control_schedule_recheck_s` (5 min to 2 h, 30 min: how often the entries' conditions
  are checked again). An entry is
  `{"id": 3, "enabled": true, "days": ["mon", "tue", "wed", "thu", "fri"], "time": "23:00",
  "action": "room_setback", "value": null, "outside_above_c": null, "outside_below_c": null,
  "room_above_c": null, "room_below_c": null}`: `id` 1 to 99 (unique), `days` at least
  one of `mon` ... `sun`, `time` `HH:MM` local to `control_timezone`, `action` one of
  `room_comfort`, `room_setback` (no value), `room_target` (°C, 10 to 25), `quiet`
  (level 0 to 3), `pump_power`, `stove_detection`, `summer_switch`, `day_shift` (0 off,
  1 on); the four optional conditions (°C) let the entry apply only while each holds.
  Codes: `schedule_value`, `schedule_condition`, `schedule_id_repeated`,
  `schedule_clash`, `schedule_power_off` and `room_signal_required` (a room condition
  without a room signal); the warning `schedule_power_never_on` (an enabled `pump_power`
  0 entry without an enabled `pump_power` 1 entry: the pump stays off until the schedule
  changes).
  `manual` holds boost and away (see `POST control/boost`, `PUT control/away`):
  `control_boost_enabled` (on), `control_boost_default_s` (900 to 43200 s, 2 h),
  `control_boost_default_k` (0.5 to 2 K, 1 K), `control_away_enabled` (on),
  `control_away_target_c` (10 to 20 °C, 16 °C), `control_away_comfort_lead_s` (0 to 24 h,
  6 h). `quiet` adds `control_quiet_enabled` (on; off ignores the windows),
  `control_quiet_start_enabled` (off), `control_quiet_start_minutes` (1 to 30, 10),
  `control_quiet_start_level` (1 to 3, 3), `control_quiet_start_arm` (on) and
  `control_quiet_start_min_outside_c` (−25 to 15 °C, −5 °C): quiet mode around a
  compressor start, the quieter of it and a window. Armed, the level is also requested
  while the compressor is off so the next run starts quiet; below the outside limit
  (filtered curve temperature) and during hot water it is not used; held through a
  defrost (sent through the same quiet-mode path), or with the advanced
  `control_quiet_start_defrost` `default_level` (default `keep`) the scheduled level
  (0 outside the windows) is asked for while the pump defrosts, as HeishaMoNR does.
  `feedback` adds the advanced `control_feedback_upper_limit_k` (0 to 15 K, unset: the
  correction limit `control_feedback_output_limit_k`, which stays the limit downwards;
  soft maximum 5 K; above 5 K only with `pump_pro_enabled`, error `upper_limit_needs_pro`,
  which also refuses switching pro mode off under such a cap): how far the room feedback
  may raise the water, with the integrator's upper clamp scaled in the same ratio. `ramp` adds
  `control_ramp_settle_s` (0 to 600 s, 120 s): the run time after a start before the ramp's
  first cap, while the outlet surges from the cold loop (0: cap at the start tick, the old
  behaviour). It also adds the advanced frequency-based soft
  start: `control_ramp_restart` (off), `control_ramp_relaxed_hz` (10 to 60 Hz, 21 Hz),
  `control_ramp_tcap` (off: a T-CAP unit), `control_ramp_tcap_hz` (10 to 80 Hz, 36 Hz),
  `control_ramp_tcap_below_c` (−15 to 15 °C, 5 °C) and `control_ramp_max_restarts` (1 to
  20, 7): the start ramp's hold restarts while the compressor runs above the relaxed
  frequency when it ends. `room` adds the advanced room-sensor fallback:
  `control_room_fallback_enabled` (off; needs `control_room_signal`,
  `room_signal_required`), `control_room_fallback_after_s` (1 to 48 h, 5 h),
  `control_room_fallback_min_c` (−10 to 15 °C, 5 °C), `control_room_fallback_max_c` (25 to
  50 °C, 35 °C) and `control_room_fallback_max_held_s` (1 h to 7 d, 24 h): after that long
  without a trusted room value the pump's `main/Room_Thermostat_Temp` drives the room
  feedback while it is fresh, inside the range and changed within the held limit; never
  the wood-stove detection or the pump power-off. `monitors` adds `safety_starts_alarm_enabled` (on),
  `safety_starts_per_hour_max` (1 to 20, 4) and `safety_starts_per_day_max` (1 to 200,
  30) for `compressor_starts`, and the board alarm limits `board_alarms_enabled` (on),
  `board_read_error_pct_max` (above 0 to 100 %, 5), `board_reconnects_per_hour_max` (1 to
  100, 6), `board_free_heap_min_bytes` (1000 to 500000, 6000) and `board_wifi_min_pct`
  (1 to 100, 25). `mqtt` also holds `heishamon_host`, the optional web address of the
  board (`host`, `host:port` or an http(s) URL, kept as `scheme://host[:port]`; no
  credentials, path or query; no loopback, link-local (169.254/16, fe80::/10), multicast or
  unspecified address, also not as an IPv4-mapped IPv6 address, and no numeric shorthand
  such as `2852039166` or `0xa9fea9fe`; empty is unset), used only by
  `system/heishamon/settings`. A host name is resolved at every fetch, all its addresses
  are checked again and the connection goes to the checked address (the name stays the
  `Host` header and the TLS name), so a changing DNS answer cannot reach a refused
  address; private LAN ranges are allowed. `control_cycling_max_raise_k` is an advanced field of
  `cycling`, as are the floor-stop rule `control_cycling_floor_stop` (`off`, `shadow` or `on`;
  off by default) and its stop distance `control_cycling_floor_stop_k` (0.5 to 5 K, 1.5 K; soft
  maximum 3 K), and the late raise `control_cycling_raise` (`legacy` or `late`; `legacy` by
  default), its margin `control_cycling_late_raise_at_k` (1.5 to below 2 K, 1.75 K) and its
  longest stepped release `control_cycling_release_max_s` (0 to 7200 s, 1800 s; shown in
  minutes); the pump's frequency floors `control_cycling_floor_mild_hz` (21 Hz),
  `_cold_hz` (36 Hz), `_cold_at_c` (4 °C) and `_mild_at_c` (5 °C; above `_cold_at_c`) are expert
  fields of `controller`.
- `feature`: the feature a field tunes (the ids of `GET control/features`), null for a
  general field. `read_only`: true for a field the API does not change (the expert tier),
  so a UI can show expert values flagged as fixed.
- `min`/`max` are hard bounds (`exclusive_*` when the bound itself is not allowed);
  `soft_min`/`soft_max` give a warning that must be acknowledged. Dynamic: the maximum
  of `control_max_supply_c` is the emitter's default (only lowering is possible here),
  `control_min_setpoint_c` at most maximum supply − 1, `control_ramp_max_below_curve_k`
  at most the envelope band below, the soft range of `control_feedback_kp` is 0.5–2 ×
  the preset's.
- `display` is the unit the UI shows (`min`, `h`) when it differs from `unit`.
- `preset_default`: unset means "the emitter preset's value"; `presets` lists them per
  emitter (for the emitter-change diff).
- `envelope`: the safety envelope of the current configuration; a curve must lie within
  `[curve − below_k, curve + above_k]` at every outside temperature.

### `GET api/v1/config` (read)

```json
{"version": 12, "applied_version": 12, "updated_at": "...", "updated_by": "admin from 192.168.1.20",
 "mode": {"configured": "auto", "effective": "auto", "paused": false, "reset_pending": false},
 "reset_pending": false, "hot_water": {"setting": "auto", "installed": true, "shown": true},
 "fields": {"control_comfort_c": {"value": 21.5, "source": "store", "locked": false,
                                  "stored": 21.5, "default": 21.0},
            "control_min_setpoint_c": {"value": 24, "source": "env", "locked": true,
                                       "stored": null, "default": 20}}}
```

`version` is the newest stored version (0 for an empty store), `applied_version` the one
the control loop runs (they differ until the next tick after an apply). `fields` covers
every settings field: `value` is effective (presets resolved), `source` `env` | `file` |
`store` | `preset` | `default`, `locked` is true for environment/options-file fields and
for every field that is not editable, `stored` the stored value (active or not),
`default` the value without environment, options file or store. Secrets appear as
`"set"`/`"unset"`.

`hot_water` says whether the app shows hot water (DHW). `setting` is the field
`hot_water` (`auto`, `on`, `off`); `installed` is the pump's `main/DHW_Installed`
(`true`/`false`, `null` until the pump reported it); `shown` is `true` for `on`, `false`
for `off` and, for `auto`, `false` only when the pump reports no tank. Display only: a DHW
run still freezes the corrections (`dhw_freeze`, `dhw_hold`) whatever the setting.

### `POST api/v1/config/validate` (operate)

Body `{"changes": {"control_comfort_c": 21.6, "control_dwell_s": null}}` (`null` removes
the stored value). Always `200` (`400` for a malformed body):

```json
{"valid": false,
 "errors": [{"field": "control_curve", "code": "outside_envelope", "message": "...",
             "params": {"at": [5.0], "by_k": [1.0]}}],
 "warnings": [{"field": "control_curve", "code": "curve_shift_large", "message": "...",
               "params": {"shift_k": 3.5, "at": 0.0, "limit_k": 3.0}}],
 "effective": {"control_comfort_c": 21.6, "control_dwell_s": 900.0}}
```

`message` is English; the UI renders from `code` and `params`. `field` is `null` for a
rule about the whole configuration. `effective` holds the effective values of the
changed fields. Every code with the `params` it carries (`path` locates a nested
value, e.g. `[0, "start"]` in the quiet windows; "-" means none):

| Code | Kind | Params | When |
|---|---|---|---|
| `unknown_field` | error | `path` (nested keys only) | not a settings field, or an unknown key inside one |
| `not_editable` | error | - | never stored, or an expert field |
| `connection_field` | error | - | a connection field in a configuration change: `ha_url`/`ha_token` are set with `PUT api/v1/config/ha`, the broker fields with `PUT api/v1/config/mqtt`, `notify_telegram_token`/`notify_telegram_chat_id`/`notify_ha_service`, `notify_ntfy_url`/`_topic`/`_token` and `notify_deadman_url`/`_interval_s`/`_allow_http` with `PUT api/v1/config/notify` |
| `ca_file_missing` | error | - | `mqtt_ca_file` is not a readable file (`config/mqtt`) |
| `https_required` | error | - | `notify_deadman_url` is plain `http` while `notify_deadman_allow_http` is off (`config/notify`) |
| `password_locked` | error | `source`, `env` | the broker password comes from the deployment (`OVENBIRD_MQTT_PASSWORD` or the options file) and the change would send it elsewhere: another effective host or port, TLS switched off or another CA file (`config/mqtt`) |
| `locked` | error | `source`, `env` | set by the environment or the options file |
| `type` | error | `path` (nested values only) | wrong type |
| `missing` | error | `path` | a required key is missing |
| `below_min` | error | `min` | below the hard bound |
| `above_max` | error | `max` | above the hard bound |
| `not_allowed` | error | `allowed` | not one of the options |
| `too_many` | error | `max_length`, `actual_length`, `field_type` | too many items |
| `too_few` | error | `min_length`, `actual_length`, `field_type` | too few items |
| `too_long` | error | `max_length`, `path` | a text over its maximum length (an MQTT input's topic, signal or unit: 256 characters) |
| `invalid` | error | - | rejected by the controller's own checks |
| `clock_time` | error | `path` | not `HH:MM` |
| `curve_order` | error | - | outside not increasing or water increasing |
| `curve_outside_range` | error | `min`, `max` | an outside temperature beyond −30…30 °C |
| `curve_points` | error | `min`, `max` | not 2–6 points |
| `integral_time` | error | `min` | neither 0 nor at least 1800 s |
| `timezone` | error | - | not an IANA zone |
| `window_empty` | error | `path` | a quiet window that starts where it ends |
| `retention_min` | error | `min` | a `history_*_days` retention between 0 and 1 day (0 keeps the data forever; any other value is at least 1 day) |
| `input_bounds` | error | `path` | an MQTT input's plausibility bound that is not a finite number, or a minimum above the maximum |
| `input_topic_reserved` | error | `path`, `topic` | an MQTT input on a topic of the HeishaMon board itself: `<base>/main`, `<base>/commands` and everything below them, `<base>/stats`, `<base>/LWT` (other subtrees of the base, such as `1wire`, stay allowed) |
| `input_topic_repeated` | error | `path`, `topic` | an MQTT input topic listed twice |
| `input_signal_reserved` | error | `path`, `signal` | an MQTT input signal id reserved for the pump, Home Assistant or the service: a HeishaMon catalogue signal, `stats`, `LWT`, or an id starting with `main/`, `ha/`, `commands/` or `derived/` |
| `input_signal_repeated` | error | `path`, `signal` | two MQTT inputs with the same signal id (also when a custom id equals another input's `mqtt/<topic>`) |
| `room_signal_required` | error | - | liveness, cross-check, the room-sensor fallback, the automatic wood-stove detection or a room condition of a time-schedule entry without a room signal |
| `liveness_is_room` | error | - | the room signal listed as its own liveness |
| `crosscheck_is_room` | error | - | the room signal as its own cross-check |
| `signal_unknown` | error | `signal` | a signal the service cannot receive |
| `grid_power_ambiguous` | error | - | `grid_net_power_signal` together with an import or export power signal |
| `grid_power_incomplete` | error | - | only one of `grid_import_power_signal` and `grid_export_power_signal` |
| `grid_unit` | error | `signal`, `unit`, `quantity` | an MQTT input used as a grid or solar power without the unit `W`, `kW` or `MW`, or as an energy without `Wh`, `kWh` or `MWh` |
| `pump_duty_order` | error | - | idle duty above heat duty |
| `pump_duty_clamp` | error | `min`, `max` | a duty outside `command_pump_duty_min`/`_max` |
| `stove_hysteresis` | error | `max` | wood-stove exit hysteresis above the entry threshold (it would end below comfort) |
| `power_hysteresis` | error | `max` | pump power-off: the power-on temperature (or margin) is not below the power-off one |
| `stove_min_above_max` | error | `max` | wood-stove minimum episode longer than the maximum |
| `stove_reference_is_room` | error | - | the room signal as the wood-stove reference room |
| `signal_not_temperature` | error | `signal` | the wood-stove reference room is not a temperature in °C (an HA entity outside `sensor`, `input_number`, `number`, or an MQTT input with another unit) |
| `min_above_max` | error | `min`, `max` | minimum setpoint not below the maximum supply (both effective) |
| `curve_range` | error | `min`, `max` | water outside [minimum setpoint, maximum supply] |
| `outside_envelope` | error | `at`, `by_k` | the curve leaves the safety envelope |
| `integral_above_output` | error | - | integrator limit above the output limit |
| `trend_fast_not_below_slow` | error | `max` | the room trend's fast filter (`control_feedback_trend_fast_s`) not shorter than its slow one (`max`) |
| `floor_mild_above_cold` | error | `max` | the mild frequency floor (`control_cycling_floor_mild_hz`) above the cold one (`max`, Hz) |
| `floor_cold_not_below_mild` | error | `max` | the cold floor's outside reading (`control_cycling_floor_cold_at_c`) not below the mild floor's (`max`, °C) |
| `late_raise_not_below_stop` | error | `max` | with the late raise (`control_cycling_raise` `late`), its margin (`control_cycling_late_raise_at_k`) not below the stop overshoot (`control_cycling_stop_delta_k`, `max`, K) |
| `ramp_below_envelope` | error | `max` | start ramp reaching below the envelope |
| `upper_limit_needs_pro` | error | `max` | a room correction cap (`control_feedback_upper_limit_k`) above `max` (5 K) while pro mode (`pump_pro_enabled`) is off; also refuses switching pro mode off under such a cap |
| `fixed_range` | error | `min`, `max` | with weather-dependent control off, a fixed water temperature outside [minimum setpoint, maximum supply] |
| `location_pair` | error | - | latitude without longitude or the reverse |
| `location_required` | error | - | a manual or browser location without coordinates |
| `max_supply_raise` | error | `max` | the maximum supply raised above the emitter's default |
| `dayshift_windows` | error | - | the day shift windows out of order: the day window wraps midnight or is empty, or, going forward from its end, the night does not start, end and reach `control_dayshift_comfort_at` before the next day window |
| `dayshift_on_needs_ack` | error | - | `control_dayshift_use` = `on` without `control_dayshift_experimental_ok`: switching on, or taking the acknowledgement back while `on` is set |
| `house_curve_on_locked` | error | - | `control_house_curve_mode` set to `on` while the house curve has not passed its evaluation (locked in the code; `advise` works). Only a change is refused: a stored or environment `on` loads with a warning and runs as `advise` |
| `house_curve_sun_locked` | error | - | `control_house_curve_use_sun` switched on while the house curve's sun gain is not evaluated yet (locked in the code; a stored one runs without the sun) |
| `schedule_value` | error | `path` | a time-schedule entry whose value does not fit its action (none for `room_comfort`/`room_setback`, 10 to 25 °C for `room_target`, 0 to 3 for `quiet`, 0 or 1 for a switch) |
| `schedule_condition` | error | `path` | a time-schedule entry whose conditions on one value leave no band (`*_above_c` not below `*_below_c`) or lie outside −30…40 °C (outside) or 5…35 °C (room) |
| `schedule_id_repeated` | error | `id`, `path` | two time-schedule entries with the same id |
| `schedule_clash` | error | `id`, `other`, `path` | two enabled time-schedule entries of one slot at the same time on a common weekday |
| `schedule_power_off` | error | `id`, `path` | an enabled `pump_power` entry while `control_schedule_power` is off |
| `warning_not_acknowledged` | error (`PUT` only) | `warning` | a warning that was not acknowledged |
| `no_change` | error (`PUT` only) | - | the changes leave the configuration as it is |
| `comment_too_long` | error (`PUT` only) | - | a comment over 200 characters |
| `below_soft_min` | warning | `value`, `soft_min` | below the usual range |
| `above_soft_max` | warning | `value`, `soft_max` | above the usual range |
| `curve_shift_large` | warning | `shift_k`, `at`, `limit_k` | the curve moves more than 3 K anywhere in −15…20 °C |
| `cycling_disabled` | warning | - | cycling protection switched off |
| `emitter_changed` | warning | `from`, `to` | a different emitter preset |
| `weather_compensation_off` | warning | - | weather-dependent control (WAR) switched off |
| `fixed_outside_envelope` | warning | `from`, `to` | the safety envelope overrides the fixed water temperature in that outside range (°C) |
| `schedule_power_never_on` | warning | `id` | an enabled `pump_power` 0 entry (the first is named) and no enabled `pump_power` 1 entry: the schedule switches the pump off and never on again |

Warnings are reported only for the changed fields.

### `POST api/v1/config/preview` (operate)

Body as `config/validate` plus an optional `"hours"` (1–72, default 24; `400`
otherwise). An invalid candidate returns the validation result alone (`valid: false`,
no `now`, no `open_loop_run`). A valid one, `200`:

```json
{"valid": true, "errors": [], "warnings": [], "effective": {"control_comfort_c": 21.6},
 "now": {"current": {"...": "decision record"}, "candidate": {"...": "decision record"},
         "delta_setpoint": 1},
 "open_loop_run": {"from": "...", "to": "...", "ticks": 1440, "skipped": 0,
             "identity_ok": true, "identity_ticks": 1440, "identity_mismatches": 0,
             "identity_first_mismatch": null, "open_loop": true,
             "series": {"at": ["..."], "recorded": [33], "candidate": [34],
                        "candidate_pre_round": [33.7]},
             "summary": {"mean_diff_k": 0.4, "min_diff_k": -1, "max_diff_k": 2,
                         "changes_recorded": 18, "changes_candidate": 22,
                         "writes_per_day": 22.0, "budget": 150,
                         "share_safety_clamped": 0.02, "share_feedback_limited": 0.0,
                         "ladder": {"schedule_curve_feedback": 0.99, "curve_only": 0.01},
                         "binding": {"deadband": 0.61, "dwell": 0.07}},
             "limitations": []}}
```

- `now`: the active configuration and the candidate, each stepped once on the current
  inputs from a copy of the current controller state (carried over to the candidate
  as an apply would: integrator clamped, ramp, cross-check); `null` without a control
  loop. `delta_setpoint` is candidate minus current (`null` when either has none).
- `open_loop_run`: every recorded tick of the last `hours` (service clock) replayed with the
  candidate from the recorded controller state just before the window, inputs rebuilt
  from each decision's `inputs_used`. **Open loop**: the candidate reacts to what the
  house did under the recorded control; no energy or comfort claim follows from it.
  `ticks` counts the recorded ticks, `skipped` those that could not be read or
  replayed; `series` has one entry per replayed tick.
- **Identity check**: the same replay with the active configuration must reproduce
  the recorded setpoint of every tick made under the active version (`identity_ticks`
  compared, `identity_mismatches` differing, the first at `identity_first_mismatch`).
  It re-seeds from the recorded state where the version changed (carried over as the
  apply did) and follows service restarts (state re-anchored, or fresh when the saved
  one was too old). `identity_ok: false` means "replay not exact — indication only".
- `summary`: differences candidate − recorded over ticks where both have a setpoint;
  setpoint changes in the window and per day versus the daily write budget; the share
  of ticks the safety stage clamped and the room feedback was limited; the share of
  each ladder level and binding constraint.
- `limitations`: what the replay cannot show for this candidate (another room signal
  was not recorded; room freshness is as recorded under the active sensor profile).

One preview runs at a time; the replay of 72 h takes about a second.

### `GET api/v1/config/signals` (admin)

Candidates for the signal pickers:

```json
{"ha": {"enabled": true, "link_up": true, "temperature_unit": "°C"},
 "room": [{"signal": "ha/sensor.living_room_temperature", "name": "Living room climate",
           "unit": "°C", "value": 21.9, "held_s": 7800.0, "source": "ha",
           "pump_mirror": false, "entity_id": "sensor.living_room_temperature",
           "area": "Living room", "device_id": "5f0c..."},
          {"signal": "ha/climate.living_room#current_temperature", "name": "Thermostaat",
           "unit": "°C", "value": 21.5, "held_s": 60.0, "source": "ha",
           "pump_mirror": false, "entity_id": "climate.living_room", "area": "Living room"},
          {"signal": "ha/sensor.panasonic_heat_pump_main_dhw_temp", "name": "...",
           "unit": "°C", "value": 48.0, "held_s": 30.0, "source": "ha",
           "pump_mirror": true, "entity_id": "sensor.panasonic_heat_pump_main_dhw_temp",
           "device_id": "9a1b..."}],
 "liveness": [{"signal": "ha/sensor.living_room_humidity", "name": "...", "unit": "%",
               "value": 54.0, "held_s": 120.0, "source": "ha", "pump_mirror": false,
               "entity_id": "sensor.living_room_humidity", "device_id": "5f0c..."}],
 "crosscheck": [{"signal": "main/Room_Thermostat_Temp", "name": null, "unit": "°C",
                 "value": 22, "held_s": 600.0, "source": "heishamon",
                 "pump_mirror": false}],
 "power": [{"signal": "ha/sensor.p1_power", "name": "P1 power", "unit": "W",
            "value": 340.0, "held_s": 8.0, "source": "ha", "pump_mirror": false,
            "entity_id": "sensor.p1_power"}],
 "energy": [{"signal": "ha/sensor.p1_energy_import_t1", "name": "P1 import tariff 1",
             "unit": "kWh", "value": 8412.4, "held_s": 60.0, "source": "ha",
             "pump_mirror": false, "entity_id": "sensor.p1_energy_import_t1"}]}
```

Home Assistant candidates come from the `get_states` result the HA input re-reads every
5 min (read-only): temperature sensors (device class `temperature` or a temperature
unit) and thermostats for `room` and `crosscheck`, every `sensor.*` for `liveness`; `power` lists sensors with device class `power` or a unit
W, kW or MW and `energy` those with device class `energy` or a unit Wh, kWh or MWh (MQTT inputs with such
a unit too), for the grid and solar pickers. A
thermostat (`climate.*`) is offered through its `current_temperature` attribute as the
signal `ha/climate.<name>#current_temperature`, in HA's temperature unit (converted to
°C when it arrives); only thermostats that report one are listed. `entity_id` is the
HA entity; `area` (the entity's or its device's area name) and `device_id` are present
when HA's registries could be read (one read-only read per connection), so the UI can
list the room sensor's own device first for liveness. `ha.temperature_unit` is HA's
unit system temperature unit (absent until known). MQTT inputs come
from the settings (temperature units for `room` and `crosscheck`, all for
`liveness`), `main/Room_Thermostat_Temp` from the catalogue; their values and held
times from the state store.

`pump_mirror` marks a Home Assistant entity on a device that copies the heat pump, such
as Home Assistant's own HeishaMon integration: ovenbird already reads those values over
MQTT, so the pickers list them apart, last and grouped (still selectable). A device
counts as a mirror when at least 3 of its entities hold pairwise different numbers
(a state, or a thermostat's `current_temperature`), each within 0.05 of the current
value of a different HeishaMon `main/*` signal in the state store. A number that more
than 3 `main/*` signals hold at once (the `0` and `1` of flags and modes) proves nothing
and is not counted. Entities without a device are never marked, and without HeishaMon
values nothing is. The test runs on the current values at every request, without any
list of names or models. `pump_mirror` is always false for MQTT and HeishaMon
candidates.

### `PUT api/v1/config/ha` (admin)

Sets the Home Assistant connection the service reads from: body `{"url": "...",
"token": "..."}`, either key alone, `null` removes the stored value (any other key:
`400`). The URL is HA's base URL, direct (`http://192.0.2.10:8123`) or behind a
reverse proxy (`https://ha.example.org`, a path prefix allowed); `http`, `https`,
`ws` or `wss`, with a host, without user name, password, query or fragment. Plain
`http` is fine on the LAN; certificates are always verified for `https`. The token is
a long-lived access token (no whitespace, at most 4096 characters). URL and token go
together, and a new URL needs its token in the same request (`token_required`
otherwise), so a stored token is never sent to another host (in app mode this includes the Supervisor
token; a stored URL to another host without a token is ignored). Both live in `config.db` (table `connection`, outside the configuration
versions, so a rollback never changes them; in the store snapshot like the rest), and
are **write-only**: `GET config`, exports, versions, diagnostics and the audit show the
token only as `"set"`/`"unset"`. A field set by `OVENBIRD_HA_URL`/`OVENBIRD_HA_TOKEN` or
the options file is locked and wins (the stored value stays, inactive).

The new connection applies at once: the HA input reconnects without a restart and the
next tick re-evaluates the signals. Removing the connection while a settings field
uses an `ha/` signal is refused (`signal_unknown` on that field). Nothing is written to
Home Assistant.

- `200` `{"config": <as GET config>}`;
- `422` `{"errors": [...], "warnings": []}` with the validation codes: `locked`, `type`,
  `invalid` (URL or token), `missing` (URL without token or the reverse),
  `token_required` (a new URL without its token), `no_change`,
  or a rule of the configuration the change would break;
- `400` for a malformed body.

### `POST api/v1/config/ha/test` (admin)

Tests a connection without saving it: body `{"url"?, "token"?, "signals"?}`. `url`
defaults to the effective one; the effective token is used only when the URL is the
effective one, so a stored token is never sent to another host (`token_required`
otherwise). `signals` (at most 32 `ha/` signals) defaults to the `ha/` signals of the
effective settings. Read-only: `GET <url>/api/`, then the WebSocket `auth`,
`get_config` and `get_states`; at most 5 s per step, one test at a time. Admin only,
like changing the connection: the test makes the service connect to a URL of the
client's choice, which an operate client must not be able to steer. Always `200`:

```json
{"ok": false, "url": "http://192.0.2.10:8123", "reachable": true, "auth_ok": true,
 "ha_version": "2026.11.1", "latency_ms": 18.4, "temperature_unit": "°C", "metric": true,
 "entities": [{"signal": "ha/sensor.living_room_temperature",
               "entity_id": "sensor.living_room_temperature", "found": false, "state": null,
               "value": null, "unit": null, "problem": "not found in Home Assistant"}],
 "error": null, "error_code": null}
```

`ok` is true when HA answered, accepted the token and every entity was found without a
`problem` (unavailable, not a number, no `current_temperature`, or a room temperature
without a unit outside a metric unit system). `error` is a human-readable English text,
`error_code` one of `invalid_url`, `not_configured`, `token_required`, `unreachable`,
`auth_failed`, `http_error` (another status, e.g. a redirect: use the final URL),
`protocol`, `timeout`, `websocket`. The token never appears in the result or the logs.

### `PUT api/v1/config/notify` (admin)

Sets the notification channels and the dead-man ping that can be configured in the app:
body with any of

| Key | Field | Value |
|---|---|---|
| `ntfy_url` | `notify_ntfy_url` | the ntfy server, an `http(s)` URL without credentials, query or fragment (a trailing `/` is dropped), e.g. `https://ntfy.sh` |
| `ntfy_topic` | `notify_ntfy_topic` | the ntfy topic, 1-64 letters, digits, `-` or `_`; a secret (anyone who knows it can read the messages) |
| `ntfy_token` | `notify_ntfy_token` | optional ntfy access token (sent as `Authorization: Bearer`); a secret |
| `telegram_token` | `notify_telegram_token` | Telegram bot token as BotFather gives it: `<digits>:<key>` (`[0-9]{1,20}:[A-Za-z0-9_-]{20,128}`); a secret |
| `telegram_chat_id` | `notify_telegram_chat_id` | the chat the bot writes to: a number (negative for a group; a JSON number or string) or `@channelname` |
| `ha_service` | `notify_ha_service` | a Home Assistant notify service or notify entity, `notify.<name>` (`notify.[a-z0-9_]{1,128}`), e.g. `notify.mobile_app_phone`. Before each send `GET api/states/notify.<name>` on Home Assistant tells which it is: an entity (it has a state) is called with `notify.send_message` and `entity_id`, a service by its own name; when that question fails the send fails |
| `deadman_url` | `notify_deadman_url` | the dead-man ping: an `http(s)` URL with a host, without spaces, control characters or a user name or password (`https` unless `deadman_allow_http`); a secret, because the address (a healthchecks.io check or a Home Assistant webhook id) is its only protection |
| `deadman_interval_s` | `notify_deadman_interval_s` | seconds between pings, a JSON number from 60 to 3600 |
| `deadman_allow_http` | `notify_deadman_allow_http` | `true` to accept a plain `http://` dead-man URL (a webhook on the LAN) |

An absent key keeps the stored value; `null` or a blank string removes it, which
unconfigures that channel (or the ping; the interval and the http switch go back to
their defaults). Surrounding spaces are stripped; a text longer than 4096 characters is
`too_long`. Any other key: `400`. The same request rules as `config/ha` (admin,
`X-Ovenbird-Request`). Token and chat id belong together, and so do the ntfy URL and
topic: after the change (counting a value the environment sets) one without the other
is refused with `missing` on the absent field. A plain `http` dead-man URL without
`deadman_allow_http` (counting a value the environment sets) is `https_required`. The
Home Assistant channel uses the HA connection (`ha_url`, `ha_token`, from `config/ha` or
the environment) and counts as configured only when the service and that URL and token
are all present; storing the service without a connection is allowed. The values live
in `config.db` (table `connection`, outside the configuration versions, like the HA
connection, in the store snapshot); the bot token, the ntfy topic and token and the
dead-man URL are **write-only** (`"set"`/`"unset"` in `GET config` and the audit, never
in an export, the diagnostics or a log; the status shows the dead-man host only), the
other values are plain fields of `GET config` (`fields.notify_telegram_chat_id`,
`fields.notify_ha_service`, `fields.notify_ntfy_url`, `fields.notify_deadman_interval_s`,
...). A field set by its variable (`OVENBIRD_NOTIFY_NTFY_URL`, `_NTFY_TOPIC`,
`_NTFY_TOKEN`, `_TELEGRAM_TOKEN`, `_TELEGRAM_CHAT_ID`, `_HA_SERVICE`, `_DEADMAN_URL`,
`_DEADMAN_INTERVAL_S`, `_DEADMAN_ALLOW_HTTP`) or the options file is locked and wins (a
stored value stays, inactive; a change is `locked` with `params.env` naming the
variable); an empty variable locks nothing.

The change applies at once: audited as `notify_connection` (detail: `changed`, the
secrets as `set`/`unset`, the chat id's last three characters, `ha_service`, `ntfy_url`,
`deadman_interval_s`, `deadman_allow_http`), the notifier takes the channels without a
restart (a channel whose values changed starts afresh: its streak and last outcome
reset, and it is offered the queued messages again; the first configured channel starts
the delivery loop and offers the active alarms), a changed dead-man URL or interval
retargets the ping (its counters start afresh, the first ping goes out at once; the
first URL starts the ping loop, removing it stops the pings), and the control loop gets
the settings at its next tick. No message is sent; use `POST notifications/test`.

- `200` `{"config": <as GET config>}`;
- `422` `{"errors": [...], "warnings": []}` with the validation codes `locked`, `type`
  (not a string or null; a whole number for the chat id), `invalid` (a value of the wrong
  form; the message never repeats it), `missing` (token without chat id or the reverse),
  `no_change`, or a rule of the configuration the change would break;
- `400` for a malformed body or an unknown key.

### `GET api/v1/config/mqtt`

The broker link and the last broker change made in the app:

```json
{"connected": true, "host": "192.0.2.20", "port": 1883, "base": "panasonic_heat_pump",
 "heishamon_messages": 144, "commands_enabled": false,
 "apply": {"state": "applied", "message": "connected; HeishaMon data arrives",
           "at": "2026-11-24T10:15:02+00:00"}}
```

`heishamon_messages` counts the `<base>/main/*` deliveries of the current session.
`apply.state` is `idle` (no change since the start), `applying` (the watch below runs),
`applied` or `reverted` (with the reason in `message`).

### `POST api/v1/config/mqtt/test` (admin)

Tests broker settings without saving them: body with any of `host`, `port`, `username`,
`password`, `tls`, `ca_file`, `client_id`, `base` (the HeishaMon base topic); an absent
key keeps the effective value, `null` or `""` the default. The password never goes to
another broker: when the effective host or port changes, TLS is switched off or the CA
file changes, a stored password is dropped unless `password` is in the body again, and a
password set by the deployment refuses the candidate (`422` `password_locked`; change
the broker in the deployment). The test opens its own subscribe-only session (own
client id, so the running session stays), subscribes to `<base>/main/#` and waits for a
live HeishaMon value: a retained one alone does not count (it may come from a board
that is long gone), HeishaMon publishes on change after every 5 s query; at most 30 s,
one test at a time, nothing is published. Always `200` for a valid candidate:

```json
{"ok": true, "host": "192.0.2.20", "port": 1883, "base": "panasonic_heat_pump",
 "connected": true, "heishamon": true, "topic": "panasonic_heat_pump/main/Heatpump_State",
 "latency_ms": 23, "error": null, "error_code": null}
```

`error_code` is one of `unreachable`, `tls`, `auth_failed`, `refused` (another
CONNACK refusal), `timeout` (no connection in time) and `no_heishamon` (connected, but
no live `main/*` value on that base; `error` says when only retained values came). An invalid candidate answers `422` with the codes of
`PUT config/mqtt`. A successful test is remembered for 10 minutes and clears
`mqtt_connection_reverted`. The password never appears in the result or the logs.

### `PUT api/v1/config/mqtt` (admin)

Applies broker settings: the same body as the test, and it must be exactly the
candidate of a successful test in the last 10 minutes (`409` `test_required`
otherwise). The values live in `config.db` (table `connection`, like the HA connection:
outside the configuration versions, the password write-only, shown as `"set"`/`"unset"`
in `GET config`, exports and the audit). A field set by `OVENBIRD_MQTT_*`,
`OVENBIRD_HEISHAMON_BASE` or the options file is locked and wins ("set by the
deployment"); changing it answers `422` `locked`.

The change applies at once: it is audited (`mqtt_connection`, without the password),
the ingest ends its session and connects with the new settings at once (also while it
waits out a reconnect delay), and a watch waits up to 60 s for the session to be up
and a live (not retained) HeishaMon `main/*` value to arrive. Without that, the
previous broker fields are put back on the current state (a configuration version or
HA connection changed in the meantime stays; audited as `mqtt_connection_reverted` by
`ovenbird`), the ingest reconnects to it and the warning `mqtt_connection_reverted`
stays active until the next successful test or change. When putting it back fails,
`apply.state` is `failed` and the critical alarm `mqtt_revert_failed` stays active
until the next successful test or change. The previous connection and an "unconfirmed"
marker are kept in `config.db` until the watch decides, so a restart during the
window watches the new broker again after the start. While commands are enabled the
broker cannot be changed here (`409` `commands_enabled`): the command link and the
publish guard keep the broker they started with, so change it in the deployment and
restart.

- `200` `{"config": <as GET config>, "mqtt": <as GET config/mqtt>}`;
- `409` `commands_enabled`, `apply_pending` (the last change is still being watched)
  or `test_required`;
- `422` `{"errors": [...], "warnings": []}` with `unknown_field`, `locked`, `type`,
  `invalid` (a host, user name or client id with spaces or too long),
  `ca_file_missing`, `no_change`, a field rule (port 1 to 65535, the base topic
  without wildcards) or a rule of the configuration the change would break.

### `PUT api/v1/config` (admin)

Body `{"base_version": 12, "changes": {...}, "comment": "<at most 200 characters>",
"acknowledge": ["curve_shift_large"]}`. Re-validates, refuses unacknowledged warnings,
writes the version and its audit row, snapshots the store and hands the new settings to
the control loop, which swaps them in **between ticks**: the controller state carries
over (integrator clamped to the new limit, a disabled ramp ends, a changed cross-check
forgets its offset; the issued setpoint and the dwell timer survive), so the setpoint
moves only through deadband and dwell or a safety bound. The store's staleness policy,
the adapter's setpoint clamp, the safety monitor's maximum and the HA subscription set
follow (a room-entity change reconnects the HA session; feedback is off until the
first fresh value). The first decision made with it carries the new `config_version`,
and a `config` WebSocket message confirms.

- `200` `{"version": 13, "applies": "next_tick", "config": <as GET config>}`;
- `409` `{"detail", "version": <current>}` for a stale `base_version`;
- `422` `{"errors": [...], "warnings": [...]}` for invalid, locked, unchanged or
  unacknowledged changes;
- `429` `{"detail", "retry_after"?}`: at most one apply per 60 s and 30 per 24 h,
  counted for valid applies only. Both are measured on the **service clock**: on the
  dev stack's scaled clock (`OVENBIRD_CLOCK_SPEED`, 60 by default) one apply per
  simulated minute is one per real second, and the 30 per simulated day are used up
  within about 24 real minutes (`retry_after` is in simulated seconds);
- `400` for a malformed body.

### `GET api/v1/config/versions?limit=<n>` (read) and `GET api/v1/config/versions/{n}` (read)

`limit` 1..500 (default 50), newest first:

```json
{"versions": [{"version": 13, "created_at": "...", "actor": "admin from 192.168.1.20",
               "origin": "ui", "comment": "a bit cooler", "applied_at": "...",
               "changed": [{"field": "control_comfort_c", "from": 21.5, "to": 21.3}]}]}
```

`origin`: `ui`, `rollback`, `seed` (`OVENBIRD_CONFIG_SEED`, version 1 of an empty
store) or `reset` (an empty document written at start when the newest version no
longer validated). `changed` compares with the previous version's stored values
(`null` = not stored). `versions/{n}` adds `values` (the stored document); `404` when
unknown.

### `POST api/v1/config/rollback` (admin)

Body `{"version": 9, "base_version": 13, "comment"?, "acknowledge"?}`: a new version with
version 9's stored values (locked fields excepted), through the same validation and
responses as `PUT`; audited as `config_rollback`. `404` for an unknown version.

### `GET api/v1/config/export` (admin)

A download (`Content-Disposition: attachment`):

```json
{"ovenbird_config": 1, "app_version": "0.12.0", "exported_at": "...", "version": 13,
 "values": {"control_comfort_c": 21.6}, "effective": {"<every non-secret field>": "..."}}
```

Import happens in the browser: the file's `values` become a draft that goes through
validate and apply. The same format is the seed file.

### `POST api/v1/config/reset-ack` (admin)

Body `{}`. When `config.db` was missing after having existed (and no snapshot could
restore it), was corrupt (moved aside as `config.db.corrupt-<time>`) or its newest
version no longer validated, the service starts with the installation's values in
shadow with the `config_reset` alarm; this acknowledges it: the alarm clears and
control returns to the configured mode (unless paused). `200` `{"mode", "config"}`;
`409` when no reset is pending. Audited as `config_reset_ack`.

## `GET api/v1/weather?back_h=24&ahead_h=48` (read)

Measured, filtered and forecast outside temperature (`back_h` up to 168, `ahead_h` up
to 72; `422` beyond). The forecast is **opt-in** (`weather_enabled`; the coordinates
leave the house, rounded to 0.01°). It is shown only; it is not a controller input.

```json
{"enabled": true, "provider": "open-meteo", "issued": "...", "age": 1200.0, "stale": false,
 "location": {"latitude": 52.09, "longitude": 5.12, "source": "ha_zone_home"},
 "now": {"measured_c": 2, "filtered_c": -0.3, "forecast_c": 1.4, "curve_c": 34.1},
 "measured": {"step": 900, "points": [["...", 2.0]]},
 "filtered": {"step": 900, "points": [["...", -0.3]]},
 "forecast": {"step": 3600, "points": [["...", 1.4, 0.0, 100.0, 3.2]]},
 "forecast_past": {"lead_h": 24, "points": [["...", 2.1]]},
 "error": {"lead_h": [6, 24], "bias_k": [0.3, 0.8], "mae_k": [0.9, 1.4], "n": [160, 140]},
 "curve_outlook": {"points": [["...", 33.2]]}}
```

- `provider`: `open-meteo` (`https://api.open-meteo.com/v1/forecast`, hourly
  temperature, radiation, cloud cover and wind, one day back and three ahead, no API
  key) or `simulated` (simulation mode: derived from the simulator's weather plus
  lead-time noise, no network). A forecast is fetched every hour (service clock, with
  backoff after a failure) and stored **as issued** in `history.db` (retention as the
  1 h rollup), so the error statistics are lead-time correct.
- `location.source`: `manual` or `browser` (the stored `weather_latitude`/
  `_longitude`), else `ha_zone_home` (Home Assistant's `zone.home`).
- `issued` and `age` (s) of the newest issue; `stale` after 3 h.
- `now`: the current `Outside_Temp` (integer, `null` when not fresh), the controller's
  filtered value, the forecast interpolated at now and the active curve at the
  filtered value.
- `measured`: `Outside_Temp` 15 min means; `filtered`: the controller's filtered
  outside temperature (last tick per 15 min).
- `forecast`: the newest issue from the start of the current hour to `ahead_h`:
  `[time, temperature °C, radiation W/m², cloud cover %, wind m/s]` (a value is `null`
  when the provider has none).
- `forecast_past`: what was forecast 24 h ahead for each past hour of the window.
- `error`: forecast minus measured (the 30 min around the hour) at 6 h and 24 h lead
  over the issues of the last 14 days: `bias_k`, `mae_k` (`null` without pairs) and
  the number of pairs `n`.
- `curve_outlook`: the active curve on the forecast, run through the controller's
  outside filter from the current filtered value ("curve only, before room
  correction").

While off: `{"enabled": false, "provider", "reason", "location"}` (`location` when one
is known).

## `GET api/v1/pump/settings` (read)

What HeishaMon reports of the pump's settings, the operator's writable ones and the
one-shot actions of pro mode:

```json
{"writable": true, "refusals": [], "model": "32 D4 0B 88 84 73 90 0C 85 84",
 "profile": {"name": "WH-MXC12J9E8",
             "source": "Panasonic service manual PAPAMY2110029CE (WH-MXC09J3E8/WH-MXC12J9E8), 14.2.2 Deice Operation"},
 "pro": false,
 "settings": [{"id": "heat_delta", "signal": "main/Heat_Delta", "value": 5, "unit": "K",
               "label": null, "fresh": true, "age": 12.0, "supported": true,
               "access": "write", "owner": "operator", "command": "SetFloorHeatDelta",
               "min": 3, "max": 10,
               "last_write": {"at": "...", "by": "admin from 192.168.1.20", "from": 5,
                              "to": 4, "status": "verified"}},
              {"id": "max_pump_duty", "signal": "main/Max_Pump_Duty", "value": 159,
               "unit": null, "label": null, "fresh": true, "age": 40.0,
               "supported": true, "access": "read", "owner": "controller"},
              {"id": "heater_delay_time", "signal": "main/Heater_Delay_Time", "value": 20,
               "unit": "min", "label": null, "fresh": true, "age": 40.0,
               "supported": true, "access": "read", "owner": "operator", "pro": true}],
 "actions": [{"id": "force_defrost", "command": "SetForceDefrost",
              "signal": "main/Defrosting_State", "done": 1, "timeout_s": 600.0,
              "available": false,
              "refusal": {"code": "pro_disabled",
                          "message": "force_defrost needs pro mode (pump_pro_enabled)"},
              "last": null},
             {"id": "error_reset", "command": "SetReset", "signal": "main/Error",
              "done": "No error", "timeout_s": 300.0, "available": false,
              "refusal": {"code": "pro_disabled", "message": "..."}, "last": null}]}
```

- Writable (`access: "write"`, always the first three rows): `heat_delta`
  (`SetFloorHeatDelta`, 3–10 K), `pump_flowrate_mode` (`SetPumpFlowrateMode`, 0
  DeltaT / 1 Max flow), `heating_off_outdoor` (`SetHeatingOffOutdoorTemp`, 10–35 °C).
- Pro settings (`"pro": true`): writable only in pro mode (`pro` is the server setting
  `pump_pro_enabled`), read-only rows otherwise; see the table under
  `POST api/v1/pump/settings/{id}`. They are `quiet_mode_priority`,
  `powerful_mode_time`, `holiday_mode`, `heater_on_outdoor`, `heater_delay_time`,
  `heater_start_delta`, `heater_stop_delta`; a writable pro row carries the write keys.
- Read-only: `max_pump_duty`, `quiet_mode_level` (owner `controller`: ovenbird's own
  settings), `heating_control`, `room_heater_state`, `heating_mode`,
  `z1_curve_target_high`, `z1_curve_target_low`, `z1_curve_outside_high`,
  `z1_curve_outside_low` (owner `operator`: the remote or the installer) and
  `operating_mode_state`, `zones_state`, `pump_duty`, `pump_flow`,
  `internal_heater_state`, `error` (owner `pump`: states).
- `label` is the catalogue's enum meaning (e.g. `max_flow`, `sound`, `direct`), `null`
  otherwise. `supported` is false when this model does not report the topic or
  reports an invalid value (HeishaMon's `-1` for an unsupported enum); `value` is
  then `null`.
- `writable` and `refusals`: why no write is possible now (paused, mode, hold,
  defrost, DHW run, a write in progress); `model` is `Heat_Pump_Model`.
- `profile`: the model profile those ID bytes select (`name`, `source`: the manual
  and section its facts come from), `null` for a model without one. Only ID bytes
  verified on a real unit have a profile; the safety monitors use it to tell a defrost
  that stops the water pump by design from one that should not.
- `last_write`: the newest operator write of the setting (`status` is its latest
  command status), from memory or after a restart from the audit trail and the
  command journal; `null` when there was none.
- `actions`: the two one-shot actions with the signal and value that verify them
  (`signal`, `done`), how long that may take (`timeout_s`), whether one may be
  requested now (`available`; otherwise `refusal` with a code of
  `POST api/v1/pump/actions/{id}`) and the newest request (`last`, shaped like
  `last_write`, `to` is `1`).

## `POST api/v1/pump/settings/{id}` (admin)

Body `{"value": 4, "expect": 5, "comment"?: "<at most 200 characters>"}`, under the
request rules above. The value goes through the command adapter like a controller
command — the same publish guard, a **second closed allowlist** (the settings below,
their topics and clamps), serial queue and spacing, effect verification against the
read-back topic with retries, daily write budget and journal — but is **refused, not
clamped**, written only when `expect` equals the fresh reported value
(compare-and-set), never during a defrost, a DHW run or any hold, one write at a time.
A failed verification raises `verification_failed` and does **not** hold setpoint
control. A write not sent within **2 min** of the request (`OPERATOR_EXPIRY_S`, for
example while the broker is down) is dropped as expired (`dropped`, `detail`
`expired: ...`). Accepted writes are audited (`pump_setting`).

The pro settings need pro mode (`pump_pro_enabled`). Commands, payload encodings and
read-back topics follow HeishaMon (`commands.cpp`, `decode.h`, `MQTT-Topics.md`); where
HeishaMon gives no range, the range is what HeishaMoNR's dashboard offers:

| id | command | range | read back on |
| --- | --- | --- | --- |
| `quiet_mode_priority` | `SetQuietModePriority` | 0 sound, 1 capacity | `Quiet_Mode_Priority` |
| `powerful_mode_time` | `SetPowerfulMode` | 0 off, 1–3 × 30 min | `Powerful_Mode_Time` |
| `holiday_mode` | `SetHolidayMode` | 0 off, 1 on | `Holiday_Mode_State` (1 scheduled and 2 active both mean on) |
| `heater_on_outdoor` | `SetHeaterOnOutdoorTemp` | −15 to 20 °C | `Heater_On_Outdoor_Temp` |
| `heater_delay_time` | `SetHeaterDelayTime` | 0–60 min (J-series) | `Heater_Delay_Time` |
| `heater_start_delta` | `SetHeaterStartDelta` | −10 to −2 K (J-series) | `Heater_Start_Delta` |
| `heater_stop_delta` | `SetHeaterStopDelta` | −8 to 0 K (J-series) | `Heater_Stop_Delta` |

`expect` is always the raw reported value (`holiday_mode`: 0, 1 or 2). The pump ends a
powerful or holiday run by itself; that return to 0 does not raise
`pump_setting_changed`. The pro settings are watched for such remote changes only in
pro mode.

- `202` `{"command": <the queued command event, see commands>}`; the progress
  (`sent`, `verified`, ...) follows in `commands` and `last_write`;
- refusals `{"detail": {"code", "message", "params"}}`:
  - `404` `unknown_setting` (any other id, the read-only ones included);
  - `400` `bad_comment`;
  - `409` `pro_disabled` (a pro setting without pro mode);
  - `422` `not_an_integer`, `out_of_range` (params `min`, `max`), `expect_required`;
  - `409` `not_publishing` (the publish guard refuses: not `auto`, paused or shadow,
    commands not allowed), `hold` (a board, mode, foreign-writer, verification or
    safety hold), `defrost`, `dhw`, `state_unknown` (`Defrosting_State` or
    `ThreeWay_Valve_State` not fresh), `not_fresh` (the setting is not freshly
    reported, or not by this model), `value_changed` (params `reported`), `unchanged`
    (already the reported value), `in_flight` (another write or action is queued, in
    flight or awaiting its effect);
  - `429` `rate_limited` (one request per setting or action per 10 min; params
    `retry_after`), `day_limit` (six writes and actions per 24 h; params `limit`,
    `retry_after`), `write_budget` (the daily command budget is used up; params
    `limit`). Measured on the service clock and kept across restarts (from the
    journal).

## `POST api/v1/pump/actions/{id}` (admin)

Pro mode only. Body `{"confirm": true, "comment"?: "<at most 200 characters>"}`, under
the request rules above. Triggers a one-shot action through the command adapter: the
same publish guard, queue, spacing, daily budget, rate limits (shared with the
settings) and journal, one operator request at a time, never during a defrost, a DHW run
or any hold. The payload is always `1`. Accepted requests are audited (`pump_action`).

| id | command | refused when | verified by | timeout |
| --- | --- | --- | --- | --- |
| `force_defrost` | `SetForceDefrost` | the compressor is not running (`Compressor_Freq` 0) | `Defrosting_State` reads 1 | 10 min |
| `error_reset` | `SetReset` | the pump reports `Error` "No error" | `Error` reads "No error" | 5 min |

An action has no setting to read back. Its turn in flight ends with the publish, so
ovenbird's own commands go on meanwhile; it is **verified** when the pump reports the
value above after the publish and within the timeout, and **failed** otherwise. A
publish that raised (a PUBACK timeout: the frame may have reached the pump) also ends
the action as **failed** (`detail` "... may have reached the pump; not retried"),
counted once against the budget. A failed action raises no alarm and is never retried:
a second defrost or reset is the operator's decision. A request, like a pump-setting
write, expires when it is not sent within **2 min** (`OPERATOR_EXPIRY_S`; for example
while the broker is down): it ends as `dropped` with `detail` `expired: ...`, also in
`last`, so a force defrost asked before an outage never goes out hours later. HeishaMon has no separate force-defrost state, and `SetReset`
is HeishaMon's "error reset (reboot)" frame: the pump restarts its controller, and an
error whose cause remains comes back.

- `202` `{"command": <the queued command event, kind force_defrost or error_reset>}`;
- refusals `{"detail": {"code", "message", "params"}}`:
  - `404` `unknown_action`; `400` `bad_comment`; `422` `confirm_required` (no
    `"confirm": true`);
  - `409` `pro_disabled`, `not_publishing`, `hold`, `defrost`, `dhw`, `state_unknown`,
    `compressor_off`, `no_error`, `not_fresh` (`Compressor_Freq` or `Error` not
    freshly reported), `in_flight`;
  - `429` `rate_limited`, `day_limit`, `write_budget` as above.

## `GET api/v1/insight/daily?days=7` (read)

Daily figures for the last `days` local days (1..90, default 7; `422` otherwise),
oldest first, today last. A day runs from local midnight to the next one in the
service's time zone (`control_timezone`, `timezone` in the body; it lasts 23 or 25 h
on a daylight saving switch); today is taken from the service clock (the simulated
time on the dev stack).

```json
{"timezone": "Europe/Amsterdam", "band_below_k": 0.5,
 "room_signal": "ha/sensor.living_room_temperature",
 "days": [{"date": "2026-01-14", "from": "2026-01-13T23:00:00Z",
           "to": "2026-01-14T23:00:00Z", "hours": 24.0, "partial": false,
           "coverage": 0.98, "electric_kwh": 9.6, "heat_kwh": 39.2, "cop": 4.08,
           "dhw_electric_kwh": null, "dhw_heat_kwh": null,
           "compressor_starts": 4, "thermostatic_starts": 2, "run_s": 51000, "defrosts": 3, "defrost_s": 1260,
           "dhw_runs": 0, "dhw_s": 0, "outside_mean_c": 3.1, "outside_min_c": 0.4,
           "room_mean_c": 21.4, "room_min_c": 20.9, "comfort_c": 21.5,
           "below_comfort_kh": 2.1, "setpoint_mean_c": 31.7, "setpoint_changes": 21,
           "writes": 21}]}
```

Every figure comes from the 1 min rollups of the history (retention
`OVENBIRD_HISTORY_1M_DAYS`, 90 days; older days have no data). A figure is `null` when
its source signal has no data that day.

- `from`/`to`: the day's bounds in UTC; `hours` its length; `partial`: today (not over
  yet).
- `coverage`: share of the day (of its elapsed part for today) for which both heating
  power estimates have data. Gaps are not filled: the energy is what was measured.
- `electric_kwh`, `heat_kwh`: the pump's heating estimates `Heat_Power_Consumption` and
  `Heat_Power_Production` integrated over time; `cop` = heat / electricity (null when
  no electricity was used). `dhw_electric_kwh`, `dhw_heat_kwh`: the same for
  `DHW_Power_*` (null when the pump does not report them).
- `compressor_starts`: `Compressor_Freq` rising to at least 1 Hz (also across a data
  gap when it was off before and runs after); `run_s`: seconds at or above 1 Hz.
  `thermostatic_starts`: the starts that do not follow a defrost. Every defrost begins
  with a compressor pause of 30 to 60 s that counts in `compressor_starts`; a start whose
  minute has `Defrosting_State` on, or follows a minute with it on by at most 5 min, is a
  defrost restart and left out here. Computed from the same 1 min rollups (no stored
  column: the `daily` table keeps only `compressor_starts`); null when the compressor or
  the defrost signal has no data that day. The real-start count is therefore a lower bound
  of the thermostat-driven starts, as a start within 5 min after a defrost is not counted.
  `defrosts`/`defrost_s` from `Defrosting_State`, `dhw_runs`/`dhw_s` from
  `ThreeWay_Valve_State`. Transitions are seen at 1 min resolution.
- `outside_mean_c`/`outside_min_c`: `Outside_Temp` (time-weighted mean, lowest value).
- `room_mean_c`/`room_min_c`: the configured room signal (`room_signal`, null without
  one). `comfort_c`: the current comfort target; `below_comfort_kh`: degree-hours
  below `comfort_c − band_below_k`. The value a signal holds since its last report
  is counted once the next report arrives (as in `history`), so today's room figures
  can lag behind for a room sensor that reports on change only.
- `setpoint_mean_c`: mean of the pump's `Z1_Water_Target_Temp`; `setpoint_changes`:
  how often it changed.
- `writes`: command events with status `sent` (all MQTT writes, retries and operator
  writes included); null for days starting before the command journal's retention
  (`OVENBIRD_HISTORY_DECISION_DAYS`) or without a journal.

## `GET api/v1/insight/periods?by=month|year|season` (read)

Energy, COP, degree days, grid and solar per month, year or heating season (August to
July, id `2026-27`), oldest first (`by` defaults to `month`; `422` for another value). It
sums the `daily` table (completed local days, kept forever) and the weather archive, so
today is never part of a period and a current period is `partial`.

```json
{"by": "season", "timezone": "Europe/Amsterdam", "hdd_base_c": 18.0, "hdd_weighted": false,
 "periods": [{"id": "2026-27", "label": "2026/27", "from": "2026-08-01", "to": "2027-07-31",
              "days": 142, "data_days": 140, "coverage": 0.986, "partial": true,
              "heat_kwh": 5120.4, "electric_kwh": 1480.2, "cop": 3.459, "scop": 3.459,
              "outside_mean_c": 7.9, "hdd": 1630.5, "hdd_days": 142, "archive_days": 0,
              "hdd_normal": 1710.2, "kwh_per_hdd": 3.21, "starts": 612, "defrosts": 88,
              "grid_import_kwh": 6110.0, "grid_export_kwh": 900.1, "pv_kwh": 1500.0,
              "hp_pv_kwh": 210.5, "hp_pv_share": 0.142, "self_consumed_kwh": 600.0,
              "self_consumption_share": 0.4, "grid_estimated": false}],
 "points": [{"date": "2027-01-10", "season": "2026-27", "hdd": 15.0, "heat_kwh": 40.0,
             "electric_kwh": 10.0, "outside_mean_c": 3.0}],
 "curves": [{"id": "2026-27", "label": "2026/27", "has_heat": true,
             "points": [[0, 0.0, 0.0], [1, 8.5, 21.3]]}],
 "archive": {"enabled": true, "days": 13520, "first": "1991-01-01", "last": "2026-12-13",
             "normals": true}}
```

- `cop`: the period's heating heat over its heating electricity, over the days that have
  both (hot water is not part of it); `scop` is the same figure for a season and `null`
  otherwise. `coverage`: `data_days` over `days`. `days` counts the days elapsed.
- `hdd`: degree days (`max(0, base - daily mean outside)`, weighted when
  `insight_hdd_weighted`) of the days with a temperature (`hdd_days`); `hdd_normal`: the
  1991-2020 normal of those same days, `null` until the archive holds the reference
  period. `archive_days`: days whose mean came from the weather archive, not from the
  pump's sensor. `kwh_per_hdd`: heat over degree days on the days with both.
- `starts`, `defrosts`: compressor starts and defrosts. `grid_import_kwh`,
  `grid_export_kwh`, `pv_kwh`, `hp_pv_kwh`: sums over the days that have them (`null`
  without grid or solar signals, see `grid_*` and `pv_*`); `hp_pv_share`: the heat pump's
  solar electricity over its electricity on those days (needs solar and grid power);
  `grid_estimated`: a day was integrated from a power signal instead of a counter.
  `self_consumed_kwh`: over the days with both solar energy and grid export, solar minus
  export (not below zero); `self_consumption_share`: that over those days' solar energy.
  A counter that dips (a reading of 0) and recovers to its earlier value within six hours
  is a glitch and ignored; a day above 600 kWh (25 kW for 24 h) is implausible and stored
  as `null`.
- `points`: one per day with heat and a temperature (the scatter of heat against degree
  days). `curves`: the current and the previous season as `[day of the season, cumulative
  degree days, cumulative heat kWh]`.
- `archive`: the stored weather archive. It is fetched by the weather component only with
  `weather_enabled` and a known location (a few requests per minute at first, then once a day),
  from Open-Meteo's archive API, rounded to 0.01°; it remembers the location it was fetched
  for and is discarded and fetched again when the location moves more than 10 km; offline it stays empty and the periods
  show the measured days only.

## `GET api/v1/insight/basics` (read)

The house basics: an estimate of the heat loss of the house at the current weather and
of the heat the house gets from the heat pump at a water temperature. With
`house_basics_enabled` off the body is `{"enabled": false, ...}` with `computed_at`,
`heat_loss`, `loss_now`, `heat_pump` and `by_weather` `null`, and nothing is read. The
fits use the 15 min rollups of the last 365 complete local days (`control_timezone`) and
are cached: they are computed again at most once an hour, when a local day closes or
when the history path, room signal or time zone changes (`computed_at`). The live values
(room, outside, heat now, the last 24 h) are read on every request.

```json
{"enabled": true, "computed_at": "2026-01-20T11:00:00Z", "timezone": "Europe/Amsterdam",
 "room_signal": "ha/sensor.living_room_temperature", "design_outside_c": -10.0,
 "heat_loss": {"status": "credible", "reasons": [], "h_w_per_k": 182.4,
   "h_low_w_per_k": 171.0, "h_high_w_per_k": 193.8, "offset_w": 640,
   "balance_offset_k": 3.5, "balance_c": 17.5, "days_used": 44, "points_used": 22,
   "outlier_points": 0, "near_balance_points": 0, "span_k": 14.2, "outside_min_c": -1.5,
   "outside_max_c": 12.7, "room_mean_c": 21.0, "residual_w": 55,
   "first_date": "2025-12-01", "last_date": "2026-01-19",
   "excluded": {"low_coverage": 1, "stove": 4, "no_heating": 3, "away": 0},
   "points": [{"first_date": "2025-12-01", "last_date": "2025-12-02", "delta_k": 12.4,
               "heat_w": 1620, "outside_c": 8.6, "room_c": 21.0, "use": "used"}]},
 "loss_now": {"room_source": "measured", "outside_source": "filtered",
   "forecast_available": true,
   "now": {"at": "2026-01-20T11:02:10Z", "outside_c": 2.0, "room_c": 21.0, "delta_k": 19.0,
           "loss_w": 2826, "low_w": 2790, "high_w": 2862, "beyond_data": false},
   "night": {"at": "2026-01-21T05:00:00Z", "outside_c": -3.0, "room_c": 21.0,
             "delta_k": 24.0, "loss_w": 3738, "low_w": 3660, "high_w": 3816,
             "beyond_data": true},
   "design": {"at": null, "outside_c": -10.0, "room_c": 21.0, "delta_k": 31.0,
              "loss_w": 5014, "low_w": 4840, "high_w": 5188, "beyond_data": true}},
 "heat_pump": {
   "delivered": {"now_w": 3120, "now_reason": null, "mean_24h_w": 2710,
                 "coverage_24h": 0.998},
   "emitter": {"status": "provisional", "reasons": ["few_hours"], "k_w_per_k": 402.5,
     "k_low_w_per_k": 380.1, "k_high_w_per_k": 424.9, "hours_used": 64, "days_used": 12,
     "span_k": 6.1, "flow_l_min": 20.0, "room_c": 21.0, "setpoint_min_c": 24.0,
     "setpoint_max_c": 45.0,
     "table": [{"supply_c": 24.0, "mean_water_c": 23.6, "heat_w": 1046, "low_w": 988,
                "high_w": 1103, "loss_now_w": 2826, "margin_w": -1780}],
     "balance_supply_c": 29.0, "balance_mean_water_c": 28.0, "balance_in_range": true}},
 "by_weather": [{"from_c": 2.0, "to_c": 4.0, "days": 6, "heat_w": 2580,
                 "electric_w": 690, "cop": 3.74, "few_days": false}]}
```

**`heat_loss`**: least squares of the mean space-heating power `P` against the room
minus outside temperature `dT`, `P = H x dT - G`. `h_w_per_k` is `H` (W/K) with its
95 % band `h_low_w_per_k`..`h_high_w_per_k` (the slope's standard error and Student's
t); `offset_w` is `G` (internal and solar gains on average); `balance_offset_k` = `G/H`
and `balance_c` = `room_mean_c - G/H`, the outside temperature at which the house needs
no heating. `P` is the loop heat `derived/heat_delivered_w` (flow x spread): hot-water
runs are not in it and a defrost's draw from the loop is netted.

- A point (`points`, oldest first) is a 48 h window of two consecutive qualifying local
  days, averaged, so heat stored in the floor one day and given back the next mostly
  cancels; windows never share a day. A day qualifies when at least 80 % of it has data
  (loop heat or hot water, outside and room), it needed real heating (mean loop heat at
  least 250 W and the room at least 4 K above outside) and no wood-stove episode
  (journal `stove_mode`) touched it or the 12 h before it, as the stove heats the room
  sensor and its heat stays in the room overnight, and no away period (journal
  `away_mode`, its return included) touched it. `excluded` counts complete days with
  data that did not qualify, by the first reason that applies (days without any data
  are not counted). `use`: `used`, `outlier` (one robust pass drops windows beyond 3.5
  robust standard deviations: a holiday, an open window, a stove the journal missed)
  or `near_balance` (less than 3 K above the fitted `G/H`: part of such a day needs no
  heat, so its mean falls below the line).
- `days_used` = 2 x `points_used`; `span_k`: range of `dT` over them; `residual_w`: the
  residual standard deviation of a window.
- `status`: `collecting` (no number: `no_room_signal` without a room signal,
  `too_few_days` under 10 days, `span_too_small`
  under 3 K, `slope_not_positive`, `slope_implausible` above 2000 W/K, `too_uncertain`
  when the band reaches zero), `provisional` (`few_days` under 30 days, `narrow_span`
  under 10 K: a number with a wide band) or `credible`.
- Limits: no irradiance is modelled, so when the milder days are also the sunnier ones
  (autumn) `H` reads high, and in a winter of clear cold days low; the room is the
  control sensor's room, so `H` describes the house as that sensor sees it; a stove
  outside the journal or a long set-back adds scatter.

**`loss_now`**: the heat loss from `H` and `G` with the 95 % band of the fitted line
(it widens away from the data; `beyond_data` when `dT` lies above every window used),
`null` while `heat_loss` is collecting. `now` uses the room now (`room_source`
`measured`, else the comfort target, `comfort`) and the controller's filtered outside
temperature (`outside_source` `filtered`, else the fresh measurement `measured`; `now`
is `null` without either). `night` is the loss at the lowest forecast temperature of
the coming night (from now, or 18:00, until the next local 09:00; `at` is that hour),
`null` when the stored forecast is stale or missing (`forecast_available`). `design`
is the load at the design outside temperature `design_outside_c` (−10 °C, a constant:
there is no setting for it) with the room at the comfort target.

**`heat_pump.delivered`**: `now_w` is `derived/heat_delivered_w` now (`null` with
`now_reason` `hot_water` during a hot-water run, else `unknown`); `mean_24h_w` the
mean loop heat of the last 24 h (1 min rollups, hot water counted as zero) and
`coverage_24h` its share with data.

**`heat_pump.emitter`**: least squares through the origin of the loop heat against the
mean water temperature (inlet and outlet averaged) minus the room, on the clock hours in
which the compressor ran (at least 1 Hz) for the house throughout, without hot water or
a defrost, in the second hour of a run or later and outside a wood-stove episode and its
tail: `Q = K x (T_water - T_room)`, `k_w_per_k` with its 95 % band (the standard error
is clustered by local day, as the hours of one day are not independent). `status`:
`collecting` (`no_room_signal`, `too_few_hours` under 24 hours or 3 days, and the same
guards as above, `slope_implausible` above 5000 W/K), `provisional` (`few_hours` under
100 hours or 7 days, `narrow_span` when `T_water - T_room` spans under 5 K) or
`credible`. `table` gives, for supply temperatures across the allowed setpoint range
(`setpoint_min_c`..`setpoint_max_c`: its ends and every 5 K between), the expected
steady heat into the house `heat_w` (`low_w`..`high_w` from the band of `K`) with the
mean water temperature it implies, `Q = K (T_s - T_room) / (1 + K / 2W)` with `W` the
loop's heat per K of spread at the mean measured flow `flow_l_min` (without flow data
the mean water is the supply), next to `loss_now_w` (`now.loss_w`) and `margin_w` =
`heat_w - loss_now_w`. `balance_supply_c`/`balance_mean_water_c` is the water
temperature at which the heat equals the loss now (`null` without both fits or when the
house needs no heat), `balance_in_range` whether it lies in the setpoint range. These
are **steady-state** figures: an under-floor system takes hours to reach them after a
change, so they say where the house settles, not what the next hour brings.

**`by_weather`**: per 2 K bin of the daily outside mean (`from_c` included, `to_c` not),
coldest first, over complete days with at least 80 % loop-heat data and no wood stove:
`days`, `heat_w` (mean loop heat), `electric_w` (mean `Heat_Power_Consumption`, `null`
without data) and `cop` = heat / electricity on the days with both. Unlike
`insight/daily`, which uses the pump's own heat estimate, the heat here is the measured
loop heat, so the COP can differ. `few_days`: fewer than 3 days in the bin.

## `GET api/v1/insight/house-curve` (read)

The house curve the learner proposes and the one that is approved, with every part of it
(`ovenbird.housecurve`, [design](design.md#house-curve)). Learned nightly at 03:30 local time
from the last 60 days (Shadow days count): the heat loss with the sun (`H`, `G`, `a`), the
floor figure `K` and the cycling calibration `c_full`, `c_cycle`. All roles may read it; the
MCP tool `get_house_curve` returns it. The read never runs the learner: before the first run
A GET never runs the learner. Before the first run `status` is `collecting` with `why_not`
`learner_not_run` (`learner_timeout` or `learner_failed` after a failed run); `attempted_at` gives
the last attempt and `learner_error` its error code (both `null` otherwise). Parameters the
controller would refuse give `null` curves and `why_not` `candidate_params_invalid`.
The house-curve routes answer `503` `{"code": "house_curve_unavailable", "reason": ...}` with
`Retry-After` while the candidate store is unavailable; the service retries opening it every
600 s. `active.edited` is `true` when the active parameters were edited by hand after the
approval (bands, priors and sources are then empty); `candidate` and `previous` carry `edited`
`false`. A `409` on approve or rollback carries a `code`: `candidate_not_pending`, `candidate_not_credible`, `no_calibration_flow`, `nothing_to_roll_back` or
`config_changed` (another configuration version was written first; the body gives the current
`version`).

- `mode`: `control_house_curve_mode`.
- `status`: `collecting` (no approved curve, no credible candidate), `candidate` (a credible
  candidate waits for approval), `approved`, or `fallback` (mode `on` without usable
  parameters or with a tick-level fallback). `why_not` lists the reasons: the candidate's
  failed rules (`few_days`, `narrow_span`, `emitter_not_credible`, `few_calibration_days`,
  `emitter_no_flow`, `params_out_of_range`), the learner's refusals (`learner_<error>`) and the
  controller's fallback code (`no_params`, `invalid_params`, `fixed_water`, `no_target`,
  `no_outside`; `no_approved_parameters` when nothing is approved).
- `active`, `candidate` and `previous`: `Params` objects `{h_w_per_k, g_w, sun_w_per_wm2,
  k_w_per_k, c_full_k, c_cycle_k, q_full_w, flow_lpm, priors, sources, bands, candidate_id,
  approved_at, approved_by}`. `priors` names the parameters that are starting values from the
  analysis, `sources` says per parameter `prior`, `fit_other_controller` or `fit_ovenbird`,
  `bands` are 95 % `[low, high]` pairs for `h`, `g`, `sun`, `c_cycle`. A `candidate` adds
  `{id, created_at, status, days_used, span_k, band_at_minus10_k, credible, reasons}`.
  `status` is `pending`, `approved`, `superseded` or `rejected`.
- `curves`: water temperature over `outside_c` (-10 to 20 °C in 1 K steps) for the room target:
  `configured`, `active`, `candidate` with `candidate_low` and `candidate_high`, and
  `measured_range` (the outside temperatures the daily points cover; beyond it a curve is an
  extrapolation).
- `loss`: `points` (one per local day: `date`, `outside_c`, `room_c`, `heat_w`, `sun_wm2`,
  `source` `shadow|ovenbird|other`, `excluded`: `low_coverage`, `stove`, `away`, `no_heating`,
  `hot_water`, `no_data`, `today` or `null`), the fitted `line` with its band and `today`.
- `floor`: `{k_w_per_k, k_s_w_per_k (at the current flow), c_full_k, c_cycle_k, q_full_w, priors,
  table: [{heat_w, water_minus_room_k, cycling_k}]}`.
- `now`: the parts of the latest decision: `target_c`, `outside_measured_c`,
  `outside_effective_c`, `outside_source`, `sun_wm2`, `q_w`, `floor_k`, `cycling_k`,
  `house_curve_c`, `configured_curve_c`, `clamp` (`deviation_low|high`, `safety_low|high`),
  `room_pi_k`, `setpoint_c`.
- `backtest`: the last 7 days, `{date, asked_c, held_c, error_k}`: what the curve would have asked
  against the mean setpoint that held the room.

```json
{"mode": "advise", "status": "candidate", "why_not": [],
 "computed_at": "2026-12-24T03:30:11+01:00",
 "active": null,
 "candidate": {"id": "hc-20261224T023011Z-1a2b3c", "created_at": "2026-12-24T03:30:11+01:00",
               "status": "pending", "credible": true, "reasons": [],
               "days_used": 34, "span_k": 12.4, "band_at_minus10_k": 1.4,
               "h_w_per_k": 350.0, "g_w": 500.0, "sun_w_per_wm2": 10.0,
               "k_w_per_k": 700.0, "c_full_k": 0.5, "c_cycle_k": 2.5, "q_full_w": 4000.0,
               "flow_lpm": 24.0, "priors": ["c_cycle_k", "c_full_k", "sun_w_per_wm2"],
               "sources": {"h_w_per_k": "fit_other_controller", "c_cycle_k": "prior"},
               "bands": {"h": [300.0, 390.0], "g": null, "sun": null, "c_cycle": null},
               "candidate_id": "hc-20261224T023011Z-1a2b3c", "approved_at": null, "approved_by": null},
 "previous": null,
 "curves": {"outside_c": [-10, -9, "..."], "configured": [40.0, 39.4, "..."],
            "active": null, "candidate": [40.5, 39.8, "..."],
            "candidate_low": ["..."], "candidate_high": ["..."], "measured_range": [1.0, 16.0]},
 "loss": {"points": [{"date": "2026-12-23", "outside_c": 5.1, "room_c": 21.4,
                      "heat_w": 5400.0, "sun_wm2": 38.0, "source": "other", "excluded": null}],
          "line": {"outside_c": ["..."], "loss_w": ["..."], "low_w": ["..."], "high_w": ["..."]},
          "today": {"outside_c": 4.0, "loss_w": 5900.0}},
 "floor": {"k_w_per_k": 700.0, "k_s_w_per_k": 579.0, "c_full_k": 0.5, "c_cycle_k": 2.5,
           "q_full_w": 4000.0, "priors": ["c_cycle_k"],
           "table": [{"heat_w": 2000.0, "water_minus_room_k": 4.8, "cycling_k": 1.8}]},
 "now": {"target_c": 21.0, "outside_measured_c": 4.0, "outside_effective_c": 3.2,
         "outside_source": "forecast", "sun_wm2": 20.0, "q_w": 5200.0, "floor_k": 8.8,
         "cycling_k": 0.0, "house_curve_c": 30.4, "configured_curve_c": 30.0, "clamp": null,
         "room_pi_k": 0.2, "setpoint_c": 30.0},
 "backtest": [{"date": "2026-12-23", "asked_c": 30.1, "held_c": 29.8, "error_k": 0.3}]}
```

## `GET api/v1/insight/house-curve/forecast` (read)

`?hours=48` (1 to 72; another value is `422`): per whole hour from 24 h back to `hours` ahead
the forecast, measured and effective outside temperature, the sun, the heat need `q_w`, the
house curve, the configured curve, `correction_k` (house curve minus configured curve) and
the expected setpoint (the setpoint that was sent for past hours: `actual_setpoint_c`).
It is computed with the controller's own functions (no second formula) and the approved
parameters, else the candidate's (`parameters` is `active`, `candidate` or `null`).
`source` is `forecast`, `stale` (the newest forecast is older than `control_forecast_lead_max_age_s`:
the effective value is then the measured one) or `missing`; `bias_k` is the correction added to the
forecast.

```json
{"source": "forecast", "bias_k": -1.0, "parameters": "candidate",
 "hours": [{"at": "2026-12-24T14:00:00+01:00", "outside_forecast_c": 5.0,
            "outside_measured_c": 3.7, "outside_effective_c": 3.5, "sun_wm2": 60.0,
            "q_w": 5100.0, "house_curve_c": 30.2, "configured_curve_c": 29.9,
            "correction_k": 0.3, "expected_setpoint_c": 30.0, "actual_setpoint_c": 30.0}]}
```

## `POST api/v1/control/house-curve/approve` (admin)

`{"candidate_id": "hc-..."}` (a string of 1 to 64 characters): writes the pending candidate's
parameters as the `control_house_curve_*` settings through the configuration apply (a new
version, audited as `house_curve_approve`, with the candidate id in the audit detail). The free
heat written is the one that matches `control_house_curve_use_sun`, so the sun is never counted
twice. It does not change the mode: approving in mode `off` or `advise` changes no decision.

- `200 {"active": Params}`;
- `409 {"detail": "the candidate is not the pending one", "candidate_id": "<the pending one or null>"}`
  when a newer run superseded it or it was approved already;
- `409 {"detail": "the candidate is not credible", "reasons": [...]}`;
- a `409` of its own (a different `detail` from the candidate conflicts above, with the current
  `version`) when the configuration changed between reading and applying: read again and retry;
- `422 {"detail": ...}` for a bad body (`candidate_id` missing or not a string of 1 to 64
  characters), or `{"errors": [...], "warnings": [...]}` when the apply refuses the settings;
- `429 {"detail": "at most one apply per 60 s", "retry_after": s}` (with `Retry-After`) from the
  apply rate, which also limits it to 30 applies per day;
- `403` for a role below admin.

```fish
curl -sS -X POST $URL/api/v1/control/house-curve/approve \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"candidate_id": "hc-20261224T023011Z-1a2b3c"}'
```

## `POST api/v1/control/house-curve/rollback` (admin)

`{}`: writes the previously approved parameters back the same way (`house_curve_rollback`).
`200 {"active": Params}`; `409 {"detail": "there is no earlier approved house curve to go back
to"}` when nothing was approved before; `403`, `422`, `429` and `503` as for approve. To stop using the
house curve at once, set `control_house_curve_mode` to `off`.

## `POST api/v1/control/house-curve/refit` (admin)

`{}`: starts a learner run that stores a new pending candidate (it supersedes the pending one).
`202 {"accepted": true, "next_allowed_at": "<iso>"}`; `429 {"detail": "at most one refit per
600 s", "retry_after": s}` with `Retry-After` within 10 min of the last refit; `403` for a role
below admin. Audited as `house_curve_refit`.

## Shadow mode and the supervised trial

### `GET api/v1/shadow/divergence?from=<iso>&to=<iso>&step=<s>&threshold_k=1.0` (read)

What ovenbird would set against what the pump runs: per minute, ovenbird's setpoint
from the decision journal (a decision is carried for at most two control intervals)
against the 1 min rollup of `main/Z1_Water_Target_Temp` (its last value). A minute
without either is a gap: not compared, never counted as agreement. `writer` is
`ovenbird` when the pump's value equals the last *verified* `water_setpoint` command,
otherwise `other` (Node-RED, the pump panel, the envelope rule; their writes are not
journalled). Default window the last 24 h, at most 31 days (`400`); `step` 60, 300,
900 or 3600 (default the finest with at most 1,500 points).

```json
{"from": "...", "to": "...", "step": 60, "threshold_k": 1.0,
 "timezone": "Europe/Amsterdam", "signal": "main/Z1_Water_Target_Temp",
 "summary": {"minutes": 1440, "compared_minutes": 1402, "gap_minutes": 38,
             "coverage": 0.974, "mean_abs_k": 0.41, "max_abs_k": 3.0, "bias_k": -0.12,
             "hours_over": 1.5, "episodes": 2, "longest_episode_min": 55},
 "days": [{"date": "2026-01-17", "from": "...", "to": "...", "...": "as summary"}],
 "episodes_total": 2,
 "episodes": [{"start": "...", "end": "...", "minutes": 55, "max_abs_k": 3.0,
               "max_diff_k": -3.0, "ovenbird_c": 31, "pump_c": 34.0,
               "reason": "curve", "reason_at_max": "room_trim", "mode": "shadow",
               "writer": "other", "ended_by": "converged"}],
 "series": {"at": ["..."], "ovenbird": [31], "pump": [34.0], "diff": [-3.0],
            "max_abs": [3.0], "writer": ["other"], "mode": ["shadow"]}}
```

An episode is a run of minutes with `|ovenbird - pump| > threshold_k`; `ended_by`
`converged`, `gap` (data stopped) or `open` (still running). `episodes` holds the
newest 500. `diff` is `ovenbird - pump` (negative: ovenbird would run cooler). Every
episode carries `explained`: `null`, or `{"note", "by", "at", "start"}` when an admin
marked it (an explanation covers the episode whose minutes contain its `start`).

### `POST api/v1/shadow/episodes/explain` (admin)

Body `{"start": "<the episode's start, ISO 8601 with zone>", "note": "<at most 500
characters>"}` marks the episode as explained (the checklist's `divergence` item then
no longer counts it); `{"start": "...", "explained": false}` removes the mark. Kept in
`config.db` (at most 500 marks), audited `divergence_explain`. `200`
`{"explained": {"start", "start_ts", "note", "by", "at"} | null}`; `400` without a
`start` or (when not removing) a `note`.

### `POST api/v1/trial/envelope-proof` (admin)

Body `{"action": "confirm"}` or `{"action": "clear"}`. The envelope rule's corrections
are recognised from readings that come over the MQTT broker, which any client of the
broker can publish to, so recorded corrections only count as proof once an admin
reviewed them. `confirm` stores who confirmed, when and the number of corrections it
covers (`state: proven`; corrections recorded later keep it proven); `409` when no
correction is recorded. `clear` removes the recorded corrections and the confirmation
(`state: declared`; the next correction is `recorded` again). Kept in `config.db`,
audited `envelope_proof_confirm` / `envelope_proof_clear`. `200`
`{"envelope_rule": {...}}` as in `system/about`'s `safety_net`; `400` for another
action; `409` without a control loop.

### `GET api/v1/trial/status?from&to&baseline_from&baseline_to` (read)

The go-live checklist and the trial summary, computed from live facts on every call.
`400` when the trial or the baseline period is longer than 30 days.

```json
{"at": "...", "mode": "shadow", "configured_mode": "shadow", "ready": false,
 "ready_for_cutover": false,
 "not_ready": [{"id": "shadow_days", "message": "9.2 of 14 days in shadow"}],
 "counts": {"ok": 6, "warn": 3, "fail": 1},
 "groups": {"go_live": {"ready": false, "counts": {"ok": 5, "warn": 2, "fail": 1},
                        "ids": ["shadow_days", "...", "pump_snapshot"]},
            "trial": {"ready": false, "counts": {"ok": 1, "warn": 1, "fail": 0},
                      "ids": ["envelope_proof", "rollback_rehearsal"]}},
 "checklist": [{"id": "shadow_days", "phase": "go_live", "status": "warn",
                "message": "9.2 of 14 days in shadow",
                "evidence": {"days": 9.2, "required_days": 14.0, "first": "...", "last": "...",
                             "journal_days": 90}}],
 "summary": {"source": "go_live", "state": "running", "days": 2.4, "min_days": 7.0,
             "trial": {"from": "...", "to": "...", "days": 7.0, "room_mean_c": 20.9,
                       "room_min_c": 20.1, "room_hours": 167.5, "outside_mean_c": 4.1,
                       "runs": {"...": "as insight/runs total"}, "pump_errors": 0,
                       "writes": 84, "writes_per_day": 12.0,
                       "setpoint_changes_per_day": 13.1},
             "baseline": {"...": "the same for the baseline period"},
             "criteria": [{"id": "room_mean", "trial": 20.9, "baseline": 21.0,
                           "delta": -0.1, "limit": 0.5, "status": "ok"}],
             "criteria_met": true, "met": false}}
```

Checklist (`status` `ok`/`warn`/`fail`, each `message` says what is missing). Two
groups (`phase`): `go_live`, everything that can be done in shadow (`ready` when all
of them are `ok`; `not_ready` lists the rest with their messages), and `trial`, what
can only be shown once ovenbird controls (`ready_for_cutover` when every item is `ok`).
`counts` covers all items.

| id | phase | ok when |
|---|---|---|
| `shadow_days` | go_live | at least 14 days in shadow in the decision journal (ticks, gaps not counted) |
| `divergence` | go_live | the last 14 days compared with at least 80 % coverage and no episode of 120 min or longer that is not marked as explained (`shadow/episodes/explain`; unexplained ones are `warn`); `fail` without data |
| `envelope_rule` | go_live | declared installed (`OVENBIRD_ENVELOPE_RULE_INSTALLED`); evidence `installed`, `state`, `count`, `last` |
| `notifications` | go_live | the notifier's `health.state` is `ok` (the same verdict as `notifications/status`; `fail` when `failing` or no channel is configured, `warn` when `untested`; any channel counts: ntfy, Telegram or a Home Assistant notify service; evidence `channels` lists the configured ones). The dead-man ping is optional (recommended): without one the item is `ok` and its message says none is set; a configured one that has not succeeded yet, fails or is held back makes it `warn`. Evidence also `deadman_configured`, `deadman_last_ok` |
| `release_plan` | go_live | a dry rehearsal (or a real one) planned or restored every setting (`outcome: ok`) |
| `alarms` | go_live | no active alarm (`warn` with warnings, `fail` with a critical one) |
| `room` | go_live | the room value is fresh, plausible and at full authority |
| `pump_snapshot` | go_live | an armed, complete snapshot that is not stale (captured in shadow, or the go-live one) |
| `envelope_proof` | trial | the envelope rule seen correcting the pump while ovenbird is the only controller and an admin confirmed it (`state: proven`, `trial/envelope-proof`); recorded but unconfirmed corrections (`state: recorded`) are `warn`. Evidence `state`, `count`, `first`, `last`, `confirmed` as in `system/about` |
| `rollback_rehearsal` | trial | the last real rehearsed release restored everything within 300 s |

Trial summary: the trial period defaults to the go-live snapshot (origin `go_live`;
a snapshot captured in shadow does not count) until now (or until a complete release;
at most 30 days; `source: go_live`), else the last 7 days (`default`); `from`/`to`
override (`query`). The baseline is the same length right before it, or
`baseline_from`/`baseline_to`. Criteria: `room_mean` (|delta| ≤ 0.5 K), `room_min`
(info), `short_runs` (the share of compressor runs under 20 min not above the
baseline's), `pump_errors` (0 raised `pump_error` alarms), `writes_per_day` (sent
commands, at most `OVENBIRD_COMMAND_DAILY_BUDGET`), `setpoint_changes_per_day` (info:
changes of the pump's water target, the comparable figure for a controller whose
writes are not journalled). A criterion without data is `unknown`; `criteria_met` when
all are `ok` or `info`. `state`: `no_trial` (no go-live: the default period compares
the previous controller with itself), `running` (`days` below `min_days`, 7),
`ended_early` (released before that), `complete`, or `not_a_trial` (a queried period
outside the go-live snapshot's trial). **`met` is true only when `state` is
`complete` and `criteria_met`**; show "the cut-over criteria are met" only then.

### `GET api/v1/insight/runs?days=7` (read)

Compressor run lengths per local day from the 1 min rollups of `main/Compressor_Freq`
(the running rule of `insight/daily`); a run touching a gap or the end of the data is
`censored` and left out; off time only between two complete runs. `days` 1..90.

```json
{"timezone": "Europe/Amsterdam", "short_run_min": 20.0, "signal": "main/Compressor_Freq",
 "total": {"runs": 41, "censored": 1, "short_runs": 6, "short_share": 0.146,
           "median_min": 48.0, "mean_min": 61.3, "longest_min": 240.0, "min_off_min": 12.0,
           "histogram": [{"from_min": 0, "to_min": 10, "runs": 2}, "...",
                         {"from_min": 240, "to_min": null, "runs": 1}]},
 "days": [{"date": "2026-01-17", "from": "...", "to": "...", "partial": false,
           "...": "as total"}]}
```

## Replay

What ovenbird would have sent over a recorded period with a chosen configuration
(replay level 1: exact and model-free). Every stored decision of the period is stepped
again from its `inputs_used`, in one pass with two controllers: one with the **chosen
configuration** (the active one, a stored version, or a draft on top of the active
one), started from the recorded controller state just before the period, and one per
tick with **the tick's own version** (the identity check). **Open loop**: the house
followed the recorded control, so a replay makes no comfort or energy claim; it shows
what ovenbird would have *sent*, next to what it recorded and what the pump actually
had (`main/Z1_Water_Target_Temp`, as in `shadow/divergence`).

A period is at most the decision retention plus a day (`history_decision_days`; at most
92 days, also when decisions are kept forever). A replay runs as a job in a worker thread,
one at a time: starting a new one while another still runs, also one that was asked to cancel and has not stopped yet, answers 409. On a developer laptop
30 days (43,200 decisions) take about 13 s; slower hardware takes proportionally longer,
hence the job and its progress.

### `GET api/v1/replay/coverage?from=<iso>&to=<iso>` (read)

Where stored decisions exist, for the period picker. Default window: the longest period
ending now.

```json
{"from": "...", "to": "...", "timezone": "Europe/Amsterdam", "interval_s": 60.0,
 "retention_days": 30.0, "max_days": 31.0,
 "oldest": "2026-10-25T00:01:00Z", "newest": "2026-11-24T10:15:00Z",
 "days": [{"date": "2026-11-23", "from": "...", "to": "...", "decisions": 1438,
           "expected": 1440, "first": "...", "last": "..."}],
 "versions": [{"version": 11, "from": "...", "to": "...", "decisions": 20160}]}
```

`expected` is the day's length divided by the control interval; `version` `null` marks
decisions from before the configuration store.

### `POST api/v1/replay` (operate)

Body `{"from": "<iso>", "to": "<iso>", "config": "active" | "version" | "draft",
"version": <n>, "changes": {"field": value}, "threshold_k": 1.0, "step": 60}`:
`version` with `"config": "version"`, `changes` (validated like `config/validate`, on
top of the active configuration) with `"draft"`; `threshold_k` (above 0, at most 20) and
`step` (60, 300, 900 or 3600; default the finest with at most 1,500 points) are optional.
`202` with the job (below, `state` `running`); `400` for a missing or too long period, an
unknown `config`, a draft that does not validate, a bad `step` or `threshold_k`; `404` for
an unknown or no longer valid version; `409` for `version`/`draft` without a
configuration store.

### `GET api/v1/replay/{id}` (read)

The job: `phase` (`replay`, `compare`, `done`) and `progress` (0-1) while `running`, then
`done` with the `result`, `failed` with an `error`, or `cancelled`. A finished job is kept
for an hour or until the next replay starts (`404` after).

```json
{"id": "9f2c...", "state": "done", "phase": "done", "progress": 1.0,
 "from": "...", "to": "...",
 "config": {"kind": "draft", "version": 11, "changes": {"control_comfort_c": 21.8}},
 "started_at": "...", "finished_at": "...", "error": null,
 "result": {
   "from": "...", "to": "...", "config": {"...": "as above"},
   "ticks": 43200, "skipped": 0, "open_loop": true, "threshold_k": 1.0, "step": 3600,
   "timezone": "Europe/Amsterdam", "signal": "main/Z1_Water_Target_Temp",
   "identity": {"ok": true, "ticks": 43200, "mismatches": 0, "first_mismatch": null,
                "unknown": 0,
                "versions": [{"version": 11, "ticks": 43200, "mismatches": 0,
                              "first_mismatch": null}]},
   "summary": {"minutes": 43200, "compared_minutes": 43010, "gap_minutes": 190,
               "coverage": 0.996, "mean_abs_k": 0.6, "max_abs_k": 4.0, "bias_k": 0.3,
               "hours_over": 21.5, "above_pump_min": 900, "below_pump_min": 390,
               "differs_recorded_min": 5200, "above_recorded_min": 5100,
               "below_recorded_min": 100, "mean_diff_recorded_k": 0.2,
               "changes_recorded": 610, "changes_replayed": 655, "changes_pump": 580,
               "writes": 655, "writes_per_day": 21.8, "max_writes_day": 34,
               "days_over_budget": 0, "budget": 150, "budget_use": 0.227,
               "sent_recorded": 0, "share_safety_clamped": 0.04,
               "share_feedback_limited": 0.0,
               "ladder": {"schedule_curve_feedback": 0.99, "curve_only": 0.01},
               "reason": {"room_feedback": 0.51, "deadband_hold": 0.38},
               "binding": {"deadband": 0.38, "safety_min": 0.05},
               "episodes": 12, "longest_episode_min": 95},
   "days": [{"date": "2026-11-23", "from": "...", "to": "...", "writes": 22,
             "changes_recorded": 20, "sent_recorded": 0}],
   "episodes_total": 12,
   "episodes": [{"start": "...", "end": "...", "minutes": 95, "max_abs_k": 4.0,
                 "max_diff_k": 4.0, "ovenbird_c": 36, "pump_c": 32.0,
                 "recorded_c": 35, "reason": "room_feedback",
                 "reason_at_max": "room_feedback", "mode": "shadow", "writer": "other",
                 "ended_by": "converged"}],
   "series": {"at": ["..."], "recorded": [35], "replayed": [36], "pump": [32.0]},
   "limitations": [], "run_s": 12.9}}
```

- Minutes follow `shadow/divergence`: a decision's setpoint is carried for at most two
  control intervals, a minute without the pump's 1 min rollup is a gap. `series` holds
  the last value per `step` of the recorded setpoint, the replayed one and the pump's.
  `recorded`, `replayed` and an episode's `ovenbird_c` and `recorded_c` are the setpoints
  as issued, whole degrees; the value before rounding is never part of the result (a
  decision's `record` keeps it).
- `identity`: each tick stepped with the settings of its own version must reproduce
  its recorded setpoint; it re-seeds where the version changes and follows restarts as
  the preview does. `ok` is `null` when no tick could be compared (`unknown` counts
  ticks of a version without valid settings or not replayable). `ok: false` means the
  replay is an indication only.
- `summary`: against the pump (`compared_minutes`, `coverage`, `mean_abs_k`,
  `max_abs_k`, `bias_k`, `hours_over`, `above_pump_min`/`below_pump_min` with the
  replayed setpoint more than `threshold_k` above or below the pump's target) and
  against the recording (`differs_recorded_min`, `above_recorded_min`,
  `below_recorded_min`, `mean_diff_recorded_k`); setpoint changes of the recording,
  the replay and the pump; `writes` are the replayed setpoint's changes (the writes
  ovenbird would make once the pump follows it), `max_writes_day` and
  `days_over_budget` against the daily write budget (`budget_use` the busiest day's
  share); `sent_recorded` counts ovenbird's own `sent` water-setpoint commands of the
  period; ladder, reason and binding-constraint shares of the replayed ticks.
- `episodes`: runs of minutes with the replayed setpoint more than `threshold_k` from
  the pump's target (newest 500), with the replayed reason and the recorded setpoint
  at the largest difference (`recorded_c`).
- `limitations`: as in `config/preview`.

### `POST api/v1/replay/{id}/cancel` (operate)

Body `{}`. Asks a running job to stop (it ends `cancelled` within a batch of
decisions); returns the job. `404` for an unknown or expired job.

## Release control

### `GET api/v1/control/snapshot` (read)

The pump state recorded at go-live (the first `auto` tick with publishing permitted,
before anything is sent; again after a complete release, and in place of a snapshot
captured in shadow). A value that was not fresh is filled in at the first tick where it
is.

```json
{"snapshot": {"taken_at": "...", "origin": "go_live", "by": null,
              "previous_mode": "shadow", "own_values_possible": false,
              "register": "setcurves_target_high", "complete": true, "released_at": null,
              "outside_c": 4.5, "age_s": 86400.0, "stale": false, "stale_after_s": 2592000.0,
              "items": [{"kind": "water_setpoint", "signal": "main/Z1_Water_Target_Temp",
                         "value": 32}, {"kind": "max_pump_duty", "...": "..."}],
              "facts": {"main/Heating_Mode": 1.0, "main/Z1_Curve_Target_High_Temp": 40.0}},
 "armed": true, "publishing": true, "can_capture": false, "capture_refusal": "in_use"}
```

`own_values_possible` warns that the snapshot was taken right after a restart in `auto`
(the values may already be ovenbird's). `armed`: a release would use it (an incomplete
release does not use it up). `origin`: `go_live` or `manual` (captured by an admin in
shadow; `by` names who, without the address). `outside_c` the outside temperature when
it was taken, `age_s` its age, `stale` after 7 days (`manual`) or 30 days (`go_live`).
`capture_refusal` says why `POST control/snapshot` would be refused now.

### `POST api/v1/control/snapshot` (admin)

Body `{}`. Captures a snapshot from the pump's current values while ovenbird does not
control (shadow, paused, off), to rehearse against before go-live; the go-live records
its own and replaces it. `200` with the body of `GET control/snapshot`. `409` with
`detail.code`: `controlling` (ovenbird writes, so the values may be its own),
`in_use` (an armed go-live snapshot has not been restored yet), `in_progress` (a
release runs). Audited `snapshot_capture`.

### `POST api/v1/control/release` (admin)

Hands control back: the pause is stored first (with `synchronous = FULL`, so a restart
or a power cut comes back paused; when it cannot be stored nothing changes and the
answer is `503 storage_failed`), the controller stops (the loop runs as `shadow`,
`control.releasing: true`, `resume` is `409`), and every snapshot value that differs
from what the pump reports now is restored through the command adapter: the same
allowlist (`water_setpoint`, `max_pump_duty`, `quiet_mode`), clamps, spacing, budget
and verification as every command, refused during a hold (a safety hold allows only
lowering the setpoint). The water setpoint is also kept inside the envelope band at
the current outside temperature (`clamped` says so), so the HeishaMon rule does not
rewrite it at once. A setting with one of ovenbird's own commands still in flight is
always restored after that command has settled (`waited_for`). Settings ovenbird does
not manage are left alone. When every item has settled and nothing is in flight, the
pump's values are read once more (an item no longer at its target ends `changed`), or
the timeout passes, and the pause takes effect. Only an `ok` release uses up the
snapshot; after an `incomplete` one it stays armed, so a resume keeps it and the next
release restores the same values. The run is stored when it starts and at every step:
after a restart in the middle it reads `outcome: interrupted` and the alarm
`release_interrupted` (warning) is raised until a release finishes ok or control is
resumed.

Request `{}` or `{"rehearsal": true, "reason": "<at most 200 characters>"}`;
`{"rehearsal": true, "dry": true}` is a **dry rehearsal**: it plans the release against
the snapshot (targets after the clamps, refusals, settings already in place) without
sending, storing a pause or using up the snapshot, also in shadow; it counts for the
`release_plan` checklist item, a real rehearsal for `rollback_rehearsal`. `202` while
restoring, `200` when nothing had to be sent (always for a dry rehearsal):

```json
{"release": {"started_at": "...", "finished_at": null, "done": false, "outcome": "running",
             "rehearsal": true, "dry": false, "by": "admin: drill", "reason": "drill",
             "paused_before": false, "duration_s": 0.0, "within_limit": true,
             "snapshot_taken_at": "...", "snapshot_origin": "go_live",
             "snapshot_age_s": 86400.0, "outside_c": -12.0, "interrupted": false,
             "items": [{"kind": "water_setpoint", "snapshot": 30, "before": 35,
                        "target": 33, "clamped": "clamped from 30 to the envelope band 33-40 at -12 °C outside",
                        "waited_for": null, "status": "queued", "ok": false,
                        "detail": "...", "at": "..."}]},
 "control": {"...": "as decisions/latest control, releasing true"}}
```

Item `status`: `queued`, `sent`, `retry`, then `verified`, `unchanged`, `not_managed`,
`planned` (dry) (the good ends) or `missing`, `refused`, `failed`, `dropped`,
`timeout`, `changed`. `outcome` `running`, `ok`, `incomplete` or (read back after a
restart) `interrupted`. `by` is the actor without the client address. Refusals with
`detail.code`: `409` `in_progress`, `not_publishing` (shadow or commands not allowed;
not for a dry rehearsal), `reset_pending`, `no_snapshot`; `503` `storage_failed`.
Commands journal with `detail` starting `release: <actor>: `.

### `GET api/v1/control/release` (read)

`{"release": <the running or last run>, "last_rehearsal": <run or null>,
"last_dry_rehearsal": <plan or null>, "timeout_s": 252.0}`, kept across restarts.

## Notifications

Three channels, any combination: **ntfy** (`notify_ntfy_url` (no credentials, query or
fragment), `notify_ntfy_topic`, `notify_ntfy_token`), **Telegram**
(`notify_telegram_token` and `notify_telegram_chat_id`) and a **Home Assistant** notify
service (`notify_ha_service`, through the HA connection); each from the environment
(`OVENBIRD_NOTIFY_NTFY_URL`, `_NTFY_TOPIC`, `_NTFY_TOKEN`, `_TELEGRAM_TOKEN`,
`_TELEGRAM_CHAT_ID`, `_HA_SERVICE`) or `PUT api/v1/config/notify`. What is sent:
`notify_min_severity`, `notify_events`, `notify_language` (`en`/`nl`), ordinary
configuration fields (group `notify`, `PUT api/v1/config`) or the environment
(`OVENBIRD_NOTIFY_MIN_SEVERITY`, `_EVENTS`, `_LANGUAGE`, which lock them). The dead-man
ping: `notify_deadman_url` (`https` unless `notify_deadman_allow_http`) and
`notify_deadman_interval_s`, from the environment (`OVENBIRD_NOTIFY_DEADMAN_URL`,
`_DEADMAN_INTERVAL_S`, `_DEADMAN_ALLOW_HTTP`) or `PUT api/v1/config/notify` (see the
service README). A change of the channels, of the dead-man ping, of the HA connection or
of these three settings reaches the notifier without a restart.

Requests: ntfy `POST <url>` with JSON `topic`, `title`, `message`, `priority`, `tags`
(the token as `Authorization: Bearer`); Telegram
`POST https://api.telegram.org/bot<token>/sendMessage` with JSON `chat_id` (a number,
or the `@channelname` text) and `text` (the title, a blank line, the body; plain text,
no `parse_mode`; at most 4096 characters); Home Assistant
`POST <ha>/api/services/notify/<name>` (the REST root of `ha_url`, as `config/ha/test`
uses it) with JSON `title` and `message` and the HA token as `Authorization: Bearer`. A
2xx status is accepted; redirects are never followed.

Per alarm the notifier keeps what the phone was told (kept across restarts) and one
message still to deliver: a raise is sent at once, a clearing once the alarm has stayed
clear for `clear_hold_s` (600 s), so a flapping alarm sends one raise and never ends
as "resolved" while it is active; a raise after a sent clearing is never dropped; an
alarm that came and went before its raise could be delivered is sent once as "came and
went". At start the active alarms are replayed. Every message goes to every configured
channel and remembers which accepted it: a retry goes only to the channels that failed,
and the message counts as delivered (the phone was told; `sent`, `last_sent`) once every
configured channel accepted it. Failed sends are retried with back-off (30 s doubling to
15 min; warning and critical until delivered or superseded). Rate limits per hour are per
severity (`rate_limits`, one per attempt whatever the number of channels; critical has
its own budget, clearings and events count as info); an alarm over the limit waits
(`deferred`), an event is dropped (`suppressed`). Titles and bodies are human-readable
in `notify_language`: the alarm's name, then the severity, "You:" what to do, what
ovenbird does, and the service's details.

Failures are counted per channel (`channels.<name>.failures_in_row`; an accepted send
ends the streak). After 3 failed sends in a row on a channel the alarm `notify_failing`
(warning, never sent itself) is raised naming that channel ("3 messages in a row could
not be sent to Telegram (ntfy still delivers): ..."; detail `failures`, `since`,
`error`, `channels`), also while another channel still delivers; it clears once no
configured channel is at that streak any more (the failing channel accepted a message,
or it was removed or changed).

### `GET api/v1/notifications/status` (read)

```json
{"configured": true,
 "ntfy": {"configured": true, "server": "ntfy.sh", "token": true, "min_severity": "warning",
          "events": false, "language": "en", "sent": 3, "suppressed": 0, "dropped": 0,
          "deferred": 0, "retries": 1, "queued": 0,
          "last_sent": {"at": "...", "title": "ovenbird · Low flow"},
          "last_error": {"at": "...", "error": "Telegram: OSError: timed out",
                         "channel": "telegram"},
          "last_test": {"at": "...", "ok": true, "error": null, "by": "admin",
                        "channels": {"ntfy": {"ok": true, "error": null},
                                     "telegram": {"ok": true, "error": null}}},
          "rate_limit_per_hour": 20,
          "rate_limits": {"critical": 30, "warning": 20, "info": 20},
          "clear_hold_s": 600.0, "test_spacing_s": 30.0},
 "channels": {
   "ntfy": {"configured": true, "server": "ntfy.sh", "target": null, "sent": 3,
            "last_sent": {"at": "...", "title": "ovenbird · Low flow"}, "last_error": null,
            "failures_in_row": 0, "failing_since": null, "failing": false},
   "telegram": {"configured": true, "server": "api.telegram.org", "target": "…321",
                "sent": 3, "last_sent": {"at": "...", "title": "ovenbird · Low flow"},
                "last_error": {"at": "...", "error": "OSError: timed out"},
                "failures_in_row": 0, "failing_since": null, "failing": false},
   "home_assistant": {"configured": false, "server": null, "target": null, "sent": 0,
                      "last_sent": null, "last_error": null, "failures_in_row": 0,
                      "failing_since": null, "failing": false}},
 "deadman": {"configured": true, "server": "hc-ping.com", "interval_s": 300, "pings": 288,
             "last_ok": "...", "last_error": null, "last_skip": null,
             "healthy": true, "unhealthy_reason": null},
 "health": {"state": "ok", "reason": null, "failing_since": null, "failures_in_row": 0,
            "failing_channels": [], "pending": [], "deadman_state": "ok"}}
```

`configured` is true when any channel is. `ntfy` keeps its former keys: `configured`,
`server` and `token` are ntfy's own; the others describe the notifier as a whole:
the settings in force, the counters, `queued`, `last_sent` (the last message every
configured channel accepted), `last_error` (the last failed send on any channel, its
`error` prefixed with the channel's label and `channel` its id) and `last_test`.
`channels` has one entry per channel id (`ntfy`, `telegram`, `home_assistant`, always
all three): `configured`, `server` (host only: the ntfy server, `api.telegram.org`, the
HA host; `null` when the channel is not configured), `target` (ntfy `null`, Telegram
the chat id's last three characters `"…321"`, Home Assistant the notify service, also
when the channel is not configured for want of the HA connection), `sent` (accepted since
the start), `last_sent`, `last_error`, `failures_in_row`, `failing_since` (kept across
restarts) and `failing` (configured and its last send failed). A channel whose values
change starts afresh. Never the ntfy topic or token, the bot token, the full chat id,
the HA token or the dead-man URL; errors are redacted of every secret (also a
`/bot<token>` path in a URL) before they are shortened; `last_test.by` is the actor
without its address. Without a notifier the body is `{"configured": false, "ntfy":
{"configured": false}, "channels": {"ntfy": {"configured": false}, "telegram":
{"configured": false}, "home_assistant": {"configured": false}}, "deadman":
{"configured": false}}`.

`health` is the single verdict the Advanced → Health tile and the checklist's `notifications` item
both use: `state` `not_configured` (no channel), `failing` (a configured channel's last
send failed, or the last test failed and nothing was delivered since; `reason` names
the channels), `untested` (no test and nothing delivered yet, or a configured channel
has never sent anything since it was set: `reason` "nothing sent to Telegram yet"), or
`ok`; `failing_channels` the configured channels whose last send failed,
`failures_in_row` and `failing_since` the longest and the oldest streak among them;
`pending` the alarm codes not yet delivered; `deadman_state` `not_configured`, `waiting`
(no ping yet), `ok`, `failing`, `skipped` (held back because the service is unhealthy:
`last_skip`).

### `POST api/v1/notifications/test` (operate)

Body `{}` or `{"channel": <name>}`. Without `channel` (or `null`) it sends a test message
now to every configured channel; `200` `{"test": <last_test>, "status": <as above>}`,
also when sending failed: `test.ok` is true only when every configured channel accepted
it, `test.error` joins the failed channels' redacted errors (`"Telegram: OSError: HTTP
Error 401: Unauthorized"`), and `test.channels` has `{"ok", "error"}` per configured
channel (absent in a test kept from before this version). With `channel` `ntfy`,
`telegram` or `home_assistant` only that channel is tried (`test.channels` holds that
one, `test.channel` names it; kept as `last_test` like a full test). With `channel`
`deadman` one dead-man ping is sent now, exactly as the loop sends it: `test` is `{"at",
"ok", "error", "by", "channel": "deadman"}`, `error` the redacted failure, or `"not sent:
the service is not healthy (<reason>)"` while the service is unhealthy (a ping would
claim a health it does not have); the outcome shows in `status.deadman` (`pings`,
`last_ok`, `last_error`, `last_skip`), not in `last_test`. At most one test per 30 s and
10 per hour, its own limit (it never uses the alarms' budget; messages and pings have one
each): `429` `{"detail": {"code": "test_rate", "message": "...", "retry_after_s": 12}}`
with `Retry-After`. `409` when no channel is configured, or when the named channel or
the dead-man ping is not; `400` for another `channel`. Audited `notify_test` (detail
`ok`, `error`, `channels` (`name: ok`), and `channel` for one target). Operate rather than admin so the Home Assistant integration can
test the channels; the limit keeps a misused token from exhausting a channel's quota.

## Data

What `history.db` holds, how large it is and how to take it out. The series and journal
exports and the yearly archive's list are open to the `read` role, like `history` and
`decisions`; compaction, the archive and the yearly archive's downloads and deletion need
`admin`.

`history.db` keeps raw samples (on change), 1 min, 15 min and 1 h rollups per signal
(no 1 min rollups for record-only HeishaMon signals and `heishamon/*`, see `GET history`),
the journals (decisions, commands, alarms) and the issued forecasts. A decision row
keeps its JSON texts deflated in one BLOB with a per-database dictionary (an earlier
decision; a new one each day), about an eighth of the plain text; the API returns the
texts unchanged. Retention per resolution is a setting (Settings → Data & backup). Rows freed by
retention go back to the file system by incremental vacuum; a database from before this
format is compacted once at start (when a quarter or more of it is free pages) or with
`POST api/v1/history/compact`. The backup snapshot `history.snapshot.db` is a full copy,
so the data directory holds about twice the database size.

### `GET api/v1/history/signals` (read)

Every signal with stored history and its range per resolution (`step` 0 is raw, else
the rollup step in seconds; `points` the stored rows; resolutions without data are left
out). `kind` is `number`, `enum`, `bool` or `text`; a `text` signal (`main/Error`, a
1-wire alias) has raw text samples only, no rollups. Besides the catalogued HeishaMon
topics (`main/*`, `extra/*`, `optional/*`), the board's 1-wire, S0 and OpenTherm values
(`1wire/<id>`, `s0/Watt/<n>`, `opentherm/write/<name>`, ...) and its `stats` numbers
(`heishamon/uptime_s`, `heishamon/wifi_pct`, ... once a minute) are stored; see
`docs/data-export.md`.

```json
{"signals": [{"id": "main/Outlet_Temp", "unit": "°C", "kind": "number",
              "resolutions": [{"step": 0, "first": "...", "last": "...", "points": 18000},
                              {"step": 60, "first": "...", "last": "...", "points": 57600}]}]}
```

### `GET api/v1/history/storage` (read)

Sizes in bytes and the projection at the retention in effect.

```json
{"files": {"database": 152027136, "wal": 4128, "snapshot": 152027136, "free": 51539607552},
 "tables": [{"name": "rollup", "bytes": 78610432, "rows": 2662741},
            {"name": "rollup_step_bucket", "bytes": 34877440, "rows": null}],
 "resolutions": [{"id": "raw", "retention_days": 14.0, "rows": 185553, "oldest": "...",
                  "newest": "...", "bytes": 4739072, "bytes_per_day": 116542.7}],
 "projected_bytes": 267002601, "growth_bytes_per_year": 78329328,
 "reclaimable_bytes": 0, "auto_vacuum": "incremental",
 "presets": [{"id": "short", "values": {"history_raw_days": 7.0, "history_1m_days": 31.0,
                                         "history_15m_days": 366.0, "history_1h_days": 0.0,
                                         "history_decision_days": 31.0},
              "projected_bytes": 98123456, "growth_bytes_per_year": 4500000}],
 "preset": "standard",
 "compaction": {"pending": false, "running": false, "last_at": "...",
                "freed_bytes": 223551488, "error": null}}
```

- `resolutions`: `raw`, `60`, `900`, `3600`, `journal` (decisions, commands, alarms;
  `history_decision_days`; the command-hold rows since the last release stay whatever
  their age, so a restart still knows a latched hold and its escalation count) and `forecast` (follows the 1 h retention). `retention_days`
  null keeps it forever. `bytes` splits the rollup table over the steps by rows;
  `bytes_per_day` is the size over the time the data covers (null under an hour).
- `projected_bytes`: the size once every limited resolution is full (its daily rate ×
  its days) plus what is kept forever at its present size and the indexes and small
  tables; `growth_bytes_per_year` what the forever-kept resolutions add per year.
- `presets`: the simple retention choices of Settings → Data & backup with their values (`0`
  keeps forever) and the same projection at their retention: `short` (a month of
  detail: raw 7, 1 min 31, 15 min 366 days, 1 h forever, decisions 31), `standard` (the
  defaults: raw 14, 1 min 90, 15 min and 1 h forever, decisions 30), `long` (a year of
  detail: raw 31, 1 min 366, 15 min and 1 h forever, decisions 366) and `unlimited`
  (everything forever). `preset` is the one the retention in effect matches, `null` for a
  custom combination.
- `tables` and the byte figures are empty/null where SQLite lacks the `dbstat` table.
- `reclaimable_bytes`: free pages inside the file; `auto_vacuum` `none` until the first
  compaction, `incremental` after it (and for databases created since).
- `compaction` is null when the service runs without a history writer. The figures are
  cached for 30 s.

### `POST api/v1/history/compact` (admin)

Body `{}`. Asks the history writer to rebuild the file (`VACUUM`, switching it to
incremental auto-vacuum) between two batches; writes queue meanwhile (seconds for a few
hundred MB) and the backup snapshot is refreshed afterwards. It needs free space of twice
the database plus `history_min_free_mb`, else `compaction.error` says so. Answers `202`:

```json
{"accepted": true, "compaction": {"pending": true, "running": false, "last_at": null,
                                  "freed_bytes": null, "error": null}}
```

`accepted` is false while one is pending or running. Audited as `history_compact`.
`409` when the service writes no history.

### `GET api/v1/export/series?signals=<ids>|all&from=<iso>&to=<iso>&step=raw|60|900|3600&layout=long|wide&format=csv|ndjson&carry=true|false` (read)

Signal history as a streamed download, read a UTC day at a time; no cap on signals,
points or range (the range is clamped to the data present, so an open range is cheap).
`signals` is a comma-separated list or `all` (default; every stored signal, by id); an
id without stored history is `400`. `from` defaults to the beginning, `to` to now;
`step` defaults to `900`.

- `layout=long` (default): one line per value. CSV columns
  `at,signal,unit,value` (raw) or `at,signal,unit,value,min,max` (rollups); NDJSON
  objects with the same keys.
- `layout=wide`: one line per time, a column per signal in request order (CSV header
  `at,<id>,<id>,...`; NDJSON `{"at": "...", "values": {"<id>": 21.5}}`). Raw lines are
  sparse: a cell is filled only where that signal changed.

Raw values are the stored changes (text signals included, their values as strings), the
first preceded by the value each signal held at `from` (as in `history`) unless
`carry=false` (default `true`): then only the changes inside the window are exported,
so consecutive windows (a daily pull) never repeat a value. `carry` has no effect on
rollups. Rollup values are the time-weighted mean (numbers) or last
value (enums, flags) of each bucket that has data, `at` its start; empty buckets are left
out. Values are rounded to 4 decimals. Media type `text/csv; charset=utf-8` or
`application/x-ndjson`, `Content-Disposition: attachment;
filename="ovenbird-series-<step>-<layout>-<from>.<format>"`, `Cache-Control: no-store`;
with `Accept-Encoding: gzip` the body is gzip-encoded (`Content-Encoding: gzip`). CSV
cells get the formula guard of the CSV exports.

### `GET api/v1/export/capture?from=<iso>&to=<iso>&carry=true|false` (read)

The stored changes in the window as capture-format JSONL (the format of `capture/`, which
the replay and simulation tools read), oldest first, streamed a UTC day at a time.
`from` defaults to the beginning, `to` to now. The first line is a header:

```json
{"v": 1, "name": "ovenbird", "broker": null, "filters": ["panasonic_heat_pump/#"],
 "recorder": "ovenbird 0.9.0", "started": "2027-01-15T00:00:00Z", "to": "2027-01-16T00:00:00Z"}
```

then one record per stored change, `{"t": <unix s, 3 decimals>, "k": <key>, "p": <payload>}`,
plus the synthetic repeats described below:

- HeishaMon signals (`main/*`, `extra/*`, `optional/*`, `1wire/*`, `s0/*`, `opentherm/*`)
  under `<heishamon_base>/<signal>`, payloads as the board publishes them (integers for
  integer and enum topics, plain decimals otherwise, `true`/`false` for OpenTherm flags,
  text as is);
- the stored `heishamon/*` numbers as `<base>/stats`, one HeishaMon `stats` object per
  stored minute with every field known by then (`uptime` in ms, `voltage`, `free heap`,
  `total reads`, ...);
- Home Assistant signals (`ha/<entity_id>`) as `ha/<entity_id>` with
  `{"state", "unit", "last_updated", "last_reported"}`; a thermostat attribute
  (`ha/climate.x#current_temperature`) under that key, the attribute value as `state`;
- plain MQTT inputs under their configured topic. Derived signals are left out.

With `carry=true` (default `false`) the window starts with the value each signal held at
`from` (within its staleness limit), each record marked `"r": true` as a broker's retained
store delivers it. History stores changes only (stats once a minute); in place of the
board's 300 s full dumps every HeishaMon value is repeated every 300 s after its change
(also a change before `from`) while its rollups show it held, until a gap or the next
change, each repeat marked `"syn": true` (see `docs/data-export.md`). Media type
`application/x-ndjson`, `Content-Disposition: attachment;
filename="ovenbird-capture-<from>.jsonl"`, gzip as for `export/series`.

### `GET api/v1/export/journal/{kind}?from=<iso>&to=<iso>&format=csv|ndjson` (read)

`kind` is `decisions`, `commands`, `alarms` or `forecast`; every row in the window,
oldest first, streamed a few hundred rows at a time (no row cap). `from` defaults to the
beginning, `to` to now. CSV columns as in the CSV exports above; `forecast` has
`issued_at,target_at,temp_c,radiation_wm2,cloud_pct,wind_ms` (window on the issue
time). NDJSON lines are the API objects of `decisions` (with the full `record`, which the
CSV leaves out), `commands` and `alarms`. Headers and gzip as for `export/series`.

### `GET api/v1/export/archive` (admin)

A zip download (`ovenbird-archive-<time>.zip`) with:

- `history.db`: a fresh copy of the whole history database made with SQLite's online
  backup (consistent while the writer runs; open it with any SQLite tool);
- `config.json`: the configuration export (`GET api/v1/config/export`: stored values and
  the effective non-secret settings; passwords and tokens are never in it);
- `manifest.json`: `{"ovenbird_archive": 1, "app_version", "created_at",
  "history_schema", "range": {"from", "to"}, "signals": [{"id", "unit", "kind"}],
  "files", "source", "notice"}`.

**Privacy:** the archive (like any export of the series) reveals occupancy: weeks of room
temperatures, heating and hot-water use show when the house is lived in, heated or
empty, and signal ids name Home Assistant entities. Share it with care. It is built in
the data directory (needs twice the database size free, else `507`), one at a time
(`409` while another is built), and the temporary files are removed after the download.

### Yearly archive

With `history_archive_enabled` (on by default; Settings → Data & backup or Advanced → Data) every
calendar month, in the installation's time zone (`control_timezone`), is frozen into
`archive/YYYY-MM.zip` in the data directory, independent of the retention: a zip of the
export archive's form (`history.db`, `config.json`, `manifest.json`) whose `history.db`
holds the month's 1 min, 15 min and 1 h rollups, decisions (packed, with their
dictionaries), commands, alarms, the forecasts issued in it and the signal table (no raw
samples; same schema, so the tools that read an archive's `history.db` read it).
`config.json` is the export form (`version` and `values` of the last version) plus
`versions`: every configuration version the month's decisions ran with, applied in it or
active at its start.

**Freeze timing.** A month is built progressively in its working copy
`archive/YYYY-MM.db`: between two writer batches, every 15 minutes, the history writer
copies what `history.db` gained (rollup buckets once they have ended, journal rows
10 minutes after they were written) and copies the last 6 hours again (a rollup bucket
still changes while a held value is integrated). Every `history_*_days` retention is at
least one day, so data reaches the archive long before retention removes it; after a
start, or when the archive is switched on, it catches up oldest first in short steps while
retention waits. Six hours after a month has ended it is frozen: zip written to a
temporary file, synced and renamed, then the working copy removed (a crash leaves one or
the other, never a torn file). Months the live history still holds are caught up as far
as it reaches; what retention had already removed shows in the manifest as missing days.
A month without any data is not written. The working copy and the frozen month leave
out raw samples and the rollup index that only serves retention.

Rows are matched on what they hold, never on `history.db`'s row ids (those are handed
out again once the newest rows are gone, e.g. after a damaged `history.db` was started
afresh): signals by name, rollups by resolution, signal and bucket, decision
dictionaries by creation time and content, decisions, commands and alarms by all their
columns (they get their own ids in the month file), forecasts by issue and target time.

**Freezing in slices.** The zip (deflate level 6) is written 1 MB at a time between
writer batches, within the step's 0.5 s budget, then read back: `manifest.json` and
`config.json` must read back as written and `history.db` is decompressed (CRC checked)
and compared byte for byte with the working copy, which passed SQLite's `PRAGMA
quick_check` before the build. Only then is the zip renamed into place and the working
copy removed; a zip that does not verify is deleted and the freeze starts over, the
working copy kept. Retention waits while a month is being frozen. A full month of 42
signals and a decision per minute (a 142 MB working copy) freezes in some 7 s spread
over about 13 steps, none holding the writer for more than about 1 s.

**Failures.** A failed step (an error, less free space than `history_min_free_mb`) is
retried every 15 minutes and keeps retention waiting, so nothing the archive has not
copied is removed. After 4 failures in a row the warning `archive_failing` is raised
(the message names the error); the next good step clears it. Retention waits at most
**3 days** from the first failure in a row; after that it runs again (logged as an
error) and data it removes before the archive works again is missing from the
archive. `state.error` and `state.behind` show the current state.

**Damage.** A working copy SQLite reports as damaged (not a database, `malformed`, a
failed `PRAGMA quick_check`; checked at every start and before every freeze) is moved
aside to `archive/YYYY-MM.db.corrupt-<time>` and rebuilt from what `history.db` still
holds; days retention already removed are missing from that month. The warning
`archive_rebuilt` says so and clears after 24 hours. The `.corrupt` file is kept for a
manual recovery and can be deleted. A damaged `history.db` itself never touches the
working copy. At start the `.archive-*` folders a crash left behind in the data
directory (downloads being built) are removed.

Size: a harness run of 41 days (42 signals, a decision per minute) gives about 30 MB per
full month, some 390 MB a year: the packed decisions about 60 % of it (they are already
compressed), the rollups the rest.

The month's `manifest.json`: `{"ovenbird_archive": 1, "kind": "month", "period":
"2026-10", "timezone", "from", "to", "frozen", "complete", "archived_to",
"app_version", "created_at", "history_schema", "resolutions": ["60", "900", "3600"],
"coverage": {"60" | "900" | "3600" | "decisions": {"rows", "first", "last", "days",
"missing_days": ["2026-10-01"]}, "commands" | "alarms" | "forecast": {"rows", "first",
"last"}}, "signals", "config_versions", "files", "notice"}`; `complete` means 1 min data
and decisions on every day of the month.

### `GET api/v1/archive` (read)

What the archive holds, newest first.

```json
{"enabled": true, "timezone": "Europe/Amsterdam",
 "state": {"last_run_at": "...", "error": null, "behind": false,
           "archived_to": "2026-11-24T10:05:00Z"},
 "months": [{"period": "2026-11", "state": "open", "bytes": 61865984, "days_total": 30,
             "from": "...", "to": "...", "complete": null, "days": null,
             "decision_days": null, "missing_days": null, "created_at": null,
             "archived_to": "2026-11-24T10:05:00Z"},
            {"period": "2026-10", "state": "frozen", "bytes": 6123456, "days_total": 31,
             "from": "...", "to": "...", "complete": false, "days": 28,
             "decision_days": 28, "missing_days": 3, "created_at": "...",
             "archived_to": "..."}],
 "years": [{"id": "2026", "kind": "year", "period": "2026", "months": ["2026-10"],
            "open_months": ["2026-11"], "of": 12, "bytes": 6123456, "complete": false,
            "first": "2026-10", "last": "2026-10"}],
 "seasons": [{"id": "2026-27", "kind": "season", "period": "2026/27", "...": "as years"}],
 "total_bytes": 67989440, "bytes_per_year": 79820000, "notice": "..."}
```

`state` is `null` without a history writer; `behind` while it catches up, `error` when
the last step failed (it retries every 15 minutes). `open` is the month being built
(its size is the uncompressed working copy). `bytes_per_year` is the frozen months' size
per day with 1 min data times 365 (`null` before the first frozen month). A year or
season lists the frozen `months` its download holds; `complete` when all of them are
there and complete.

### `GET api/v1/archive/months/{month}` (admin)

`month` is `YYYY-MM`. A frozen month is its file (`ovenbird-archive-YYYY-MM.zip`); the
open month is built as it stands (`ovenbird-archive-YYYY-MM-partial.zip`, `frozen`
false in its manifest). `400` for a malformed month, `404` for one not in the archive.

### `GET api/v1/archive/years/{year}` (admin) and `GET api/v1/archive/seasons/{season}` (admin)

A calendar year (`2026`) or heating season, August to July (`2026-27`): a zip
(`ovenbird-archive-2026.zip`, `ovenbird-archive-season-2026-27.zip`) of the frozen
months' files as they are plus a combined `manifest.json`: `{"ovenbird_archive": 1,
"kind": "year" | "season", "period": "2026" | "2026/27", "timezone", "from", "to",
"app_version", "created_at", "months": [{"period", "file", "bytes", "complete", "days",
"days_total"}], "missing_months", "coverage": {"months", "of", "first", "last"},
"partial", "notice"}`. A partial year is allowed; `partial` says so and `coverage` how
much it holds. Built in the data directory like the export archive (`507` without the
space, `409` while another is built); `404` when the period has no frozen month.

**Privacy:** as the export archive: the months reveal occupancy. Share them with care.

### `POST api/v1/archive/delete` (admin)

Body `{"period": "2026-10"}` (a month) or `{"period": "2026"}` (every frozen month of a
year). Deleted months are remembered (`archive/state.json`) and never frozen again.
Returns `{"deleted": ["2026-10"], "archive": {...GET archive...}}`; `404` when nothing
frozen matches, `409` for the open month (it can be deleted once frozen), `400` for a
malformed period. Audited as `archive_delete`.

## System

### `GET api/v1/system/heishamon` (read)

The HeishaMon board's health and the heat pump's lifetime counters.

```json
{"board": {"known": true, "age_s": 4.2, "firmware": "v4.2.1", "board": "ESP32",
           "uptime_s": 86400.0, "wired": true, "wifi_pct": null, "voltage_v": 3.3,
           "free_memory_pct": 68.0, "free_heap_bytes": 231480, "mqtt_reconnects": 7,
           "rules_active": 0, "restarts_seen": 0,
           "reads": {"window_s": 3600, "reads": 1800, "error_pct": 0.222,
                     "kinds": {"bad_crc_reads": 0.0, "bad_header_reads": 0.111,
                               "too_short_reads": 0.0, "too_long_reads": 0.111,
                               "timeout_reads": 0.0}},
           "reconnects_hour": 0,
           "lwt_offline_days": [{"date": "2026-12-19", "count": 0}],
           "limits": {"enabled": true, "read_error_pct_max": 5.0,
                      "reconnects_per_hour_max": 6, "free_heap_min_bytes": 6000,
                      "wifi_min_pct": 25}},
 "lifetime": {"days": 410, "first_day": "2025-11-01", "last_day": "2026-12-18",
              "starts": 5120, "defrosts": 880, "run_hours": 6120.5,
              "max_compressor_hz": 74.0, "max_compressor_hz_day": "2026-01-12"}}
```

`board` comes from the live `stats` messages (`known` false and everything else `null`
before the first one; retained ones are ignored). `wired` is true when the board reports
Wi-Fi `-1`; `wifi_pct` is then `null`, never a weak signal. `reads` and `reconnects_hour`
come from differences of the board's counters over the last hour, kept once a minute; a
board restart (uptime or a counter going back; the 32-bit uptime wrap after 49.7 days is not one) starts them again, so they are `null`
until the new run has 50 reads (`reads`) or a second sample (`reconnects_hour`). `kinds`
are the failed reads per kind in percent of all reads. `lwt_offline_days` lists the last
30 local days, oldest first, with the live (not retained) `Offline` notices of the
board's last will; kept 60 days across restarts as the fact `heishamon_lwt_days`. The
30-day graphs use the history signals `heishamon/<field>` of `GET api/v1/history` (step 900 or 3600, no 1 min rollups).
`lifetime` sums the `daily` table (completed local days, so today is missing): compressor
starts, defrosts, compressor run hours and the highest compressor frequency with the day
it was first seen; zeros and `null` without rows.

### `GET api/v1/system/heishamon/settings` (admin)

The board's own options, read-only, for the expert view.

```json
{"configured": true, "host": "http://192.168.1.20", "ok": true, "error": null,
 "options": {"listenonly": false, "use_1wire": false, "use_s0": false,
             "opentherm": false, "optionalPCB": true}}
```

ovenbird does a `GET <heishamon_host>/getsettings` and keeps only the on/off options
(`listenonly`, `use_1wire`, `use_s0`, `optionalPCB`, `opentherm`, `proxy`, `hotspot`,
`force_rules`, `mqtt_tls_enabled`, `logMqtt`, `logHexdump`, `logSerial1`); the board's
passwords, SSID and user names are never read out. Only the configured `heishamon_host`
is contacted (http or https, no credentials, redirects refused, proxies ignored,
3 s in total for connect, headers and body, 64 KiB at most) and the answer is cached for
30 s, failures included, and concurrent requests share one fetch, so the board is not
hammered; the address is expected on the private network (see `heishamon_host` for the
refused addresses). A failure is an answer, not an error: `ok` false with `error`
`timeout`, `unreachable` (also for a refused address), `too_large` or `bad_response` (also
a host that does not speak HTTP);
`configured` false without a host. It runs in a worker thread and never blocks the
service.

### `GET api/v1/system/about` (read)

```json
{"version": "0.12.0", "api_version": 1, "service_time": "...",
 "timezone": "Europe/Amsterdam", "started_at": "...", "uptime_s": 86400.0,
 "service_starts": 7, "previous_start": "...", "failing_components": {},
 "restored_state": true, "setpoint_register": "setcurves_target_high",
 "control_interval_s": 60.0,
 "control": {"mode": "shadow", "configured_mode": "auto", "interval_s": 60.0, "ticks": 1440,
             "last_tick_at": "...", "publishing": true, "paused": true, "releasing": false,
             "restored_state": true},
 "admin_password_short": false,
 "connections": {"mqtt": {"connected": true, "tls": false, "heishamon_base": "panasonic_heat_pump",
                          "heishamon_alive": true},
                 "ha": {"configured": true, "connected": true}, "integration_token": true},
 "simulation": false, "clock_speed": 1.0,
 "safety_net": {"envelope_rule": {"installed": true, "state": "proven", "count": 1,
                                  "first_at": "...",
                                  "first": {"at": "...", "from_c": 55.0, "to_c": 36.0,
                                            "outside_c": 5.0, "low_c": 33.5, "high_c": 38.5},
                                  "last": {"at": "...", "from_c": 55.0, "to_c": 36.0,
                                           "outside_c": 5.0, "low_c": 33.5, "high_c": 38.5},
                                  "confirmed": {"by": "admin", "at": "...", "count": 1},
                                  "adopted": 0},
                "envelope_now": {"outside_c": 5.0, "low_c": 33.5, "high_c": 38.5},
                "max_supply_c": 45.0, "min_setpoint_c": 24.0,
                "envelope_below_k": 3.0, "envelope_above_k": 2.0,
                "ovenbird_corrections": {"...": "adapter corrections", "total": 0},
                "rule_text": "on System#Boot then\n  setTimer(3, 60);\nend\n..."}}
```

The envelope rule runs on the HeishaMon board; the service cannot see it. `state`:
`not_declared`, `declared` (`OVENBIRD_ENVELOPE_RULE_INSTALLED=true`), `recorded` or
`proven`. `recorded`: corrections were recorded but an admin has not confirmed them yet
(the readings come over the broker, so a recorded correction alone proves nothing);
`proven`: an admin confirmed them (`POST api/v1/trial/envelope-proof`; `confirmed`
holds who, without the client address, when and how many corrections it covered; `null`
before). `first` and `last` are the first and last recorded corrections (`first` is
`null` for evidence recorded before this field existed). A correction is a
change of the pump's water target from outside the envelope band (by more than 0.5 K)
to exactly the value the rule writes there that no known writer explains was seen
(ovenbird did not send it in the last 10 min and ovenbird was the only controller:
`auto` with publishing, so never in shadow or while paused, when another controller writes), or
the command adapter recognised the rule correcting ovenbird's own value (an
`envelope_correction` journal entry; one correction seen both ways counts once); kept
across restarts. `adopted` is the adapter's `envelope_corrections` since start (null
without a publishing adapter). `rule_text` is the envelope rule in HeishaMon's rules
language, rendered from the current safety limits and setpoint register: the text to
paste on the board's Rules page (see [deploy.md](deploy.md#envelope-rule)); it changes
when the envelope curve, the band, the minimum setpoint or the maximum supply changes.
`service_starts` counts starts of this data directory. `admin_password_short` is `true`
when the admin password is shorter than 12 characters and the caller is the admin (it is
always `false` for other roles); the service still starts, logs a
warning, and Advanced → Health shows it.

### `GET api/v1/system/access` (read)

What the UI's Access & API area shows: how requests log in, which bearer tokens are set,
the publish gates and where the API lives. All of it is set in the environment (in the
Home Assistant app partly in its options) and read-only here; every part names its
variables in `env`, so the UI can say how to change a value.

```json
{"login": {"auth": "on", "admin_configured": true, "admin_password": "set",
           "admin_username": "admin", "ingress": false,
           "trusted_proxies": ["192.168.1.2"],
           "env": {"auth": "OVENBIRD_AUTH", "admin_username": "OVENBIRD_ADMIN_USERNAME",
                   "admin_password": "OVENBIRD_ADMIN_PASSWORD",
                   "trusted_proxies": "OVENBIRD_TRUSTED_PROXIES",
                   "ingress": "OVENBIRD_INGRESS"}},
 "env_tokens": {"operate": "set", "read": "unset",
                "env": {"operate": "OVENBIRD_OPERATE_TOKEN", "read": "OVENBIRD_READ_TOKEN"}},
 "gates": {"control_mode": "auto", "effective_mode": "shadow", "allow_commands": true,
           "command_brokers": ["mosquitto.lan"], "broker_listed": true,
           "simulation": false, "publishing": false, "refusals": ["control is paused"],
           "env": {"control_mode": "OVENBIRD_CONTROL_MODE",
                   "allow_commands": "OVENBIRD_ALLOW_COMMANDS",
                   "command_brokers": "OVENBIRD_COMMAND_BROKERS",
                   "simulation": "OVENBIRD_SIMULATION"}},
 "api": {"version": 1, "base_path": "api/v1/", "openapi_path": "api/v1/openapi.json",
         "websocket_path": "api/v1/ws", "ticket_path": "api/v1/live/ticket"},
 "caller": {"role": "admin", "via": "basic"}}
```

`login`: `auth` is `off` with `OVENBIRD_AUTH=off`; `admin_configured` as in `auth/me`
(a password, ingress, or authentication off); `admin_password` is only `set` or
`unset`; `admin_username` is the configured user name for an admin caller and `null` for
every other role; `ingress` is the Home Assistant app mode; `trusted_proxies` the
networks whose `X-Forwarded-For` is honoured. `env_tokens`: whether
`OVENBIRD_OPERATE_TOKEN` and `OVENBIRD_READ_TOKEN` are set, never their values. `gates`:
the conditions of the publish guard (see `docs/deploy.md`): `control_mode` is the
installation's mode (the ceiling), `effective_mode` the one the loop runs in (`shadow`
while paused or after a configuration reset), `broker_listed` whether the connected broker
is one of `command_brokers` (exact names, `host` or `host:port`), `publishing` whether a
command may be published now and `refusals` every reason it may not (empty when it may).
`api`: the paths, relative to the page like every path here. `caller`: the role and `via`
of the request, as in `auth/me`. No password, token or key is ever part of it; sent with
`Cache-Control: no-store`. None of these can be changed through the API: a switch in the
UI would let one admin session (or one script injected into it) remove the login or
open the way to the pump.

### `GET api/v1/openapi.json` (read)

The OpenAPI 3.1 document of API v1, byte for byte the committed `docs/openapi.json`:
every route with its parameters and response model, and the WebSocket messages as the
component `ServerMessage`. It is built once per process from a scratch app with default
settings (the environment is never read), so it is the same on every installation and
describes every optional route; sent with `Cache-Control: no-cache`. When it cannot be
built (for example a full disk) the answer is `503` with `Retry-After: 60` and no rebuild is
tried for a minute. The service has no Swagger or ReDoc page.

### `GET api/v1/diagnostics?format=json|zip&items=100` (admin)

A redacted bundle for issue reports (a download): `version`, `about`, `health`,
`config` (`effective`: every setting, secrets as `set`/`unset`), `control`, the newest
`items` (1..1000) `decisions`, `commands` and `alarms`, `notifications`, `release`,
`trial`, `signals` and `history_writer` (`dropped_overflow`: samples dropped because the
writer fell behind; `dropped_journal`: journal rows dropped, which needs a very long stall;
`null` without a history database). `format=zip` puts each part in its own `<part>.json`.

Never in it: passwords, tokens (the Telegram bot token too), the ntfy topic, the
dead-man URL, the audit trail; any string containing a configured secret value (or the
Telegram chat id) is replaced by `[redacted]`. Removed as well:
`weather_latitude`/`_longitude`, `mqtt_host`, `mqtt_username`, `mqtt_client_id`,
`mqtt_ca_file`, `ha_url`, `notify_telegram_chat_id`, `notify_ha_service`,
`admin_username`, `http_allowed_origins`, `command_brokers`, `config_seed`,
`weather_sim_file` (`[removed]` when set), the `server` and `target` of the `telegram`
and `home_assistant` notification channels, every `by`, `actor`, `user`
and coordinate value (`[removed]`), the actor in command details (`release: [removed]:
…`), every IPv4/IPv6 address in any string (`[address]`) and the data and UI
directories (`<data_dir>`, `<ui_dir>`). What is left: the version, the other effective
settings (curve, limits, room signal and Home Assistant entity ids, HeishaMon base
topic, ports, time zone), health, the journals (values, reasons, alarm messages), the
notification counters with the ntfy and dead-man host names, the release and trial
status (snapshot values, outside temperatures) and the current signals.

## `WS api/v1/ws`

Authenticated like every request, or with a single-use pass from `POST api/v1/live/ticket`
as `?ticket=` (see Roles and request rules).

Server → client messages, JSON:

- `{"type": "snapshot", "data": <snapshot as above>}` — the default snapshot (no record-only
  signals); on connect, then at most every 5 s
  when something changed (coalesced; slow clients are disconnected).
- `{"type": "health", "data": <health as above>}` — on change.
- `{"type": "decision", "data": <decision as in api/v1/decisions>}` — after every
  controller tick (coalesced like the others).
- `{"type": "config", "data": {"version": 13, "applied_at": "..."}}` — when a new
  configuration version is in effect (at the first tick after the apply).

Client → server messages are ignored in v1.
