"""HTTP failures become clear tool errors, and never leak the token."""

from collections.abc import Callable

import httpx2
import pytest
from fakes import FakeApi, connected, error_text

TOKEN = "s" * 40


def raising(exc: Exception) -> Callable[[httpx2.Request], httpx2.Response]:
    """Return a reply that raises ``exc`` as the transport would."""

    def reply(request: httpx2.Request) -> httpx2.Response:
        """Raise the exception."""
        raise exc

    return reply


async def call(api: FakeApi, token: str | None = TOKEN) -> str:
    """Call get_access and return the error text."""
    async with connected(api, token=token) as client:
        return str(error_text(await client.call_tool("get_access", {})))


async def test_401_with_token() -> None:
    """A rejected key is called wrong, expired or revoked, with where to make a new one."""
    message = await call(FakeApi({"GET auth/me": (401, {"detail": "unauthorized"})}))
    assert "401" in message
    assert "OVENBIRD_TOKEN" in message
    assert "wrong, expired or revoked" in message
    assert "Advanced → Access & API" in message
    assert TOKEN not in message


async def test_401_without_token() -> None:
    """A missing token is named as such."""
    message = await call(FakeApi({"GET auth/me": (401, {"detail": "unauthorized"})}), token=None)
    assert "OVENBIRD_TOKEN" in message
    assert "not set" in message
    assert "Access & API" in message


async def test_403_names_the_role() -> None:
    """A forbidden read says which role is missing."""
    message = await call(FakeApi({"GET auth/me": (403, {"detail": "admin only"})}))
    assert "403" in message
    assert "admin only" in message


async def test_429_reports_the_lockout() -> None:
    """A lockout is reported with the wait the service gives."""

    def locked(request: httpx2.Request) -> httpx2.Response:
        """Answer 429 with a Retry-After."""
        return httpx2.Response(
            429, json={"detail": "too many failed attempts"}, headers={"Retry-After": "120"}
        )

    message = await call(FakeApi({"GET auth/me": locked}))
    assert "429" in message
    assert "locked out" in message
    assert "120" in message


async def test_timeout() -> None:
    """A timeout names the time limit and the URL."""
    api = FakeApi({"GET auth/me": raising(httpx2.ReadTimeout("slow"))})
    message = await call(api)
    assert "did not answer within" in message
    assert "ovenbird.local" in message


async def test_connection_failure() -> None:
    """An unreachable service is reported with the URL, not a traceback."""
    api = FakeApi({"GET auth/me": raising(httpx2.ConnectError("refused"))})
    message = await call(api)
    assert "could not connect" in message
    assert "ovenbird.local" in message
    assert "Traceback" not in message


async def test_server_error() -> None:
    """A 5xx reports the status and any detail."""
    message = await call(FakeApi({"GET auth/me": (503, {"detail": "starting"})}))
    assert "503" in message
    assert "starting" in message


@pytest.mark.parametrize(
    ("detail", "expected"),
    [
        ({"code": "boost_off", "message": "boost is off"}, "boost is off"),
        ([{"loc": ["query", "days"], "msg": "must be at most 90"}], "must be at most 90"),
        ("plain text", "plain text"),
    ],
)
async def test_detail_shapes(detail: object, expected: str) -> None:
    """String, object and validation-list details are all rendered."""
    message = await call(FakeApi({"GET auth/me": (422, {"detail": detail})}))
    assert expected in message


async def test_non_json_error_body() -> None:
    """An HTML error page does not break the error path."""

    def html(request: httpx2.Request) -> httpx2.Response:
        """Answer 502 with HTML."""
        return httpx2.Response(502, text="<html>bad gateway</html>")

    message = await call(FakeApi({"GET auth/me": html}))
    assert "502" in message


async def test_non_json_success_body() -> None:
    """A 200 that is not JSON is an error, not a crash."""

    def html(request: httpx2.Request) -> httpx2.Response:
        """Answer 200 with HTML."""
        return httpx2.Response(200, text="<html>login</html>")

    message = await call(FakeApi({"GET auth/me": html}))
    assert "not JSON" in message
