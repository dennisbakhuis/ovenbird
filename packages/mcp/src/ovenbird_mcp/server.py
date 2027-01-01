"""The MCP server: read tools always, action tools only when switched on."""

import asyncio
import logging
import os
import sys
from importlib.metadata import version
from typing import Annotated, Any, Final, Literal

import httpx2
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from pydantic import Field

from ovenbird_mcp import shape
from ovenbird_mcp.api import OvenbirdApi
from ovenbird_mcp.config import ConfigError, Settings
from ovenbird_mcp.shape import MAX_COMMANDS, MAX_DECISIONS

ACTION_TOOLS: Final = frozenset(
    {
        "start_boost",
        "stop_boost",
        "set_away",
        "clear_away",
        "pause_control",
        "resume_control",
        "set_stove_mode",
    }
)
INSTRUCTIONS: Final = (
    "Reads an ovenbird heat pump controller (a Panasonic Aquarea behind a HeishaMon). "
    "Temperatures are in degrees Celsius, energy in kWh, times are ISO 8601 UTC. "
    "Start with get_status; use get_latest_decision to explain why the setpoint is what it is."
)
CONFIRM = (
    " This changes the real heat pump's behaviour: describe the change and confirm it with "
    "the user before calling. Needs an operate key."
)
OPEN_ACCESS_WARNING: Final = (
    "ovenbird's login is off and no API key is set, so the assistant acts as admin: it "
    "can do anything on this LAN. A key is advised: create one in Advanced → Access & API "
    "and set it as OVENBIRD_TOKEN."
)
NO_KEY_WARNING: Final = (
    "OVENBIRD_TOKEN is not set: against an ovenbird with its login off the assistant acts "
    "as admin. A key is advised: create one in Advanced → Access & API."
)
LOGGER = logging.getLogger("ovenbird_mcp")
READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)
CHANGES = ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=False)
Start = Annotated[str | None, Field(description="ISO 8601 start; default 24 h before the end")]
End = Annotated[str | None, Field(description="ISO 8601 end; default now")]


def build_server(
    settings: Settings, transport: httpx2.AsyncBaseTransport | None = None
) -> MCPServer:
    """Build the MCP server for ``settings``.

    Parameters
    ----------
    settings
        URL, token, action switch and timeout.
    transport
        Optional httpx transport, for tests.

    Returns
    -------
    MCPServer
        A server with the read tools, and the action tools when ``settings.actions``.
    """
    server = MCPServer("ovenbird", instructions=INSTRUCTIONS, version=version("ovenbird-mcp"))
    api = OvenbirdApi(settings, transport)
    register_read_tools(server, api)
    if settings.actions:
        register_action_tools(server, api)
    return server


def register_read_tools(server: MCPServer, api: OvenbirdApi) -> None:
    """Register the tools that only read.

    Parameters
    ----------
    server
        Server to add the tools to.
    api
        Client of the ovenbird API the tools read from.
    """

    @server.tool(annotations=READ_ONLY)
    async def get_status() -> dict[str, Any]:
        """Return the current state of the heat pump and controller.

        Mode (auto, shadow, paused), room, outside and water temperatures, the setpoints,
        compressor, pump power state, command holds, wood stove and active alarms.
        """
        snapshot, latest = await asyncio.gather(api.get("snapshot"), api.get("decisions/latest"))
        return shape.status(snapshot, latest)

    @server.tool(annotations=READ_ONLY)
    async def get_latest_decision() -> dict[str, Any]:
        """Return the latest decision and why: reason, setpoint, note, commands."""
        return shape.latest_decision(await api.get("decisions/latest"))

    @server.tool(annotations=READ_ONLY)
    async def get_decisions(
        start: Start = None,
        end: End = None,
        limit: Annotated[int, Field(ge=1, description="Newest entries to keep (max 200)")] = 50,
    ) -> dict[str, Any]:
        """Return controller decisions (one per minute) in a time range, oldest first, compact."""
        reply = await api.get(
            "decisions", **{"from": start, "to": end, "limit": min(limit, MAX_DECISIONS)}
        )
        return shape.decisions(reply)

    @server.tool(annotations=READ_ONLY)
    async def get_history(
        signals: Annotated[
            list[str],
            Field(
                min_length=1,
                max_length=12,
                description=(
                    "Signal ids, e.g. main/Outside_Temp, main/Main_Outlet_Temp, "
                    "main/Z1_Water_Target_Temp, main/Compressor_Freq, main/Heat_Power_Production, "
                    "main/Heat_Power_Consumption, ha/<entity_id>"
                ),
            ),
        ],
        start: Start = None,
        end: End = None,
        step: Annotated[
            Literal[60, 900, 3600] | None,
            Field(description="Seconds per point; default lets ovenbird pick for the range"),
        ] = None,
    ) -> dict[str, Any]:
        """Return chosen signals over a range, averaged per step, at most 200 points each.

        Parameters
        ----------
        signals
            Signal ids to fetch.
        start
            ISO 8601 start.
        end
            ISO 8601 end.
        step
            Seconds per point.
        """
        reply = await api.get(
            "history", signals=",".join(signals), step=step, **{"from": start, "to": end}
        )
        return shape.history(reply)

    @server.tool(annotations=READ_ONLY)
    async def get_alarms(
        start: Start = None,
        end: End = None,
        limit: Annotated[int, Field(ge=1, le=500, description="Newest events")] = 50,
    ) -> dict[str, Any]:
        """Return active alarms plus the alarm and hold events in a time range."""
        reply = await api.get("alarms", **{"from": start, "to": end, "limit": limit})
        return shape.alarms(reply)

    @server.tool(annotations=READ_ONLY)
    async def get_energy_daily(
        days: Annotated[int, Field(ge=1, le=90, description="Local days, today last")] = 7,
    ) -> dict[str, Any]:
        """Return energy per day: electricity, heat, COP, starts, defrosts, temperatures."""
        return shape.energy_daily(await api.get("insight/daily", days=days))

    @server.tool(annotations=READ_ONLY)
    async def get_energy_periods(
        by: Annotated[Literal["month", "year", "season"], Field(description="Grouping")] = "month",
    ) -> dict[str, Any]:
        """Return energy, COP, degree days and starts per month, year or heating season."""
        return shape.energy_periods(await api.get("insight/periods", by=by))

    @server.tool(annotations=READ_ONLY)
    async def get_schedule_preview(
        days: Annotated[int, Field(ge=1, le=14, description="Days ahead")] = 7,
    ) -> dict[str, Any]:
        """Return the time schedule's coming changes (room setbacks, power on/off), up to 40."""
        return shape.schedule(await api.get("control/schedule/preview", days=days))

    @server.tool(annotations=READ_ONLY)
    async def get_house_curve() -> dict[str, Any]:
        """Return the learned house curve: status, approved and candidate parameters, now.

        The heat loss (W per K), free heat, sun and floor figures, the cycling lift, which
        figures are still generic starting values (priors), the water temperature at a few
        outside temperatures, the parts of the curve now and the last 7 days' backtest.
        """
        return shape.house_curve(await api.get("insight/house-curve"))

    @server.tool(annotations=READ_ONLY)
    async def get_boost_away_features() -> dict[str, Any]:
        """Return the state of boost, away and every controller feature (off, shadow, on)."""
        boost, away, features = await asyncio.gather(
            api.get("control/boost"), api.get("control/away"), api.get("control/features")
        )
        return shape.boost_away_features(boost, away, features)

    @server.tool(annotations=READ_ONLY)
    async def get_config(
        group: Annotated[
            str | None, Field(description="Only the fields of this settings group, e.g. control")
        ] = None,
        prefix: Annotated[
            str | None, Field(description="Only the fields whose name starts with this text")
        ] = None,
    ) -> dict[str, Any]:
        """Return the effective configuration: value, source and default per field.

        ``source`` is env, file, store, preset or default; ``default`` is left out when it
        equals the value. Secrets show as set or unset. Without a filter only the fields
        that differ from their default come back (the full configuration is large); a
        group or a name prefix gives every field it matches.

        Parameters
        ----------
        group
            Settings group to keep.
        prefix
            Field-name prefix to keep.
        """
        if group:
            reply, schema = await asyncio.gather(api.get("config"), api.get("config/schema"))
            groups = {name: item.get("group") for name, item in schema.get("fields", {}).items()}
            return shape.config(reply, groups, group=group, prefix=prefix)
        return shape.config(await api.get("config"), prefix=prefix)

    @server.tool(annotations=READ_ONLY)
    async def get_commands(
        start: Start = None,
        end: End = None,
        limit: Annotated[int, Field(ge=1, description="Newest entries to keep (max 200)")] = 50,
    ) -> dict[str, Any]:
        """Return the command journal in a time range: what was sent to the pump and its outcome."""
        reply = await api.get(
            "commands", **{"from": start, "to": end, "limit": min(limit, MAX_COMMANDS)}
        )
        return shape.commands(reply)

    @server.tool(annotations=READ_ONLY)
    async def get_runs(
        days: Annotated[int, Field(ge=1, le=90, description="Local days, today last")] = 7,
    ) -> dict[str, Any]:
        """Return compressor run statistics: runs, short runs, median, longest, shortest off."""
        return shape.runs(await api.get("insight/runs", days=days))

    @server.tool(annotations=READ_ONLY)
    async def get_weather(
        back_h: Annotated[int, Field(ge=0, le=168, description="Hours back")] = 24,
        ahead_h: Annotated[int, Field(ge=0, le=72, description="Hours ahead")] = 48,
    ) -> dict[str, Any]:
        """Return the outside temperature now, measured, filtered, forecast and forecast error."""
        return shape.weather(await api.get("weather", back_h=back_h, ahead_h=ahead_h))

    @server.tool(annotations=READ_ONLY)
    async def get_shadow_divergence(
        start: Start = None,
        end: End = None,
        threshold_k: Annotated[
            float | None, Field(gt=0, description="Episode threshold in kelvin; default 1.0")
        ] = None,
    ) -> dict[str, Any]:
        """Return how far ovenbird's setpoint differs from the pump's: summary, days, episodes.

        Parameters
        ----------
        start
            ISO 8601 start.
        end
            ISO 8601 end.
        threshold_k
            Difference in kelvin from which a minute counts as diverging.
        """
        reply = await api.get(
            "shadow/divergence", threshold_k=threshold_k, **{"from": start, "to": end}
        )
        return shape.shadow_divergence(reply)

    @server.tool(annotations=READ_ONLY)
    async def get_access() -> dict[str, Any]:
        """Return the role (read, operate, admin), how it was granted and whether login is on.

        With an API key it also names the key (name, role, expiry).
        """
        reply = await api.get("auth/me")
        access = {key: reply.get(key) for key in ("role", "via", "admin_configured", "auth")}
        if isinstance(reply.get("key"), dict):
            access["key"] = reply["key"]
        if reply.get("via") == "open":
            LOGGER.warning(OPEN_ACCESS_WARNING)
            access["warning"] = OPEN_ACCESS_WARNING
        return access


def register_action_tools(server: MCPServer, api: OvenbirdApi) -> None:
    """Register the tools that change the controller; they need the operate role."""

    @server.tool(annotations=CHANGES, description="Start a temporary room boost." + CONFIRM)
    async def start_boost(
        offset_k: Annotated[
            float | None, Field(description="Kelvin from comfort, -3 to 2, not 0")
        ] = None,
        target_c: Annotated[float | None, Field(description="Room target in °C instead")] = None,
        duration_s: Annotated[
            int | None, Field(ge=900, le=43200, description="Seconds, 900 to 43200")
        ] = None,
    ) -> dict[str, Any]:
        """Start a boost; the service applies its defaults for omitted values."""
        body = {
            key: value
            for key, value in {
                "offset_k": offset_k,
                "target_c": target_c,
                "duration_s": duration_s,
            }.items()
            if value is not None
        }
        reply = await api.send("POST", "control/boost", body)
        return shape.action_result(reply, reply.get("boost"))

    @server.tool(annotations=CHANGES, description="End the running boost now." + CONFIRM)
    async def stop_boost() -> dict[str, Any]:
        """End the boost."""
        reply = await api.send("DELETE", "control/boost")
        return shape.action_result(reply, reply.get("boost"))

    @server.tool(annotations=CHANGES, description="Set an away period until a time." + CONFIRM)
    async def set_away(
        until: Annotated[str, Field(description="ISO 8601 time the household is back")],
        target_c: Annotated[float | None, Field(description="Away room target, 10 to 20")] = None,
        comfort_lead_s: Annotated[
            int | None, Field(ge=0, le=86400, description="Seconds of warm-up before return")
        ] = None,
    ) -> dict[str, Any]:
        """Set away until a time."""
        body: dict[str, Any] = {"until": until}
        if target_c is not None:
            body["target_c"] = target_c
        if comfort_lead_s is not None:
            body["comfort_lead_s"] = comfort_lead_s
        reply = await api.send("PUT", "control/away", body)
        return shape.action_result(reply, reply.get("away"))

    @server.tool(annotations=CHANGES, description="End the away period now." + CONFIRM)
    async def clear_away() -> dict[str, Any]:
        """End away."""
        reply = await api.send("DELETE", "control/away")
        return shape.action_result(reply, reply.get("away"))

    @server.tool(
        annotations=CHANGES,
        description="Switch the controller off (paused: it decides but sends nothing)." + CONFIRM,
    )
    async def pause_control(
        reason: Annotated[str | None, Field(max_length=200, description="Why")] = None,
    ) -> dict[str, Any]:
        """Pause the controller."""
        reply = await api.send("POST", "control/pause", {"reason": reason} if reason else None)
        return shape.action_result(reply, reply.get("mode"))

    @server.tool(
        annotations=CHANGES, description="Switch the controller on again (resume)." + CONFIRM
    )
    async def resume_control() -> dict[str, Any]:
        """Resume the controller."""
        reply = await api.send("POST", "control/resume")
        return shape.action_result(reply, reply.get("mode"))

    @server.tool(annotations=CHANGES, description="Start or end wood stove mode." + CONFIRM)
    async def set_stove_mode(
        on: Annotated[bool, Field(description="True to start, false to end")],
        until: Annotated[str | None, Field(description="ISO 8601 end, at most 24 h ahead")] = None,
    ) -> dict[str, Any]:
        """Start or end wood stove mode."""
        body: dict[str, Any] = {"on": on}
        if until is not None:
            body["until"] = until
        reply = await api.send("POST", "control/stove", body)
        stove = reply.get("stove") or {}
        keys = ("enabled", "active", "source", "trigger", "since")
        return shape.action_result(reply, {key: stove.get(key) for key in keys})


def warn_without_key(settings: Settings) -> None:
    """Log that a start without a key runs as admin against an ovenbird with its login off."""
    if settings.token is None:
        LOGGER.warning(NO_KEY_WARNING)


def main() -> None:
    """Run the server over stdio with the settings from the environment."""
    try:
        settings = Settings.from_env(os.environ)
    except ConfigError as exc:
        sys.exit(f"ovenbird-mcp: {exc}")
    logging.basicConfig(stream=sys.stderr, format="ovenbird-mcp: %(message)s")
    warn_without_key(settings)
    build_server(settings).run("stdio")
