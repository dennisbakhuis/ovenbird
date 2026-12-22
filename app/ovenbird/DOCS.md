# ovenbird

ovenbird is a standalone heat pump controller. This app runs the same container image that is
used in production, packaged for Home Assistant OS and Supervised installs.

## Status

Pre-alpha. ovenbird starts in **shadow**: it reads the HeishaMon MQTT topics (and optionally
Home Assistant entities), decides every minute and shows what it would send, but publishes
nothing to the heat pump or the broker. Sending stays off unless the deployment enables
commands.

## HeishaMon

With newer HeishaMon firmware, open HeishaMon's Settings, Topic groups, and tick
**Installer settings**, then save. The group is off by default and carries
`Max_Pump_Duty` and `Pump_Flowrate_Mode`; without them ovenbird cannot confirm its
pump-duty commands and the go-live checklist stays incomplete. This only changes what
HeishaMon reports.

## Features

Settings → Features has one switch per feature: weather compensation, room correction,
slow start, minimum run, pump duty, quiet mode (also around a compressor start), wood-stove
mode, sun day shift (experimental; records only unless you accept that and switch it on),
summer switch, boost, away, house basics and the compressor-starts alarm. The House page
shows the heat loss of the house and the heat from the heat pump, from the daily figures;
it needs about 10 heating days before it shows a number. Set the time zone in the control settings for the day shift and the quiet windows.

## Production recommendation

Run ovenbird as a standalone container next to the MQTT broker for production use. A controller
should keep running when Home Assistant restarts, updates or is restored from a backup, and
should not depend on the Supervisor being healthy. The app is a convenience for trying it out
and for read-only monitoring.

## Access

Open ovenbird from the Home Assistant sidebar (ingress). Requests coming through ingress are
trusted and need no login. Nothing else is trusted: the optional direct port (8099, disabled by
default under Network) always requires the admin password. If no admin password is set, the
direct port rejects every request.

## Configuration

| Option | Description |
| --- | --- |
| `mqtt_host`, `mqtt_port` | MQTT broker; default is the Mosquitto app (`core-mosquitto`). |
| `mqtt_username`, `mqtt_password` | Broker credentials; leave empty for an anonymous broker. |
| `mqtt_tls` | Connect with TLS. |
| `heishamon_base` | The HeishaMon `mqtt_topic_base`, default `panasonic_heat_pump`. |
| `ha_entities` | Optional extra Home Assistant entity ids to read. The sensors chosen in ovenbird's settings are read without listing them here. Uses the Supervisor proxy; no token needed. |
| `admin_password` | HTTP Basic password (user `admin`) for the optional direct port. |
| `log_level` | `debug`, `info`, `warning`, `error` or `critical`. |

### Tokens for jobs

`OVENBIRD_READ_TOKEN` (the read-only Bearer token for a job that pulls the data) and
`OVENBIRD_OPERATE_TOKEN` are environment variables only. The app has no option for them: the
Supervisor passes only the options listed above, so the tokens cannot be set here. Use them with
the Docker deployment (see `docs/deploy.md`). A job that must pull data from the app can use the
direct port with the admin password, which grants the admin role, so prefer the Docker
deployment for such a job.

## Data and backups

History is stored in the app's `/data` volume. Backups are hot and never copy the live database
(a copy of a database that is being written can be torn). Instead the app writes a consistent
snapshot, `history.snapshot.db`, every 6 hours (and at start when the last one is older), and
backups contain only that snapshot. After a restore the app rebuilds its history from the
snapshot, so a restored history misses at most the last 6 hours. The snapshot needs about as
much disk space as the history itself.

Every finished month is also frozen into `/data/archive/YYYY-MM.zip` (System → Data, on by
default; some 30 MB a month). Backups include these files; the month still being built is
left out and rebuilt from the history after a restore.

The app starts as root only to give `/data` to its own unprivileged user (uid 10001); the
service itself always runs as that user.
