# ovenbird-mcp

A stdio [MCP](https://modelcontextprotocol.io) server over the ovenbird HTTP API: ask an AI
assistant about your heat pump. Read tools always; boost, away, pause and wood stove only with
`OVENBIRD_MCP_ACTIONS=on`. Configuration, tools and client setup: [docs/mcp.md](../../docs/mcp.md).

```sh
OVENBIRD_URL=http://ovenbird.local:8080 uv run --package ovenbird-mcp ovenbird-mcp
```
