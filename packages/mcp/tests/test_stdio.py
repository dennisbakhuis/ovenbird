"""The server as a subprocess over stdio, the way an assistant starts it."""

import sys

from mcp import Client
from mcp.client.stdio import StdioServerParameters


async def test_initialize_and_list_tools_over_stdio() -> None:
    """The console entry point starts, initializes and lists its tools."""
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "ovenbird_mcp"],
        env={"OVENBIRD_URL": "http://127.0.0.1:9", "OVENBIRD_MCP_ACTIONS": "on"},
    )
    async with Client(params) as client:
        names = {tool.name for tool in (await client.list_tools()).tools}
    assert {"get_status", "start_boost"} <= names


async def test_missing_url_exits_with_a_message() -> None:
    """Without OVENBIRD_URL the process exits non-zero and says why on stderr."""
    import asyncio

    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "ovenbird_mcp",
        env={"PATH": ""},
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    _, stderr = await process.communicate()
    assert process.returncode != 0
    assert b"OVENBIRD_URL" in stderr
