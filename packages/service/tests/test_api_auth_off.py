from __future__ import annotations

import json
import logging
from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from ovenbird.__main__ import main
from ovenbird.api.app import create_app
from ovenbird.api.auth import is_local_client
from ovenbird.config import ENV_ONLY_FIELDS, ConfigError, Settings, load_settings
from ovenbird.configstore import NEVER_IN_STORE
from ovenbird.runtime import Runtime
from ovenbird.testing import FakeClock

LAN = "192.168.1.20"
PUBLIC = "203.0.113.7"
PROXY = "10.0.0.1"
PAUSE = "/api/v1/control/pause"
WRITE_MARKERS = {"Content-Type": "application/json", "X-Ovenbird-Request": "1"}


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
def open_lan(make_settings: Callable[..., Settings], ui_dir: Path) -> Settings:
    """Provide settings with authentication off on an all-interfaces bind."""
    return make_settings(http_host="0.0.0.0", auth="off", ui_dir=ui_dir)


def lan_client(app: object, host: str = LAN, base: str = "http://192.168.1.10:8099") -> TestClient:
    """Return a test client connecting from ``host``."""
    return TestClient(app, base_url=base, client=(host, 50000))  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",
        "::1",
        "10.1.2.3",
        "172.16.0.1",
        "172.31.255.254",
        "192.168.0.1",
        "169.254.10.10",
        "fe80::1",
        "fd12:3456::1",
        "::ffff:192.168.1.1",
    ],
)
def test_local_client_addresses(address: str) -> None:
    """Loopback, RFC 1918, link-local and IPv6 ULA addresses count as local."""
    assert is_local_client(address)


@pytest.mark.parametrize(
    "address",
    ["8.8.8.8", "172.32.0.1", "100.64.0.1", "2001:db8::1", "unknown", "testclient", ""],
)
def test_other_client_addresses_are_not_local(address: str) -> None:
    """Public, CGNAT, documentation and unparsable addresses are not local."""
    assert not is_local_client(address)


def test_auth_off_accepts_a_lan_bind_without_password(open_lan: Settings) -> None:
    """With authentication off a non-loopback bind needs no admin password."""
    assert open_lan.auth_off
    assert not open_lan.auth_required


def test_auth_is_on_by_default(make_settings: Callable[..., Settings]) -> None:
    """Authentication is on unless switched off."""
    settings = make_settings()
    assert settings.auth == "on"
    assert not settings.auth_off


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        ({"admin_password": "a-long-enough-pw"}, "admin_password"),
        ({"operate_token": "o" * 40}, "operate_token"),
        ({"read_token": "r" * 40}, "read_token"),
        ({"ingress": True}, "Home Assistant app"),
    ],
)
def test_auth_off_refuses_credentials_and_ingress(
    make_settings: Callable[..., Settings], extra: dict[str, object], message: str
) -> None:
    """Authentication off together with a credential or ingress is refused at start."""
    with pytest.raises(ConfigError, match=message):
        make_settings(http_host="0.0.0.0", auth="off", **extra)


def test_auth_off_comes_from_the_environment(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """``OVENBIRD_AUTH=off`` switches authentication off; other values are refused."""
    monkeypatch.setenv("OVENBIRD_AUTH", "OFF")
    monkeypatch.setenv("OVENBIRD_HTTP_HOST", "0.0.0.0")
    assert load_settings(data_dir=tmp_path / "data", http_port=0).auth_off
    monkeypatch.setenv("OVENBIRD_AUTH", "maybe")
    with pytest.raises(ConfigError, match="auth"):
        load_settings(data_dir=tmp_path / "data", http_port=0)


def test_auth_off_is_not_read_from_the_options_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Like ``allow_commands``, an options file cannot switch authentication off."""
    options = tmp_path / "options.json"
    options.write_text(json.dumps({"auth": "off"}), encoding="utf-8")
    monkeypatch.setenv("OVENBIRD_OPTIONS_FILE", str(options))
    assert "auth" in ENV_ONLY_FIELDS
    settings = load_settings(data_dir=tmp_path / "data", http_port=0)
    assert not settings.auth_off


def test_auth_and_trusted_proxies_never_come_from_the_store() -> None:
    """The configuration store can neither hold nor change these local decisions."""
    assert {"auth", "trusted_proxies"} <= NEVER_IN_STORE


def test_a_lan_client_acts_as_admin(runtime: Runtime, open_lan: Settings) -> None:
    """A private client is served as admin through open access."""
    with lan_client(create_app(runtime, open_lan)) as client:
        assert client.get("/api/v1/snapshot").status_code == 200
        me = client.get("/api/v1/auth/me").json()
        assert me == {"role": "admin", "via": "open", "admin_configured": True, "auth": "off"}
        response = client.post(PAUSE, json={}, headers=WRITE_MARKERS)
        assert response.status_code == 409
        assert "configuration store" in response.json()["detail"]


def test_a_public_client_is_refused(runtime: Runtime, open_lan: Settings) -> None:
    """A client outside the local network gets 403 with authentication off."""
    with lan_client(create_app(runtime, open_lan), PUBLIC) as client:
        response = client.get("/api/v1/snapshot")
        assert response.status_code == 403
        assert "local network" in response.json()["detail"]
        assert client.get("/api/v1/health").status_code == 200


def test_a_public_client_cannot_open_the_websocket(runtime: Runtime, open_lan: Settings) -> None:
    """A WebSocket handshake from outside the local network is closed with 1008."""
    with lan_client(create_app(runtime, open_lan), PUBLIC) as client:
        with (
            pytest.raises(WebSocketDisconnect) as excinfo,
            client.websocket_connect("/api/v1/ws") as ws,
        ):
            ws.receive_json()
        assert excinfo.value.code == 1008


def test_forwarded_for_from_an_untrusted_peer_is_never_honoured(
    runtime: Runtime, open_lan: Settings
) -> None:
    """Without a trusted proxy X-Forwarded-For never makes a public client local."""
    with lan_client(create_app(runtime, open_lan), PUBLIC) as client:
        spoofed = client.get("/api/v1/snapshot", headers={"X-Forwarded-For": LAN})
        assert spoofed.status_code == 403


@pytest.mark.parametrize(
    "header",
    [
        {"X-Forwarded-For": PUBLIC},
        {"Forwarded": f"for={PUBLIC}"},
        {"X-Real-IP": PUBLIC},
        {"X-Forwarded-Host": "ovenbird.example.org"},
    ],
)
def test_a_forwarded_request_from_an_untrusted_proxy_is_refused(
    runtime: Runtime, open_lan: Settings, header: dict[str, str]
) -> None:
    """A proxy route (private peer, forwarding header) is refused until the proxy is trusted."""
    with lan_client(create_app(runtime, open_lan), PROXY) as client:
        response = client.get("/api/v1/snapshot", headers=header)
        assert response.status_code == 403
        assert "OVENBIRD_TRUSTED_PROXIES" in response.json()["detail"]
        assert client.get("/api/v1/snapshot").status_code == 200


def test_a_forwarded_websocket_from_an_untrusted_proxy_is_closed(
    runtime: Runtime, open_lan: Settings
) -> None:
    """A WebSocket handshake through an untrusted proxy is closed with 1008."""
    with lan_client(create_app(runtime, open_lan), PROXY) as client:
        with (
            pytest.raises(WebSocketDisconnect) as excinfo,
            client.websocket_connect("/api/v1/ws", headers={"X-Forwarded-For": LAN}) as ws,
        ):
            ws.receive_json()
        assert excinfo.value.code == 1008


def test_forwarding_headers_do_not_matter_with_auth_on(
    runtime: Runtime, make_settings: Callable[..., Settings], ui_dir: Path
) -> None:
    """The proxy guard belongs to authentication off; a loopback service still serves."""
    with TestClient(create_app(runtime, make_settings(ui_dir=ui_dir))) as client:
        response = client.get("/api/v1/snapshot", headers={"X-Forwarded-For": PUBLIC})
        assert response.status_code == 200


def test_a_trusted_proxy_forwards_the_client_address(
    runtime: Runtime, make_settings: Callable[..., Settings], ui_dir: Path
) -> None:
    """Behind a trusted proxy the forwarded client decides, so a public route stays closed."""
    settings = make_settings(
        http_host="0.0.0.0", auth="off", trusted_proxies=f"{PROXY}/32", ui_dir=ui_dir
    )
    app = create_app(runtime, settings)
    with lan_client(app, PROXY) as client:
        public = client.get("/api/v1/snapshot", headers={"X-Forwarded-For": f"{LAN}, {PUBLIC}"})
        assert public.status_code == 403
        local = client.get("/api/v1/snapshot", headers={"X-Forwarded-For": f"{PUBLIC}, {LAN}"})
        assert local.status_code == 200
        broken = client.get("/api/v1/snapshot", headers={"X-Forwarded-For": "not-an-address"})
        assert broken.status_code == 403


@pytest.mark.parametrize(
    "header",
    [
        {},
        {"X-Forwarded-For": ""},
        {"X-Forwarded-For": " , "},
        {"Forwarded": f"for={PUBLIC}"},
        {"X-Real-IP": PUBLIC},
    ],
)
def test_a_trusted_proxy_without_forwarded_for_is_refused(
    runtime: Runtime, make_settings: Callable[..., Settings], ui_dir: Path, header: dict[str, str]
) -> None:
    """A trusted proxy that does not name the client in X-Forwarded-For gets no admin."""
    settings = make_settings(
        http_host="0.0.0.0", auth="off", trusted_proxies=f"{PROXY}/32", ui_dir=ui_dir
    )
    with lan_client(create_app(runtime, settings), PROXY) as client:
        response = client.get("/api/v1/snapshot", headers=header)
        assert response.status_code == 403
        assert "X-Forwarded-For" in response.json()["detail"]
        assert client.get("/api/v1/health").status_code == 200


@pytest.mark.parametrize(
    "header",
    [
        {"X-Forwarded-Proto": "https"},
        {"Via": "1.1 proxy"},
        {"CF-Connecting-IP": PUBLIC},
        {"True-Client-IP": PUBLIC},
    ],
)
def test_other_proxy_headers_from_an_untrusted_peer_are_refused(
    runtime: Runtime, open_lan: Settings, header: dict[str, str]
) -> None:
    """Any proxy header from an untrusted peer marks a proxy route and is refused."""
    with lan_client(create_app(runtime, open_lan), PROXY) as client:
        assert client.get("/api/v1/snapshot", headers=header).status_code == 403


@pytest.mark.parametrize("host", ["203.0.113.9", "[2001:db8::1]", "8.8.8.8:8099"])
def test_a_public_ip_host_is_refused(runtime: Runtime, open_lan: Settings, host: str) -> None:
    """A public address in Host (a mistaken port forward) is turned away."""
    with lan_client(create_app(runtime, open_lan), base=f"http://{host}") as client:
        assert client.get("/api/v1/snapshot").status_code == 400


def test_request_rules_stay_active(runtime: Runtime, open_lan: Settings) -> None:
    """Cross-site and marker rules still refuse state-changing requests."""
    with lan_client(create_app(runtime, open_lan)) as client:
        no_marker = client.post(PAUSE, json={})
        assert no_marker.status_code == 403
        cross_site = client.post(
            PAUSE, json={}, headers={**WRITE_MARKERS, "Sec-Fetch-Site": "cross-site"}
        )
        assert cross_site.status_code == 403
        foreign = client.post(
            PAUSE, json={}, headers={**WRITE_MARKERS, "Origin": "https://evil.example"}
        )
        assert foreign.status_code == 403


def test_the_websocket_origin_check_stays_active(runtime: Runtime, open_lan: Settings) -> None:
    """A foreign page cannot open the live feed of an open installation."""
    with lan_client(create_app(runtime, open_lan)) as client:
        with client.websocket_connect("/api/v1/ws") as ws:
            assert ws.receive_json()["type"] == "snapshot"
        with (
            pytest.raises(WebSocketDisconnect) as excinfo,
            client.websocket_connect(
                "/api/v1/ws", headers={"Origin": "https://evil.example"}
            ) as ws,
        ):
            ws.receive_json()
        assert excinfo.value.code == 1008


def test_security_headers_stay(runtime: Runtime, open_lan: Settings) -> None:
    """Responses of an open installation keep the security headers."""
    with lan_client(create_app(runtime, open_lan)) as client:
        headers = client.get("/api/v1/snapshot").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert "frame-ancestors" in headers["content-security-policy"]


@pytest.mark.parametrize(
    "host",
    ["192.168.1.10:8099", "[fd00::5]:8099", "ovenbird", "ovenbird.local", "pump.home.arpa"],
)
def test_lan_host_names_are_served(runtime: Runtime, open_lan: Settings, host: str) -> None:
    """Addresses, single-label and local-only names reach an open installation."""
    with lan_client(create_app(runtime, open_lan), base=f"http://{host}") as client:
        assert client.get("/api/v1/snapshot").status_code == 200


@pytest.mark.parametrize("host", ["evil.example", "192.168.1.10.evil.example"])
def test_a_public_host_name_is_refused(runtime: Runtime, open_lan: Settings, host: str) -> None:
    """A public Host name (DNS rebinding) cannot reach an open installation."""
    with lan_client(create_app(runtime, open_lan), base=f"http://{host}") as client:
        response = client.get("/api/v1/snapshot")
        assert response.status_code == 400
        assert response.json() == {"detail": "invalid host"}


def test_an_allowed_origin_host_is_served(
    runtime: Runtime, make_settings: Callable[..., Settings], ui_dir: Path
) -> None:
    """The host of an allowed origin reaches an open installation."""
    settings = make_settings(
        http_host="0.0.0.0",
        auth="off",
        http_allowed_origins="https://pump.example",
        ui_dir=ui_dir,
    )
    with lan_client(create_app(runtime, settings), base="http://pump.example") as client:
        assert client.get("/api/v1/snapshot").status_code == 200


def test_auth_me_reports_auth_on(
    runtime: Runtime, make_settings: Callable[..., Settings], ui_dir: Path
) -> None:
    """With authentication on ``auth/me`` says so."""
    with TestClient(create_app(runtime, make_settings(ui_dir=ui_dir))) as client:
        assert client.get("/api/v1/auth/me").json()["auth"] == "on"


def test_auth_off_is_logged_at_start(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, tmp_path: Path
) -> None:
    """The service warns at start that authentication is off."""
    monkeypatch.setenv("OVENBIRD_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("OVENBIRD_AUTH", "off")
    monkeypatch.setenv("OVENBIRD_HTTP_HOST", "0.0.0.0")

    async def stop_at_once(settings: Settings) -> None:
        """Return at once instead of running the service."""
        return

    monkeypatch.setattr("ovenbird.__main__.run_until_terminated", stop_at_once)
    with caplog.at_level(logging.WARNING):
        assert main([]) == 0
    assert any("authentication is off" in record.getMessage() for record in caplog.records)
