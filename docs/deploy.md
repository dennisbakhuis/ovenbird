# Deploying ovenbird

How to run the service as a standalone container next to an MQTT broker, start it in
**shadow** and keep it there until the go-live checklist says otherwise. The settings are
described in [../packages/service/README.md](../packages/service/README.md#configuration);
the behaviour in [design.md](design.md). The Home Assistant app (`app/`) is for trying it
out; a controller should not depend on Home Assistant being up.

## What runs

One container, `ghcr.io/dennisbakhuis/ovenbird`:

| | |
| --- | --- |
| Process | `python -m ovenbird.launcher`: the service, its UI and API on one port |
| Port | `8099` (`OVENBIRD_HTTP_PORT`) |
| User | uid/gid `10001`; run it as `10001:10001` so it needs no capability at all |
| Data | `/data` (`OVENBIRD_DATA_DIR`), the only writable path besides `/tmp` |
| Health | `HEALTHCHECK` built in (`python -m ovenbird.launcher --check`) |
| Size | about 1 vCPU and 1 GB RAM is plenty; `history.db` grows with the raw retention (14 days by default) |

Outbound it talks to the broker, Home Assistant's WebSocket API (optional; a connection
test also makes one `GET /api/`), Open-Meteo
(optional, only with the weather forecast on), the notification channels (optional: ntfy,
the Telegram Bot API, a Home Assistant notify service) and a dead-man URL (optional).
Nothing calls in except the browser and your reverse proxy.

### Getting the image

| Way | When |
| --- | --- |
| Release image | `.github/workflows/release.yml` builds `linux/amd64` and `linux/arm64` and pushes `ghcr.io/dennisbakhuis/ovenbird:<version>` (plus `latest` for a non-prerelease) on a pushed tag `v*` whose version matches `packages/service/src/ovenbird/__init__.py` and `app/ovenbird/config.yaml`. A manual run (`workflow_dispatch`) pushes `sha-<sha7>` only. Pin the digest: `ghcr.io/dennisbakhuis/ovenbird:0.1.0@sha256:...` (`docker buildx imagetools inspect <tag>` prints it). |
| Local build | From a checkout: `docker build --platform linux/amd64 -t ovenbird:(git rev-parse --short HEAD) .` (the runtime stage is the default target). Move it with `docker save ovenbird:<sha> \| gzip > ovenbird.tar.gz` and `docker load` on the host. `make image-check` builds and smoke-tests it. |

Never use `latest` for a controller: an upgrade must be a deliberate step.

## HeishaMon settings

ovenbird reads the HeishaMon topics under `<base>/main/` and needs a few of them that newer
firmware does not publish by default. HeishaMon sorts its topics into groups; every group
except the basic one can be switched off in its Settings under **Topic groups**, and the
**Installer settings** group is **off** by default. That group carries topics ovenbird
uses:

| Topic | Used for |
| --- | --- |
| `Max_Pump_Duty` (TOP95) | confirming its pump-duty commands, the pump snapshot and the release plan |
| `Pump_Flowrate_Mode` (TOP106) | the pump settings shown and changed on Insights → Heat pump |

Without them ovenbird keeps running, but it never sends a pump-duty command (it cannot
confirm the value), the go-live checklist shows the pump snapshot as incomplete and the
release plan as unable to plan `max_pump_duty`.

1. Open the HeishaMon web page, **Settings**, **Topic groups**.
2. Tick **Installer settings** and save. HeishaMon may restart.
3. Check that the topic arrives:
   `mosquitto_sub -h <broker> -u ovenbird -P <password> -t 'panasonic_heat_pump/main/Max_Pump_Duty' -v -C 1 -W 330`
   (HeishaMon sends unchanged values again every few minutes).

This only changes what HeishaMon reports; nothing is sent to the pump. A firmware update
can bring the default back, so check this after updating HeishaMon. Older firmware without
topic groups publishes every topic and needs nothing.

## Shadow first

A new installation computes and journals every decision but **publishes nothing**.
Publishing needs all four conditions of the publish guard
([../packages/service/README.md](../packages/service/README.md#publish-guard)):

1. `OVENBIRD_CONTROL_MODE=auto`;
2. `OVENBIRD_ALLOW_COMMANDS=true`;
3. the broker listed exactly in `OVENBIRD_COMMAND_BROKERS`;
4. the real clock (or `OVENBIRD_SIMULATION=true`, which only accepts a loopback or dev broker).

For shadow, set the safe values explicitly rather than relying on defaults:

```
OVENBIRD_CONTROL_MODE=shadow
OVENBIRD_ALLOW_COMMANDS=false
OVENBIRD_COMMAND_BROKERS=
OVENBIRD_SIMULATION=false
```

`OVENBIRD_CONTROL_MODE` is the ceiling: the UI, the API and the Home Assistant switch can
switch an `auto` installation off and on but never raise `shadow`. The mode, `allow_commands`, `command_brokers` and
`simulation` are never stored in `config.db` and an options file cannot set the last three,
so neither a configuration seed, an import nor the UI can switch publishing on. Without the
four conditions the publishing connection is never created; the ingest connection has no
publish method and connects without a last will.

Make the broker enforce it too: give ovenbird its own MQTT user that may only read the
HeishaMon topics. For Mosquitto:

```
# acl_file
user ovenbird
topic read panasonic_heat_pump/#
```

With an `acl_file` Mosquitto denies everything not listed, so every other user needs its
own entry (`topic readwrite #` keeps today's behaviour). A denied publish is dropped
silently (MQTT 3.1.1), so a misconfigured ovenbird can never reach the pump. Add the topics
of plain MQTT inputs (`OVENBIRD_MQTT_INPUTS`) to the `read` lines if you use any. At go-live
the user needs `topic write panasonic_heat_pump/commands/#` as well.

## Configuration

Two kinds of settings:

- **Installation** (environment): connections, credentials, bind address, publish gates,
  the mode ceiling. They are locked in the UI.
- **Control** (the configuration store `config.db`): room sensor, comfort, emitter,
  minimum setpoint, pump duty, stove, weather, floor area. Editable in the UI with
  validation, preview, audit and rollback. Do not set them in the environment: an
  environment value locks the field.

### Environment

| Variable | Shadow deployment |
| --- | --- |
| `OVENBIRD_MQTT_HOST` / `_PORT` | the broker; can also be set in the app (below), these win |
| `OVENBIRD_MQTT_USERNAME` / `_PASSWORD` | the read-only user (secret) |
| `OVENBIRD_HEISHAMON_BASE` | HeishaMon's `mqtt_topic_base` (default `panasonic_heat_pump`) |
| `OVENBIRD_HA_URL` / `_TOKEN` | optional: Home Assistant base URL and a long-lived token (secret) of a non-admin user. Usually set in the app instead (below); when set here they are locked in the UI and win |
| `OVENBIRD_HA_ENTITIES` | optional: extra HA entities to read besides the ones the control settings use (the subscription follows the settings by itself) |
| `OVENBIRD_HTTP_HOST` | `0.0.0.0` inside the container |
| `OVENBIRD_ADMIN_PASSWORD` | required for a non-loopback bind (secret), unless authentication is off (below); use at least 12 characters, a shorter one still starts but logs a warning and shows on Advanced → Health |
| `OVENBIRD_HTTP_ALLOWED_ORIGINS` | the public origin behind a reverse proxy, e.g. `https://ovenbird.example` (the service does not trust `X-Forwarded-Host` or `-Proto`, so the browser's WebSocket and state-changing requests are checked against this list) |
| `OVENBIRD_TRUSTED_PROXIES` | optional: the reverse proxy's address or network (CIDR, comma-separated), e.g. `10.0.0.5`. Only for requests from these addresses the client is taken from `X-Forwarded-For` (below); empty by default, so the header is ignored |
| `OVENBIRD_AUTH` | `on` (default) or `off` for a LAN-only install without any login (below); environment only, never the options file |
| `OVENBIRD_CONFIG_SEED` | path of the seed file (below) |
| `OVENBIRD_CONTROL_MODE`, `_ALLOW_COMMANDS`, `_COMMAND_BROKERS`, `_SIMULATION` | the shadow values above |
| `OVENBIRD_NOTIFY_NTFY_URL` / `_NTFY_TOPIC` / `_NTFY_TOKEN`, `_DEADMAN_URL` / `_DEADMAN_INTERVAL_S` / `_DEADMAN_ALLOW_HTTP` | optional alarms through ntfy and the dead-man ping (optional, recommended; topic, token and URL are secrets); they can also be set in the app (Settings → Alerts), and a variable set here locks the field |
| `OVENBIRD_NOTIFY_TELEGRAM_TOKEN` / `_TELEGRAM_CHAT_ID`, `_HA_SERVICE` | optional alarm channels Telegram and a Home Assistant notify service (the bot token is a secret); they can also be set in the app, and a variable set here locks the field |
| `OVENBIRD_LOG_LEVEL` | `INFO` |

Secrets (`mqtt_password`, `ha_token`, `admin_password`, `operate_token`,
`read_token`, `notify_ntfy_topic`, `notify_ntfy_token`, `notify_telegram_token`, `notify_deadman_url`)
are never logged and appear as `set`/`unset` in the API. Only the Home Assistant token,
the broker password, the Telegram bot token, the ntfy topic and token and the dead-man
URL can be stored, and only when they are entered in the app (below); the others are
never stored. Keep them in an env file of mode `0600`
outside the data directory. Leave `OVENBIRD_OPERATE_TOKEN` unset until the HA
integration needs it. `OVENBIRD_READ_TOKEN` (at least 32 characters, different from the other
credentials) is the token for a scheduled job that only pulls data (`docs/data-export.md`).

### Host check and the admin password

A service without an admin password listens on loopback only and serves requests without
credentials as read. To stop a foreign web page from reaching it through DNS rebinding it
then accepts only requests whose `Host` is `localhost`, a loopback address, or the host of
an entry in `OVENBIRD_HTTP_ALLOWED_ORIGINS`; anything else gets `400 invalid host`. Set
`OVENBIRD_HTTP_ALLOWED_ORIGINS` when you reach a loopback-only service through a reverse
proxy or a name of your own, for example `https://ovenbird.example`. A service with an
admin password, ingress requests and `/api/v1/health` are not affected.

### Behind a reverse proxy

Behind a reverse proxy every request arrives from the proxy's address, so the failed-login
lockout, the refusal audit, the live-connection limits and the audit names would treat all
clients as one. Set `OVENBIRD_TRUSTED_PROXIES` to the proxy's address (or network) and let
the proxy append the client to `X-Forwarded-For` (Traefik and Caddy do; nginx only with
`proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;`). For a
request from a trusted proxy the client is the right-most `X-Forwarded-For` entry that is
not itself a trusted proxy; from any other address the header is ignored, so a client cannot
pick its own address. A malformed entry makes the client `unknown`. List only proxies you
run: a trusted address can claim to be any client.

### Authentication off (LAN only)

`OVENBIRD_AUTH=off` switches every login off: each request from a loopback, private
(`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), link-local or IPv6 ULA (`fc00::/7`)
client acts as admin, and every other client gets `403`. It is meant for a home network
where everyone who can reach the service may control the heat pump anyway.

Use it only when the service is reachable from your own network alone: never forward the
port on your router or publish it through a public proxy route. The address check is a
safety net, not a reason to expose it. Devices on a guest network or a VPN with a private
address count as local too. The check only sees the address the service is given: when
Docker's userland proxy, Docker Desktop, rootless Docker or a NAS bridge network rewrites
every client to the bridge gateway, every client looks local and the check protects
nothing. Use host networking (or a bridge that keeps the source address) with auth off.

A reverse proxy has a private address itself, so its requests would look local. With
authentication off the service therefore refuses (`403`, a WebSocket is closed with
`1008`) every request that carries a proxy header (`X-Forwarded-For`, `Forwarded`,
`X-Real-IP`, `X-Forwarded-Host`, `-Proto`, `-Port` or `-Server`, `Via`,
`CF-Connecting-IP`, `True-Client-IP`, `X-Client-IP`) from a peer that is not in
`OVENBIRD_TRUSTED_PROXIES`; the reason says to set it. With the proxy listed there, the
forwarded client must be local, so a public route through it is refused while the same
proxy still serves your LAN, and a request from that proxy without an `X-Forwarded-For`
entry is refused as well. A proxy that adds no header at all is not recognised: make sure
yours adds `X-Forwarded-For` (Traefik and Caddy do; nginx needs `proxy_set_header`).

- A non-loopback bind (`OVENBIRD_HTTP_HOST=0.0.0.0`) needs no admin password then.
- The service refuses to start when `OVENBIRD_AUTH=off` is combined with
  `OVENBIRD_ADMIN_PASSWORD`, `OVENBIRD_OPERATE_TOKEN` or `OVENBIRD_READ_TOKEN` (it would be
  unclear which you meant) and as the Home Assistant app (ingress has its own login).
- It is a local decision: the environment only, like `OVENBIRD_ALLOW_COMMANDS`; the options
  file, the app and `config.db` cannot switch it off.
- The cross-site rules, the WebSocket origin check and the security headers stay, so a
  foreign web page in a browser on your network still cannot act on the service. The `Host`
  must be a local IP address, a single-label name (`ovenbird`), a local-only name (`.local`,
  `.lan`, `.home.arpa`, `.internal`) or the host of an `OVENBIRD_HTTP_ALLOWED_ORIGINS`
  entry (`400 invalid host` otherwise), so a page cannot reach it through DNS rebinding.
- The service logs a warning at start, Advanced → Health shows "The login is switched off",
  and `GET api/v1/auth/me` answers `"auth": "off"`, `"via": "open"`. Audit names are
  `open access from <ip>`.

Choose an admin password of at least 12 characters. A shorter one is accepted and the
service starts, but it logs a warning and Advanced → Health shows it (`admin_password_short`
in `GET api/v1/system/about`).

### Home Assistant

Home Assistant is optional and read-only. Set it up in the app: **Settings → Connections**
(Home Assistant) takes the address and a long-lived access token, **Test connection** checks
them without saving (reachable, token accepted, HA version, response time, unit system,
and whether the sensors in use exist), and **Save connection** applies them at once: the
HA input reconnects without a restart.

- **Address**: HA's base URL, direct (`http://192.0.2.10:8123`) or behind a reverse
  proxy (`https://ha.example.org`, a path prefix is fine). `http`, `https`, `ws` or
  `wss` with a host; no user name, password, query or fragment; redirects are not
  followed (use the final address). Plain `http` is fine on the LAN. Certificates are
  always verified for `https`; there is no option to switch that off (a token would go
  to whoever answers). For a private CA, point OpenSSL's `SSL_CERT_FILE` at a bundle that
  contains it, or use `http` on the LAN.
- **Token**: a long-lived access token of a non-admin user. It is kept in `config.db`
  (table `connection`, outside the configuration versions, so a rollback or a seed never
  touches it) and therefore also in `config.snapshot.db` and in backups of the data
  directory; protect that directory like the env file. The API never returns it: `GET
  api/v1/config`, exports, diagnostics and the audit show `set`/`unset`.
- **Environment wins**: `OVENBIRD_HA_URL`/`OVENBIRD_HA_TOKEN` (or the options file) lock
  the fields in the UI; a stored value stays but is inactive. An empty variable counts
  as unset.
- **Sensors**: chosen in the settings (room sensor, liveness, cross-check, wood-stove
  reference, the outside thermometer of the curve); a thermostat's measured temperature can be picked as
  `ha/climate.<name>#current_temperature`. The service subscribes to exactly the
  entities those settings use, plus `OVENBIRD_HA_ENTITIES`, and follows every change.
  With none in use it stays connected for the picker lists but subscribes to nothing.
  The heat pump itself is read over MQTT, never through Home Assistant: entities of a
  Home Assistant device that copies the heat pump's HeishaMon values (such as HA's own
  HeishaMon integration) are listed last in the pickers, grouped as "Heat pump, via
  Home Assistant" (`pump_mirror` in `GET api/v1/config/signals`).
- **Units**: °F and K are converted to °C when they arrive. A temperature input (room,
  cross-check, wood-stove reference, outside thermometer) without a temperature unit is
  accepted only when HA's unit system is metric; otherwise it is refused (the controller
  treats the value as missing; for the room signal the `room_unit_refused` alarm).
- **What it sends**: `auth`, `get_config`, the read-only registry lists
  (`config/entity_registry/list_for_display`, `config/device_registry/list`,
  `config/area_registry/list`, for area and device names in the pickers),
  `subscribe_entities` and `get_states`; the test adds a `GET /api/`. Nothing is
  written to Home Assistant.

Existing installations need nothing: a `config.db` without the connection table is
migrated at start, and `OVENBIRD_HA_URL`/`_TOKEN`/`_ENTITIES` keep working as before.

### Broker (MQTT)

The broker can be set in the environment (above) or in the app: **Settings → Connections** takes
the host, port, user name, password, TLS, a CA file, the client id and HeishaMon's base
topic. **Test connection** opens a separate subscribe-only session and reports whether
HeishaMon values arrive on `<base>/main/#`; **Save connection** is offered only for
exactly the settings that just passed the test. The service then reconnects at once and
watches for 60 s: without a connection and live (not retained) HeishaMon data in that
time it puts the previous broker back (keeping any configuration or HA change made
meanwhile), writes `mqtt_connection_reverted` to the audit and raises the warning of the
same name; if that fails, the critical alarm `mqtt_revert_failed` asks for a working
broker. A restart during the 60 s runs the watch again after the start; when the
service restarts with commands enabled, the new broker is kept instead, because the
command link starts on it. A successful test of the current broker ends a trial left
unfinished.

- **Environment wins**: a field set by `OVENBIRD_MQTT_*`, `OVENBIRD_HEISHAMON_BASE` or
  the options file shows read-only ("set by the deployment"); a stored value stays but
  is inactive.
- **Password**: stored like the HA token (table `connection`, write-only, `set`/`unset`
  in the API). It never goes to another broker: a change of the effective host or port,
  switching TLS off or another CA file drops the stored password unless the same change
  (test and save) brings it again. A password from `OVENBIRD_MQTT_PASSWORD` or the
  options file cannot be dropped, so such a change is refused (`password_locked`):
  change the broker in the deployment and restart. The rule applies to changes made in
  the app: when the deployment itself moves the host, a password stored in the app goes
  along, so set the password in the deployment too, or clear it in the app first.
- **Commands enabled**: the command link and the publish guard keep the broker they
  started with, so the broker cannot be changed in the app then; change it in the
  deployment and restart.
- **Extra topics**: **Settings → Connections** also edits `mqtt_inputs` (a plain topic read as a
  numeric signal, e.g. a garden thermometer); they are part of the configuration
  versions and appear in the sensor pickers next to the HA entities.

### Configuration seed

`OVENBIRD_CONFIG_SEED` names an export file (the format of `GET api/v1/config/export`,
see [../dev/config-seed.json](../dev/config-seed.json)) whose `values` become version 1
of an **empty** store; it is ignored once `config.db` has a version. Keep the seed with
the deployment, not in the image. Signals are `ha/<entity_id>` for Home Assistant
entities, `main/<name>` for HeishaMon values and the `signal` of an MQTT input.
`"weather_location_source": "ha_zone_home"` takes the location from Home Assistant's
`zone.home` (rounded to 0.01°, sent to Open-Meteo once weather is on), so no coordinates
have to be written anywhere. A seed that does not validate stops the service at start
with the field and the rule.

## Container

```yaml
services:
  ovenbird:
    image: ghcr.io/dennisbakhuis/ovenbird:<version>@sha256:<digest>
    user: "10001:10001"
    restart: unless-stopped
    read_only: true
    cap_drop: [ALL]
    security_opt: ["no-new-privileges:true"]
    tmpfs: [/tmp]
    env_file: ./ovenbird.env
    environment:
      OVENBIRD_HTTP_HOST: 0.0.0.0
      OVENBIRD_CONFIG_SEED: /seed/config-seed.json
      OVENBIRD_CONTROL_MODE: shadow
      OVENBIRD_ALLOW_COMMANDS: "false"
      OVENBIRD_COMMAND_BROKERS: ""
      OVENBIRD_SIMULATION: "false"
    ports: ["8099:8099"]
    volumes:
      - /srv/ovenbird/data:/data
      - /srv/ovenbird/config-seed.json:/seed/config-seed.json:ro
```

The data directory must be owned by uid 10001 (mode `0750`). Without `user:` the launcher
starts as root only to give `/data` to 10001 and then drops to it.

## Deploy-day check

Read-only, in this order:

1. The broker answers with ovenbird's user and HeishaMon publishes:
   `mosquitto_sub -h <broker> -u ovenbird -P <password> -t 'panasonic_heat_pump/main/#' -v -C 5 -W 30`.
   With newer firmware, switch on HeishaMon's **Installer settings** topic group first
   ([HeishaMon settings](#heishamon-settings)) so `Max_Pump_Duty` is among them.
2. The token reads the room entity:
   `curl -fsS -H "Authorization: Bearer <token>" <ha_url>/api/states/<room entity>`.
3. After start: `curl -fsS <url>/api/v1/health` shows `live` and `ready` true with
   `mqtt` connected, `heishamon` alive and `ha` connected.
4. `make shadow-check URL=<url>` (password in `OVENBIRD_ADMIN_PASSWORD`;
   [../dev/check_shadow.py](../dev/check_shadow.py)): only `GET`s to ovenbird; it fails
   unless the mode is `shadow` configured and effective, `allow_commands` is off,
   `command_brokers` is empty, nothing is publishing, the room input is fresh and the
   shadow divergence has compared minutes. Run it again after an hour.
5. The Shadow page fills: ovenbird's would-be setpoint next to the pump's
   `Z1_Water_Target_Temp`, minute by minute.

## Envelope rule

The envelope rule is the safety net for the case that ovenbird is not there. The pump
keeps the last water setpoint it was given until someone sends another. When the service,
the broker, the network or the host stops, that value stays: a low one (a mild afternoon,
stove mode) through a frost night, or a high one into mild weather. The rule runs on the
HeishaMon board itself and needs only the board and the pump.

**What it does.** Once a minute it computes the envelope curve from the pump's
`Outside_Temp`. When the water setpoint lies outside the band around that curve
(`control_envelope_below_k` below, `control_envelope_above_k` above, never under the
minimum setpoint or over the maximum supply temperature) on three checks in a row, it
writes the curve value. Inside the band it does nothing. The wait of two to three
minutes keeps the rule from racing ovenbird: the band moves with the outside
temperature, so a value at its edge lies outside it until ovenbird's next tick. HeishaMon rules cannot see MQTT, so the rule cannot
check whether ovenbird is alive; it only keeps the setpoint acceptable for the weather.
ovenbird clamps every setpoint to the same band, so the two do not disagree in normal
operation. The rule acts only in direct mode (`Heating_Mode` 1) and on the register
ovenbird writes (`OVENBIRD_COMMAND_SETPOINT_REGISTER`).

**Install.**

1. Open Advanced → Health, Safety net card, "Rule for the HeishaMon" and copy the text
   (also `safety_net.rule_text` in `GET api/v1/system/about`). The service renders it
   from the current limits; do not write it by hand.
2. Open the HeishaMon web page, Rules. Keep rules that are already there and add the
   text below them; the rule uses timer 3, which no other rule may use.
3. Save and read the Console: an invalid ruleset is refused and the previous one stays
   active. The rule needs a HeishaMon firmware with the rules engine and its `concat`
   function.
4. While another controller still writes the setpoint, check first that its setpoints
   stay inside the band (`envelope_now` on the same card), or the two will overwrite
   each other.

**Declare.** Set `OVENBIRD_ENVELOPE_RULE_INSTALLED=true` and restart. The checklist item
`envelope_rule` turns ok, and the command adapter then treats a correction by the rule as
the rule's, not as a foreign writer.

**Prove.** The service cannot see the rule. The proof is part of the trial: with ovenbird
in control, stop the service and let the outside temperature or a deliberate setpoint put
the value outside the band; after the restart the Safety net card says "Recorded" with the
correction it saw. The correction is recognised from readings that come over the MQTT
broker, which any device on it can publish to, so it only counts once an admin checked it:
on Advanced → Go-live, the `envelope_proof` item shows the recorded corrections (first and
last, with their values) and **Confirm as proof** (audited `envelope_proof_confirm`) turns
it ok and the card "Proven"; **Clear evidence** forgets the corrections and the
confirmation.

**Keep in step.** The text follows the envelope curve, the band, the minimum setpoint and
the maximum supply temperature. After a change of one of these, copy the new text to the
board.

For a floor-heating preset the text looks like this:

```text
on System#Boot then
  #envelopeStrikes = 0;
  setTimer(3, 60);
end

on timer=3 then
  setTimer(3, 60);
  if @Heating_Mode == 1 then
    if @Outside_Temp <= -10 then
      $curve = 39;
    elseif @Outside_Temp < 0 then
      $curve = 39 - ((@Outside_Temp + 10) * 5 / 10);
    elseif @Outside_Temp < 15 then
      $curve = 34 - (@Outside_Temp * 9 / 15);
    else
      $curve = 25;
    end
    $high = max(20, min(40, $curve + 5));
    $low = min($high, max(20, $curve - 6));
    if @Z1_Heat_Curve_Target_High_Temp < $low || @Z1_Heat_Curve_Target_High_Temp > $high then
      #envelopeStrikes = #envelopeStrikes + 1;
    else
      #envelopeStrikes = 0;
    end
    if #envelopeStrikes >= 3 then
      #envelopeStrikes = 0;
      $set = min($high, max($low, $curve));
      @SetCurves = concat('{zone1:{heat:{target:{high:', round($set), '}}}}');
    end
  else
    #envelopeStrikes = 0;
  end
end
```

## Watchdog without an outside service

Alerts tell you when ovenbird sees a problem. They cannot tell you that ovenbird itself
has stopped. The dead-man ping covers that: while it is healthy, ovenbird calls one
address every five minutes, and whoever owns that address raises the alarm when the calls
stop. The ping is optional. An outside service is the most complete owner of that
address, because it also notices when your whole network or host is down. If you prefer
no outside service, Home Assistant can do it with one automation:

```yaml
alias: ovenbird watchdog
mode: restart
triggers:
  - trigger: webhook
    webhook_id: choose-a-long-random-id
    allowed_methods: [GET]
    local_only: true
  - trigger: homeassistant
    event: start
actions:
  - delay: "00:15:00"
  - action: notify.your_notify_service
    data:
      title: ovenbird
      message: ovenbird has not reported for 15 minutes.
```

Every call restarts the automation, so the message is only sent when no call arrived for
15 minutes (three missed pings). The second trigger starts the count after a restart of
Home Assistant, so an ovenbird that was already down is still noticed.

Then point ovenbird at the webhook. In the app: Settings → Alerts → Watchdog ping, paste
`http://<home-assistant>:8123/api/webhook/choose-a-long-random-id` as the URL, switch on
"Allow plain http" (not needed over `https`), save and press "Send test ping". Or set it
in the environment, which locks the fields in the app:

```text
OVENBIRD_NOTIFY_DEADMAN_URL=http://<home-assistant>:8123/api/webhook/choose-a-long-random-id
OVENBIRD_NOTIFY_DEADMAN_ALLOW_HTTP=true
```

The webhook id is the only protection of that address, so treat it as a secret (the app
stores it write-only and never shows it again). Advanced → Health shows the ping as
healthy after the first call.

What this does not cover: when ovenbird and Home Assistant run on the same host and that
host goes down, neither can warn you.

## Go-live

Not before the checklist on Advanced → Go-live (`GET api/v1/trial/status`, see
[design.md](design.md#shadow-mode-and-the-supervised-trial-service)): 14 shadow days with
the divergence reviewed, the HeishaMon [envelope rule](#envelope-rule) declared and seen acting,
notifications live (a dead-man ping is optional and recommended; when set it must be
live), a rehearsed release, no open critical alarm and a
trusted room value. Going live is a local change of all three gates
(`OVENBIRD_CONTROL_MODE=auto`, `OVENBIRD_ALLOW_COMMANDS=true`,
`OVENBIRD_COMMAND_BROKERS=<broker>`) plus the broker ACL's write line, and a restart. A
`COMMANDS ENABLED` warning is logged at start.

After that restart ovenbird runs in `auto` but **starts switched off**: it reads and decides,
sends nothing, and the pump keeps the values of the previous controller. The change can
therefore go in ahead of the switch day. On the day, switch the previous controller off and
then ovenbird on (Status → mode, or the Home Assistant integration's Control switch);
the first write is shown before you confirm. Switching off again stops sending at once and
leaves the pump at its current values; "Release control" also writes back the values the
pump had at go-live, to hand back to the previous controller. Never leave both
controllers on: ovenbird holds when it sees another writer, but that is a safety net.

## Upgrade

1. Read `CHANGELOG.md` between the two versions.
2. Take an app-consistent copy: the service keeps `config.snapshot.db` (after every
   change) and `history.snapshot.db` (every 6 h) in the data directory; copy the whole
   directory while the container is stopped, or rely on file-system snapshots that
   include those two files.
3. Pin the new tag and digest, pull, recreate the container. Database migrations run on
   start and are forward-only. An older image does not run on a newer `config.db` (0.6.x refuses it); on a newer `history.db` it keeps running with the history off. Restore the copy from step 2 to go back.

The config store moves to schema 3 (the audit prune trigger). A 0.6.x image refuses a
`config.db` of schema 3, so a downgrade needs the copy from step 2 as well.

Upgrading to 0.10: the config store moves to schema 4 (the `api_key` table and the
audit's budget column). A 0.9.x image refuses a `config.db` of schema 4
(`SchemaTooNewError`), so a downgrade needs the copy from step 2. API keys live in
`config.db` and so in `config.snapshot.db`: restoring an older copy brings back the keys as
they were then, including a key revoked after that copy was made. After any restore, check
Advanced → Access & API → API keys and revoke again what should not be there.

Upgrading to 0.9: see [upgrading-0.9.md](upgrading-0.9.md) (schema 7 to 10, new alarms, the
Open-Meteo archive, checking the wall-panel detection in Shadow).

Rollback: pin the previous image. If the newer one migrated a database, restore the copy
from step 2 (decisions recorded meanwhile are lost; the pump is unaffected in shadow).

### Upgrading an installation in Auto to 0.6.6 or later

The first start in `auto` without a recorded mode comes up switched off, and that
includes the first start after upgrading from 0.6.5 or earlier. ovenbird then sends
nothing and the pump keeps its values; switch it on once (Status → mode, or the Home
Assistant Control switch). Later starts keep the switch where it was.

### Upgrading from 0.5.0

The house model of 0.5.0 is removed: the learner, the model plan, the what-if and the
House page tabs built on them. Nothing to migrate: the databases are unchanged.

- The image is smaller again, about 146 MB instead of 356 MB: it no longer carries numpy
  and scipy.
- Stored settings of the removed features (`house_learn_*`, the `house_*` bounds,
  `control_model_*`) are ignored on load; the facts about the house (floor area, volume,
  build period, windows, occupants) are kept.
- The `models/` and `learner/` directories in the data directory are no longer read or
  written and are left as they are; delete them by hand when you no longer want them.
- The recorded `derived/model_plan_*` signals are no longer written; rows already in the
  history stay readable.
- Every new feature is off by default: the sun day shift, the summer switch and quiet mode
  after a compressor start. House basics (`house_basics_enabled`) is on, and boost and
  away act only when you ask for them. The `compressor_starts` alarm is on as well. The
  What’s switched on list in Settings lists all of them; `GET api/v1/control/features` shows
  their state.
- The sun day shift is experimental: its simulator evaluation did not pass (a house with
  large sun-facing windows got too warm). `shadow` records what it would do; `on` needs
  `control_dayshift_experimental_ok` as well (the checkbox under the switch in Settings → Heating). In the environment or the options file, set both together, or the service
  refuses the configuration (`dayshift_on_needs_ack`). A client of
  `GET api/v1/control/dayshift` that read `locked` reads `on_available` and
  `experimental` instead.
- The heat-loss estimate of House basics shows no number until about 10 heating days
  (days that qualify, see `GET api/v1/insight/basics`) are in the history; until then the
  page says how many are missing.
- Set the time zone (`control_timezone`, for example `Europe/Amsterdam`) before you use
  the day shift or the quiet windows: both follow the local clock, as do the local days of
  the house basics.
- Details of what changed: [../CHANGELOG.md](../CHANGELOG.md#060---2026-11-28) and
  [notes/house-model-attempt.md](notes/house-model-attempt.md).

After upgrading, check that `GET api/v1/health` shows `live` and `ready` true and that
decisions keep their one-minute cadence on Insights → Why.

## Backup and restore

The audit trail is append-only, with one exception: `auth_refused` rows (refused requests)
keep at most 200 characters of path and reason and are removed after 90 days, once a day.
Every other audit row stays.

Back up the data directory. The two `*.snapshot.db` files are consistent copies made by
the service, so a crash-consistent file-system snapshot or a plain file copy of a running
service is enough. To restore: stop the container, put the directory back (or only the two
snapshots), delete `config.db` and `history.db` with their `-wal`/`-shm` files, start. The
service rebuilds both from the snapshots and logs that it did; the history misses at most
the last 6 hours.

The yearly archive lives in `archive/` in the data directory: one finished
`YYYY-MM.zip` per month (written atomically, safe to copy at any time) and the working
copy `YYYY-MM.db` of the current month, which can be left out of a backup (it is rebuilt
from `history.db`). Plan some 30 MB a month for it, or switch it off in Settings → Data & backup.
While the archive cannot copy (an error, the disk too full) history retention waits for
it, at most 3 days, and the warning `archive_failing` shows; after those 3 days old
history is removed again even if it never reached the archive. A damaged working copy is
moved aside as `YYYY-MM.db.corrupt-<time>` (keep it for a recovery or delete it) and
rebuilt from `history.db` (warning `archive_rebuilt`).

Removal: stop and delete the container, then the data directory if the history is not
needed. In shadow nothing has to be handed back to the pump.
