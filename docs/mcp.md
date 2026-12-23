# MCP server

`ovenbird-mcp` lets an AI assistant answer questions about your heat pump: what is it doing
now, why did the setpoint change, how much energy did it use last month. It is a small
[Model Context Protocol](https://modelcontextprotocol.io) server that runs on your computer
(stdio) and talks to a running ovenbird over its [HTTP API](api-v1.md). It holds no state and
no data of its own.

It reads by default. The tools that change something (boost, away, pause, wood stove) exist
only when you switch them on, and they still need an operate key. There are no tools for
the configuration, the pump's settings or anything admin-only.

## Tools

Always available:

| Tool | Answers | API |
| --- | --- | --- |
| `get_status` | mode, room/outside/water temperatures, setpoints, compressor, pump power state, command holds, wood stove, active alarms | `snapshot`, `decisions/latest` |
| `get_latest_decision` | the latest decision and why: reason, setpoint, explanation, intents, commands | `decisions/latest` |
| `get_decisions` | decisions in a time range (newest 50 by default, at most 200) | `decisions` |
| `get_history` | chosen signals over a range with a step (60, 900 or 3600 s), at most 200 points per signal | `history` |
| `get_alarms` | active alarms and the alarm and hold events in a range | `alarms` |
| `get_energy_daily` | electricity, heat, COP, starts and temperatures per day, with totals | `insight/daily` |
| `get_energy_periods` | the same per month, year or heating season, with degree days | `insight/periods` |
| `get_schedule_preview` | the time schedule's coming changes | `control/schedule/preview` |
| `get_boost_away_features` | boost, away and every feature's state | `control/boost`, `control/away`, `control/features` |
| `get_access` | the role this connection has | `auth/me` |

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
| `OVENBIRD_TOKEN` | The assistant's own API key (`ovb_...`, see below): a read key, or an operate key with actions on |
| `OVENBIRD_MCP_ACTIONS` | `on` registers the action tools. Default off |
| `OVENBIRD_MCP_TIMEOUT_S` | Timeout of every request. Default 15 |

Which key: give the assistant **an API key of its own**, made in the app under **Advanced →
Access & API** (purpose "AI assistant (MCP)"; see [API keys](api-v1.md#api-keys)). Make a
**read** key for questions, and an **operate** key only together with
`OVENBIRD_MCP_ACTIONS=on`. A key of its own is the advice also when the service's login is
off: there a key caps the assistant to the key's role (a wrong or revoked key gets 401, never
the open admin), so an assistant steered by untrusted text can do no more than its key
allows, and you can revoke it at any time without touching anything else. Revoking it ends
the assistant's access at once (its next call gets 401). The secret is shown once when you
make the key; store it in the MCP client's configuration right away. `get_access` shows
which role the assistant ended up with.

The environment tokens (`OVENBIRD_READ_TOKEN`, `OVENBIRD_OPERATE_TOKEN` of the service, see
[deploy.md](deploy.md)) still work as `OVENBIRD_TOKEN`, but they are shared with other
clients (the Home Assistant integration) and can only be changed by restarting the service.

The token is sent as `Authorization: Bearer ...` and is never logged or shown in a tool
reply. The server refuses to start when a token would go over plain `http` to a host that is
not on this machine or a private network (loopback, private and link-local addresses,
single-label names and `.local`, `.lan`, `.home.arpa` or `.internal` names). Use `https` for
anything else. Redirects are not followed. A service started with `OVENBIRD_AUTH=off`
(see [deploy](deploy.md#authentication-off-lan-only)) would serve the assistant without a key
as admin (every client on the local network is), which is why the app always makes a key for
it: with the key the assistant gets exactly the key's role. A service without an admin
password that only listens on loopback serves keyless requests with the read role, so actions
need an operate key there.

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
actions, add `--env OVENBIRD_MCP_ACTIONS=on` and use an operate key.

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
missing, wrong, expired or revoked, a `403` that the role is too low (reads need a read key,
actions an operate key), a `429` that the client is locked out and for how long, a timeout or an
unreachable service names the URL. A `409` such as "boost is off" is passed on in the
service's own words.
