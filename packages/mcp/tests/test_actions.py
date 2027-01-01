"""The action tools: only with the switch on, and the request rules of a bearer client."""

import json

from fakes import FakeApi, connected, error_text, payload

from ovenbird_mcp.server import ACTION_TOOLS

TOKEN = "o" * 40
OK = (200, {"request": None, "boost": {"active": False}})


def sent_body(api: FakeApi) -> object:
    """Return the decoded JSON body of the last request."""
    return json.loads(api.last().content)


async def test_actions_are_not_registered_when_off() -> None:
    """With the switch off no action tool exists, so none can be called."""
    async with connected(FakeApi(), token=TOKEN, actions=False) as client:
        names = {tool.name for tool in (await client.list_tools()).tools}
        result = await client.call_tool("start_boost", {})
    assert names.isdisjoint(ACTION_TOOLS)
    assert result.is_error


async def test_actions_are_registered_when_on() -> None:
    """With the switch on every action tool exists and warns about the real pump."""
    async with connected(FakeApi(), token=TOKEN, actions=True) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    assert set(tools) >= ACTION_TOOLS
    for name in ACTION_TOOLS:
        description = (tools[name].description or "").lower()
        assert "real heat pump" in description
        assert "confirm" in description


async def test_no_admin_or_config_tools_exist() -> None:
    """The tool list offers no configuration change, pump settings or admin actions."""
    async with connected(FakeApi(), token=TOKEN, actions=True) as client:
        tools = (await client.list_tools()).tools
    forbidden = ("config", "pump_setting", "release", "rollback", "admin", "defrost")
    flagged = {tool.name: tool for tool in tools if any(word in tool.name for word in forbidden)}
    assert set(flagged) == {"get_config"}
    annotations = flagged["get_config"].annotations
    assert annotations is not None
    assert annotations.read_only_hint is True


async def test_start_boost_follows_the_request_rules() -> None:
    """A boost is a POST with a JSON body, the marker header and no Origin."""
    api = FakeApi({"POST control/boost": OK})
    async with connected(api, token=TOKEN, actions=True) as client:
        await client.call_tool("start_boost", {"offset_k": 1.5, "duration_s": 3600})
    request = api.last()
    assert request.method == "POST"
    assert request.url.path == "/api/v1/control/boost"
    assert request.headers["content-type"].split(";")[0] == "application/json"
    assert request.headers["x-ovenbird-request"] == "1"
    assert request.headers["authorization"] == f"Bearer {TOKEN}"
    assert "origin" not in request.headers
    assert "sec-fetch-site" not in request.headers
    assert sent_body(api) == {"offset_k": 1.5, "duration_s": 3600}


async def test_start_boost_without_arguments_sends_an_empty_object() -> None:
    """The defaults of the service apply when nothing is given."""
    api = FakeApi({"POST control/boost": OK})
    async with connected(api, token=TOKEN, actions=True) as client:
        await client.call_tool("start_boost", {})
    assert sent_body(api) == {}


async def test_stop_boost_sends_a_json_body_with_delete() -> None:
    """DELETE carries the empty JSON object the request rules demand."""
    api = FakeApi({"DELETE control/boost": OK})
    async with connected(api, token=TOKEN, actions=True) as client:
        await client.call_tool("stop_boost", {})
    request = api.last()
    assert request.method == "DELETE"
    assert request.headers["content-type"].split(";")[0] == "application/json"
    assert request.headers["x-ovenbird-request"] == "1"
    assert sent_body(api) == {}


async def test_set_and_clear_away() -> None:
    """Away is a PUT with until and optional target; clearing is a DELETE."""
    api = FakeApi(
        {
            "PUT control/away": (200, {"request": {}, "away": {"active": True}}),
            "DELETE control/away": (200, {"request": None, "away": {"active": False}}),
        }
    )
    async with connected(api, token=TOKEN, actions=True) as client:
        await client.call_tool(
            "set_away", {"until": "2026-01-20T18:00:00Z", "target_c": 15.0, "comfort_lead_s": 7200}
        )
        put = api.last()
        await client.call_tool("clear_away", {})
        delete = api.last()
    assert put.method == "PUT"
    assert json.loads(put.content) == {
        "until": "2026-01-20T18:00:00Z",
        "target_c": 15.0,
        "comfort_lead_s": 7200,
    }
    assert delete.method == "DELETE"
    assert json.loads(delete.content) == {}
    assert delete.headers["x-ovenbird-request"] == "1"


async def test_pause_and_resume() -> None:
    """Pause may carry a reason; resume sends an empty object."""
    reply = (200, {"mode": {"paused": True}, "control": {}})
    api = FakeApi({"POST control/pause": reply, "POST control/resume": reply})
    async with connected(api, token=TOKEN, actions=True) as client:
        await client.call_tool("pause_control", {"reason": "away for a week"})
        assert api.last().url.path == "/api/v1/control/pause"
        assert sent_body(api) == {"reason": "away for a week"}
        await client.call_tool("resume_control", {})
    assert api.last().url.path == "/api/v1/control/resume"
    assert sent_body(api) == {}


async def test_stove_on_and_off() -> None:
    """Stove mode sends on, with until when given."""
    api = FakeApi({"POST control/stove": (200, {"request": {"on": True}, "stove": {}})})
    async with connected(api, token=TOKEN, actions=True) as client:
        await client.call_tool("set_stove_mode", {"on": True, "until": "2026-01-14T23:00:00Z"})
        assert sent_body(api) == {"on": True, "until": "2026-01-14T23:00:00Z"}
        await client.call_tool("set_stove_mode", {"on": False})
    assert sent_body(api) == {"on": False}


async def test_action_result_is_compact_json() -> None:
    """The reply of an action is trimmed to what changed."""
    api = FakeApi(
        {
            "POST control/boost": (
                200,
                {"request": {"offset_k": 1.0, "until": "u"}, "boost": {"active": True, "x": 1}},
            )
        }
    )
    async with connected(api, token=TOKEN, actions=True) as client:
        data = payload(await client.call_tool("start_boost", {}))
    assert data["ok"] is True
    assert data["request"] == {"offset_k": 1.0, "until": "u"}
    assert data["state"]["active"] is True


async def test_forbidden_action_is_explained() -> None:
    """A 403 names the operate role and how the token was granted."""
    api = FakeApi({"POST control/boost": (403, {"detail": "operate role required"})})
    async with connected(api, token=TOKEN, actions=True) as client:
        result = await client.call_tool("start_boost", {})
    message = error_text(result)
    assert "403" in message
    assert "operate" in message
    assert TOKEN not in message


async def test_refused_by_the_service_passes_the_reason_on() -> None:
    """A 409 such as boost switched off reaches the assistant in the service's words."""
    api = FakeApi({"POST control/boost": (409, {"detail": "boost is switched off"})})
    async with connected(api, token=TOKEN, actions=True) as client:
        result = await client.call_tool("start_boost", {})
    assert "boost is switched off" in error_text(result)
