"""ntfy and the dead-man ping set in the app: stored like Telegram, locked by the environment."""

from __future__ import annotations

import asyncio
import base64
import json
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from ovenbird.api.app import create_app
from ovenbird.config import ConfigError, Settings
from ovenbird.configstore import Actor, ConfigManager, ConfigRefusedError, Source, provided_sources
from ovenbird.configstore.fields import schema_payload
from ovenbird.notify.notifier import TEST_SPACING_S, Notifier
from ovenbird.notify.transport import HttpRequest
from ovenbird.runtime import Runtime
from ovenbird.service import build_service
from ovenbird.system.diagnostics import bundle
from ovenbird.system.facts import Facts
from ovenbird.testing import FakeClock
from ovenbird.trial.supervision import Supervision

NTFY_URL = "https://ntfy.example.test"
TOPIC = "ovenbird-topic-secret"
NTFY_TOKEN = "tk_ntfy_token_secret"
DEADMAN = "https://hc.example.test/ping/deadman-secret-uuid"
WEBHOOK = "http://192.0.2.20:8123/api/webhook/webhook-secret-id"
SECRETS = (TOPIC, NTFY_TOKEN, DEADMAN, "deadman-secret-uuid", "webhook-secret-id")
ACTOR = Actor("admin from 10.0.0.2", "10.0.0.2")
PASSWORD = "pw-123"
MARK = {"X-Ovenbird-Request": "1"}
POLLS = 1000
ALL = {
    "notify_ntfy_url": NTFY_URL,
    "notify_ntfy_topic": TOPIC,
    "notify_ntfy_token": NTFY_TOKEN,
    "notify_deadman_url": DEADMAN,
    "notify_deadman_interval_s": 120,
    "notify_deadman_allow_http": False,
}


class Transport:
    """Fake transport: records requests and fails the hosts listed in ``failing``."""

    def __init__(self) -> None:
        """Start with every host accepting."""
        self.requests: list[HttpRequest] = []
        self.failing: dict[str, Exception] = {}

    def __call__(self, request: HttpRequest) -> int:
        """Record the request, then raise the host's error or return 200."""
        self.requests.append(request)
        for host, error in self.failing.items():
            if host in request.url:
                raise error
        return 200

    def to(self, host: str) -> list[HttpRequest]:
        """Return the requests sent to URLs containing ``host``."""
        return [request for request in self.requests if host in request.url]


class Ticker:
    """Manually advanced monotonic clock."""

    def __init__(self) -> None:
        """Start at zero."""
        self.t = 0.0

    def __call__(self) -> float:
        """Return the current monotonic time in seconds."""
        return self.t


def basic(password: str = PASSWORD) -> dict[str, str]:
    """Return Basic-auth headers for the admin user."""
    return {"Authorization": "Basic " + base64.b64encode(f"admin:{password}".encode()).decode()}


def leaks(text: str) -> list[str]:
    """Return the secrets that appear in ``text``."""
    return [secret for secret in SECRETS if secret in text]


def test_ntfy_and_the_dead_man_ping_are_stored_outside_the_versions(
    make_settings: Callable[..., Settings],
) -> None:
    """The six fields live in the connection table; secrets write-only, audited without them."""
    manager = ConfigManager.open(make_settings(), FakeClock(), locked={})
    seen: list[Settings] = []
    manager.notify_listeners.append(seen.append)
    result = manager.set_notify(ALL, ACTOR)
    fields = result["config"]["fields"]
    for name in ("notify_ntfy_topic", "notify_ntfy_token", "notify_deadman_url"):
        assert (fields[name]["value"], fields[name]["stored"], fields[name]["source"]) == (
            "set",
            "set",
            "store",
        )
    assert fields["notify_ntfy_url"]["value"] == NTFY_URL
    assert fields["notify_deadman_interval_s"]["value"] == 120.0
    assert fields["notify_deadman_allow_http"]["value"] is False
    assert manager.version is None
    assert seen[-1].notify_deadman_url is not None
    assert seen[-1].notify_deadman_url.get_secret_value() == DEADMAN
    assert seen[-1].notify_deadman_interval_s == 120.0
    audit = manager.store.latest_audit("notify_connection")
    assert audit[0].detail == {
        "changed": sorted(ALL),
        "telegram_token": "unset",
        "telegram_chat_id": None,
        "ha_service": None,
        "ntfy_url": NTFY_URL,
        "ntfy_topic": "set",
        "ntfy_token": "set",
        "deadman_url": "set",
        "deadman_interval_s": 120.0,
        "deadman_allow_http": False,
    }
    everything = json.dumps(
        [
            manager.payload(),
            manager.export(),
            [e.detail for e in manager.store.audit_events(0, 1e12, 99)],
        ]
    )
    assert leaks(everything) == []
    manager.close()
    reopened = ConfigManager.open(make_settings(), FakeClock(), locked={})
    assert reopened.settings.notify_ntfy_url == NTFY_URL
    assert reopened.settings.notify_deadman_interval_s == 120.0
    assert reopened.settings.notify_deadman_allow_http is False
    deadman = reopened.settings.notify_deadman_url
    assert deadman is not None
    assert deadman.get_secret_value() == DEADMAN
    reopened.set_notify(
        {"notify_ntfy_url": None, "notify_ntfy_topic": " ", "notify_deadman_url": None}, ACTOR
    )
    assert reopened.settings.notify_ntfy_topic is None
    assert reopened.settings.notify_ntfy_token is not None
    assert reopened.settings.notify_deadman_url is None
    reopened.close()


def test_plain_http_needs_allow_http_set_with_it(make_settings: Callable[..., Settings]) -> None:
    """An http dead-man URL is refused without allow_http and stored with it."""
    manager = ConfigManager.open(make_settings(), FakeClock(), locked={})
    with pytest.raises(ConfigRefusedError) as refused:
        manager.set_notify({"notify_deadman_url": WEBHOOK}, ACTOR)
    assert [(e["field"], e["code"]) for e in refused.value.body["errors"]] == [
        ("notify_deadman_url", "https_required")
    ]
    assert leaks(json.dumps(refused.value.body)) == []
    manager.set_notify({"notify_deadman_url": WEBHOOK, "notify_deadman_allow_http": True}, ACTOR)
    assert manager.store.connection()["notify_deadman_allow_http"] == "true"
    with pytest.raises(ConfigRefusedError) as again:
        manager.set_notify({"notify_deadman_allow_http": False}, ACTOR)
    assert [(e["field"], e["code"]) for e in again.value.body["errors"]] == [
        ("notify_deadman_url", "https_required")
    ]
    manager.close()


@pytest.mark.parametrize(
    ("changes", "field", "code"),
    [
        ({"notify_ntfy_url": NTFY_URL}, "notify_ntfy_topic", "missing"),
        ({"notify_ntfy_topic": TOPIC}, "notify_ntfy_url", "missing"),
        ({"notify_ntfy_url": NTFY_URL, "notify_ntfy_topic": "a b"}, "notify_ntfy_topic", "invalid"),
        (
            {"notify_ntfy_url": "https://u:p@ntfy.example.test", "notify_ntfy_topic": TOPIC},
            "notify_ntfy_url",
            "invalid",
        ),
        (
            {"notify_ntfy_url": "ftp://ntfy.example.test", "notify_ntfy_topic": TOPIC},
            "notify_ntfy_url",
            "invalid",
        ),
        ({"notify_ntfy_url": 5, "notify_ntfy_topic": TOPIC}, "notify_ntfy_url", "type"),
        ({"notify_deadman_url": "hc.example.test/ping"}, "notify_deadman_url", "invalid"),
        (
            {"notify_deadman_url": "https://user:pw@hc.example.test/ping/x"},
            "notify_deadman_url",
            "invalid",
        ),
        ({"notify_deadman_url": "https://hc.example.test:0/x"}, "notify_deadman_url", "invalid"),
        ({"notify_deadman_url": "https://hc.example.test/a b"}, "notify_deadman_url", "invalid"),
        ({"notify_deadman_url": "https://h.test/" + "x" * 5000}, "notify_deadman_url", "too_long"),
        ({"notify_deadman_interval_s": 30}, "notify_deadman_interval_s", "below_min"),
        ({"notify_deadman_interval_s": 7200}, "notify_deadman_interval_s", "above_max"),
        ({"notify_deadman_interval_s": True}, "notify_deadman_interval_s", "type"),
        ({"notify_deadman_interval_s": "300"}, "notify_deadman_interval_s", "type"),
        ({"notify_deadman_allow_http": "yes"}, "notify_deadman_allow_http", "type"),
    ],
)
def test_invalid_ntfy_and_dead_man_values_are_refused(
    make_settings: Callable[..., Settings], changes: dict[str, Any], field: str, code: str
) -> None:
    """Invalid or unpaired values are refused naming the field, storing nothing."""
    manager = ConfigManager.open(make_settings(), FakeClock(), locked={})
    with pytest.raises(ConfigRefusedError) as refused:
        manager.set_notify(changes, ACTOR)
    assert refused.value.status == 422
    assert (field, code) in [(e["field"], e["code"]) for e in refused.value.body["errors"]]
    assert leaks(json.dumps(refused.value.body)) == []
    assert "user:pw" not in json.dumps(refused.value.body)
    assert manager.store.connection() == {}
    manager.close()


def test_the_dead_man_url_refuses_credentials_from_the_environment_too(
    make_settings: Callable[..., Settings],
) -> None:
    """The same URL check runs on the installation's value."""
    with pytest.raises(ConfigError, match="user name or password"):
        make_settings(notify_deadman_url="https://user:pw@hc.example.test/ping/x")


def test_the_environment_locks_ntfy_and_the_dead_man_ping(
    make_settings: Callable[..., Settings], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A value from the environment is locked and wins; an empty variable locks nothing."""
    stored = ConfigManager.open(make_settings(), FakeClock(), locked={})
    stored.set_notify({"notify_deadman_url": DEADMAN, "notify_deadman_interval_s": 600}, ACTOR)
    stored.close()
    other = "https://hc.example.test/ping/from-the-environment"
    monkeypatch.setenv("OVENBIRD_NOTIFY_DEADMAN_URL", other)
    monkeypatch.setenv("OVENBIRD_NOTIFY_DEADMAN_INTERVAL_S", "900")
    monkeypatch.setenv("OVENBIRD_NOTIFY_NTFY_TOPIC", "")
    locked = provided_sources()
    assert locked["notify_deadman_url"] is Source.ENV
    assert locked["notify_deadman_interval_s"] is Source.ENV
    assert "notify_ntfy_topic" not in locked
    monkeypatch.delenv("OVENBIRD_NOTIFY_NTFY_TOPIC")
    settings = make_settings(notify_deadman_url=other, notify_deadman_interval_s=900)
    manager = ConfigManager.open(settings, FakeClock(), locked=locked)
    deadman = manager.settings.notify_deadman_url
    assert deadman is not None
    assert deadman.get_secret_value() == other
    assert manager.settings.notify_deadman_interval_s == 900.0
    fields = manager.payload()["fields"]
    assert (fields["notify_deadman_url"]["locked"], fields["notify_deadman_url"]["stored"]) == (
        True,
        "set",
    )
    with pytest.raises(ConfigRefusedError) as refused:
        manager.set_notify({"notify_deadman_url": None, "notify_deadman_interval_s": 300}, ACTOR)
    errors = refused.value.body["errors"]
    assert {(e["field"], e["code"]) for e in errors} == {
        ("notify_deadman_url", "locked"),
        ("notify_deadman_interval_s", "locked"),
    }
    assert {e["params"]["env"] for e in errors} == {
        "OVENBIRD_NOTIFY_DEADMAN_URL",
        "OVENBIRD_NOTIFY_DEADMAN_INTERVAL_S",
    }
    manager.set_notify({"notify_ntfy_url": NTFY_URL, "notify_ntfy_topic": TOPIC}, ACTOR)
    assert manager.settings.notify_ntfy_url == NTFY_URL
    manager.close()


def test_a_configuration_change_refuses_the_new_channel_fields(
    make_settings: Callable[..., Settings],
) -> None:
    """A version cannot carry them; the schema offers them as basic fields of ``notify``."""
    manager = ConfigManager.open(make_settings(), FakeClock(), locked={})
    result = manager.validate({"notify_deadman_interval_s": 600, "notify_ntfy_url": NTFY_URL})
    assert {(e.field, e.code) for e in result.errors} == {
        ("notify_deadman_interval_s", "connection_field"),
        ("notify_ntfy_url", "connection_field"),
    }
    assert all("config/notify" in e.message for e in result.errors)
    schema = schema_payload(manager.settings)
    group = next(g for g in schema["groups"] if g["id"] == "notify")
    assert group["fields"] == [
        "notify_ntfy_url",
        "notify_ntfy_topic",
        "notify_ntfy_token",
        "notify_telegram_token",
        "notify_telegram_chat_id",
        "notify_ha_service",
        "notify_min_severity",
        "notify_events",
        "notify_house_curve_proposal",
        "notify_deadman_url",
        "notify_deadman_interval_s",
        "notify_deadman_allow_http",
        "notify_language",
    ]
    for name in group["fields"]:
        entry = schema["fields"][name]
        assert (entry["tier"], entry["editable"], entry["read_only"]) == ("basic", True, False)
    for name in ("notify_ntfy_topic", "notify_ntfy_token", "notify_deadman_url"):
        assert schema["fields"][name]["type"] == "secret"
    interval = schema["fields"]["notify_deadman_interval_s"]
    assert (interval["min"], interval["max"], interval["unit"]) == (60.0, 3600.0, "s")
    manager.close()


def test_the_put_route_takes_the_new_keys(make_settings: Callable[..., Settings]) -> None:
    """``PUT config/notify`` takes the ntfy and dead-man keys, never echoing a secret."""
    settings = make_settings(http_host="0.0.0.0", admin_password=PASSWORD)
    manager = ConfigManager.open(settings, FakeClock(), locked={})
    app = create_app(Runtime(), manager.settings, config=manager)
    with TestClient(app) as client:
        put = client.put(
            "/api/v1/config/notify",
            json={
                "ntfy_url": NTFY_URL,
                "ntfy_topic": TOPIC,
                "ntfy_token": NTFY_TOKEN,
                "deadman_url": WEBHOOK,
                "deadman_interval_s": 300.0,
                "deadman_allow_http": True,
            },
            headers={**basic(), **MARK},
        )
        assert put.status_code == 200, put.text
        assert leaks(put.text) == []
        fields = put.json()["config"]["fields"]
        assert fields["notify_deadman_url"]["value"] == "set"
        assert fields["notify_deadman_allow_http"]["value"] is True
        bad = client.put(
            "/api/v1/config/notify",
            json={"deadman_interval_s": 10},
            headers={**basic(), **MARK},
        )
        assert bad.status_code == 422
        assert bad.json()["errors"][0]["field"] == "notify_deadman_interval_s"
        unknown = client.put(
            "/api/v1/config/notify", json={"deadman": DEADMAN}, headers={**basic(), **MARK}
        )
        assert unknown.status_code == 400
        assert leaks(unknown.text) == []
    manager.close()


def test_the_notifier_takes_ntfy_and_the_dead_man_ping_live(
    make_settings: Callable[..., Settings],
) -> None:
    """ntfy becomes a channel and the ping retargets, its outcome starting afresh."""
    transport = Transport()
    notifier = Notifier(
        make_settings(notify_deadman_url=DEADMAN),
        FakeClock(),
        Facts(),
        transport=transport,
        healthy=lambda: None,
    )
    started: list[str] = []
    notifier.runner = lambda: started.append("notify")
    notifier.deadman_runner = lambda: started.append("deadman")
    assert asyncio.run(notifier.ping_once()) is True
    assert notifier.status()["deadman"]["pings"] == 1
    other = "https://other.example.test/ping/x"
    notifier.reconfigure(
        make_settings(
            notify_ntfy_url=NTFY_URL,
            notify_ntfy_topic=TOPIC,
            notify_deadman_url=other,
            notify_deadman_interval_s=600,
        )
    )
    assert notifier.configured_channels() == ["ntfy"]
    assert "notify" in started
    status = notifier.status()["deadman"]
    assert (status["server"], status["interval_s"], status["pings"], status["last_ok"]) == (
        "other.example.test",
        600.0,
        0,
        None,
    )
    assert "deadman" in started
    asyncio.run(notifier.ping_once())
    assert transport.requests[-1].url == other
    assert other.rsplit("/", 1)[-1] in notifier.secrets() or other in notifier.secrets()
    notifier.reconfigure(make_settings())
    assert notifier.deadman_configured is False
    assert notifier.health()["deadman_state"] == "not_configured"
    assert asyncio.run(notifier.ping_once()) is False


async def test_the_dead_man_loop_pings_at_once_after_a_change(
    make_settings: Callable[..., Settings],
) -> None:
    """A running ping loop wakes up for a new URL instead of finishing its interval."""
    transport = Transport()
    naps: list[float] = []
    forever = asyncio.Event()

    async def sleep(seconds: float) -> None:
        """Record the nap and never return on its own."""
        naps.append(seconds)
        await forever.wait()

    notifier = Notifier(
        make_settings(),
        FakeClock(),
        Facts(),
        transport=transport,
        healthy=lambda: None,
        sleep=sleep,
    )
    task = asyncio.create_task(notifier.run_deadman())
    try:
        for _ in range(5):
            await asyncio.sleep(0)
        assert transport.requests == []
        assert naps == []
        notifier.reconfigure(make_settings(notify_deadman_url=DEADMAN))
        for _ in range(POLLS):
            await asyncio.sleep(0.01)
            if transport.requests:
                break
        assert [request.url for request in transport.requests] == [DEADMAN]
        for _ in range(5):
            await asyncio.sleep(0)
        assert naps == [300.0]
    finally:
        task.cancel()
        notifier.close()


def test_a_dead_man_url_set_in_the_app_starts_the_ping_component(
    make_settings: Callable[..., Settings],
) -> None:
    """A service built without the ping starts its component once a URL is stored."""
    service = build_service(make_settings(), notify_transport=Transport())
    try:
        assert "deadman" not in [c.name for c in service.components]
        assert service.config is not None
        service.config.set_notify({"notify_deadman_url": DEADMAN}, ACTOR)
        assert [c.name for c in service.components].count("deadman") == 1
        service.config.set_notify({"notify_deadman_interval_s": 900}, ACTOR)
        assert [c.name for c in service.components].count("deadman") == 1
        service.config.set_notify({"notify_ntfy_url": NTFY_URL, "notify_ntfy_topic": TOPIC}, ACTOR)
        assert [c.name for c in service.components].count("notify") == 1
    finally:
        assert service.config is not None
        service.config.close()


def _app(
    settings: Settings, transport: Transport, healthy: Callable[[], str | None] = lambda: None
) -> tuple[TestClient, ConfigManager, Notifier]:
    """Return a client of an app with a notifier on the fake transport."""
    clock = FakeClock()
    runtime = Runtime(clock=clock)
    manager = ConfigManager.open(settings, clock, locked={})
    facts = Facts(manager.store)
    notifier = Notifier(settings, clock, facts, transport=transport, healthy=healthy)
    supervision = Supervision(
        runtime, lambda: manager.settings, None, manager, notifier, facts, clock()
    )
    app = create_app(runtime, settings, config=manager, supervision=supervision)
    return TestClient(app), manager, notifier


def test_a_test_of_one_channel_and_of_the_dead_man_ping(
    make_settings: Callable[..., Settings],
) -> None:
    """``channel`` tests one channel or sends one dead-man ping; each is audited without secrets."""
    settings = make_settings(
        notify_ntfy_url=NTFY_URL,
        notify_ntfy_topic=TOPIC,
        notify_telegram_token="123456789:" + "AbC-dEf_" * 5,
        notify_telegram_chat_id="987654321",
        notify_deadman_url=DEADMAN,
        http_host="0.0.0.0",
        admin_password=PASSWORD,
    )
    transport = Transport()
    client, manager, _ = _app(settings, transport)
    with client:
        ping = client.post(
            "/api/v1/notifications/test", json={"channel": "deadman"}, headers={**basic(), **MARK}
        )
        assert ping.status_code == 200, ping.text
        test = ping.json()["test"]
        assert (test["ok"], test["error"], test["channel"]) == (True, None, "deadman")
        assert ping.json()["status"]["deadman"]["pings"] == 1
        assert [r.url for r in transport.requests] == [DEADMAN]
        assert leaks(ping.text) == []
        one = client.post(
            "/api/v1/notifications/test", json={"channel": "ntfy"}, headers={**basic(), **MARK}
        )
        assert one.status_code == 200, one.text
        assert one.json()["test"]["channels"] == {"ntfy": {"ok": True, "error": None}}
        assert one.json()["test"]["channel"] == "ntfy"
        assert transport.to("api.telegram.org") == []
        unknown = client.post(
            "/api/v1/notifications/test", json={"channel": "pager"}, headers={**basic(), **MARK}
        )
        assert unknown.status_code == 400
    audits = manager.store.latest_audit("notify_test")
    assert [a.detail.get("channel") for a in audits] == ["ntfy", "deadman"]
    assert audits[1].detail == {"ok": True, "error": None, "channel": "deadman"}
    manager.close()


def test_a_dead_man_test_reports_a_failure_and_an_unhealthy_service(
    make_settings: Callable[..., Settings],
) -> None:
    """A failed ping says why (redacted); while unhealthy no ping is sent; unset answers 409."""
    reason: list[str | None] = [None]
    transport = Transport()
    transport.failing["hc.example.test"] = OSError(f"refused for {DEADMAN}")
    ticker = Ticker()
    settings = make_settings(notify_deadman_url=DEADMAN)
    notifier = Notifier(
        settings,
        FakeClock(),
        Facts(),
        transport=transport,
        healthy=lambda: reason[0],
        monotonic=ticker,
    )
    failed = asyncio.run(notifier.send_test(ACTOR, "deadman"))
    assert failed["ok"] is False
    assert failed["error"] is not None
    assert leaks(json.dumps(failed)) == []
    ticker.t = TEST_SPACING_S
    reason[0] = "MQTT is disconnected"
    skipped = asyncio.run(notifier.send_test(ACTOR, "deadman"))
    assert (skipped["ok"], skipped["error"]) == (
        False,
        "not sent: the service is not healthy (MQTT is disconnected)",
    )
    assert len(transport.requests) == 1
    assert notifier.last_test() is None
    plain = Notifier(make_settings(), FakeClock(), Facts(), transport=transport)
    with pytest.raises(LookupError, match="dead-man"):
        asyncio.run(plain.send_test(ACTOR, "deadman"))


def test_an_unconfigured_channel_test_answers_409(make_settings: Callable[..., Settings]) -> None:
    """A test of a channel that is not set up is refused, also when another one is."""
    settings = make_settings(
        notify_ntfy_url=NTFY_URL,
        notify_ntfy_topic=TOPIC,
        http_host="0.0.0.0",
        admin_password=PASSWORD,
    )
    client, manager, _ = _app(settings, Transport())
    with client:
        for channel in ("telegram", "deadman"):
            refused = client.post(
                "/api/v1/notifications/test", json={"channel": channel}, headers={**basic(), **MARK}
            )
            assert refused.status_code == 409, channel
    manager.close()


def test_the_diagnostics_hold_no_ntfy_or_dead_man_secret(
    make_settings: Callable[..., Settings],
) -> None:
    """Stored in the app, the secrets stay out of the diagnostics bundle."""
    clock = FakeClock()
    manager = ConfigManager.open(make_settings(), clock, locked={})
    manager.set_notify(ALL, ACTOR)
    facts = Facts(manager.store)
    notifier = Notifier(manager.settings, clock, facts, transport=Transport())
    supervision = Supervision(
        Runtime(clock=clock), lambda: manager.settings, None, manager, notifier, facts, clock()
    )
    try:
        text = json.dumps(bundle(supervision, 10))
    finally:
        manager.close()
    assert leaks(text) == []


def test_an_invalid_stored_notify_group_keeps_the_broker_login(
    make_settings: Callable[..., Settings], caplog: pytest.LogCaptureFixture
) -> None:
    """A stored http ping the environment no longer allows drops only the alert settings."""
    stored = ConfigManager.open(make_settings(), FakeClock(), locked={})
    stored.store.set_connection(
        {
            "mqtt_host": "broker.local",
            "mqtt_username": "heat",
            "mqtt_password": PASSWORD,
            "notify_deadman_url": WEBHOOK,
            "notify_deadman_allow_http": "true",
            "notify_telegram_chat_id": "1",
        },
        0.0,
    )
    stored.close()
    locked = {"notify_deadman_allow_http": Source.ENV}
    settings = make_settings(notify_deadman_allow_http=False)
    with caplog.at_level("WARNING", logger="ovenbird.configstore"):
        manager = ConfigManager.open(settings, FakeClock(), locked=locked)
    try:
        assert manager.settings.mqtt_host == "broker.local"
        assert manager.settings.mqtt_username == "heat"
        assert manager.settings.mqtt_password is not None
        assert manager.settings.mqtt_password.get_secret_value() == PASSWORD
        assert manager.settings.notify_deadman_url is None
        assert manager.connection.get("mqtt_password") == PASSWORD
        assert "notify_deadman_url" not in manager.connection
        warnings = [r.getMessage() for r in caplog.records if r.levelname == "WARNING"]
        assert any("notification" in message for message in warnings)
        assert not [r for r in caplog.records if r.levelname == "CRITICAL"]
        assert leaks(caplog.text) == []
    finally:
        manager.close()
