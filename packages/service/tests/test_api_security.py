from __future__ import annotations

import asyncio
import base64
import logging
import secrets
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from starlette.types import Message
from starlette.websockets import WebSocketDisconnect

from ovenbird.__main__ import main
from ovenbird.api.app import create_app
from ovenbird.api.auth import FailedAuthLimiter
from ovenbird.api.deps import MAX_BODY
from ovenbird.config import Settings
from ovenbird.runtime import Runtime
from ovenbird.testing import FakeClock

PASSWORD = "pw-123"
SOURCE = "10.9.8.7"
PAUSE = "/api/v1/control/pause"
CHUNK = 16 * 1024


class OkHistory:
    """History stub that accepts samples and reports itself healthy."""

    def offer(self, sample: object) -> None:
        """Discard the sample."""
        return

    def healthy(self) -> bool:
        """Report a healthy history database."""
        return True

    def starting(self) -> bool:
        """Report that the history database is not starting."""
        return False


@pytest.fixture
def runtime() -> Runtime:
    """Provide a runtime with a fake clock and a healthy history stub."""
    return Runtime(clock=FakeClock(), history=OkHistory())


@pytest.fixture
def ui_dir(tmp_path: Path) -> Path:
    """Provide a minimal UI directory."""
    ui = tmp_path / "ui"
    ui.mkdir()
    (ui / "index.html").write_text("<!doctype html><title>ovenbird</title>", encoding="utf-8")
    return ui


def basic(user: str, password: str) -> dict[str, str]:
    """Return HTTP Basic authorization headers for the given credentials."""
    token = base64.b64encode(f"{user}:{password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


def write_headers() -> dict[str, str]:
    """Return the admin credentials and the markers of a state-changing request."""
    return {
        **basic("admin", PASSWORD),
        "Content-Type": "application/json",
        "X-Ovenbird-Request": "1",
    }


def test_flooding_usernames_keeps_the_admin_lockout() -> None:
    """Thousands of new usernames from one source neither unlock ``admin`` nor grow memory."""
    limiter = FailedAuthLimiter(clock=lambda: 0.0)
    for _ in range(6):
        limiter.failure((SOURCE, "admin"), pinned=True)
    assert limiter.retry_after((SOURCE, "admin"), pinned=True) > 0
    for _ in range(5000):
        limiter.failure((SOURCE, secrets.token_hex(8)))
    assert limiter.retry_after((SOURCE, "admin"), pinned=True) > 0
    assert len(limiter) <= limiter.max_keys_per_source + 3


def test_new_usernames_beyond_the_cap_share_the_overflow_lockout() -> None:
    """Past the per-source cap every new username counts under one locked overflow key."""
    limiter = FailedAuthLimiter(clock=lambda: 0.0)
    for index in range(limiter.max_keys_per_source + limiter.free_attempts + 1):
        limiter.failure((SOURCE, f"user{index}"))
    assert limiter.retry_after((SOURCE, "never-seen")) > 0
    assert limiter.retry_after(("10.0.0.1", "never-seen")) == 0
    assert limiter.retry_after((SOURCE, "user0")) == 0


def test_the_configured_username_is_tracked_apart_from_the_overflow() -> None:
    """Filling a source's keys first neither blocks nor merges the configured username."""
    limiter = FailedAuthLimiter(clock=lambda: 0.0)
    for index in range(limiter.max_keys_per_source + limiter.free_attempts + 1):
        limiter.failure((SOURCE, f"user{index}"))
    assert limiter.retry_after((SOURCE, "admin"), pinned=True) == 0
    limiter.failure((SOURCE, "admin"), pinned=True)
    assert limiter.retry_after((SOURCE, "admin"), pinned=True) == 0
    for _ in range(limiter.free_attempts):
        limiter.failure((SOURCE, "admin"), pinned=True)
    assert limiter.retry_after((SOURCE, "admin"), pinned=True) > 0


def test_eviction_keeps_locked_keys() -> None:
    """When the limiter is full it forgets an unlocked key before a locked one."""
    limiter = FailedAuthLimiter(max_sources=4, clock=lambda: 0.0)
    for _ in range(6):
        limiter.failure((SOURCE, "admin"), pinned=True)
    for index in range(100):
        limiter.failure((f"10.0.{index // 250}.{index % 250}", "root"))
    assert len(limiter) == 4
    assert limiter.retry_after((SOURCE, "admin"), pinned=True) > 0


def test_eviction_falls_back_to_the_oldest_unpinned_for_a_new_pinned_key() -> None:
    """When every key is locked a new pinned key replaces the oldest unpinned one."""
    limiter = FailedAuthLimiter(free_attempts=0, max_sources=3, clock=lambda: 0.0)
    for index in range(3):
        limiter.failure((f"10.0.0.{index}", "root"))
    limiter.failure(("10.0.0.4", "admin"), pinned=True)
    assert len(limiter) == 3
    assert limiter.retry_after(("10.0.0.0", "root")) == 0
    assert limiter.retry_after(("10.0.0.4", "admin"), pinned=True) > 0


def test_a_username_flood_never_blocks_the_admin(
    runtime: Runtime, make_settings: Callable[..., Settings], ui_dir: Path
) -> None:
    """After a flood of usernames from one source the admin still logs in from it."""
    secured = make_settings(http_host="0.0.0.0", admin_password=PASSWORD, ui_dir=ui_dir)
    with TestClient(create_app(runtime, secured), client=(SOURCE, 4000)) as client:
        for index in range(60):
            client.get("/api/v1/snapshot", headers=basic(f"user{index}", "guess"))
        assert client.get("/api/v1/snapshot", headers=basic("nobody", "x")).status_code == 429
        assert client.get("/api/v1/snapshot", headers=basic("admin", PASSWORD)).status_code == 200
        for _ in range(5):
            refused = client.get("/api/v1/snapshot", headers=basic("admin", "guess"))
            assert refused.status_code == 401
        assert client.get("/api/v1/snapshot", headers=basic("admin", "guess")).status_code == 429


def test_short_admin_password_is_reported(
    make_settings: Callable[..., Settings],
) -> None:
    """A password under 12 characters is flagged; a long one or none is not."""
    assert make_settings(admin_password="short-pw").admin_password_short is True
    assert make_settings(admin_password="a-long-enough-pw").admin_password_short is False
    assert make_settings().admin_password_short is False


def test_short_admin_password_is_in_about(
    runtime: Runtime, make_settings: Callable[..., Settings], ui_dir: Path
) -> None:
    """``GET system/about`` says whether the admin password is too short."""
    for password, short in ((PASSWORD, True), ("a-long-enough-pw", False)):
        secured = make_settings(http_host="0.0.0.0", admin_password=password, ui_dir=ui_dir)
        with TestClient(create_app(runtime, secured)) as client:
            body = client.get("/api/v1/system/about", headers=basic("admin", password)).json()
        assert body["admin_password_short"] is short


def test_short_admin_password_is_shown_to_admins_only(
    runtime: Runtime, make_settings: Callable[..., Settings], ui_dir: Path
) -> None:
    """An operate token sees ``admin_password_short`` as false even for a short password."""
    token = secrets.token_urlsafe(24)
    secured = make_settings(
        http_host="0.0.0.0", admin_password=PASSWORD, operate_token=token, ui_dir=ui_dir
    )
    with TestClient(create_app(runtime, secured)) as client:
        as_admin = client.get("/api/v1/system/about", headers=basic("admin", PASSWORD)).json()
        as_operate = client.get(
            "/api/v1/system/about", headers={"Authorization": f"Bearer {token}"}
        ).json()
    assert as_admin["admin_password_short"] is True
    assert as_operate["admin_password_short"] is False


def test_short_admin_password_is_logged_at_start(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, tmp_path: Path
) -> None:
    """The service warns about a short admin password at start and still runs."""
    monkeypatch.setenv("OVENBIRD_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("OVENBIRD_ADMIN_PASSWORD", PASSWORD)

    async def stop_at_once(settings: Settings) -> None:
        """Return at once instead of running the service."""
        return

    monkeypatch.setattr("ovenbird.__main__.run_until_terminated", stop_at_once)
    with caplog.at_level(logging.WARNING):
        assert main([]) == 0
    assert any("admin password" in record.getMessage() for record in caplog.records)


def test_a_chunked_body_over_the_limit_is_refused(
    runtime: Runtime, make_settings: Callable[..., Settings], ui_dir: Path
) -> None:
    """A body without Content-Length is refused with 413 once it passes the limit."""
    secured = make_settings(http_host="0.0.0.0", admin_password=PASSWORD, ui_dir=ui_dir)

    def megabyte() -> Iterator[bytes]:
        """Yield one megabyte in chunks."""
        for _ in range(64):
            yield b" " * CHUNK

    with TestClient(create_app(runtime, secured)) as client:
        response = client.post(PAUSE, content=megabyte(), headers=write_headers())
    assert response.request.headers.get("content-length") is None
    assert response.status_code == 413


def test_a_chunked_body_is_not_buffered_past_the_limit(
    runtime: Runtime, make_settings: Callable[..., Settings], ui_dir: Path
) -> None:
    """The service stops reading a chunked body as soon as it passes the limit."""
    secured = make_settings(http_host="0.0.0.0", admin_password=PASSWORD, ui_dir=ui_dir)
    app = create_app(runtime, secured)
    pulled = 0
    sent: list[Message] = []

    async def receive() -> Message:
        """Hand out 16 kB chunks of a one-megabyte body."""
        nonlocal pulled
        pulled += 1
        return {"type": "http.request", "body": b" " * CHUNK, "more_body": pulled < 64}

    async def send(message: Message) -> None:
        """Record what the application sends."""
        sent.append(message)

    headers: list[tuple[bytes, bytes]] = [
        (key.lower().encode(), value.encode()) for key, value in write_headers().items()
    ]
    scope: dict[str, Any] = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": PAUSE,
        "raw_path": PAUSE.encode(),
        "query_string": b"",
        "root_path": "",
        "headers": [(b"host", b"127.0.0.1:8099"), (b"transfer-encoding", b"chunked"), *headers],
        "client": (SOURCE, 4000),
        "server": ("127.0.0.1", 8099),
    }
    asyncio.run(app(scope, receive, send))
    assert sent[0]["status"] == 413
    assert pulled <= MAX_BODY // CHUNK + 1


def test_a_small_chunked_body_is_read(
    runtime: Runtime, make_settings: Callable[..., Settings], ui_dir: Path
) -> None:
    """A chunked body under the limit is read in full and parsed."""
    secured = make_settings(http_host="0.0.0.0", admin_password=PASSWORD, ui_dir=ui_dir)

    def pieces() -> Iterator[bytes]:
        """Yield a JSON object in two chunks."""
        yield b'{"reason": '
        yield b'"x" * 1}'

    with TestClient(create_app(runtime, secured)) as client:
        bad = client.post(PAUSE, content=pieces(), headers=write_headers())
        good = client.post(PAUSE, content=iter([b'{"reason":', b'"ok"}']), headers=write_headers())
    assert bad.status_code == 400
    assert good.status_code == 409


@pytest.mark.parametrize("host", ["evil.example", "evil.example:8099", "127.0.0.1.evil.example"])
def test_an_open_loopback_service_refuses_a_foreign_host(
    runtime: Runtime, make_settings: Callable[..., Settings], ui_dir: Path, host: str
) -> None:
    """Without a password a request with a foreign Host (DNS rebinding) gets 400."""
    open_settings = make_settings(ui_dir=ui_dir)
    with TestClient(create_app(runtime, open_settings), base_url=f"http://{host}") as client:
        response = client.get("/api/v1/snapshot")
        assert response.status_code == 400
        assert response.json() == {"detail": "invalid host"}
        assert client.get("/api/v1/health").status_code == 200


def test_an_open_loopback_service_refuses_a_foreign_host_websocket(
    runtime: Runtime, make_settings: Callable[..., Settings], ui_dir: Path
) -> None:
    """Without a password a WebSocket handshake with a foreign Host is closed with 1008."""
    open_settings = make_settings(ui_dir=ui_dir)
    app = create_app(runtime, open_settings)
    with TestClient(app, base_url="http://evil.example") as client:
        with (
            pytest.raises(WebSocketDisconnect) as excinfo,
            client.websocket_connect("ws://evil.example/api/v1/ws") as ws,
        ):
            ws.receive_json()
        assert excinfo.value.code == 1008


@pytest.mark.parametrize(
    "host", ["127.0.0.1:8099", "127.0.0.1", "localhost", "localhost:8099", "[::1]:8099", "[::1]"]
)
def test_an_open_loopback_service_serves_loopback_hosts(
    runtime: Runtime, make_settings: Callable[..., Settings], ui_dir: Path, host: str
) -> None:
    """Without a password loopback Host names and addresses are served as read."""
    open_settings = make_settings(ui_dir=ui_dir)
    with TestClient(create_app(runtime, open_settings), base_url=f"http://{host}") as client:
        assert client.get("/api/v1/snapshot").status_code == 200
        with client.websocket_connect(f"ws://{host}/api/v1/ws") as ws:
            assert ws.receive_json()["type"] == "snapshot"


def test_an_open_loopback_service_serves_an_allowed_origin_host(
    runtime: Runtime, make_settings: Callable[..., Settings], ui_dir: Path
) -> None:
    """The host of an allowed origin is served without a password."""
    open_settings = make_settings(ui_dir=ui_dir, http_allowed_origins="https://Pump.Example:8443")
    with TestClient(create_app(runtime, open_settings), base_url="http://pump.example") as client:
        assert client.get("/api/v1/snapshot").status_code == 200


def test_the_host_check_leaves_credentials_and_ingress_alone(
    runtime: Runtime, make_settings: Callable[..., Settings], ui_dir: Path
) -> None:
    """Authenticated requests and the ingress proxy are served whatever their Host."""
    token = "t" * 32
    open_settings = make_settings(ui_dir=ui_dir, operate_token=token)
    with TestClient(create_app(runtime, open_settings), base_url="http://evil.example") as client:
        bearer = {"Authorization": f"Bearer {token}"}
        assert client.get("/api/v1/snapshot", headers=bearer).status_code == 200
    secured = make_settings(http_host="0.0.0.0", admin_password=PASSWORD, ui_dir=ui_dir)
    with TestClient(create_app(runtime, secured), base_url="http://evil.example") as client:
        assert client.get("/api/v1/snapshot", headers=basic("admin", PASSWORD)).status_code == 200
    ingress = make_settings(ingress=True, ui_dir=ui_dir)
    with TestClient(
        create_app(runtime, ingress), base_url="http://evil.example", client=("172.30.32.2", 1)
    ) as client:
        assert client.get("/api/v1/snapshot").status_code == 200
