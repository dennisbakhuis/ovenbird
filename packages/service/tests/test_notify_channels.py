"""Notification channels: Telegram and Home Assistant next to ntfy, from the app or environment."""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import urllib.error
from collections.abc import Callable
from email.message import Message as Message_
from typing import Any

import pytest
from fastapi.testclient import TestClient

from ovenbird.api.app import create_app
from ovenbird.config import ConfigError, Settings
from ovenbird.configstore import Actor, ConfigManager, ConfigRefusedError, Source, provided_sources
from ovenbird.configstore.fields import schema_payload
from ovenbird.control.alarms import AlarmBoard, AlarmCode
from ovenbird.notify.channels import HomeAssistantChannel, TelegramChannel, dispatch
from ovenbird.notify.notifier import (
    DELIVERY_KEY,
    FAILING_AFTER,
    RETRY_BASE_S,
    TEST_SPACING_S,
    Message,
    Notifier,
)
from ovenbird.notify.transport import HttpRequest
from ovenbird.runtime import Runtime
from ovenbird.service import build_control, build_service
from ovenbird.system.diagnostics import bundle
from ovenbird.system.facts import Facts
from ovenbird.testing import FakeClock
from ovenbird.trial.checklist import notifications_item
from ovenbird.trial.supervision import Supervision

BOT = "123456789:" + "AbC-dEf_" * 5
CHAT = "987654321"
HA_URL = "http://192.0.2.10:8123"
HA_TOKEN = "ha-token-" + "h" * 40
SERVICE = "notify.mobile_app_phone"
ENTITY = "notify.telegram_someone"
TELEGRAM = {"notify_telegram_token": BOT, "notify_telegram_chat_id": CHAT}
HOME = {"ha_url": HA_URL, "ha_token": HA_TOKEN, "notify_ha_service": SERVICE}
NTFY = {"notify_ntfy_url": "https://ntfy.example.test", "notify_ntfy_topic": "topic-secret-x"}
ACTOR = Actor("admin from 10.0.0.2", "10.0.0.2")
PASSWORD = "pw-123"
MARK = {"X-Ovenbird-Request": "1"}


class Transport:
    """Fake transport: records requests and fails the hosts listed in ``failing``.

    A state request is kept apart in ``probes`` and answered 200 for a name in
    ``entities``, else 404.
    """

    def __init__(self) -> None:
        """Start with every host accepting and no notify entity."""
        self.requests: list[HttpRequest] = []
        self.probes: list[HttpRequest] = []
        self.entities: set[str] = set()
        self.failing: dict[str, Exception] = {}

    def __call__(self, request: HttpRequest) -> int:
        """Answer a state request, else record, then raise the host's error or return 200."""
        if request.method == "GET" and "/api/states/" in request.url:
            self.probes.append(request)
            return 200 if request.url.rsplit("/", 1)[-1] in self.entities else 404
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


def body(request: HttpRequest) -> dict[str, Any]:
    """Return the decoded JSON body of a request."""
    decoded: dict[str, Any] = json.loads(request.body or b"{}")
    return decoded


def notifier_for(
    settings: Settings, transport: Transport, facts: Facts | None = None
) -> tuple[Notifier, Ticker, AlarmBoard, FakeClock]:
    """Return a notifier on the fake transport attached to a fresh alarm board."""
    ticker = Ticker()
    clock = FakeClock()
    notifier = Notifier(settings, clock, facts or Facts(), transport=transport, monotonic=ticker)
    board = AlarmBoard()
    notifier.attach(board)
    return notifier, ticker, board, clock


def basic(password: str = PASSWORD) -> dict[str, str]:
    """Return Basic-auth headers for the admin user."""
    return {"Authorization": "Basic " + base64.b64encode(f"admin:{password}".encode()).decode()}


def test_the_settings_check_the_channel_values(make_settings: Callable[..., Settings]) -> None:
    """Token, chat id and service are checked, stripped and paired; a chat number is text."""
    settings = make_settings(
        notify_telegram_token=f" {BOT} ", notify_telegram_chat_id=-100123, **HOME
    )
    assert settings.notify_telegram_chat_id == "-100123"
    assert settings.notify_telegram_token is not None
    assert settings.notify_telegram_token.get_secret_value() == BOT
    assert make_settings(notify_telegram_chat_id="@ovenbird_alerts", notify_telegram_token=BOT)
    assert make_settings(notify_ha_service="").notify_ha_service is None
    for bad in (
        {"notify_telegram_token": BOT},
        {"notify_telegram_chat_id": CHAT},
        {**TELEGRAM, "notify_telegram_token": "no-colon"},
        {**TELEGRAM, "notify_telegram_chat_id": "12 34"},
        {"notify_ha_service": "mobile_app_phone"},
        {"notify_ha_service": "notify.Mobile"},
        {"notify_ha_service": "light.kitchen"},
    ):
        with pytest.raises(ConfigError) as refused:
            make_settings(**bad)
        assert BOT not in str(refused.value)


def test_the_telegram_request_shape() -> None:
    """Telegram gets sendMessage with the chat id as a number and the title above the body."""
    channel = TelegramChannel(BOT, "-100123")
    request = channel.request(Message("ovenbird · Low flow", "Critical.\nYou: open a valve"))
    assert request.method == "POST"
    assert request.url == f"https://api.telegram.org/bot{BOT}/sendMessage"
    assert request.headers == {"Content-Type": "application/json"}
    assert body(request) == {
        "chat_id": -100123,
        "text": "ovenbird · Low flow\n\nCritical.\nYou: open a valve",
    }
    named = TelegramChannel(BOT, "@ovenbird_alerts").request(Message("t", "b"))
    assert body(named)["chat_id"] == "@ovenbird_alerts"
    assert channel.server == "api.telegram.org"
    assert channel.target == "…123"
    assert len(body(channel.request(Message("t", "x" * 5000)))["text"]) == 4096


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        (HA_URL, f"{HA_URL}/api/services/notify/mobile_app_phone"),
        (
            "https://proxy.example.org/ha/",
            "https://proxy.example.org/ha/api/services/notify/mobile_app_phone",
        ),
        ("http://supervisor/core", "http://supervisor/core/api/services/notify/mobile_app_phone"),
        ("ws://192.0.2.10:8123/api/websocket", f"{HA_URL}/api/services/notify/mobile_app_phone"),
    ],
)
def test_the_home_assistant_request_shape(url: str, expected: str) -> None:
    """The HA channel calls the notify service with title and message and the HA token."""
    channel = HomeAssistantChannel(url, HA_TOKEN, SERVICE)
    request = channel.request(Message("ovenbird · Low flow", "Critical."))
    assert request.method == "POST"
    assert request.url == expected
    assert request.headers == {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {HA_TOKEN}",
    }
    assert body(request) == {"title": "ovenbird · Low flow", "message": "Critical."}
    assert channel.target == SERVICE


def test_a_notify_entity_is_called_through_send_message() -> None:
    """A target with a state is an entity: ``notify.send_message`` with it as ``entity_id``."""
    transport = Transport()
    transport.entities.add(ENTITY)
    channel = HomeAssistantChannel(HA_URL, HA_TOKEN, ENTITY)
    assert dispatch(channel, transport, Message("ovenbird · Low flow", "Critical.")) == 200
    (probe,) = transport.probes
    assert probe.url == f"{HA_URL}/api/states/{ENTITY}"
    assert probe.headers is not None
    assert probe.headers["Authorization"] == f"Bearer {HA_TOKEN}"
    (request,) = transport.requests
    assert request.url == f"{HA_URL}/api/services/notify/send_message"
    assert body(request) == {
        "entity_id": ENTITY,
        "title": "ovenbird · Low flow",
        "message": "Critical.",
    }


def test_a_target_without_a_state_is_called_as_a_service() -> None:
    """No state (a returned or raised 404) means the service of that name is called."""
    message = Message("ovenbird · Low flow", "Critical.")
    channel = HomeAssistantChannel(HA_URL, HA_TOKEN, SERVICE)
    transport = Transport()
    dispatch(channel, transport, message)
    assert transport.requests[0].url == f"{HA_URL}/api/services/notify/mobile_app_phone"
    assert "entity_id" not in body(transport.requests[0])

    def missing(request: HttpRequest) -> int:
        """Raise "not found" the way the real transport reports a 404."""
        raise urllib.error.HTTPError(request.url, 404, "Not Found", Message_(), None)

    assert channel.is_entity(missing) is False


def test_a_failing_state_request_fails_the_send(
    make_settings: Callable[..., Settings],
) -> None:
    """When Home Assistant cannot say what the target is, nothing is sent and it counts."""

    def refused(request: HttpRequest) -> int:
        """Refuse every request the way the real transport reports a bad token."""
        raise urllib.error.HTTPError(request.url, 401, "Unauthorized", Message_(), None)

    notifier = Notifier(make_settings(**HOME), FakeClock(), Facts(), transport=refused)
    sent = asyncio.run(notifier.send_channels(Message("ovenbird · Test", "Text.")))
    error = sent["home_assistant"]
    assert error is not None
    assert "401" in error
    assert HA_TOKEN not in error
    assert notifier.states["home_assistant"].failures_in_row == 1


def test_the_home_assistant_channel_needs_the_connection(
    make_settings: Callable[..., Settings],
) -> None:
    """A notify service without the HA URL and token configures nothing."""
    alone = Notifier(make_settings(notify_ha_service=SERVICE), FakeClock(), Facts())
    assert not alone.configured
    status = alone.status()["channels"]["home_assistant"]
    assert (status["configured"], status["server"], status["target"]) == (False, None, SERVICE)
    joined = Notifier(make_settings(**HOME), FakeClock(), Facts())
    assert joined.configured
    assert joined.configured_channels() == ["home_assistant"]
    assert joined.status()["channels"]["home_assistant"]["server"] == "192.0.2.10"


def test_every_channel_gets_each_message_and_a_retry_only_the_failed_one(
    make_settings: Callable[..., Settings],
) -> None:
    """A message goes to every channel; a retry only to the one that failed; then it counts."""
    transport = Transport()
    transport.failing["api.telegram.org"] = OSError("network unreachable")
    notifier, ticker, board, clock = notifier_for(
        make_settings(**NTFY, **TELEGRAM, **HOME), transport
    )
    board.raise_alarm(AlarmCode.LOW_FLOW, "flow is low", clock())
    assert asyncio.run(notifier.flush()) == RETRY_BASE_S
    assert [len(transport.to(h)) for h in ("ntfy", "telegram", "192.0.2.10")] == [1, 1, 1]
    assert notifier.pending["low_flow"].accepted == {"ntfy", "home_assistant"}
    status = notifier.status()
    assert status["channels"]["telegram"]["failing"] is True
    assert status["channels"]["ntfy"]["failing"] is False
    assert status["ntfy"]["last_sent"] is None
    assert status["ntfy"]["last_error"]["channel"] == "telegram"
    assert status["health"]["state"] == "failing"
    assert status["health"]["failing_channels"] == ["telegram"]
    assert status["health"]["reason"].startswith("Telegram: the last 1 sends failed")
    transport.failing.clear()
    ticker.t = RETRY_BASE_S
    asyncio.run(notifier.flush())
    assert [len(transport.to(h)) for h in ("ntfy", "telegram", "192.0.2.10")] == [1, 2, 1]
    assert "low_flow" not in notifier.pending
    status = notifier.status()
    assert status["health"]["state"] == "ok"
    assert status["ntfy"]["sent"] == 1
    assert status["ntfy"]["last_sent"]["title"] == "ovenbird · Low flow"
    assert [status["channels"][n]["sent"] for n in ("ntfy", "telegram", "home_assistant")] == [
        1,
        1,
        1,
    ]


def test_one_failing_channel_raises_notify_failing_naming_it(
    make_settings: Callable[..., Settings],
) -> None:
    """Three failed sends on one channel raise notify_failing for it while the other delivers."""
    transport = Transport()
    transport.failing["192.0.2.10"] = OSError("connection refused")
    notifier, ticker, board, clock = notifier_for(make_settings(**TELEGRAM, **HOME), transport)
    board.raise_alarm(AlarmCode.PUMP_ERROR, "H23", clock())
    for attempt in range(FAILING_AFTER):
        asyncio.run(notifier.flush())
        ticker.t += RETRY_BASE_S * 2**attempt
    failing = board.get(AlarmCode.NOTIFY_FAILING)
    assert failing is not None
    assert "could not be sent to Home Assistant (Telegram still delivers)" in failing.message
    assert "connection refused" in failing.message
    assert len(transport.to("telegram")) == 1
    assert notifier.health()["failures_in_row"] == FAILING_AFTER
    transport.failing.clear()
    ticker.t += 3600.0
    asyncio.run(notifier.flush())
    assert not board.is_active(AlarmCode.NOTIFY_FAILING)
    assert notifier.health()["state"] == "ok"
    assert len(transport.to("telegram")) == 1


def test_the_bot_token_never_leaks(
    make_settings: Callable[..., Settings], caplog: pytest.LogCaptureFixture
) -> None:
    """An error carrying the request URL never shows the bot token, the chat id or the HA token."""
    transport = Transport()
    quoted = BOT.replace(":", "%3A")
    transport.failing["api.telegram.org"] = OSError(
        f"failed https://api.telegram.org/bot{BOT}/sendMessage ({quoted}) chat {CHAT}"
    )
    transport.failing["192.0.2.10"] = OSError(f"rejected Bearer {HA_TOKEN}")
    notifier, _, board, clock = notifier_for(make_settings(**TELEGRAM, **HOME), transport)
    caplog.set_level(logging.DEBUG, logger="ovenbird.notify")
    result = asyncio.run(notifier.send_test(ACTOR))
    board.raise_alarm(AlarmCode.PUMP_ERROR, "H23", clock())
    asyncio.run(notifier.flush())
    text = json.dumps([result, notifier.status(), caplog.text, notifier.facts.get(DELIVERY_KEY)])
    for secret in (BOT, quoted, BOT.split(":")[1], CHAT, HA_TOKEN):
        assert secret not in text
    assert "/bot[redacted]/sendMessage" in result["channels"]["telegram"]["error"]
    assert result["ok"] is False
    assert BOT in notifier.secrets()
    assert CHAT in notifier.secrets()


def test_the_diagnostics_leave_out_the_channel_targets(
    make_settings: Callable[..., Settings],
) -> None:
    """The diagnostics show no chat id, notify service or HA host of the channels."""
    settings = make_settings(**TELEGRAM, **HOME)
    clock = FakeClock()
    runtime = Runtime(clock=clock)
    manager = ConfigManager.open(settings, clock, locked={})
    facts = Facts(manager.store)
    notifier = Notifier(settings, clock, facts, transport=Transport())
    supervision = Supervision(
        runtime, lambda: manager.settings, None, manager, notifier, facts, clock()
    )
    try:
        text = json.dumps(bundle(supervision, 10))
    finally:
        manager.close()
    for private in (BOT, CHAT, "…321", SERVICE, "mobile_app_phone", "192.0.2.10"):
        assert private not in text


def test_a_test_reports_each_channel(make_settings: Callable[..., Settings]) -> None:
    """A test goes to every configured channel and reports each; a later one waits its turn."""
    transport = Transport()
    transport.failing["api.telegram.org"] = OSError("HTTP Error 401: Unauthorized")
    notifier, ticker, _, _ = notifier_for(make_settings(**NTFY, **TELEGRAM), transport)
    result = asyncio.run(notifier.send_test(ACTOR))
    assert result["ok"] is False
    assert result["error"] == "Telegram: OSError: HTTP Error 401: Unauthorized"
    assert result["channels"] == {
        "ntfy": {"ok": True, "error": None},
        "telegram": {"ok": False, "error": "OSError: HTTP Error 401: Unauthorized"},
    }
    assert notifier.last_test() == result
    transport.failing.clear()
    ticker.t = TEST_SPACING_S
    again = asyncio.run(notifier.send_test(ACTOR))
    assert again["ok"] is True
    assert len(transport.to("ntfy")) == 2
    assert notifier.health()["state"] == "ok"


def test_a_new_channel_is_untested_until_it_sent_something(
    make_settings: Callable[..., Settings],
) -> None:
    """Adding Telegram next to a working ntfy makes the verdict untested until a test."""
    transport = Transport()
    notifier, ticker, _, _ = notifier_for(make_settings(**NTFY), transport)
    asyncio.run(notifier.send_test(ACTOR))
    assert notifier.health()["state"] == "ok"
    notifier.reconfigure(make_settings(**NTFY, **TELEGRAM))
    health = notifier.health()
    assert (health["state"], health["reason"]) == ("untested", "nothing sent to Telegram yet")
    ticker.t = TEST_SPACING_S
    asyncio.run(notifier.send_test(ACTOR))
    assert notifier.health()["state"] == "ok"


def test_reconfigure_takes_channels_and_settings_live(
    make_settings: Callable[..., Settings],
) -> None:
    """A channel set later gets the active alarms; removing the last one empties the queue."""
    transport = Transport()
    notifier, _, board, clock = notifier_for(make_settings(), transport)
    started: list[bool] = []
    notifier.runner = lambda: started.append(True)
    board.raise_alarm(AlarmCode.LOW_FLOW, "flow is low", clock())
    board.raise_alarm(AlarmCode.HEATING_OFF_OUTDOOR, "info only", clock())
    assert not notifier.pending
    notifier.reconfigure(make_settings(**TELEGRAM, notify_language="nl", notify_events=True))
    assert started == [True]
    assert (notifier.language, notifier.events) == ("nl", True)
    assert list(notifier.pending) == ["low_flow"]
    notifier.reconfigure(
        make_settings(**TELEGRAM, notify_language="nl", notify_min_severity="info")
    )
    assert sorted(notifier.pending) == ["heating_off_outdoor", "low_flow"]
    asyncio.run(notifier.flush())
    assert body(transport.requests[0])["text"].startswith("ovenbird · Laag debiet\n\nKritiek.")
    notifier.reconfigure(make_settings())
    assert not notifier.configured
    board.raise_alarm(AlarmCode.PUMP_ERROR, "H23", clock())
    assert not notifier.pending


def test_a_changed_channel_gets_a_partly_delivered_message_again(
    make_settings: Callable[..., Settings],
) -> None:
    """A new chat id starts its channel afresh and is offered the message it missed."""
    transport = Transport()
    transport.failing["192.0.2.10"] = OSError("down")
    notifier, ticker, board, clock = notifier_for(make_settings(**TELEGRAM, **HOME), transport)
    board.raise_alarm(AlarmCode.LOW_FLOW, "flow is low", clock())
    asyncio.run(notifier.flush())
    assert notifier.pending["low_flow"].accepted == {"telegram"}
    notifier.reconfigure(make_settings(**HOME, **{**TELEGRAM, "notify_telegram_chat_id": "555"}))
    assert notifier.pending["low_flow"].accepted == set()
    assert notifier.states["telegram"].sent == 0
    assert notifier.states["home_assistant"].failures_in_row == 1
    transport.failing.clear()
    ticker.t = RETRY_BASE_S
    asyncio.run(notifier.flush())
    assert body(transport.to("telegram")[-1])["chat_id"] == 555
    assert "low_flow" not in notifier.pending


def test_a_delivery_state_from_before_the_channels_is_ntfys(
    make_settings: Callable[..., Settings],
) -> None:
    """A kept delivery state without channels becomes ntfy's, so its failure streak stays."""
    facts = Facts()
    error = {"at": "2026-12-01T10:00:00Z", "error": "OSError: down"}
    facts.set(
        DELIVERY_KEY,
        {
            "failures_in_row": FAILING_AFTER,
            "failing_since": "2026-12-01T09:00:00Z",
            "last_sent": None,
            "last_error": error,
        },
    )
    notifier, _, board, _ = notifier_for(make_settings(**NTFY), Transport(), facts)
    assert notifier.states["ntfy"].failures_in_row == FAILING_AFTER
    assert notifier.status()["channels"]["ntfy"]["last_error"] == error
    assert board.is_active(AlarmCode.NOTIFY_FAILING)


@pytest.mark.parametrize("channel", [TELEGRAM, HOME])
def test_one_channel_alone_counts_as_configured(
    make_settings: Callable[..., Settings], channel: dict[str, str]
) -> None:
    """The checklist item and the test endpoint accept Telegram or HA without ntfy."""
    settings = make_settings(**channel)
    notifier = Notifier(settings, FakeClock(), Facts(), transport=Transport())
    item = notifications_item(notifier)
    assert item["status"] == "warn"
    assert "send one" in item["message"]
    assert item["evidence"]["channels"] == notifier.configured_channels()
    asyncio.run(notifier.send_test(ACTOR))
    done = notifications_item(notifier)
    assert done["status"] == "ok"
    assert "no dead-man ping is set (optional" in done["message"]
    assert done["evidence"]["deadman_configured"] is False
    assert done["evidence"]["deadman_last_ok"] is None
    off = notifications_item(Notifier(make_settings(), FakeClock(), Facts()))
    assert off["status"] == "fail"
    assert "ntfy, Telegram or a Home Assistant notify service" in off["message"]


def test_the_status_and_test_endpoints(make_settings: Callable[..., Settings]) -> None:
    """Status shows each channel without secrets; a test answers per channel and is audited."""
    settings = make_settings(**TELEGRAM, http_host="0.0.0.0", admin_password=PASSWORD)
    clock = FakeClock()
    runtime = Runtime(clock=clock)
    manager = ConfigManager.open(settings, clock, locked={})
    facts = Facts(manager.store)
    transport = Transport()
    notifier = Notifier(settings, clock, facts, transport=transport)
    supervision = Supervision(runtime, lambda: settings, None, manager, notifier, facts, clock())
    app = create_app(runtime, settings, config=manager, supervision=supervision)
    with TestClient(app) as client:
        status = client.get("/api/v1/notifications/status", headers=basic()).json()
        assert status["configured"] is True
        assert status["ntfy"]["configured"] is False
        assert status["channels"]["telegram"] == {
            "configured": True,
            "server": "api.telegram.org",
            "target": "…321",
            "sent": 0,
            "last_sent": None,
            "last_error": None,
            "failures_in_row": 0,
            "failing_since": None,
            "failing": False,
        }
        assert status["channels"]["home_assistant"]["configured"] is False
        sent = client.post("/api/v1/notifications/test", json={}, headers={**basic(), **MARK})
        assert sent.status_code == 200
        assert sent.json()["test"]["channels"] == {"telegram": {"ok": True, "error": None}}
        assert sent.json()["status"]["channels"]["telegram"]["sent"] == 1
        assert BOT not in sent.text
        assert CHAT not in sent.text
    audit = manager.store.latest_audit("notify_test")
    assert audit[0].detail == {"ok": True, "error": None, "channels": {"telegram": True}}
    manager.close()


def test_without_a_notifier_the_status_lists_every_channel(
    make_settings: Callable[..., Settings],
) -> None:
    """Without a notifier the status says nothing is configured and the test answers 409."""
    settings = make_settings(http_host="0.0.0.0", admin_password=PASSWORD)
    with TestClient(create_app(Runtime(clock=FakeClock()), settings)) as client:
        status = client.get("/api/v1/notifications/status", headers=basic()).json()
        assert status == {
            "configured": False,
            "ntfy": {"configured": False},
            "channels": {
                "ntfy": {"configured": False},
                "telegram": {"configured": False},
                "home_assistant": {"configured": False},
            },
            "deadman": {"configured": False},
        }
        refused = client.post("/api/v1/notifications/test", json={}, headers={**basic(), **MARK})
        assert refused.status_code == 409
        assert "Telegram" in refused.json()["detail"]


def test_the_channels_are_stored_outside_the_versions(
    make_settings: Callable[..., Settings],
) -> None:
    """The channels live in the connection table, the token write-only, audited without it."""
    manager = ConfigManager.open(make_settings(), FakeClock(), locked={})
    seen: list[Settings] = []
    manager.notify_listeners.append(seen.append)
    result = manager.set_notify(
        {
            "notify_telegram_token": BOT,
            "notify_telegram_chat_id": CHAT,
            "notify_ha_service": SERVICE,
        },
        ACTOR,
    )
    fields = result["config"]["fields"]
    assert (
        fields["notify_telegram_token"]["value"],
        fields["notify_telegram_token"]["stored"],
    ) == (
        "set",
        "set",
    )
    assert fields["notify_telegram_chat_id"]["value"] == CHAT
    assert fields["notify_ha_service"]["source"] == "store"
    assert manager.version is None
    assert [s.notify_telegram_chat_id for s in seen] == [CHAT]
    audit = manager.store.latest_audit("notify_connection")
    assert audit[0].detail == {
        "changed": ["notify_ha_service", "notify_telegram_chat_id", "notify_telegram_token"],
        "telegram_token": "set",
        "telegram_chat_id": "…321",
        "ha_service": SERVICE,
        "ntfy_url": None,
        "ntfy_topic": "unset",
        "ntfy_token": "unset",
        "deadman_url": "unset",
        "deadman_interval_s": 300.0,
        "deadman_allow_http": False,
    }
    everything = json.dumps(
        [
            manager.payload(),
            manager.export(),
            [e.detail for e in manager.store.audit_events(0, 1e12, 99)],
        ]
    )
    assert BOT not in everything
    with pytest.raises(ConfigRefusedError) as same:
        manager.set_notify({"notify_ha_service": SERVICE}, ACTOR)
    assert same.value.body["errors"][0]["code"] == "no_change"
    manager.set_notify({"notify_telegram_token": None, "notify_telegram_chat_id": " "}, ACTOR)
    assert manager.settings.notify_telegram_token is None
    assert manager.settings.notify_ha_service == SERVICE
    manager.close()
    reopened = ConfigManager.open(make_settings(), FakeClock(), locked={})
    assert reopened.settings.notify_ha_service == SERVICE
    assert reopened.settings.notify_telegram_chat_id is None
    reopened.close()


@pytest.mark.parametrize(
    ("changes", "field", "code"),
    [
        ({"notify_telegram_token": BOT}, "notify_telegram_chat_id", "missing"),
        ({"notify_telegram_chat_id": CHAT}, "notify_telegram_token", "missing"),
        (
            {"notify_telegram_token": "bad token", "notify_telegram_chat_id": CHAT},
            "notify_telegram_token",
            "invalid",
        ),
        (
            {"notify_telegram_token": BOT, "notify_telegram_chat_id": "x y"},
            "notify_telegram_chat_id",
            "invalid",
        ),
        ({"notify_ha_service": "mobile_app_phone"}, "notify_ha_service", "invalid"),
        ({"notify_ha_service": 5}, "notify_ha_service", "type"),
        ({"notify_ntfy_url": "https://x.test"}, "notify_ntfy_topic", "missing"),
        ({"notify_min_severity": "info"}, "notify_min_severity", "unknown_field"),
    ],
)
def test_invalid_channels_are_refused(
    make_settings: Callable[..., Settings], changes: dict[str, Any], field: str, code: str
) -> None:
    """Invalid or unpaired channel values are refused naming the field, storing nothing."""
    manager = ConfigManager.open(make_settings(), FakeClock(), locked={})
    with pytest.raises(ConfigRefusedError) as refused:
        manager.set_notify(changes, ACTOR)
    assert refused.value.status == 422
    assert (field, code) in [(e["field"], e["code"]) for e in refused.value.body["errors"]]
    assert BOT not in json.dumps(refused.value.body)
    assert manager.store.connection() == {}
    manager.close()


def test_the_environment_locks_a_channel_and_wins(
    make_settings: Callable[..., Settings], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A channel value from the environment is locked, wins over the store and pairs."""
    stored = ConfigManager.open(make_settings(), FakeClock(), locked={})
    stored.set_notify({"notify_ha_service": "notify.stored"}, ACTOR)
    stored.close()
    monkeypatch.setenv("OVENBIRD_NOTIFY_TELEGRAM_TOKEN", BOT)
    monkeypatch.setenv("OVENBIRD_NOTIFY_HA_SERVICE", SERVICE)
    monkeypatch.setenv("OVENBIRD_NOTIFY_TELEGRAM_CHAT_ID", "")
    locked = provided_sources()
    assert locked["notify_telegram_token"] is Source.ENV
    assert locked["notify_ha_service"] is Source.ENV
    assert "notify_telegram_chat_id" not in locked
    with pytest.raises(ConfigError):
        make_settings()
    monkeypatch.delenv("OVENBIRD_NOTIFY_TELEGRAM_CHAT_ID")
    settings = make_settings(notify_telegram_chat_id=CHAT)
    manager = ConfigManager.open(settings, FakeClock(), locked=locked)
    assert manager.settings.notify_ha_service == SERVICE
    fields = manager.payload()["fields"]
    assert (fields["notify_ha_service"]["locked"], fields["notify_ha_service"]["stored"]) == (
        True,
        "notify.stored",
    )
    with pytest.raises(ConfigRefusedError) as refused:
        manager.set_notify({"notify_telegram_token": None, "notify_ha_service": None}, ACTOR)
    codes = {(e["field"], e["code"]) for e in refused.value.body["errors"]}
    assert codes == {("notify_telegram_token", "locked"), ("notify_ha_service", "locked")}
    with pytest.raises(ConfigRefusedError) as unpaired:
        manager.set_notify({"notify_telegram_chat_id": None}, ACTOR)
    assert [(e["field"], e["code"]) for e in unpaired.value.body["errors"]] == [
        ("notify_telegram_chat_id", "missing")
    ]
    manager.close()


def test_the_put_route(make_settings: Callable[..., Settings]) -> None:
    """``PUT config/notify`` takes the short keys, needs admin and refuses unknown keys."""
    settings = make_settings(http_host="0.0.0.0", admin_password=PASSWORD)
    manager = ConfigManager.open(settings, FakeClock(), locked={})
    app = create_app(Runtime(), manager.settings, config=manager)
    with TestClient(app) as client:
        put = client.put(
            "/api/v1/config/notify",
            json={"telegram_token": BOT, "telegram_chat_id": int(CHAT), "ha_service": SERVICE},
            headers={**basic(), **MARK},
        )
        assert put.status_code == 200, put.text
        assert BOT not in put.text
        assert put.json()["config"]["fields"]["notify_telegram_token"]["value"] == "set"
        unknown = client.put(
            "/api/v1/config/notify", json={"token": BOT}, headers={**basic(), **MARK}
        )
        assert unknown.status_code == 400
        bad = client.put(
            "/api/v1/config/notify", json={"ha_service": "x"}, headers={**basic(), **MARK}
        )
        assert bad.status_code == 422
        assert bad.json()["errors"][0]["field"] == "notify_ha_service"
        anonymous = client.put("/api/v1/config/notify", json={"ha_service": None}, headers=MARK)
        assert anonymous.status_code == 401
        unmarked = client.put("/api/v1/config/notify", json={"ha_service": None}, headers=basic())
        assert unmarked.status_code == 403
    assert manager.settings.notify_telegram_chat_id == CHAT
    manager.close()


def test_a_configuration_change_refuses_channel_fields(
    make_settings: Callable[..., Settings],
) -> None:
    """A version cannot carry a channel field; the three plain settings are ordinary fields."""
    manager = ConfigManager.open(make_settings(), FakeClock(), locked={})
    result = manager.validate({"notify_telegram_chat_id": CHAT})
    assert [(e.field, e.code) for e in result.errors] == [
        ("notify_telegram_chat_id", "connection_field")
    ]
    assert "config/notify" in result.errors[0].message
    valid = manager.validate(
        {"notify_min_severity": "critical", "notify_events": True, "notify_language": "nl"}
    )
    assert valid.valid, valid.errors
    wrong = manager.validate({"notify_language": "de"})
    assert [(e.field, e.code) for e in wrong.errors] == [("notify_language", "not_allowed")]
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
    assert schema["fields"]["notify_telegram_token"]["type"] == "secret"
    assert schema["fields"]["notify_language"]["options"] == ["en", "nl"]
    manager.close()


def test_the_plain_settings_reach_the_notifier_at_the_next_tick(
    make_settings: Callable[..., Settings],
) -> None:
    """Severity, events and language applied in the store reach the notifier without a restart."""
    clock = FakeClock()
    settings = make_settings(**TELEGRAM)
    manager = ConfigManager.open(settings, clock, locked={})
    runtime = Runtime(clock=clock)

    async def no_sleep(_: float) -> None:
        """Replace the asyncio sleep so the control loop does not wait."""
        return

    loop, _ = build_control(
        manager.settings, runtime, None, sleep=no_sleep, hold=manager.hold, config_version=None
    )
    manager.attach(loop, loop.alarms)
    notifier = Notifier(manager.settings, clock, Facts(), transport=Transport())
    loop.reconfigure_hooks.append(notifier.reconfigure)
    manager.connection_listeners.append(notifier.reconfigure)
    manager.apply(
        0,
        {"notify_min_severity": "critical", "notify_events": True, "notify_language": "nl"},
        ACTOR,
    )
    assert notifier.language == "en"
    loop.tick()
    assert (notifier.min_severity.value, notifier.events, notifier.language) == (
        "critical",
        True,
        "nl",
    )
    manager.set_connection({"ha_url": HA_URL, "ha_token": HA_TOKEN}, ACTOR)
    assert notifier.channels["home_assistant"].server is None
    clock.advance(61.0)
    manager.set_notify({"notify_ha_service": SERVICE}, ACTOR)
    loop.tick()
    assert notifier.configured_channels() == ["telegram", "home_assistant"]
    manager.close()


def test_a_channel_set_in_the_app_starts_the_delivery_loop(
    make_settings: Callable[..., Settings],
) -> None:
    """A service built without a channel starts its notify component once one is set."""
    transport = Transport()
    service = build_service(make_settings(), notify_transport=transport)
    try:
        assert "notify" not in [c.name for c in service.components]
        assert service.config is not None
        service.config.set_notify(
            {"notify_telegram_token": BOT, "notify_telegram_chat_id": CHAT}, ACTOR
        )
        assert [c.name for c in service.components].count("notify") == 1
        owners = [getattr(f, "__self__", None) for f in service.control.alarms.listeners]
        notifier = next(owner for owner in owners if isinstance(owner, Notifier))
        assert notifier.configured_channels() == ["telegram"]
        service.config.set_notify({"notify_ha_service": SERVICE}, ACTOR)
        assert [c.name for c in service.components].count("notify") == 1
    finally:
        assert service.config is not None
        service.config.close()


async def test_a_running_service_starts_the_notifier_at_once(
    make_settings: Callable[..., Settings],
) -> None:
    """While the service runs, a channel set in the app starts a supervised notify task."""
    service = build_service(make_settings(), notify_transport=Transport())
    assert service.config is not None
    try:
        async with asyncio.TaskGroup() as group:
            service._group = group
            service.config.set_notify({"notify_ha_service": SERVICE}, ACTOR)
            assert service._tasks == []
            service.config.set_connection({"ha_url": HA_URL, "ha_token": HA_TOKEN}, ACTOR)
            assert [task.get_name() for task in service._tasks] == ["notify"]
            await asyncio.sleep(0)
            assert not service._tasks[0].done()
            for task in service._tasks:
                task.cancel()
    finally:
        service._group = None
        service.config.close()


def test_a_configured_dead_man_ping_still_counts(make_settings: Callable[..., Settings]) -> None:
    """A dead-man ping that is set but fails or has not succeeded keeps the item at warn."""
    settings = make_settings(**TELEGRAM, notify_deadman_url="https://hc.example.test/ping/abcd")
    transport = Transport()
    notifier = Notifier(settings, FakeClock(), Facts(), transport=transport, healthy=lambda: None)
    asyncio.run(notifier.send_test(ACTOR))
    waiting = notifications_item(notifier)
    assert (waiting["status"], waiting["message"]) == (
        "warn",
        "the dead-man ping has not succeeded yet",
    )
    transport.failing["hc.example.test"] = OSError("down")
    asyncio.run(notifier.ping_once())
    failing = notifications_item(notifier)
    assert (failing["status"], failing["message"]) == ("warn", "the last dead-man ping failed")
    assert failing["evidence"]["deadman_configured"] is True
    transport.failing.clear()
    asyncio.run(notifier.ping_once())
    alive = notifications_item(notifier)
    assert (alive["status"], alive["message"]) == ("ok", "alerts arrive; dead-man ping alive")
