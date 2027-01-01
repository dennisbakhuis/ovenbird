"""The read tools: the request each one makes and how it trims the reply."""

import json
import logging
from urllib.parse import parse_qs

import pytest
from canned import (
    ALARMS,
    AWAY,
    BOOST,
    COMMANDS,
    CONFIG,
    CONFIG_SCHEMA,
    DAILY,
    DIVERGENCE,
    FEATURES,
    HOUSE_CURVE,
    LATEST,
    ME,
    PERIODS,
    RUNS,
    SCHEDULE,
    SNAPSHOT,
    WEATHER,
    decisions,
    history,
)
from fakes import FakeApi, connected, error_text, payload

from ovenbird_mcp.config import Settings
from ovenbird_mcp.server import warn_without_key

EXPECTED_READ_TOOLS = {
    "get_status",
    "get_latest_decision",
    "get_decisions",
    "get_history",
    "get_alarms",
    "get_energy_daily",
    "get_energy_periods",
    "get_schedule_preview",
    "get_boost_away_features",
    "get_house_curve",
    "get_access",
    "get_config",
    "get_commands",
    "get_runs",
    "get_weather",
    "get_shadow_divergence",
}


def query(api: FakeApi) -> dict[str, list[str]]:
    """Return the query of the last request."""
    return parse_qs(api.last().url.query.decode())


async def test_read_tools_are_listed() -> None:
    """Every read tool is registered, each with a description."""
    async with connected(FakeApi()) as client:
        tools = (await client.list_tools()).tools
    assert {tool.name for tool in tools} == EXPECTED_READ_TOOLS
    assert all(tool.description for tool in tools)


async def test_status_combines_snapshot_and_control() -> None:
    """The status holds the readings, the power state, holds and active alarms."""
    api = FakeApi({"GET snapshot": (200, SNAPSHOT), "GET decisions/latest": (200, LATEST)})
    async with connected(api) as client:
        data = payload(await client.call_tool("get_status", {}))
    assert data["mode"] == "auto"
    assert data["paused"] is False
    assert data["pump_power"] == "on"
    assert data["temperatures_c"] == {
        "room": 21.9,
        "outside": 3,
        "water_outlet": 33.5,
        "water_inlet": 29.0,
    }
    assert data["setpoint_c"] == {"ovenbird": 31, "pump": 31}
    assert data["compressor"] == {"running": True, "frequency_hz": 41}
    assert data["holds"] == {"reason": "foreign writer", "until": "2026-01-14T19:00:00Z"}
    assert data["alarms"] == [
        {
            "code": "foreign_writer",
            "severity": "warning",
            "message": "someone else changed the setpoint",
            "since": "2026-01-14T17:00:00Z",
        }
    ]
    assert data["stove"] == {"active": True, "source": "auto"}
    assert data["stale_signals"] == ["main/Heating_Mode"]
    assert "ha/sensor.big" not in json.dumps(data)
    assert {r.url.path for r in api.requests} == {"/api/v1/snapshot", "/api/v1/decisions/latest"}


async def test_status_without_decision_or_control_loop() -> None:
    """A service without a decision yet still answers."""
    api = FakeApi(
        {
            "GET snapshot": (200, SNAPSHOT),
            "GET decisions/latest": (200, {"decision": None, "control": None}),
        }
    )
    async with connected(api) as client:
        data = payload(await client.call_tool("get_status", {}))
    assert data["mode"] is None
    assert data["alarms"] == []
    assert data["setpoint_c"]["ovenbird"] is None


async def test_latest_decision_is_trimmed() -> None:
    """The decision drops the record, caps the note and keeps the why."""
    api = FakeApi({"GET decisions/latest": (200, LATEST)})
    async with connected(api) as client:
        data = payload(await client.call_tool("get_latest_decision", {}))
    assert data["reason"] == "room_feedback"
    assert data["setpoint"] == 31
    assert data["ladder"] == "schedule_curve_feedback"
    assert len(data["note"]) <= 600
    assert data["intents"] == [
        {
            "kind": "water_setpoint",
            "intent": 31,
            "actual": 30,
            "action": "send",
            "reason": "pump reports 30",
        }
    ]
    assert data["commands"] == [
        {
            "at": "2026-01-14T18:00:01Z",
            "kind": "water_setpoint",
            "value": 31,
            "status": "queued",
        }
    ]
    assert "record" not in data
    assert "inputs_used" not in json.dumps(data)


async def test_latest_decision_none_yet() -> None:
    """Before the first tick the tool says so."""
    api = FakeApi({"GET decisions/latest": (200, {"decision": None, "control": None})})
    async with connected(api) as client:
        data = payload(await client.call_tool("get_latest_decision", {}))
    assert data == {"decision": None}


async def test_decisions_range_limit_and_trim() -> None:
    """The range and limit are passed on; entries are compact and capped."""
    api = FakeApi({"GET decisions": (200, decisions(300))})
    async with connected(api) as client:
        data = payload(
            await client.call_tool(
                "get_decisions",
                {"start": "2026-01-14T00:00:00Z", "end": "2026-01-15T00:00:00Z", "limit": 400},
            )
        )
    sent = query(api)
    assert sent["from"] == ["2026-01-14T00:00:00Z"]
    assert sent["to"] == ["2026-01-15T00:00:00Z"]
    assert sent["limit"] == ["200"]
    assert data["count"] == 200
    assert set(data["decisions"][0]) == {"at", "mode", "ladder", "reason", "setpoint", "note"}
    assert len(data["decisions"][0]["note"]) <= 200


async def test_decisions_default_limit() -> None:
    """Without arguments the newest 50 are asked for."""
    api = FakeApi({"GET decisions": (200, decisions(3))})
    async with connected(api) as client:
        await client.call_tool("get_decisions", {})
    assert query(api) == {"limit": ["50"]}


async def test_history_request_and_downsampling() -> None:
    """Signals, range and step are passed; long series are thinned to a point budget."""
    api = FakeApi({"GET history": (200, history(1000))})
    async with connected(api) as client:
        data = payload(
            await client.call_tool(
                "get_history",
                {
                    "signals": ["main/Outside_Temp", "main/Nope"],
                    "start": "2026-01-01T00:00:00Z",
                    "end": "2026-01-10T00:00:00Z",
                    "step": 900,
                },
            )
        )
    sent = query(api)
    assert sent["signals"] == ["main/Outside_Temp,main/Nope"]
    assert sent["step"] == ["900"]
    series = data["series"]["main/Outside_Temp"]
    assert series["unit"] == "°C"
    assert len(series["points"]) <= 200
    assert series["points"][0] == ["t0", 0.0]
    assert series["points"][-1] == ["t999", 999.0]
    assert series["downsampled_from"] == 1000
    assert data["series"]["main/Nope"]["points"] == []
    assert "downsampled_from" not in data["series"]["main/Nope"]


async def test_history_default_step_is_left_to_the_api() -> None:
    """Without a step the API picks one within its own point budget."""
    api = FakeApi({"GET history": (200, history(5))})
    async with connected(api) as client:
        data = payload(await client.call_tool("get_history", {"signals": ["main/Outside_Temp"]}))
    assert "step" not in query(api)
    assert "downsampled_from" not in data["series"]["main/Outside_Temp"]


async def test_history_refuses_raw_step_and_too_many_signals() -> None:
    """Raw steps and long signal lists are refused before any request is made."""
    api = FakeApi({"GET history": (200, history(5))})
    async with connected(api) as client:
        raw = await client.call_tool("get_history", {"signals": ["a"], "step": 0})
        many = await client.call_tool("get_history", {"signals": [f"s{i}" for i in range(20)]})
        none = await client.call_tool("get_history", {"signals": []})
    assert raw.is_error
    assert many.is_error
    assert none.is_error
    assert api.requests == []


async def test_alarms_active_and_events() -> None:
    """Active alarms and events come without their detail blobs."""
    api = FakeApi({"GET alarms": (200, ALARMS)})
    async with connected(api) as client:
        data = payload(
            await client.call_tool("get_alarms", {"start": "2026-01-14T00:00:00Z", "limit": 10})
        )
    sent = query(api)
    assert sent["from"] == ["2026-01-14T00:00:00Z"]
    assert sent["limit"] == ["10"]
    assert data["active"] == [
        {"code": "low_flow", "severity": "critical", "message": "m", "since": "s"}
    ]
    assert data["events"] == [
        {
            "at": "2026-01-14T10:00:00Z",
            "code": "low_flow",
            "severity": "critical",
            "event": "raised",
            "message": "Pump_Flow 3.0",
        }
    ]


async def test_energy_daily_is_compact_with_totals() -> None:
    """Days keep the energy figures; totals cover the completed days with data."""
    api = FakeApi({"GET insight/daily": (200, DAILY)})
    async with connected(api) as client:
        data = payload(await client.call_tool("get_energy_daily", {"days": 14}))
    assert query(api) == {"days": ["14"]}
    assert data["timezone"] == "Europe/Amsterdam"
    first = data["days"][0]
    assert first["date"] == "2026-01-14"
    assert first["cop"] == 4.08
    assert first["electric_kwh"] == 9.6
    assert "from" not in first
    assert "run_s" not in first
    assert data["days"][1]["partial"] is True
    assert data["totals"] == {
        "days": 1,
        "electric_kwh": 9.6,
        "heat_kwh": 39.2,
        "cop": 4.08,
    }


async def test_energy_periods_drop_scatter_and_cap_rows() -> None:
    """Periods keep the energy figures; points, curves and archive are dropped."""
    api = FakeApi({"GET insight/periods": (200, PERIODS)})
    async with connected(api) as client:
        data = payload(await client.call_tool("get_energy_periods", {"by": "month"}))
    assert query(api) == {"by": ["month"]}
    assert len(data["periods"]) == 12
    assert data["periods"][0]["cop"] == 4.0
    assert data["periods"][0]["hdd"] == 300.0
    assert "points" not in data
    assert "curves" not in data
    assert "archive" not in data


async def test_energy_periods_rejects_unknown_grouping() -> None:
    """Only month, year and season are valid groupings."""
    api = FakeApi({"GET insight/periods": (200, PERIODS)})
    async with connected(api) as client:
        result = await client.call_tool("get_energy_periods", {"by": "week"})
    assert result.is_error
    assert api.requests == []


async def test_schedule_preview_caps_changes() -> None:
    """The days are passed on and a long list of changes is cut with a count."""
    api = FakeApi({"GET control/schedule/preview": (200, SCHEDULE)})
    async with connected(api) as client:
        data = payload(await client.call_tool("get_schedule_preview", {"days": 3}))
    assert query(api) == {"days": ["3"]}
    assert len(data["changes"]) == 40
    assert data["total_changes"] == 80
    assert data["changes"][0] == {
        "at": "2026-12-14T22:00:00Z",
        "local": "23:00",
        "slot": "room",
        "action": "room_setback",
        "target_c": 19.0,
        "value": None,
        "conditional": False,
    }


async def test_boost_away_features() -> None:
    """Boost, away and the feature states come in one answer."""
    api = FakeApi(
        {
            "GET control/boost": (200, BOOST),
            "GET control/away": (200, AWAY),
            "GET control/features": (200, FEATURES),
        }
    )
    async with connected(api) as client:
        data = payload(await client.call_tool("get_boost_away_features", {}))
    assert data["boost"]["active"] is True
    assert data["boost"]["remaining_s"] == 5400.0
    assert data["boost"]["until"] == "2026-01-14T19:00:00Z"
    assert data["away"]["active"] is False
    assert data["features"] == {"boost": "active_now", "dayshift": "shadow"}
    assert data["mode"] == "auto"


async def test_boost_away_features_report_a_missing_control_loop() -> None:
    """A 409 (no control loop) becomes a tool error with the service's own words."""
    gone = (409, {"detail": "no control loop"})
    api = FakeApi(
        {"GET control/boost": gone, "GET control/away": gone, "GET control/features": gone}
    )
    async with connected(api) as client:
        result = await client.call_tool("get_boost_away_features", {})
    assert result.is_error
    assert "no control loop" in error_text(result)


async def test_access_reports_the_role() -> None:
    """auth/me is passed on as role, how it was granted and whether admin exists."""
    api = FakeApi({"GET auth/me": (200, ME)})
    async with connected(api) as client:
        data = payload(await client.call_tool("get_access", {}))
    assert data == {"role": "read", "via": "token", "admin_configured": True, "auth": "on"}


async def test_token_is_sent_as_bearer_on_every_request() -> None:
    """Every request carries the bearer token; with no token there is no header."""
    api = FakeApi({"GET auth/me": (200, ME)})
    async with connected(api, token="t" * 40) as client:
        await client.call_tool("get_access", {})
    assert api.last().headers["authorization"] == "Bearer " + "t" * 40
    api = FakeApi({"GET auth/me": (200, ME)})
    async with connected(api) as client:
        await client.call_tool("get_access", {})
    assert "authorization" not in api.last().headers


async def test_the_key_is_sent_when_login_is_off() -> None:
    """With ovenbird's login off a configured key is still sent, so it caps the role."""
    open_me = {"role": "read", "via": "token", "admin_configured": True, "auth": "off"}
    api = FakeApi(
        {
            "GET auth/me": (200, open_me),
            "GET snapshot": (200, SNAPSHOT),
            "GET decisions/latest": (200, LATEST),
        }
    )
    async with connected(api, token="k" * 40) as client:
        access = payload(await client.call_tool("get_access", {}))
        await client.call_tool("get_status", {})
    assert access["auth"] == "off"
    assert access["role"] == "read"
    assert api.requests
    assert all(r.headers["authorization"] == "Bearer " + "k" * 40 for r in api.requests)


async def test_get_access_names_the_key() -> None:
    """A key caller's ``key`` object from auth/me is passed on."""
    key = {"name": "claude desktop", "role": "read", "expires_at": None}
    api = FakeApi({"GET auth/me": (200, {**ME, "via": "key", "key": key})})
    async with connected(api, token="k" * 40) as client:
        data = payload(await client.call_tool("get_access", {}))
    assert data["key"] == key


async def test_requests_do_not_follow_redirects() -> None:
    """A redirect is an error, so the token never travels to another host."""
    api = FakeApi({"GET auth/me": (302, {})})
    async with connected(api, token="t" * 40) as client:
        result = await client.call_tool("get_access", {})
    assert result.is_error


async def test_get_access_warns_when_the_assistant_is_admin(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Without a key against a login-off ovenbird the answer and the log say: admin, add a key."""
    open_me = {"role": "admin", "via": "open", "admin_configured": True, "auth": "off"}
    api = FakeApi({"GET auth/me": (200, open_me)})
    with caplog.at_level(logging.WARNING, logger="ovenbird_mcp"):
        async with connected(api) as client:
            data = payload(await client.call_tool("get_access", {}))
    assert data["via"] == "open"
    assert "admin" in data["warning"]
    assert "Advanced → Access & API" in data["warning"]
    assert any("Access & API" in record.getMessage() for record in caplog.records)


async def test_get_access_has_no_warning_with_a_key() -> None:
    """A key caller gets no warning."""
    api = FakeApi({"GET auth/me": (200, {**ME, "via": "key"})})
    async with connected(api, token="k" * 40) as client:
        data = payload(await client.call_tool("get_access", {}))
    assert "warning" not in data


def test_a_start_without_a_key_warns(caplog: pytest.LogCaptureFixture) -> None:
    """Starting without OVENBIRD_TOKEN warns that a login-off ovenbird makes it admin."""
    with caplog.at_level(logging.WARNING, logger="ovenbird_mcp"):
        warn_without_key(Settings(url="http://ovenbird.local:8080"))
    assert any("Access & API" in record.getMessage() for record in caplog.records)
    caplog.clear()
    with caplog.at_level(logging.WARNING, logger="ovenbird_mcp"):
        warn_without_key(Settings(url="http://ovenbird.local:8080", token="k" * 40))
    assert not caplog.records


async def test_server_info_carries_the_package_version() -> None:
    """The initialize answer names the installed ovenbird-mcp version."""
    from importlib.metadata import version

    async with connected(FakeApi()) as client:
        info = client.server_info
        assert info is not None
        assert info.version == version("ovenbird-mcp")
        assert info.version != ""


async def test_house_curve_keeps_parameters_and_drops_the_daily_points() -> None:
    """The house curve keeps status, parameters and a few curve points, not the daily data."""
    api = FakeApi({"GET insight/house-curve": (200, HOUSE_CURVE)})
    async with connected(api) as client:
        data = payload(await client.call_tool("get_house_curve", {}))
    assert api.last().url.path.endswith("/insight/house-curve")
    assert data["status"] == "candidate"
    assert data["active"] is None
    assert data["candidate"]["h_w_per_k"] == 350.0
    assert data["candidate"]["priors"] == ["c_cycle", "q_full"]
    assert data["candidate"]["credible"] is True
    assert "bands" not in data["candidate"]
    assert [row["outside_c"] for row in data["curve_c"]] == [-10.0, -5.0, 0.0, 5.0, 10.0, 15.0]
    assert data["curve_c"][0] == {
        "outside_c": -10.0,
        "configured": 40.0,
        "active": None,
        "candidate": 40.5,
    }
    assert data["measured_outside_range_c"] == [1.0, 16.0]
    assert "loss" not in data
    assert "floor" not in data
    assert data["backtest"][0]["error_k"] == 0.1


async def test_energy_daily_carries_the_starts_without_defrost() -> None:
    """Each day names the starts that do not follow a defrost next to all starts."""
    api = FakeApi({"GET insight/daily": (200, DAILY)})
    async with connected(api) as client:
        data = payload(await client.call_tool("get_energy_daily", {"days": 2}))
    assert data["days"][0]["compressor_starts"] == 4
    assert data["days"][0]["thermostatic_starts"] == 2
    assert data["days"][1]["thermostatic_starts"] is None


async def test_config_keeps_value_source_and_default_and_filters_by_prefix() -> None:
    """The configuration drops stored and locked, hides a default equal to the value."""
    api = FakeApi({"GET config": (200, CONFIG)})
    async with connected(api) as client:
        data = payload(await client.call_tool("get_config", {"prefix": "control_"}))
    assert data["version"] == 12
    assert data["applied_version"] == 11
    assert data["count"] == 2
    assert data["fields"] == {
        "control_comfort_c": {"value": 21.5, "source": "store", "default": 21.0},
        "control_dwell_s": {"value": 300, "source": "default"},
    }
    assert "changed_only" not in data
    assert "hint" not in data
    assert [r.url.path for r in api.requests] == ["/api/v1/config"]


async def test_config_without_a_filter_keeps_only_the_changed_fields() -> None:
    """Unfiltered, only fields that differ from their default, with a hint to the full list."""
    api = FakeApi({"GET config": (200, CONFIG)})
    async with connected(api) as client:
        data = payload(await client.call_tool("get_config", {}))
    assert data["version"] == 12
    assert data["applied_version"] == 11
    assert data["mode"] == {"configured": "auto", "effective": "auto", "paused": False}
    assert data["changed_only"] is True
    assert data["total"] == 4
    assert data["count"] == 2
    assert data["fields"] == {
        "control_comfort_c": {"value": 21.5, "source": "store", "default": 21.0},
        "mqtt_password": {"value": "set", "source": "env", "default": None},
    }
    assert "group" in data["hint"]
    assert "prefix" in data["hint"]
    assert [r.url.path for r in api.requests] == ["/api/v1/config"]


async def test_config_filters_by_group_through_the_schema() -> None:
    """A group filter reads the schema for the group of each field."""
    api = FakeApi({"GET config": (200, CONFIG), "GET config/schema": (200, CONFIG_SCHEMA)})
    async with connected(api) as client:
        data = payload(await client.call_tool("get_config", {"group": "history"}))
        unknown = payload(await client.call_tool("get_config", {"group": "nope"}))
    assert list(data["fields"]) == ["history_1m_days"]
    assert unknown["count"] == 0
    assert unknown["groups"] == ["control", "history", "mqtt"]
    paths = {r.url.path for r in api.requests}
    assert paths == {"/api/v1/config", "/api/v1/config/schema"}
    assert "/api/v1/config/export" not in paths


async def test_config_shows_secrets_only_as_set() -> None:
    """A secret field reaches the assistant as the word set, never a value."""
    api = FakeApi({"GET config": (200, CONFIG)})
    async with connected(api) as client:
        data = payload(await client.call_tool("get_config", {"prefix": "mqtt_"}))
    assert data["fields"]["mqtt_password"]["value"] == "set"


async def test_commands_drop_topic_and_payload_and_cap_the_count() -> None:
    """The journal keeps the newest 200, without topic and payload, with a capped detail."""
    api = FakeApi({"GET commands": (200, COMMANDS)})
    async with connected(api) as client:
        data = payload(
            await client.call_tool("get_commands", {"start": "2026-01-14T00:00:00Z", "limit": 999})
        )
    assert data["count"] == 200
    assert set(data["commands"][0]) == {"at", "kind", "value", "status", "attempt", "detail"}
    assert len(data["commands"][0]["detail"]) <= 200
    assert query(api)["limit"] == ["200"]
    assert query(api)["from"] == ["2026-01-14T00:00:00Z"]


async def test_runs_drop_the_histograms() -> None:
    """Run statistics keep the counts and lengths of the total and each day."""
    api = FakeApi({"GET insight/runs": (200, RUNS)})
    async with connected(api) as client:
        data = payload(await client.call_tool("get_runs", {"days": 14}))
    assert query(api)["days"] == ["14"]
    assert data["total"]["short_runs"] == 6
    assert "histogram" not in data["total"]
    assert data["days"][0]["median_min"] == 48.0
    assert "histogram" not in data["days"][0]


async def test_weather_thins_series_and_drops_the_past_forecast() -> None:
    """The weather keeps now and the error, thins long series and leaves the past forecast."""
    api = FakeApi({"GET weather": (200, WEATHER)})
    async with connected(api) as client:
        data = payload(await client.call_tool("get_weather", {"back_h": 48, "ahead_h": 12}))
    assert query(api)["back_h"] == ["48"]
    assert query(api)["ahead_h"] == ["12"]
    assert data["now"]["forecast_c"] == 1.4
    assert len(data["measured"]["points"]) == 200
    assert data["measured"]["downsampled_from"] == 500
    assert "forecast_past" not in data


async def test_weather_off_gives_the_short_answer() -> None:
    """A disabled forecast returns the service's reason only."""
    off = {"enabled": False, "provider": "open-meteo", "reason": "weather_enabled is off"}
    api = FakeApi({"GET weather": (200, off)})
    async with connected(api) as client:
        data = payload(await client.call_tool("get_weather", {}))
    assert data["enabled"] is False
    assert data["reason"] == "weather_enabled is off"
    assert "measured" not in data


async def test_divergence_keeps_summary_days_and_newest_episodes() -> None:
    """The divergence drops the per-minute series and keeps the newest 20 episodes."""
    api = FakeApi({"GET shadow/divergence": (200, DIVERGENCE)})
    async with connected(api) as client:
        data = payload(await client.call_tool("get_shadow_divergence", {"threshold_k": 2.0}))
    assert query(api)["threshold_k"] == ["2.0"]
    assert data["summary"]["mean_abs_k"] == 0.41
    assert data["days"][0]["date"] == "2026-01-13"
    assert data["episodes_total"] == 30
    assert len(data["episodes"]) == 20
    assert {item["explained"] for item in data["episodes"]} == {True, False}
    assert "series" not in data
