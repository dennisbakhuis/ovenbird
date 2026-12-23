"""The tool catalogue the UI shows is generated from the server and stays committed."""

import json
from pathlib import Path

from ovenbird_mcp.catalogue import DEFAULT_PATH, catalogue, description, main, render
from ovenbird_mcp.config import ACTIONS_ENV, TIMEOUT_ENV, TOKEN_ENV, URL_ENV
from ovenbird_mcp.server import ACTION_TOOLS

ROOT = Path(__file__).resolve().parents[3]


def test_the_committed_catalogue_is_current() -> None:
    """``ui/src/lib/mcp/tools.gen.json`` equals the freshly built catalogue."""
    assert DEFAULT_PATH == ROOT / "ui" / "src" / "lib" / "mcp" / "tools.gen.json"
    assert DEFAULT_PATH.read_text(encoding="utf-8") == render(catalogue()), (
        "ui/src/lib/mcp/tools.gen.json is stale: run make mcp-tools"
    )


def test_every_tool_is_listed_with_its_kind() -> None:
    """Read tools are read-only for the read role, action tools need the operate role."""
    tools = {tool["name"]: tool for tool in catalogue()["tools"]}
    actions = {name for name, tool in tools.items() if tool["kind"] == "action"}
    assert actions == ACTION_TOOLS
    assert "get_status" in tools
    assert "get_access" in tools
    for name, tool in tools.items():
        action = name in ACTION_TOOLS
        assert tool["read_only"] is not action
        assert tool["role"] == ("operate" if action else "read")
        assert tool["description"]
        assert "Parameters\n" not in tool["description"]


def test_parameters_carry_types_limits_and_descriptions() -> None:
    """A parameter names its type, whether it is required, its choices and limits."""
    tools = {tool["name"]: tool for tool in catalogue()["tools"]}
    history = {item["name"]: item for item in tools["get_history"]["parameters"]}
    assert history["signals"]["type"] == "array of string"
    assert history["signals"]["required"] is True
    assert history["signals"]["limits"] == {"min_items": 1, "max_items": 12}
    assert history["step"]["enum"] == [60, 900, 3600]
    assert history["step"]["nullable"] is True
    assert history["step"]["required"] is False
    stove = {item["name"]: item for item in tools["set_stove_mode"]["parameters"]}
    assert stove["on"] == {
        "name": "on",
        "type": "boolean",
        "required": True,
        "nullable": False,
        "description": "True to start, false to end",
    }
    for tool in tools.values():
        for item in tool["parameters"]:
            assert item["description"], f"{tool['name']}.{item['name']} has no description"


def test_the_environment_is_described() -> None:
    """Every variable the server reads is listed with a description."""
    environment = catalogue()["environment"]
    assert [item["name"] for item in environment] == [
        URL_ENV,
        TOKEN_ENV,
        ACTIONS_ENV,
        TIMEOUT_ENV,
    ]
    assert [item["required"] for item in environment] == [True, False, False, False]
    assert all(item["description"] for item in environment)
    token = next(item for item in environment if item["name"] == TOKEN_ENV)
    assert "Access & API" in token["description"]
    assert "login is off" in token["description"]


def test_description_drops_numpy_sections() -> None:
    """Only the text before the first numpy section is kept, one paragraph per block."""
    text = "Do a thing.\n\n    More about\n    it.\n\nParameters\n----------\nx\n    The x.\n"
    assert description(text) == "Do a thing.\n\nMore about it."


def test_check_mode_reports_a_stale_file(tmp_path: Path) -> None:
    """``--check`` fails on a different file and passes on a fresh one."""
    target = tmp_path / "tools.gen.json"
    assert main(["--check", str(target)]) == 1
    assert main([str(target)]) == 0
    assert main(["--check", str(target)]) == 0
    assert json.loads(target.read_text(encoding="utf-8"))["server"] == "ovenbird"
    target.write_text("{}\n", encoding="utf-8")
    assert main(["--check", str(target)]) == 1
