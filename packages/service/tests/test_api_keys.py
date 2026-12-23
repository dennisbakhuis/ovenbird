from __future__ import annotations

import asyncio
import base64
import hashlib
import logging
import sqlite3
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.websockets import WebSocket, WebSocketDisconnect

from ovenbird.api.app import create_app
from ovenbird.api.auth import (
    CLIENT_SCOPE_KEY,
    KEY_SCOPE_KEY,
    PRINCIPAL_SCOPE_KEY,
    ROLE_SCOPE_KEY,
    VIA_SCOPE_KEY,
    LiveTickets,
    Role,
    Via,
    key_principal,
)
from ovenbird.api.ws import RECONNECT_CLOSE, REVOKED_CLOSE, Broadcaster
from ovenbird.config import Settings
from ovenbird.configstore import ConfigManager
from ovenbird.configstore.keys import (
    MAX_ACTIVE_KEYS,
    TOUCH_INTERVAL_S,
    ApiKeys,
    KeyRefusedError,
    KeyRequest,
)
from ovenbird.configstore.store import (
    MAX_OPERATE_ROWS_PER_DAY,
    ApiKeyRow,
    ConfigStore,
)
from ovenbird.runtime import Runtime
from ovenbird.service import build_control
from ovenbird.testing import FakeClock

PASSWORD = "pw-123"
OPERATE = "o" * 40
WRITE = {"Content-Type": "application/json", "X-Ovenbird-Request": "1"}
KEYS = "/api/v1/auth/keys"
PAUSE = "/api/v1/control/pause"
LAN = "192.168.1.20"
DAY_S = 86400.0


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
    """Never wait."""
    return


def basic() -> dict[str, str]:
    """Return the admin's Basic authorization header."""
    token = base64.b64encode(f"admin:{PASSWORD}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


def bearer(secret: str) -> dict[str, str]:
    """Return a Bearer authorization header."""
    return {"Authorization": f"Bearer {secret}"}


@dataclass
class Service:
    """An app over a real configuration store, and what the tests inspect."""

    app: FastAPI
    manager: ConfigManager
    settings: Settings

    @property
    def keys(self) -> ApiKeys:
        """Return the app's key store."""
        keys = self.app.state.keys
        assert isinstance(keys, ApiKeys)
        return keys


def build(settings: Settings) -> Service:
    """Build the app with a configuration manager and a control loop."""
    clock = FakeClock()
    manager = ConfigManager.open(settings, clock, locked={})
    runtime = Runtime(clock=clock, history=OkHistory())
    loop, _ = build_control(
        manager.settings, runtime, None, sleep=no_sleep, hold=manager.hold, config_version=None
    )
    manager.attach(loop, loop.alarms)
    app = create_app(runtime, manager.settings, control=loop, config=manager)
    return Service(app, manager, settings)


@pytest.fixture
def ui_dir(tmp_path: Path) -> Path:
    """Provide a minimal UI directory."""
    ui = tmp_path / "ui"
    ui.mkdir()
    (ui / "index.html").write_text("<!doctype html><title>ovenbird</title>", encoding="utf-8")
    return ui


@pytest.fixture
def secured(make_settings: Callable[..., Settings], ui_dir: Path) -> Settings:
    """Settings with an admin password and the operate token, on all interfaces."""
    return make_settings(
        http_host="0.0.0.0",
        admin_password=PASSWORD,
        operate_token=OPERATE,
        control_mode="auto",
        ui_dir=ui_dir,
    )


@pytest.fixture
def service(secured: Settings) -> Iterator[Service]:
    """Provide the app with login on."""
    built = build(secured)
    yield built
    built.manager.close()


@pytest.fixture
def client(service: Service) -> Iterator[TestClient]:
    """Provide a test client of the login-on app."""
    with TestClient(service.app) as test_client:
        yield test_client


@pytest.fixture
def open_service(make_settings: Callable[..., Settings], ui_dir: Path) -> Iterator[Service]:
    """Provide the app with login off on a LAN bind."""
    built = build(
        make_settings(http_host="0.0.0.0", auth="off", control_mode="auto", ui_dir=ui_dir)
    )
    yield built
    built.manager.close()


@pytest.fixture
def lan(open_service: Service) -> Iterator[TestClient]:
    """Provide a test client of the login-off app connecting from the LAN."""
    with TestClient(
        open_service.app, base_url="http://192.168.1.10:8099", client=(LAN, 50000)
    ) as test_client:
        yield test_client


def create(
    client: TestClient,
    name: str = "mcp laptop",
    role: str = "read",
    *,
    headers: dict[str, str] | None = None,
    **extra: Any,
) -> dict[str, Any]:
    """Create a key as admin and return the 201 body."""
    response = client.post(
        KEYS,
        json={"name": name, "role": role, **extra},
        headers={**WRITE, **(basic() if headers is None else headers)},
    )
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def revoke(client: TestClient, key_id: str, headers: dict[str, str] | None = None) -> Any:
    """Revoke a key as admin and return the response."""
    return client.request(
        "DELETE",
        f"{KEYS}/{key_id}",
        json={},
        headers={**WRITE, **(basic() if headers is None else headers)},
    )


def stored_rows(store: ConfigStore) -> list[tuple[Any, ...]]:
    """Return every ``api_key`` row as stored."""
    return store._conn.execute("SELECT * FROM api_key").fetchall()


def test_a_new_key_has_a_random_secret_with_the_ovb_prefix(client: TestClient) -> None:
    """The secret is ``ovb_`` and 43 URL-safe characters; the answer is not cached."""
    response = client.post(KEYS, json={"name": "a", "role": "read"}, headers={**WRITE, **basic()})
    other = create(client, "b")
    assert response.status_code == 201
    assert response.headers["cache-control"] == "no-store"
    secret = response.json()["secret"]
    assert secret.startswith("ovb_")
    assert len(secret) == 47
    assert secret != other["secret"]
    assert response.json()["key"]["prefix"] == secret[:8]
    assert response.json()["key"]["state"] == "active"
    assert response.json()["key"]["purpose"] == "api"


def test_only_the_hash_and_the_prefix_are_stored(service: Service, client: TestClient) -> None:
    """``config.db``, its snapshot and its WAL hold the SHA-256 of the secret, never the secret."""
    body = create(client)
    secret = body["secret"]
    rows = stored_rows(service.manager.store)
    assert len(rows) == 1
    flat = [str(value) for value in rows[0]]
    assert hashlib.sha256(secret.encode()).hexdigest() in flat
    assert secret[:8] in flat
    assert not any(secret in value for value in flat)
    service.manager.store._conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    data = service.settings.data_dir
    for path in (data / "config.db", data / "config.snapshot.db"):
        assert path.exists()
        assert secret.encode() not in path.read_bytes()


def test_the_secret_is_shown_only_once(service: Service, client: TestClient) -> None:
    """No later answer carries the secret or its hash: not the list, me, audit or revoke."""
    body = create(client)
    secret = body["secret"]
    digest = hashlib.sha256(secret.encode()).hexdigest()
    answers = [
        client.get(KEYS, headers=basic()),
        client.get("/api/v1/auth/me", headers=bearer(secret)),
        client.get("/api/v1/audit", headers=basic()),
        client.get("/api/v1/config/export", headers=basic()),
        client.get("/api/v1/diagnostics", headers=basic()),
        client.get("/api/v1/system/about", headers=basic()),
        revoke(client, body["key"]["id"]),
        client.get(KEYS, headers=basic()),
    ]
    for answer in answers:
        assert answer.status_code == 200, answer.text
        assert secret not in answer.text
        assert secret[4:] not in answer.text
        assert digest not in answer.text


def test_the_list_has_no_secrets_and_shows_the_environment_tokens(client: TestClient) -> None:
    """``GET auth/keys`` lists keys newest first without secret or hash, plus env tokens."""
    first = create(client, "first", "read", purpose="mcp")
    second = create(client, "second", "operate", expires_in_days=30)
    response = client.get(KEYS, headers=basic())
    body = response.json()
    assert response.headers["cache-control"] == "no-store"
    assert [key["name"] for key in body["keys"]] == ["second", "first"]
    assert body["active"] == 2
    assert body["max_active"] == MAX_ACTIVE_KEYS
    assert body["environment"] == [
        {
            "source": "environment",
            "role": "operate",
            "variable": "OVENBIRD_OPERATE_TOKEN",
            "set": True,
        },
        {"source": "environment", "role": "read", "variable": "OVENBIRD_READ_TOKEN", "set": False},
    ]
    listed = body["keys"][1]
    assert set(listed) == {
        "id",
        "name",
        "role",
        "purpose",
        "prefix",
        "state",
        "created_at",
        "created_by",
        "expires_at",
        "last_used_at",
        "last_used_from",
        "revoked_at",
        "revoked_by",
    }
    assert listed["purpose"] == "mcp"
    assert listed["expires_at"] is None
    assert body["keys"][0]["expires_at"] is not None
    assert first["secret"] not in response.text
    assert second["secret"] not in response.text
    assert OPERATE not in response.text


def test_only_admins_manage_keys(client: TestClient) -> None:
    """Keys and tokens below admin can neither list, create nor revoke keys."""
    reader = create(client, "reader")
    operator = create(client, "operator", "operate")
    for headers in (bearer(reader["secret"]), bearer(operator["secret"]), bearer(OPERATE)):
        assert client.get(KEYS, headers=headers).status_code == 403
        made = client.post(KEYS, json={"name": "x", "role": "read"}, headers={**WRITE, **headers})
        assert made.status_code == 403
        assert revoke(client, reader["key"]["id"], headers).status_code == 403
    assert client.get(KEYS).status_code == 401


def test_the_request_rules_apply(client: TestClient) -> None:
    """Creating a key needs the request marker like every state-changing request."""
    response = client.post(
        KEYS,
        json={"name": "x", "role": "read"},
        headers={"Content-Type": "application/json", **basic()},
    )
    assert response.status_code == 403
    assert client.get(KEYS, headers=basic()).json()["keys"] == []


@pytest.mark.parametrize("role", ["admin", "ADMIN", "root", None, 1])
def test_no_admin_key_can_be_made(client: TestClient, role: Any) -> None:
    """Only ``read`` and ``operate`` keys exist."""
    response = client.post(KEYS, json={"name": "x", "role": role}, headers={**WRITE, **basic()})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "role_invalid"


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ({"name": "", "role": "read"}, "name_invalid"),
        ({"name": "x" * 65, "role": "read"}, "name_invalid"),
        ({"name": " padded", "role": "read"}, "name_invalid"),
        ({"name": "tab\there", "role": "read"}, "name_invalid"),
        ({"name": 5, "role": "read"}, "name_invalid"),
        ({"role": "read"}, "name_invalid"),
        ({"name": "x", "role": "read", "purpose": "shell"}, "purpose_invalid"),
        ({"name": "x", "role": "read", "expires_in_days": 0}, "expiry_invalid"),
        ({"name": "x", "role": "read", "expires_in_days": 3651}, "expiry_invalid"),
        ({"name": "x", "role": "read", "expires_in_days": 1.5}, "expiry_invalid"),
        ({"name": "x", "role": "read", "expires_in_days": True}, "expiry_invalid"),
        ({"name": "x", "role": "read", "secret": "ovb_mine"}, "unknown_field"),
    ],
)
def test_invalid_requests_are_refused(client: TestClient, body: dict[str, Any], code: str) -> None:
    """Names, purposes, expiry and unknown fields are checked; nothing is stored."""
    response = client.post(KEYS, json=body, headers={**WRITE, **basic()})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == code
    assert client.get(KEYS, headers=basic()).json()["keys"] == []


def test_a_name_is_unique_among_keys_that_are_not_revoked(client: TestClient) -> None:
    """A name in use (any case) is refused; it is free again once that key is revoked."""
    first = create(client, "MCP laptop")
    taken = client.post(
        KEYS, json={"name": "mcp LAPTOP", "role": "read"}, headers={**WRITE, **basic()}
    )
    assert taken.status_code == 409
    assert taken.json()["detail"]["code"] == "name_taken"
    assert revoke(client, first["key"]["id"]).status_code == 200
    again = create(client, "MCP laptop")
    assert again["key"]["id"] != first["key"]["id"]
    assert len(create(client, "x" * 64)["key"]["name"]) == 64
    assert create(client, "Ünïcode ✓ at home")["key"]["name"] == "Ünïcode ✓ at home"


def test_at_most_32_keys_are_active(service: Service, client: TestClient) -> None:
    """The 33rd key is refused with 409 until one is revoked."""
    made = [create(client, f"key {index}") for index in range(MAX_ACTIVE_KEYS)]
    refused = client.post(
        KEYS, json={"name": "one more", "role": "read"}, headers={**WRITE, **basic()}
    )
    assert refused.status_code == 409
    assert refused.json()["detail"]["code"] == "key_limit"
    assert revoke(client, made[0]["key"]["id"]).status_code == 200
    assert create(client, "one more")["key"]["name"] == "one more"
    assert len(stored_rows(service.manager.store)) == MAX_ACTIVE_KEYS + 1


def test_keys_authenticate_with_their_role(client: TestClient) -> None:
    """A read key reads and is refused a pause; an operate key may pause; neither is admin."""
    reader = create(client, "reader")["secret"]
    operator = create(client, "operator", "operate")["secret"]
    assert client.get("/api/v1/snapshot", headers=bearer(reader)).status_code == 200
    assert client.post(PAUSE, json={}, headers={**WRITE, **bearer(reader)}).status_code == 403
    assert client.post(PAUSE, json={}, headers={**WRITE, **bearer(operator)}).status_code == 200
    assert client.get("/api/v1/config/export", headers=bearer(operator)).status_code == 403
    assert client.get("/api/v1/snapshot", headers=bearer(reader + "x")).status_code == 401


def test_me_reports_the_key(client: TestClient) -> None:
    """``auth/me`` names the key, its role, purpose and expiry; other callers have no key."""
    made = create(client, "assistant", "operate", purpose="mcp", expires_in_days=7)
    body = client.get("/api/v1/auth/me", headers=bearer(made["secret"])).json()
    assert body == {
        "role": "operate",
        "via": "key",
        "admin_configured": True,
        "auth": "on",
        "key": {
            "id": made["key"]["id"],
            "name": "assistant",
            "role": "operate",
            "purpose": "mcp",
            "expires_at": made["key"]["expires_at"],
        },
    }
    assert "key" not in client.get("/api/v1/auth/me", headers=bearer(OPERATE)).json()
    assert "key" not in client.get("/api/v1/auth/me", headers=basic()).json()


def test_a_revoked_key_is_refused_at_once(client: TestClient) -> None:
    """The next request after a revoke gets 401; revoking again is 409, unknown 404."""
    made = create(client)
    secret, key_id = made["secret"], made["key"]["id"]
    assert client.get("/api/v1/snapshot", headers=bearer(secret)).status_code == 200
    response = revoke(client, key_id)
    assert response.status_code == 200
    assert response.json()["key"]["state"] == "revoked"
    assert response.json()["key"]["revoked_by"].startswith("admin from ")
    assert client.get("/api/v1/snapshot", headers=bearer(secret)).status_code == 401
    assert revoke(client, key_id).status_code == 409
    missing = revoke(client, "no-such-key")
    assert missing.status_code == 404
    assert missing.json()["detail"]["code"] == "not_found"
    listed = client.get(KEYS, headers=basic()).json()
    assert listed["keys"][0]["state"] == "revoked"
    assert listed["keys"][0]["revoked_at"] is not None
    assert listed["active"] == 0


def receive_until_closed(ws: Any) -> int:
    """Read messages until the server closes the WebSocket; return the close code."""
    for _ in range(100):
        try:
            ws.receive_json()
        except WebSocketDisconnect as closed:
            return int(closed.code)
    raise AssertionError("the WebSocket stayed open")


def test_revoking_closes_the_keys_websockets(client: TestClient) -> None:
    """A live connection opened with the key closes with 4001; another key's stays open."""
    doomed = create(client, "doomed")
    kept = create(client, "kept")
    with (
        client.websocket_connect("/api/v1/ws", headers=bearer(doomed["secret"])) as ws,
        client.websocket_connect("/api/v1/ws", headers=bearer(kept["secret"])) as other,
    ):
        assert ws.receive_json()["type"] == "snapshot"
        assert other.receive_json()["type"] == "snapshot"
        assert revoke(client, doomed["key"]["id"]).status_code == 200
        assert receive_until_closed(ws) == 4001
        assert other.receive_json()["type"] == "health"
    with (
        pytest.raises(WebSocketDisconnect) as refused,
        client.websocket_connect("/api/v1/ws", headers=bearer(doomed["secret"])) as again,
    ):
        again.receive_json()
    assert refused.value.code == 1008


def test_a_pass_bought_with_a_key_dies_with_the_key(client: TestClient) -> None:
    """A WebSocket pass of a revoked key no longer opens the live connection."""
    made = create(client)
    ticket = client.post(
        "/api/v1/live/ticket", json={}, headers={**WRITE, **bearer(made["secret"])}
    ).json()["ticket"]
    spare = client.post(
        "/api/v1/live/ticket", json={}, headers={**WRITE, **bearer(made["secret"])}
    ).json()["ticket"]
    with client.websocket_connect(f"/api/v1/ws?ticket={ticket}") as ws:
        assert ws.receive_json()["type"] == "snapshot"
        assert revoke(client, made["key"]["id"]).status_code == 200
        assert receive_until_closed(ws) == 4001
    with (
        pytest.raises(WebSocketDisconnect) as refused,
        client.websocket_connect(f"/api/v1/ws?ticket={spare}") as again,
    ):
        again.receive_json()
    assert refused.value.code == 1008


def test_an_expired_key_is_refused(service: Service, client: TestClient) -> None:
    """Past its expiry a key gets 401 and is listed as expired."""
    made = create(client, expires_in_days=1)
    secret = made["secret"]
    assert client.get("/api/v1/snapshot", headers=bearer(secret)).status_code == 200
    later = time.time() + DAY_S + 60
    service.keys._clock = lambda: later
    assert client.get("/api/v1/snapshot", headers=bearer(secret)).status_code == 401
    assert client.get(KEYS, headers=basic()).json()["keys"][0]["state"] == "expired"


def test_wrong_keys_count_toward_the_lockout(client: TestClient) -> None:
    """A guessed key is locked out after the free attempts; a valid key is still served."""
    made = create(client)
    wrong = bearer("ovb_" + "A" * 43)
    codes = [client.get("/api/v1/snapshot", headers=wrong).status_code for _ in range(7)]
    assert codes[:5] == [401] * 5
    assert codes[-1] == 429
    assert client.get("/api/v1/snapshot", headers=bearer(made["secret"])).status_code == 200


def test_the_audit_records_creation_and_revocation_without_secrets(
    service: Service, client: TestClient
) -> None:
    """``key_create`` and ``key_revoke`` name the key, role, purpose and prefix."""
    made = create(client, "assistant", "operate", purpose="mcp")
    revoke(client, made["key"]["id"])
    events = service.manager.store.audit_events(0, float("inf"), 10)
    by_action = {event.action: event for event in events}
    for action in ("key_create", "key_revoke"):
        event = by_action[action]
        assert event.actor.startswith("admin from ")
        assert event.detail["name"] == "assistant"
        assert event.detail["role"] == "operate"
        assert event.detail["purpose"] == "mcp"
        assert event.detail["prefix"] == made["secret"][:8]
        assert made["secret"] not in str(event.detail)
        assert "hash" not in event.detail


def test_a_keys_actions_are_audited_under_its_name(service: Service, client: TestClient) -> None:
    """An operate key's pause is audited as ``key <name> from <ip>``."""
    made = create(client, "ha automation", "operate")
    assert (
        client.post(PAUSE, json={}, headers={**WRITE, **bearer(made["secret"])}).status_code == 200
    )
    pause = service.manager.store.latest_audit("mode_pause")[0]
    assert pause.actor == f"key ha automation from {pause.source_ip}"


def test_a_refused_key_request_is_audited_under_its_name(
    service: Service, client: TestClient
) -> None:
    """A read key refused a pause leaves an ``auth_refused`` row under its own name."""
    made = create(client, "reader")
    client.post(PAUSE, json={}, headers={**WRITE, **bearer(made["secret"])})
    refused = service.manager.store.latest_audit("auth_refused")[0]
    assert refused.actor.startswith("key reader from ")


def test_the_last_use_is_recorded(service: Service, client: TestClient) -> None:
    """A key's use is written with the client address, at most once a minute."""
    made = create(client)
    assert client.get(KEYS, headers=basic()).json()["keys"][0]["last_used_at"] is None
    client.get("/api/v1/snapshot", headers=bearer(made["secret"]))
    listed = client.get(KEYS, headers=basic()).json()["keys"][0]
    assert listed["last_used_at"] is not None
    assert listed["last_used_from"] == "testclient"


def test_use_is_written_at_most_once_a_minute(service: Service) -> None:
    """``touch_due`` lets one write through per key per minute."""
    now = [1000.0]
    keys = ApiKeys(service.manager.store, monotonic=lambda: now[0])
    assert keys.touch_due("a")
    assert not keys.touch_due("a")
    assert keys.touch_due("b")
    now[0] += TOUCH_INTERVAL_S - 1
    assert not keys.touch_due("a")
    now[0] += 1
    assert keys.touch_due("a")


def test_keys_survive_a_restart(secured: Settings) -> None:
    """A key made before a restart still works after it; a revoked one stays revoked."""
    first = build(secured)
    with TestClient(first.app) as client:
        kept = create(client, "kept")
        gone = create(client, "gone")
        revoke(client, gone["key"]["id"])
    first.manager.close()
    second = build(secured)
    try:
        with TestClient(second.app) as client:
            assert client.get("/api/v1/snapshot", headers=bearer(kept["secret"])).status_code == 200
            assert client.get("/api/v1/snapshot", headers=bearer(gone["secret"])).status_code == 401
            states = {
                k["name"]: k["state"] for k in client.get(KEYS, headers=basic()).json()["keys"]
            }
        assert states == {"kept": "active", "gone": "revoked"}
    finally:
        second.manager.close()


def test_the_secret_is_never_logged(client: TestClient, caplog: pytest.LogCaptureFixture) -> None:
    """Creating, using and revoking a key logs no secret."""
    caplog.set_level(logging.DEBUG)
    made = create(client)
    client.get("/api/v1/snapshot", headers=bearer(made["secret"]))
    revoke(client, made["key"]["id"])
    client.get("/api/v1/snapshot", headers=bearer(made["secret"]))
    assert made["secret"] not in caplog.text
    assert made["secret"][4:] not in caplog.text


def test_stored_rows_are_kept_and_a_revocation_is_final(
    service: Service, client: TestClient
) -> None:
    """The table refuses deleting a row, changing a key's identity and undoing a revoke."""
    made = create(client)
    revoke(client, made["key"]["id"])
    conn = service.manager.store._conn
    with pytest.raises(sqlite3.DatabaseError, match="kept"):
        conn.execute("DELETE FROM api_key")
    with pytest.raises(sqlite3.DatabaseError, match="identity"):
        conn.execute("UPDATE api_key SET role = 'operate'")
    with pytest.raises(sqlite3.DatabaseError, match="stays revoked"):
        conn.execute("UPDATE api_key SET revoked_at = NULL")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE api_key SET revoked_at = NULL, role = 'admin'")


def test_the_store_refuses_an_admin_role() -> None:
    """``KeyRequest`` never parses an admin key."""
    with pytest.raises(KeyRefusedError) as refused:
        KeyRequest.parse({"name": "x", "role": "admin"})
    assert refused.value.code == "role_invalid"


def test_login_off_without_a_key_is_admin(lan: TestClient) -> None:
    """With login off a LAN client without credentials stays admin."""
    body = lan.get("/api/v1/auth/me").json()
    assert body == {"role": "admin", "via": "open", "admin_configured": True, "auth": "off"}
    assert lan.get(KEYS).status_code == 200


def test_login_off_a_key_caps_the_role(lan: TestClient) -> None:
    """With login off a read key is read: a pause is refused with 403."""
    made = create(lan, "assistant", headers={})
    secret = made["secret"]
    body = lan.get("/api/v1/auth/me", headers=bearer(secret)).json()
    assert body["role"] == "read"
    assert body["via"] == "key"
    assert body["auth"] == "off"
    assert body["key"]["name"] == "assistant"
    assert lan.post(PAUSE, json={}, headers={**WRITE, **bearer(secret)}).status_code == 403
    admin_only = lan.get(KEYS, headers=bearer(secret))
    assert admin_only.status_code == 403
    assert admin_only.json()["detail"] == "this action needs the admin role"
    operator = create(lan, "operator", "operate", headers={})["secret"]
    assert lan.post(PAUSE, json={}, headers={**WRITE, **bearer(operator)}).status_code == 200
    assert lan.get("/api/v1/config/export", headers=bearer(operator)).status_code == 403


def test_login_off_a_wrong_key_is_401_and_counted(lan: TestClient) -> None:
    """With login off a wrong key never falls back to admin: 401, then 429 when locked."""
    wrong = bearer("ovb_" + "B" * 43)
    first = lan.get("/api/v1/auth/me", headers=wrong)
    assert first.status_code == 401
    assert first.headers["www-authenticate"].startswith("Bearer ")
    codes = [lan.get("/api/v1/auth/me", headers=wrong).status_code for _ in range(6)]
    assert codes[:4] == [401] * 4
    assert codes[-1] == 429
    assert lan.get("/api/v1/auth/me").json()["role"] == "admin"


def test_login_off_a_revoked_or_expired_key_is_401(open_service: Service, lan: TestClient) -> None:
    """With login off a revoked or expired key gets 401, never admin."""
    gone = create(lan, "gone", headers={})
    old = create(lan, "old", headers={}, expires_in_days=1)
    assert revoke(lan, gone["key"]["id"], headers={}).status_code == 200
    assert lan.get("/api/v1/auth/me", headers=bearer(gone["secret"])).status_code == 401
    later = time.time() + 2 * DAY_S
    open_service.keys._clock = lambda: later
    assert lan.get("/api/v1/auth/me", headers=bearer(old["secret"])).status_code == 401


def test_login_off_ignores_a_basic_header(lan: TestClient) -> None:
    """With login off a Basic header is ignored as before: the LAN client stays admin."""
    body = lan.get("/api/v1/auth/me", headers=basic()).json()
    assert body["role"] == "admin"
    assert body["via"] == "open"


def test_login_off_revoking_closes_the_keys_websocket(lan: TestClient) -> None:
    """With login off a key's live connection (header or pass) closes when it is revoked."""
    made = create(lan, headers={})
    ticket = lan.post(
        "/api/v1/live/ticket", json={}, headers={**WRITE, **bearer(made["secret"])}
    ).json()["ticket"]
    with (
        lan.websocket_connect("/api/v1/ws", headers=bearer(made["secret"])) as ws,
        lan.websocket_connect(f"/api/v1/ws?ticket={ticket}") as passed,
        lan.websocket_connect("/api/v1/ws") as admin,
    ):
        assert ws.receive_json()["type"] == "snapshot"
        assert passed.receive_json()["type"] == "snapshot"
        assert admin.receive_json()["type"] == "snapshot"
        assert revoke(lan, made["key"]["id"], headers={}).status_code == 200
        assert receive_until_closed(ws) == 4001
        assert receive_until_closed(passed) == 4001
        assert admin.receive_json()["type"] == "health"


def test_each_principal_is_budgeted_by_what_authenticated_it(
    service: Service, client: TestClient
) -> None:
    """A key's rows carry its id, the operate token's its name; the admin's carry none."""
    made = create(client, "ha automation", "operate")
    resume = "/api/v1/control/resume"
    assert (
        client.post(PAUSE, json={}, headers={**WRITE, **bearer(made["secret"])}).status_code == 200
    )
    assert client.post(resume, json={}, headers={**WRITE, **bearer(OPERATE)}).status_code == 200
    assert client.post(PAUSE, json={}, headers={**WRITE, **basic()}).status_code == 200
    rows = service.manager.store._conn.execute(
        "SELECT action, principal FROM audit WHERE action LIKE 'mode_%' ORDER BY id"
    ).fetchall()
    assert rows == [
        ("mode_pause", key_principal(made["key"]["id"])),
        ("mode_resume", "operate token"),
        ("mode_pause", None),
    ]


def test_operate_keys_have_separate_daily_budgets(service: Service) -> None:
    """One key's operate rows never use up another key's or the operate token's budget."""
    store = service.manager.store
    now = time.time()
    for index in range(MAX_OPERATE_ROWS_PER_DAY):
        actor = f"key a from 10.0.{index // 250}.{index % 250}"
        assert store.audit(now + index, actor, "boost", {}, budget="key:a")
    assert not store.audit(now + 600, "key a from 10.9.9.9", "boost", {}, budget="key:a")
    assert store.audit(now + 600, "key a from 10.9.9.9", "boost", {}, budget="key:b")
    assert store.audit(now + 600, "key a from 10.9.9.9", "boost", {})
    assert store.audit(
        now + 600, "operate token from 10.9.9.9", "boost", {}, budget="operate token"
    )


class QuietWebSocket:
    """WebSocket stand-in that accepts, sends nothing back and records its close code."""

    def __init__(self, scope: dict[str, Any]) -> None:
        """Start open, with the scope the middleware would stamp."""
        self.scope = scope
        self.client = None
        self.closed_with: int | None = None

    async def accept(self) -> None:
        """Accept the connection."""
        return

    async def send_text(self, text: str) -> None:
        """Take the text."""
        return

    async def receive(self) -> dict[str, Any]:
        """Wait for ever: the client says nothing."""
        await asyncio.Event().wait()
        return {}

    async def close(self, code: int = 1000, reason: str | None = None) -> None:
        """Record the close code."""
        self.closed_with = code


async def test_a_live_connection_ends_when_its_key_expires() -> None:
    """A connection opened with a key closes with the reconnect code at the key's expiry."""
    key = ApiKeyRow(
        "k1", "short", "read", "api", "0" * 64, "ovb_abcd", 0.0, "admin", time.time() + 0.05
    )
    socket = QuietWebSocket(
        {
            CLIENT_SCOPE_KEY: "10.0.0.7",
            ROLE_SCOPE_KEY: Role.READ,
            VIA_SCOPE_KEY: Via.KEY,
            PRINCIPAL_SCOPE_KEY: key_principal(key.id),
            KEY_SCOPE_KEY: key,
        }
    )
    broadcaster = Broadcaster(Runtime(clock=FakeClock(), history=OkHistory()))
    await asyncio.wait_for(broadcaster.serve(cast(WebSocket, socket)), 2)
    assert socket.closed_with == RECONNECT_CLOSE


async def test_close_principal_ends_only_that_principals_connections() -> None:
    """``close_principal`` closes the key's connections with 4001 and leaves the others."""
    broadcaster = Broadcaster(Runtime(clock=FakeClock(), history=OkHistory()))
    sockets = [
        QuietWebSocket(
            {CLIENT_SCOPE_KEY: f"10.0.0.{n}", ROLE_SCOPE_KEY: Role.READ, PRINCIPAL_SCOPE_KEY: p}
        )
        for n, p in enumerate(["key:a", "key:a", "key:b"])
    ]
    tasks = [asyncio.create_task(broadcaster.serve(cast(WebSocket, s))) for s in sockets]
    await asyncio.sleep(0.05)
    assert broadcaster.close_principal("key:a") == 2
    await asyncio.wait_for(asyncio.gather(tasks[0], tasks[1]), 2)
    assert [s.closed_with for s in sockets] == [REVOKED_CLOSE, REVOKED_CLOSE, None]
    assert broadcaster.close_principal("key:a") == 0
    tasks[2].cancel()
    await asyncio.gather(tasks[2], return_exceptions=True)


def no_space() -> None:
    """Fail like a full disk."""
    raise OSError(28, "No space left on device")


def test_a_failed_snapshot_never_stops_a_revoke(
    service: Service,
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """With the snapshot failing, a revoke still closes the key's sockets and is audited."""
    made = create(client)
    monkeypatch.setattr(service.manager.store, "snapshot", no_space)
    with client.websocket_connect("/api/v1/ws", headers=bearer(made["secret"])) as ws:
        assert ws.receive_json()["type"] == "snapshot"
        with caplog.at_level(logging.WARNING, logger="ovenbird.configstore.keys"):
            response = revoke(client, made["key"]["id"])
        assert response.status_code == 200
        assert receive_until_closed(ws) == 4001
    assert client.get("/api/v1/snapshot", headers=bearer(made["secret"])).status_code == 401
    assert [e.detail["id"] for e in service.manager.store.latest_audit("key_revoke")] == [
        made["key"]["id"]
    ]
    assert any("snapshot" in record.getMessage() for record in caplog.records)


def test_a_failed_snapshot_never_loses_a_new_key(
    service: Service,
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """With the snapshot failing, a new key is still answered with its secret and audited."""
    monkeypatch.setattr(service.manager.store, "snapshot", no_space)
    with caplog.at_level(logging.WARNING, logger="ovenbird.configstore.keys"):
        made = create(client, "kept", "operate")
    assert client.get("/api/v1/snapshot", headers=bearer(made["secret"])).status_code == 200
    assert [e.detail["id"] for e in service.manager.store.latest_audit("key_create")] == [
        made["key"]["id"]
    ]
    assert any("snapshot" in record.getMessage() for record in caplog.records)
    assert made["secret"] not in caplog.text


def test_a_pass_bought_with_a_key_carries_the_key(client: TestClient) -> None:
    """A WebSocket opened with a key's pass is that key's: its scope names the key."""
    made = create(client, "pass holder", expires_in_days=1)
    ticket = client.post(
        "/api/v1/live/ticket", json={}, headers={**WRITE, **bearer(made["secret"])}
    ).json()["ticket"]
    seen: dict[str, Any] = {}
    app = cast(Any, client.app)
    serve = app.state.broadcaster.serve

    async def spy(websocket: WebSocket) -> None:
        """Note the key the middleware stamped, then serve."""
        seen["key"] = websocket.scope.get(KEY_SCOPE_KEY)
        seen["via"] = websocket.scope.get(VIA_SCOPE_KEY)
        await serve(websocket)

    app.state.broadcaster.serve = spy
    with client.websocket_connect(f"/api/v1/ws?ticket={ticket}") as ws:
        assert ws.receive_json()["type"] == "snapshot"
    assert seen["via"] is Via.TICKET
    assert seen["key"] is not None
    assert seen["key"].id == made["key"]["id"]
    assert seen["key"].expires_at is not None


def test_login_off_a_pass_bought_with_a_key_carries_the_key(lan: TestClient) -> None:
    """With login off a key's pass also stamps the key, so its expiry ends the socket."""
    made = create(lan, "assistant", headers={}, expires_in_days=1)
    ticket = lan.post(
        "/api/v1/live/ticket", json={}, headers={**WRITE, **bearer(made["secret"])}
    ).json()["ticket"]
    seen: dict[str, Any] = {}
    app = cast(Any, lan.app)
    serve = app.state.broadcaster.serve

    async def spy(websocket: WebSocket) -> None:
        """Note the role and key the middleware stamped, then serve."""
        seen["role"] = websocket.scope.get(ROLE_SCOPE_KEY)
        seen["key"] = websocket.scope.get(KEY_SCOPE_KEY)
        await serve(websocket)

    app.state.broadcaster.serve = spy
    with lan.websocket_connect(f"/api/v1/ws?ticket={ticket}") as ws:
        assert ws.receive_json()["type"] == "snapshot"
    assert seen["role"] is Role.READ
    assert seen["key"].id == made["key"]["id"]


async def test_a_pass_opened_socket_ends_when_its_key_expires() -> None:
    """A connection opened with a key's pass closes with the reconnect code at the expiry."""
    key = ApiKeyRow(
        "k2", "short", "read", "api", "1" * 64, "ovb_efgh", 0.0, "admin", time.time() + 0.05
    )
    passes = LiveTickets()
    claimed = passes.claim(passes.issue(Role.READ, key_principal(key.id), key))
    assert claimed is not None
    assert claimed.key is key
    socket = QuietWebSocket(
        {
            CLIENT_SCOPE_KEY: "10.0.0.8",
            ROLE_SCOPE_KEY: claimed.role,
            VIA_SCOPE_KEY: Via.TICKET,
            PRINCIPAL_SCOPE_KEY: claimed.principal,
            KEY_SCOPE_KEY: claimed.key,
        }
    )
    broadcaster = Broadcaster(Runtime(clock=FakeClock(), history=OkHistory()))
    await asyncio.wait_for(broadcaster.serve(cast(WebSocket, socket)), 2)
    assert socket.closed_with == RECONNECT_CLOSE


@pytest.mark.parametrize(
    "header",
    [
        "Bearer\tabc",
        "Token abc",
        "Bearerx abc",
        "ovb_" + "C" * 43,
        "Digest username=x",
        "Basic abc",
        "Basic " + base64.b64encode(b"no-colon").decode(),
    ],
)
def test_login_off_a_header_that_is_not_basic_or_a_key_is_401(lan: TestClient, header: str) -> None:
    """With login off any other credential is refused with the Bearer challenge, not admin."""
    response = lan.get("/api/v1/auth/me", headers={"Authorization": header})
    assert response.status_code == 401
    assert response.headers["www-authenticate"].startswith("Bearer ")


def test_login_off_malformed_headers_count_toward_the_lockout(lan: TestClient) -> None:
    """Repeated malformed credentials are locked out like a wrong key."""
    header = {"Authorization": "Token abc"}
    codes = [lan.get("/api/v1/auth/me", headers=header).status_code for _ in range(7)]
    assert codes[:5] == [401] * 5
    assert codes[-1] == 429


def test_login_off_an_empty_header_is_no_credential(lan: TestClient) -> None:
    """An empty or blank Authorization header is the same as none: open admin."""
    for header in ("", "   "):
        body = lan.get("/api/v1/auth/me", headers={"Authorization": header}).json()
        assert (body["role"], body["via"]) == ("admin", "open")


@pytest.mark.parametrize("name", ["laptop from home", "x FROM y", "a From b"])
def test_a_name_never_holds_from(client: TestClient, name: str) -> None:
    """A name with `` from `` would make the audit actor ambiguous: refused."""
    response = client.post(KEYS, json={"name": name, "role": "read"}, headers={**WRITE, **basic()})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "name_invalid"
    assert "from" in response.json()["detail"]["message"]


def test_names_are_unique_under_unicode_case_folding(client: TestClient) -> None:
    """Names differing only in Unicode case (or composition) are the same name."""
    create(client, "Café")
    create(client, "Straße")
    for twin in ("CAFÉ", "cafe\u0301", "STRASSE"):
        taken = client.post(KEYS, json={"name": twin, "role": "read"}, headers={**WRITE, **basic()})
        assert taken.status_code == 409, twin
        assert taken.json()["detail"]["code"] == "name_taken"
    assert create(client, "Cafe")["key"]["name"] == "Cafe"


def test_an_admin_named_like_a_key_is_never_budgeted(
    make_settings: Callable[..., Settings], ui_dir: Path
) -> None:
    """The budget follows the authenticated principal, not the text of the audit actor.

    An admin named ``key a`` and a key named ``a`` are both audited as ``key a from
    <ip>``: the admin's rows never use up the key's budget and the key's full budget
    never drops the admin's rows.
    """
    service = build(
        make_settings(
            http_host="0.0.0.0",
            admin_username="key a",
            admin_password=PASSWORD,
            control_mode="auto",
            ui_dir=ui_dir,
        )
    )
    admin = {"Authorization": "Basic " + base64.b64encode(f"key a:{PASSWORD}".encode()).decode()}
    try:
        with TestClient(service.app) as client:
            made = create(client, "a", "operate", headers=admin)
            key = bearer(made["secret"])
            store = service.manager.store
            now = service.manager.clock().wall.timestamp()
            for index in range(MAX_OPERATE_ROWS_PER_DAY):
                assert store.audit(now - 600 + index / 10, "key a from testclient", "boost", {})
            assert client.post(PAUSE, json={}, headers={**WRITE, **key}).status_code == 200
            assert len(store.latest_audit("mode_pause")) == 1
            budget = key_principal(made["key"]["id"])
            for index in range(MAX_OPERATE_ROWS_PER_DAY):
                store.audit(now - 300 + index / 10, "key a from testclient", "boost", budget=budget)
            resume = "/api/v1/control/resume"
            assert client.post(resume, json={}, headers={**WRITE, **admin}).status_code == 200
            assert len(store.latest_audit("mode_resume")) == 1
            assert client.post(PAUSE, json={}, headers={**WRITE, **key}).status_code == 200
            assert len(store.latest_audit("mode_pause")) == 1
    finally:
        service.manager.close()
