"""Helpers: an in-process MCP client over a server wired to a fake ovenbird API."""

import json
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

import httpx2
from mcp import Client

from ovenbird_mcp.config import Settings
from ovenbird_mcp.server import build_server

type Reply = tuple[int, Any] | Callable[[httpx2.Request], httpx2.Response]


@dataclass
class FakeApi:
    """A fake ovenbird API: canned replies per ``METHOD path`` and a log of requests."""

    replies: dict[str, Reply] = field(default_factory=dict)
    requests: list[httpx2.Request] = field(default_factory=list)

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        """Answer a request from the canned replies, ``404`` when there is none."""
        self.requests.append(request)
        path = request.url.path.removeprefix("/api/v1/")
        reply = self.replies.get(f"{request.method} {path}")
        if reply is None:
            return httpx2.Response(404, json={"detail": f"no fake for {request.method} {path}"})
        if callable(reply):
            return reply(request)
        status, body = reply
        return httpx2.Response(status, json=body)

    def last(self) -> httpx2.Request:
        """Return the most recent request."""
        return self.requests[-1]


@asynccontextmanager
async def connected(
    api: FakeApi,
    *,
    token: str | None = None,
    actions: bool = False,
    url: str = "http://ovenbird.local:8080",
) -> AsyncIterator[Client]:
    """Yield an MCP client connected in-process to a server that talks to ``api``."""
    settings = Settings(url=url, token=token, actions=actions, timeout_s=5.0)
    server = build_server(settings, transport=httpx2.MockTransport(api.handle))
    async with Client(server) as client:
        yield client


def payload(result: Any) -> Any:
    """Return the JSON a tool result carries."""
    return json.loads(result.content[0].text)


def error_text(result: Any) -> str:
    """Return the message of a tool error result."""
    assert result.is_error
    return str(result.content[0].text)
