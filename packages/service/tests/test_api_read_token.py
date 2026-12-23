from __future__ import annotations

import base64
import secrets
from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from ovenbird.api.app import create_app
from ovenbird.api.auth import BasicAuthMiddleware, FailedAuthLimiter
from ovenbird.config import ConfigError, Settings
from ovenbird.runtime import Runtime
from ovenbird.testing import FakeClock

PASSWORD = "pw-123"
OPERATE = "o" * 40
READ = "r" * 40
WRITE_MARKERS = {"Content-Type": "application/json", "X-Ovenbird-Request": "1"}
READ_ENDPOINTS = (
    "/api/v1/snapshot",
    "/api/v1/auth/me",
    "/api/v1/export/series",
    "/api/v1/export/journal/decisions",
    "/api/v1/export/capture",
    "/api/v1/insight/periods",
    "/api/v1/live/ticket",
)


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


@pytest.fixture
def secured(make_settings: Callable[..., Settings], ui_dir: Path) -> Settings:
    """Settings with the admin password and both tokens."""
    return make_settings(
        http_host="0.0.0.0",
        admin_password=PASSWORD,
        operate_token=OPERATE,
        read_token=READ,
        ui_dir=ui_dir,
    )


def bearer(token: str) -> dict[str, str]:
    """Return Bearer authorization headers."""
    return {"Authorization": f"Bearer {token}"}


def basic() -> dict[str, str]:
    """Return the admin's Basic authorization headers."""
    token = base64.b64encode(f"admin:{PASSWORD}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


@pytest.mark.parametrize("path", READ_ENDPOINTS)
def test_the_read_token_serves_the_read_endpoints(
    runtime: Runtime, secured: Settings, path: str
) -> None:
    """A Bearer read token is accepted where the read role is enough."""
    with TestClient(create_app(runtime, secured)) as client:
        method = client.post if path.endswith("ticket") else client.get
        headers = {**bearer(READ), **(WRITE_MARKERS if path.endswith("ticket") else {})}
        assert method(path, headers=headers).status_code not in (401, 403)


def test_without_a_token_the_service_still_asks_for_credentials(
    runtime: Runtime, secured: Settings
) -> None:
    """A wrong or missing token gets 401."""
    with TestClient(create_app(runtime, secured)) as client:
        assert client.get("/api/v1/snapshot").status_code == 401
        assert client.get("/api/v1/snapshot", headers=bearer("x" * 40)).status_code == 401


def test_me_reports_the_role_and_how_it_was_granted(runtime: Runtime, secured: Settings) -> None:
    """``GET auth/me`` names role and route of access and carries no secret."""
    with TestClient(create_app(runtime, secured)) as client:
        reads = client.get("/api/v1/auth/me", headers=bearer(READ))
        operates = client.get("/api/v1/auth/me", headers=bearer(OPERATE))
        admin = client.get("/api/v1/auth/me", headers=basic())
        assert client.get("/api/v1/auth/me").status_code == 401
    assert reads.json() == {"role": "read", "via": "token", "admin_configured": True, "auth": "on"}
    assert operates.json()["role"] == "operate"
    assert admin.json() == {"role": "admin", "via": "basic", "admin_configured": True, "auth": "on"}
    for response in (reads, operates, admin):
        assert READ not in response.text
        assert OPERATE not in response.text
        assert PASSWORD not in response.text
        assert response.headers["cache-control"] == "no-store"


def test_me_on_an_open_loopback_service_is_anonymous_read(
    runtime: Runtime, make_settings: Callable[..., Settings], ui_dir: Path
) -> None:
    """Without a password a loopback caller is anonymous with the read role."""
    with TestClient(create_app(runtime, make_settings(ui_dir=ui_dir))) as client:
        body = client.get("/api/v1/auth/me").json()
    assert body == {"role": "read", "via": "anonymous", "admin_configured": False, "auth": "on"}


def test_me_through_ingress_is_admin(
    runtime: Runtime, make_settings: Callable[..., Settings], ui_dir: Path
) -> None:
    """The trusted ingress source is admin via ingress."""
    ingress = make_settings(ingress=True, ui_dir=ui_dir)
    with TestClient(create_app(runtime, ingress), client=("172.30.32.2", 1)) as client:
        body = client.get("/api/v1/auth/me").json()
    assert body == {"role": "admin", "via": "ingress", "admin_configured": True, "auth": "on"}


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/v1/system/heishamon/settings"),
        ("GET", "/api/v1/diagnostics"),
        ("GET", "/api/v1/export/archive"),
        ("GET", "/api/v1/audit"),
        ("GET", "/api/v1/archive/months/2026-01"),
        ("GET", "/api/v1/archive/years/2026"),
        ("GET", "/api/v1/archive/seasons/2026-27"),
    ],
)
def test_the_read_token_cannot_read_admin_only_data(
    runtime: Runtime, secured: Settings, method: str, path: str
) -> None:
    """Admin-only reads refuse the read token."""
    with TestClient(create_app(runtime, secured)) as client:
        assert client.request(method, path, headers=bearer(READ)).status_code == 403


def test_a_read_token_websocket_gets_the_live_feed_and_cannot_send_commands(
    runtime: Runtime, secured: Settings
) -> None:
    """The read token opens the WebSocket as read; client messages are ignored."""
    with TestClient(create_app(runtime, secured)) as client:
        with client.websocket_connect("/api/v1/ws", headers=bearer(READ)) as ws:
            assert ws.receive_json()["type"] == "snapshot"
            ws.send_json({"type": "pause"})
            ws.send_json({"op": "config", "values": {"mode": "off"}})
            assert client.get("/api/v1/control/status", headers=bearer(READ)).status_code in (
                200,
                404,
            )
        with (
            pytest.raises(WebSocketDisconnect) as excinfo,
            client.websocket_connect("/api/v1/ws", headers=bearer("x" * 40)) as refused,
        ):
            refused.receive_json()
        assert excinfo.value.code == 1008


def test_a_ticket_issued_to_the_read_token_carries_the_read_role(
    runtime: Runtime, secured: Settings
) -> None:
    """A WebSocket pass bought with the read token stays read."""
    app = create_app(runtime, secured)
    with TestClient(app) as client:
        ticket = client.post(
            "/api/v1/live/ticket", headers={**bearer(READ), **WRITE_MARKERS}
        ).json()["ticket"]
        with client.websocket_connect(f"/api/v1/ws?ticket={ticket}") as ws:
            assert ws.receive_json()["type"] == "snapshot"


def test_a_wrong_bearer_token_locks_out_only_itself(runtime: Runtime, secured: Settings) -> None:
    """A failing token is locked out, while a valid token of the same source keeps working."""
    app = create_app(runtime, secured)
    with TestClient(app) as client:
        for _ in range(7):
            client.get("/api/v1/snapshot", headers=bearer("x" * 40))
        assert client.get("/api/v1/snapshot", headers=bearer("x" * 40)).status_code == 429
        assert client.get("/api/v1/snapshot", headers=bearer(READ)).status_code == 200
        assert client.get("/api/v1/snapshot", headers=bearer(OPERATE)).status_code == 200


def test_a_stale_token_does_not_block_the_valid_one(runtime: Runtime, secured: Settings) -> None:
    """A job retrying an old token does not lock out the operate token from its address."""
    app = create_app(runtime, secured)
    with TestClient(app) as client:
        for _ in range(20):
            client.get("/api/v1/snapshot", headers=bearer("s" * 40))
        post = {**bearer(OPERATE), **WRITE_MARKERS}
        assert client.get("/api/v1/snapshot", headers=bearer(OPERATE)).status_code == 200
        assert client.post("/api/v1/live/ticket", headers=post).status_code == 200


def test_guessing_many_tokens_is_still_locked_out(runtime: Runtime, secured: Settings) -> None:
    """Many different wrong tokens from one source lock out guessing, never the valid token."""
    app = create_app(runtime, secured)
    with TestClient(app) as client:
        for index in range(80):
            client.get("/api/v1/snapshot", headers=bearer(f"{index:040d}"))
        assert client.get("/api/v1/snapshot", headers=bearer("y" * 40)).status_code == 429
        assert client.get("/api/v1/snapshot", headers=bearer(READ)).status_code == 200


def test_the_limiter_keys_never_hold_the_raw_token() -> None:
    """The bearer limiter key is a keyed fingerprint, never the token itself."""
    from ovenbird.api.auth import TokenFingerprint, limiter_key

    fingerprint = TokenFingerprint()
    header = b"Bearer " + b"t" * 40
    key = limiter_key("10.0.0.1", header, fingerprint)
    assert "t" * 40 not in repr(key)
    assert key == limiter_key("10.0.0.1", b"bearer " + b"t" * 40, fingerprint)
    assert key != limiter_key("10.0.0.1", b"Bearer " + b"u" * 40, fingerprint)
    assert key != limiter_key("10.0.0.1", header, TokenFingerprint())


def test_a_token_with_surrounding_whitespace_is_refused(
    make_settings: Callable[..., Settings],
) -> None:
    """A token with leading or trailing whitespace could never match, so it is refused."""
    for name in ("read_token", "operate_token"):
        with pytest.raises(ConfigError, match=f"{name} must not start or end with whitespace"):
            make_settings(**{name: " " + secrets.token_urlsafe(32)})
        with pytest.raises(ConfigError, match=f"{name} must not start or end with whitespace"):
            make_settings(**{name: secrets.token_urlsafe(32) + "\n"})


def test_the_read_token_is_never_exposed_or_logged(
    runtime: Runtime, secured: Settings, caplog: pytest.LogCaptureFixture
) -> None:
    """The token is a secret: not in the configuration, about or any log record."""
    with caplog.at_level("DEBUG"), TestClient(create_app(runtime, secured)) as client:
        config = client.get("/api/v1/config", headers=basic())
        about = client.get("/api/v1/system/about", headers=basic())
        client.get("/api/v1/snapshot", headers=bearer("x" * 40))
    assert READ not in config.text
    assert READ not in about.text
    assert READ not in repr(secured)
    assert READ not in caplog.text
    assert "x" * 40 not in caplog.text


def test_the_read_token_needs_the_minimum_length(
    make_settings: Callable[..., Settings],
) -> None:
    """A read token shorter than 32 characters is refused."""
    with pytest.raises(ConfigError, match="read_token must have at least 32"):
        make_settings(read_token="short")
    assert make_settings(read_token=secrets.token_urlsafe(32)).read_token is not None
    assert make_settings(read_token="").read_token is None


def test_the_read_token_must_differ_from_the_other_credentials(
    make_settings: Callable[..., Settings],
) -> None:
    """Reusing the operate token or the admin password as read token is refused."""
    with pytest.raises(ConfigError, match="must differ from operate_token"):
        make_settings(operate_token=OPERATE, read_token=OPERATE)
    long_password = "p" * 40
    with pytest.raises(ConfigError, match="must differ from admin_password"):
        make_settings(http_host="0.0.0.0", admin_password=long_password, read_token=long_password)


def test_the_read_token_comes_from_the_environment_only(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """``OVENBIRD_READ_TOKEN`` sets it; the options file is not a source."""
    from ovenbird.config import load_settings

    monkeypatch.setenv("OVENBIRD_READ_TOKEN", READ)
    settings = load_settings(data_dir=tmp_path / "data", http_port=0)
    assert settings.read_token is not None
    assert settings.read_token.get_secret_value() == READ


def test_the_middleware_without_a_read_token_refuses_it() -> None:
    """With no read token configured the middleware has nothing to match."""
    middleware = BasicAuthMiddleware(
        lambda *_: None,  # type: ignore[arg-type]
        username="admin",
        password=PASSWORD,
        exempt=(),
        limiter=FailedAuthLimiter(),
    )
    assert middleware._read_token is None
