"""The tool catalogue the UI shows: every MCP tool and environment variable, as JSON.

``make mcp-tools`` runs this module to write ``ui/src/lib/mcp/tools.gen.json`` from the
server itself (built with the action tools on, never connected), and ``make
mcp-tools-check`` (also in CI) fails when the committed file differs. Each tool has its
name, whether it only reads or acts on the controller, the role its key needs, its
description and its parameters with their types, limits and descriptions.

Usage::

    python -m ovenbird_mcp.catalogue [--check] [PATH]
"""

import argparse
import asyncio
import json
import re
import sys
from pathlib import Path
from typing import Any, Final

from mcp.types import Tool

from ovenbird_mcp.config import ENVIRONMENT, Settings
from ovenbird_mcp.server import ACTION_TOOLS, INSTRUCTIONS, build_server

DEFAULT_PATH: Final = (
    Path(__file__).resolve().parents[4] / "ui" / "src" / "lib" / "mcp" / "tools.gen.json"
)
GENERATOR: Final = "make mcp-tools (python -m ovenbird_mcp.catalogue); do not edit"
OFFLINE_URL: Final = "http://localhost"
NUMPY_SECTION: Final = re.compile(
    r"\n*^(?:Parameters|Returns|Raises|Notes|Examples)\n-{3,}\n", re.MULTILINE
)
LIMITS: Final = {
    "minimum": "minimum",
    "maximum": "maximum",
    "exclusiveMinimum": "exclusive_minimum",
    "exclusiveMaximum": "exclusive_maximum",
    "minLength": "min_length",
    "maxLength": "max_length",
    "minItems": "min_items",
    "maxItems": "max_items",
}


def description(text: str | None) -> str:
    """Return a tool description without its numpy sections, in one paragraph per block."""
    head = NUMPY_SECTION.split(text or "", maxsplit=1)[0].strip()
    blocks = [" ".join(block.split()) for block in re.split(r"\n\s*\n", head)]
    return "\n\n".join(block for block in blocks if block)


def type_name(schema: dict[str, Any]) -> str:
    """Return a short type for a JSON schema: ``integer``, ``array of string``, ``a | b``."""
    if "anyOf" in schema:
        kinds = [type_name(item) for item in schema["anyOf"] if item.get("type") != "null"]
        return " | ".join(kinds) or "null"
    kind = schema.get("type", "any")
    if kind == "array":
        return f"array of {type_name(schema.get('items', {}))}"
    return str(kind)


def parameter(name: str, schema: dict[str, Any], *, required: bool) -> dict[str, Any]:
    """Describe one tool parameter for people.

    Parameters
    ----------
    name
        The parameter.
    schema
        Its JSON schema from the tool's input schema.
    required
        Whether the tool needs it.

    Returns
    -------
    dict
        ``name``, ``type``, ``required``, ``nullable``, ``description``, and when they
        apply ``default``, ``enum`` and ``limits``.
    """
    options = schema.get("anyOf", [schema])
    values = [item for item in options if item.get("type") != "null"]
    found: dict[str, Any] = {
        "name": name,
        "type": type_name(schema),
        "required": required,
        "nullable": len(values) < len(options),
        "description": schema.get("description", ""),
    }
    if "default" in schema:
        found["default"] = schema["default"]
    enum = [value for item in values for value in item.get("enum", [])]
    if enum:
        found["enum"] = enum
    limits = {label: item[key] for item in values for key, label in LIMITS.items() if key in item}
    if limits:
        found["limits"] = limits
    return found


def tool_entry(tool: Tool) -> dict[str, Any]:
    """Describe one MCP tool: kind, role, description and parameters."""
    schema = tool.input_schema or {}
    needed = set(schema.get("required", []))
    action = tool.name in ACTION_TOOLS
    return {
        "name": tool.name,
        "kind": "action" if action else "read",
        "read_only": bool(tool.annotations and tool.annotations.read_only_hint),
        "role": "operate" if action else "read",
        "description": description(tool.description),
        "parameters": [
            parameter(name, body, required=name in needed)
            for name, body in schema.get("properties", {}).items()
        ],
    }


def catalogue() -> dict[str, Any]:
    """Return the catalogue: the instructions, the environment and every tool.

    The server is built with the action tools on and is never connected; listing its
    tools makes no request.
    """
    server = build_server(Settings(url=OFFLINE_URL, actions=True))
    tools = asyncio.run(server.list_tools())
    return {
        "generated_by": GENERATOR,
        "server": server.name,
        "instructions": INSTRUCTIONS,
        "environment": [
            {
                "name": item.name,
                "required": item.required,
                "default": item.default,
                "description": item.description,
            }
            for item in ENVIRONMENT
        ],
        "tools": [tool_entry(tool) for tool in tools],
    }


def render(document: dict[str, Any]) -> str:
    """Return the stable text form: two-space indent, final newline."""
    return json.dumps(document, indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    """Write the catalogue, or with ``--check`` report whether the file is current."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("path", nargs="?", type=Path, default=DEFAULT_PATH)
    parser.add_argument("--check", action="store_true", help="fail when the file differs")
    args = parser.parse_args(argv)
    text = render(catalogue())
    path: Path = args.path
    if args.check:
        current = path.read_text(encoding="utf-8") if path.exists() else ""
        if current != text:
            print(f"{path} is stale; run make mcp-tools", file=sys.stderr)
            return 1
        return 0
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
