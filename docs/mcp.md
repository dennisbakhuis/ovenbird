# MCP server

`ovenbird-mcp` lets an AI assistant answer questions about your heat pump: what is it doing
now, why did the setpoint change, how much energy did it use last month. It is a small
[Model Context Protocol](https://modelcontextprotocol.io) server that runs on your computer
(stdio) and talks to a running ovenbird over its [HTTP API](api-v1.md). It holds no state and
no data of its own.

It reads by default. The tools that change something (boost, away, pause, wood stove) exist
only when you switch them on, and they still need an operate key. There are no tools for
changing the configuration, the pump's settings or anything admin-only; `get_config` only reads
the effective configuration.

The UI lists the same tools and settings under Advanced → Access & API, from
`ui/src/lib/mcp/tools.gen.json`. That file is generated from the server itself (`make
mcp-tools`; `make mcp-tools-check` and CI fail when it is stale), so the list there and the
tables below never drift from what the server registers.

## Tools

Always available:

| Tool | Answers | API |
| --- | --- | --- |
| `get_status` | mode, room/outside/water temperatures, setpoints, compressor, pump power state, command holds, wood stove, active alarms | `snapshot`, `decisions/latest` |
| `get_latest_decision` | the latest decision and why: reason, setpoint, explanation, intents, commands | `decisions/latest` |
| `get_decisions` | decisions in a time range (newest 50 by default, at most 200) | `decisions` |
| `get_history` | chosen signals over a range with a step (60, 900 or 3600 s), at most 200 points per signal | `history` |
| `get_alarms` | active alarms and the alarm and hold events in a range | `alarms` |
| `get_energy_daily` | electricity, heat, COP, starts (all, and without those after a defrost) and temperatures per day, with totals | `insight/daily` |
| `get_energy_periods` | the same per month, year or heating season, with degree days | `insight/periods` |
| `get_schedule_preview` | the time schedule's coming changes | `control/schedule/preview` |
| `get_boost_away_features` | boost, away and every feature's state | `control/boost`, `control/away`, `control/features` |
| `get_access` | the role this connection has | `auth/me` |
| `get_config` | the effective configuration: value, source (env, file, store, preset, default) and default per field, the version and the applied version; without a filter only the fields whose value differs from the default (`changed_only`, the `total` field count and a `hint`), with a `group` or a name `prefix` every field they match; secrets show as `set`/`unset` | `config` (`config/schema` for a group filter) |
| `get_commands` | the command journal in a range (newest 50 by default, at most 200): kind, value, status, attempt, detail, without topic and payload | `commands` |
| `get_runs` | compressor run statistics per day and in total: runs, short runs, median, longest, shortest off time | `insight/runs` |
| `get_weather` | the outside temperature now, measured, filtered and forecast (thinned to 200 points), forecast error | `weather` |
| `get_shadow_divergence` | how far ovenbird's setpoint is from the pump's: summary, per day, the newest 20 episodes | `shadow/divergence` |

Every always-available tool calls an endpoint the read role may use (all `GET`s except the
ten admin-only ones in [api-v1.md](api-v1.md#roles-and-request-rules)); none calls `config/export`,
`config/signals` or other admin endpoints, so a read key is enough.

Only with `OVENBIRD_MCP_ACTIONS=on` (each one tells the assistant that it changes the real
heat pump and must be confirmed with you first):

| Tool | Does | API |
| --- | --- | --- |
| `start_boost` | a temporary room boost | `POST control/boost` |
| `stop_boost` | ends the boost | `DELETE control/boost` |
| `set_away` | an away period until a time | `PUT control/away` |
| `clear_away` | ends away | `DELETE control/away` |
| `pause_control` | switches the controller off (it decides, sends nothing) | `POST control/pause` |
| `resume_control` | switches it on again | `POST control/resume` |
| `set_stove_mode` | starts or ends wood stove mode | `POST control/stove` |

Replies are trimmed for a language model: no raw decision records, no scatter plots, notes
cut to a few hundred characters, history thinned to a point budget.

## Configuration

| Variable | Meaning |
| --- | --- |
| `OVENBIRD_URL` | Required. Where ovenbird runs, e.g. `http://ovenbird.local:8080` |
| `OVENBIRD_TOKEN` | The API key: a read key for questions, an operate key with actions on. Created in Advanced → Access & API |
| `OVENBIRD_MCP_ACTIONS` | `on` registers the action tools. Default off |
| `OVENBIRD_MCP_TIMEOUT_S` | Timeout of every request. Default 15 |

Which key: create one for the assistant in **Advanced → Access & API** (an admin can; the
secret is shown once, so copy it into the assistant's configuration straight away). Use a
**read** key for questions; an **operate** key only together with
`OVENBIRD_MCP_ACTIONS=on`. Give every assistant its own key, so you can revoke one without
touching the others: a revoked or expired key is refused at once. The bearer tokens from
the service's environment (`OVENBIRD_READ_TOKEN`, `OVENBIRD_OPERATE_TOKEN`, see
[deploy.md](deploy.md)) work as well, but cannot be revoked from the UI. `get_access` shows
which role the assistant ended up with (and, with a key, the key's name and expiry).

The key is sent as `Authorization: Bearer ...` on every request whenever it is set, and is
never logged or shown in a tool reply. The server refuses to start when a key would go over plain `http` to a host that is
not on this machine or a private network (loopback, private and link-local addresses,
single-label names and `.local`, `.lan`, `.home.arpa` or `.internal` names). Use `https` for
anything else. Redirects are not followed.

With the login off (`OVENBIRD_AUTH=off`, see
[deploy](deploy.md#authentication-off-lan-only)) a request without a key is served as admin
from the local network. Still give the assistant a key: a presented key always caps the
role, also with the login off, so the assistant can do no more than its key allows (read,
or operate with actions on), whatever text in a sensor name or alarm steers it. A wrong,
expired or revoked key gets `401` there too, never a fallback to admin. A service without
an admin password that only listens on loopback serves keyless requests with the read
role, so actions need an operate key there.

Without `OVENBIRD_TOKEN` the server warns on stderr at start that, against an ovenbird with
its login off, the assistant acts as admin. When `get_access` then reports `via` `open`, its
reply carries a `warning` saying the same, and the server logs it again: create a key in
Advanced → Access & API and set it as `OVENBIRD_TOKEN`.

What the tools return (sensor names, alarm texts, decision notes, Home Assistant entity
names) reaches the assistant as it is. Anyone who can name an entity in Home Assistant or
publish to the broker can put text there, so keep `OVENBIRD_MCP_ACTIONS` off unless you want
the assistant to act, and confirm every action it proposes.

State-changing calls follow the service's request rules: a JSON body, `Content-Type:
application/json` and `X-Ovenbird-Request: 1`, and no `Origin` header, which a non-browser
client never sends.

## Running it

From a checkout:

```sh
OVENBIRD_URL=http://ovenbird.local:8080 OVENBIRD_TOKEN=... \
  uv run --package ovenbird-mcp ovenbird-mcp
```

Without a checkout, straight from the repository:

```sh
uvx --from "git+https://github.com/dennisbakhuis/ovenbird#subdirectory=packages/mcp" ovenbird-mcp
```

### Claude Code

```sh
claude mcp add ovenbird \
  --env OVENBIRD_URL=http://ovenbird.local:8080 \
  --env OVENBIRD_TOKEN=<read key> \
  -- uvx --from "git+https://github.com/dennisbakhuis/ovenbird#subdirectory=packages/mcp" ovenbird-mcp
```

From a checkout, replace the command after `--` with
`uv run --directory /path/to/ovenbird --package ovenbird-mcp ovenbird-mcp`. To allow the
actions, add `--env OVENBIRD_MCP_ACTIONS=on` and use an operate key. Advanced → Access & API
shows this command with your ovenbird's address and the new key filled in.

### Claude Desktop

In `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "ovenbird": {
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/dennisbakhuis/ovenbird#subdirectory=packages/mcp",
        "ovenbird-mcp"
      ],
      "env": {
        "OVENBIRD_URL": "http://ovenbird.local:8080",
        "OVENBIRD_TOKEN": "<read key>"
      }
    }
  }
}
```

## Errors

A failure comes back as a tool error the assistant can read: a `401` says the key is
missing, or wrong, expired or revoked (create a new one in Advanced → Access & API), a `403`
that the key's role is too low (reads need a read key, actions an operate key), a `429` that the client is locked out and for how long, a timeout or an
unreachable service names the URL. A `409` such as "boost is off" is passed on in the
service's own words.
