# docs

Index of the project documentation.

## Living documents

| File | Content |
| --- | --- |
| [architecture.md](architecture.md) | Package map, feature map per layer, how to add a feature, safety nets |
| [design.md](design.md) | The approved design and phase plan |
| [control-interface.md](control-interface.md) | The interface between the control algorithm and the service |
| [api-v1.md](api-v1.md) | HTTP and WebSocket API contract |
| [mcp.md](mcp.md) | The MCP server: ask an AI assistant about the heat pump, read-only by default |
| [data-export.md](data-export.md) | What is recorded and the contract of a daily pull into the Datalake |
| [room-sensors.md](room-sensors.md) | Room sensors as ovenbird's room input: the Sonoff SNZB-02D, its reporting and firmware |
| [deploy.md](deploy.md) | Running the container: image, environment, secrets, data, shadow first, upgrade, backup |
| [upgrading-0.9.md](upgrading-0.9.md) | What changes for an installation that upgrades to 0.9 |
| [decisions/](decisions/README.md) | One short file per owner decision |
| [brand/](brand/README.md) | Brand assets and the wordmark build script |

Other places:

- [../ui/README.md](../ui/README.md): UI primitives, tokens and guard tests
- [../dev/README.md](../dev/README.md): the simulated dev stack
- [../capture/README.md](../capture/README.md): recorder and replayer
- `../packages/*/README.md`: one README per Python package
- [../CHANGELOG.md](../CHANGELOG.md), [../CONTRIBUTING.md](../CONTRIBUTING.md)
