"""``GET system/access`` and ``GET openapi.json``: read-only, no secrets, the committed contract."""

from __future__ import annotations

import base64
import json
import logging
import sqlite3
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from ovenbird.api import openapi
from ovenbird.api.app import create_app
from ovenbird.api.models.access import SystemAccess
from ovenbird.api.openapi import DEFAULT_PATH, contract, render
from ovenbird.config import Settings
from ovenbird.configstore import ConfigManager
from ovenbird.control.guard import ModeHold
from ovenbird.runtime import Runtime
from ovenbird.service import build_control
from ovenbird.testing import FakeClock

PASSWORD = "admin-pw-1234567"
OPERATE = "o" * 40
READ = "r" * 40
ACCESS = "/api/v1/system/access"
OPENAPI = "/api/v1/openapi.json"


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


async def no_sleep(_: float) -> None:
    """Skip sleeping."""
    return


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
    """Settings with the admin password, both tokens and a trusted proxy."""
    return make_settings(
        http_host="0.0.0.0",
        admin_username="keeper",
        admin_password=PASSWORD,
        operate_token=OPERATE,
        read_token=READ,
        trusted_proxies="10.0.0.0/8",
        ui_dir=ui_dir,
    )


def bearer(token: str) -> dict[str, str]:
    """Return Bearer authorization headers."""
    return {"Authorization": f"Bearer {token}"}


def basic(user: str = "keeper", password: str = PASSWORD) -> dict[str, str]:
    """Return Basic authorization headers."""
    token = base64.b64encode(f"{user}:{password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


def undeclared(model: BaseModel, path: str = "") -> list[str]:
    """Return the keys of ``model`` (recursively) that its class does not declare."""
    found = [f"{path}{key}" for key in model.model_extra or {}]
    for name in type(model).model_fields:
        value = getattr(model, name)
        if isinstance(value, BaseModel):
            found += undeclared(value, f"{path}{name}.")
    return found


def access(client: TestClient, headers: dict[str, str]) -> dict[str, Any]:
    """Fetch the access page, check its model and caching, and return the body."""
    reply = client.get(ACCESS, headers=headers)
    assert reply.status_code == 200, reply.text
    assert reply.headers["cache-control"] == "no-store"
    body: dict[str, Any] = reply.json()
    assert not undeclared(SystemAccess.model_validate(body))
    return body


def test_admin_sees_the_whole_page(runtime: Runtime, secured: Settings) -> None:
    """An admin gets the login, the token states, the gates, the API paths and itself."""
    with TestClient(create_app(runtime, secured)) as client:
        body = access(client, basic())
    assert body["login"] == {
        "auth": "on",
        "admin_configured": True,
        "admin_password": "set",
        "admin_username": "keeper",
        "ingress": False,
        "trusted_proxies": ["10.0.0.0/8"],
        "env": {
            "auth": "OVENBIRD_AUTH",
            "admin_username": "OVENBIRD_ADMIN_USERNAME",
            "admin_password": "OVENBIRD_ADMIN_PASSWORD",
            "trusted_proxies": "OVENBIRD_TRUSTED_PROXIES",
            "ingress": "OVENBIRD_INGRESS",
        },
    }
    assert body["env_tokens"] == {
        "operate": "set",
        "read": "set",
        "env": {"operate": "OVENBIRD_OPERATE_TOKEN", "read": "OVENBIRD_READ_TOKEN"},
    }
    assert body["api"] == {
        "version": 1,
        "base_path": "api/v1/",
        "openapi_path": "api/v1/openapi.json",
        "websocket_path": "api/v1/ws",
        "ticket_path": "api/v1/live/ticket",
    }
    assert body["caller"] == {"role": "admin", "via": "basic"}


@pytest.mark.parametrize(
    ("headers", "role"), [(bearer(READ), "read"), (bearer(OPERATE), "operate")]
)
def test_below_admin_the_user_name_is_hidden(
    runtime: Runtime, secured: Settings, headers: dict[str, str], role: str
) -> None:
    """The read and operate roles see everything but the admin user name."""
    with TestClient(create_app(runtime, secured)) as client:
        body = access(client, headers)
    assert body["login"]["admin_username"] is None
    assert body["caller"] == {"role": role, "via": "token"}


@pytest.mark.parametrize("headers", [basic(), bearer(READ), bearer(OPERATE)])
def test_no_secret_is_ever_returned(
    runtime: Runtime, secured: Settings, headers: dict[str, str]
) -> None:
    """Neither the password nor a token appears in the body, for any role."""
    with TestClient(create_app(runtime, secured)) as client:
        text = client.get(ACCESS, headers=headers).text
    for secret in (PASSWORD, OPERATE, READ, OPERATE[:12], READ[:12]):
        assert secret not in text


def test_a_login_is_needed(runtime: Runtime, secured: Settings) -> None:
    """Without credentials the page is refused like every API path."""
    with TestClient(create_app(runtime, secured)) as client:
        assert client.get(ACCESS).status_code == 401
        assert client.get(ACCESS, headers=basic(password="wrong-password")).status_code == 401


def test_the_default_gates_refuse_publishing(
    runtime: Runtime, make_settings: Callable[..., Settings], ui_dir: Path
) -> None:
    """A default installation is shadow, commands are not allowed and nothing is published."""
    settings = make_settings(ui_dir=ui_dir)
    with TestClient(create_app(runtime, settings)) as client:
        body = access(client, {})
    gates = body["gates"]
    assert gates["control_mode"] == "shadow"
    assert gates["effective_mode"] == "shadow"
    assert gates["allow_commands"] is False
    assert gates["command_brokers"] == []
    assert gates["broker_listed"] is False
    assert gates["simulation"] is False
    assert gates["publishing"] is False
    assert "control mode is shadow, not auto" in gates["refusals"]
    assert "OVENBIRD_ALLOW_COMMANDS is not true" in gates["refusals"]
    assert gates["env"] == {
        "control_mode": "OVENBIRD_CONTROL_MODE",
        "allow_commands": "OVENBIRD_ALLOW_COMMANDS",
        "command_brokers": "OVENBIRD_COMMAND_BROKERS",
        "simulation": "OVENBIRD_SIMULATION",
    }
    assert body["env_tokens"]["operate"] == "unset"
    assert body["env_tokens"]["read"] == "unset"
    assert body["login"]["admin_password"] == "unset"
    assert body["caller"] == {"role": "read", "via": "anonymous"}


def test_open_gates_follow_the_live_guard(
    runtime: Runtime, make_settings: Callable[..., Settings], ui_dir: Path
) -> None:
    """With every gate open the loop publishes, and a pause shows as the one refusal."""
    settings = make_settings(
        ui_dir=ui_dir,
        control_mode="auto",
        allow_commands=True,
        command_brokers="localhost",
    )
    hold = ModeHold()
    loop, _ = build_control(settings, runtime, None, sleep=no_sleep, hold=hold)
    with TestClient(create_app(runtime, settings, control=loop)) as client:
        running = access(client, {})["gates"]
        hold.paused = True
        paused = access(client, {})["gates"]
    assert running["publishing"] is True
    assert running["refusals"] == []
    assert running["broker_listed"] is True
    assert running["command_brokers"] == ["localhost"]
    assert running["effective_mode"] == "auto"
    assert paused["publishing"] is False
    assert paused["refusals"] == ["control is paused"]
    assert paused["control_mode"] == "auto"
    assert paused["effective_mode"] == "shadow"


def test_with_login_off_the_caller_is_open_admin(
    runtime: Runtime, make_settings: Callable[..., Settings], ui_dir: Path
) -> None:
    """With authentication off a local client is admin by ``open`` and sees ``auth`` off."""
    settings = make_settings(http_host="0.0.0.0", auth="off", ui_dir=ui_dir)
    app = create_app(runtime, settings)
    with TestClient(app, base_url="http://192.168.1.10:8099", client=("192.168.1.20", 5000)) as c:
        body = access(c, {})
    assert body["login"]["auth"] == "off"
    assert body["login"]["admin_configured"] is True
    assert body["caller"] == {"role": "admin", "via": "open"}


def test_the_served_contract_is_the_committed_document(runtime: Runtime, secured: Settings) -> None:
    """``GET openapi.json`` answers the generator's output, which is ``docs/openapi.json``."""
    with TestClient(create_app(runtime, secured)) as client:
        assert client.get(OPENAPI).status_code == 401
        reply = client.get(OPENAPI, headers=bearer(READ))
    assert reply.status_code == 200
    assert reply.headers["content-type"] == "application/json"
    assert reply.headers["cache-control"] == "no-cache"
    expected = render(contract())
    assert reply.content.decode() == expected
    assert DEFAULT_PATH.read_text(encoding="utf-8") == expected, "run make api-schema"
    paths = json.loads(reply.content)["paths"]
    assert "/api/v1/openapi.json" in paths
    assert "/api/v1/system/access" in paths


def test_the_contract_ignores_the_environment(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Environment, options file and supervisor never change the served document."""
    options = tmp_path / "options.json"
    options.write_text(json.dumps({"control_mode": "auto", "http_port": 1}), encoding="utf-8")
    monkeypatch.setenv("OVENBIRD_OPTIONS_FILE", str(options))
    monkeypatch.setenv("OVENBIRD_CONTROL_MODE", "auto")
    monkeypatch.setenv("OVENBIRD_ALLOW_COMMANDS", "true")
    monkeypatch.setenv("OVENBIRD_COMMAND_BROKERS", "localhost")
    monkeypatch.setenv("OVENBIRD_AUTH", "off")
    monkeypatch.setenv("SUPERVISOR_TOKEN", "supervisor-token")
    assert render(contract()) == DEFAULT_PATH.read_text(encoding="utf-8")


def test_building_the_served_contract_logs_nothing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The scratch app's log lines never reach the service log; another thread's still do."""
    monkeypatch.setattr(openapi, "_served", {})
    other = logging.getLogger("ovenbird.test.other")
    caplog.set_level(logging.DEBUG)
    built: list[bytes] = []

    def build() -> None:
        """Build the document while another thread logs."""
        built.append(openapi.served_document(tmp_path))

    worker = threading.Thread(target=build)
    worker.start()
    other.warning("still logged")
    worker.join()
    assert built[0].decode() == DEFAULT_PATH.read_text(encoding="utf-8")
    assert [record.getMessage() for record in caplog.records] == ["still logged"]
    assert openapi.served_document(tmp_path) is built[0]
    assert not list(tmp_path.iterdir())


def test_building_the_contract_closes_its_scratch_store(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The scratch configuration store is closed once the document is built."""
    opened: list[ConfigManager] = []
    real_open = ConfigManager.open

    def tracked(*args: Any, **kwargs: Any) -> ConfigManager:
        """Open a manager and remember it."""
        manager = real_open(*args, **kwargs)
        opened.append(manager)
        return manager

    monkeypatch.setattr(openapi, "_served", {})
    monkeypatch.setattr(ConfigManager, "open", tracked)
    openapi.served_document(tmp_path)
    assert len(opened) == 1
    with pytest.raises(sqlite3.ProgrammingError):
        opened[0].store._conn.execute("SELECT 1")


def test_a_failed_build_is_not_retried_for_a_minute(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A failure answers at once for a minute without rebuilding, then is tried again."""
    calls: list[Path | None] = []
    now = [100.0]

    def broken(scratch_root: Path | None = None) -> dict[str, Any]:
        """Fail like a full disk."""
        calls.append(scratch_root)
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(openapi, "_served", {})
    monkeypatch.setattr(openapi, "contract", broken)
    with caplog.at_level(logging.WARNING, logger="ovenbird.api.openapi"):
        for _ in range(3):
            with pytest.raises(openapi.ContractUnavailableError):
                openapi.served_document(tmp_path, clock=lambda: now[0])
    assert len(calls) == 1
    assert any("contract" in record.getMessage() for record in caplog.records)
    now[0] += openapi.FAILURE_RETRY_S + 1
    with pytest.raises(openapi.ContractUnavailableError):
        openapi.served_document(tmp_path, clock=lambda: now[0])
    assert len(calls) == 2


def test_an_unavailable_contract_answers_503(
    monkeypatch: pytest.MonkeyPatch, runtime: Runtime, secured: Settings
) -> None:
    """The route answers 503 with a retry hint while the document cannot be built."""

    def broken(scratch_root: Path | None = None) -> dict[str, Any]:
        """Fail."""
        raise OSError("no scratch directory")

    monkeypatch.setattr(openapi, "_served", {})
    monkeypatch.setattr(openapi, "contract", broken)
    with TestClient(create_app(runtime, secured)) as client:
        reply = client.get(OPENAPI, headers=bearer(READ))
    assert reply.status_code == 503
    assert reply.headers["retry-after"] == str(int(openapi.FAILURE_RETRY_S))
    assert "contract" in reply.json()["detail"]
