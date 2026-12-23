from __future__ import annotations

import base64
from collections.abc import Callable
from ipaddress import ip_network
from pathlib import Path

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from starlette.types import Receive, Scope, Send

from ovenbird.api.app import create_app
from ovenbird.api.auth import (
    WATCH_SOURCES,
    WATCH_WINDOW_S,
    BasicAuthMiddleware,
    FailedAuthLimiter,
    LivePass,
    LiveTickets,
    Role,
    UsernameWatch,
    Via,
    limiter_key,
    limiter_source,
    principal_key,
    resolve_client,
)
from ovenbird.api.deps import RefusalAudit, client_host, principal
from ovenbird.config import ConfigError, Settings
from ovenbird.configstore import Actor
from ovenbird.runtime import Runtime
from ovenbird.testing import FakeClock

PASSWORD = "a-long-enough-pw"
PROXY = "10.0.0.1"
ATTACKER = "203.0.113.66"
OWNER = "198.51.100.20"
TRUSTED = (ip_network("10.0.0.0/24"),)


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
def proxied(make_settings: Callable[..., Settings], ui_dir: Path) -> Settings:
    """Provide secured settings behind a trusted reverse proxy."""
    return make_settings(
        http_host="0.0.0.0",
        admin_password=PASSWORD,
        operate_token="o" * 40,
        trusted_proxies=f"{PROXY}/32",
        ui_dir=ui_dir,
    )


def basic(user: str, password: str) -> dict[str, str]:
    """Return HTTP Basic authorization headers for the given credentials."""
    token = base64.b64encode(f"{user}:{password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


def scope_from(peer: str, *forwarded: str) -> Scope:
    """Return an HTTP scope from ``peer`` carrying the given X-Forwarded-For headers."""
    headers = [(b"x-forwarded-for", value.encode()) for value in forwarded]
    return {"type": "http", "client": (peer, 1234), "headers": headers}


@pytest.mark.parametrize(
    ("peer", "forwarded", "expected"),
    [
        (OWNER, (ATTACKER,), OWNER),
        (PROXY, (), PROXY),
        (PROXY, (f"{ATTACKER}, {OWNER}",), OWNER),
        (PROXY, (ATTACKER, OWNER), OWNER),
        (PROXY, (f"{OWNER}, 10.0.0.7",), OWNER),
        (PROXY, ("10.0.0.9, 10.0.0.7",), "10.0.0.9"),
        (PROXY, (f"{ATTACKER}, garbage",), "unknown"),
        (PROXY, (f"{OWNER}:4711",), OWNER),
        (PROXY, ("[2001:db8::7]:4711",), "2001:db8::7"),
        (PROXY, ("::ffff:198.51.100.20",), OWNER),
        ("::ffff:10.0.0.1", (OWNER,), OWNER),
    ],
)
def test_resolve_client(peer: str, forwarded: tuple[str, ...], expected: str) -> None:
    """The right-most hop that is not a trusted proxy is the client, only from a proxy."""
    assert resolve_client(scope_from(peer, *forwarded), TRUSTED) == expected


def test_without_trusted_proxies_the_peer_is_the_client() -> None:
    """With no trusted proxies X-Forwarded-For is never read."""
    assert resolve_client(scope_from(PROXY, OWNER), ()) == PROXY


@pytest.mark.parametrize("value", ["not-a-network", "10.0.0.0/33", "*"])
def test_invalid_trusted_proxies_are_refused(
    make_settings: Callable[..., Settings], value: str
) -> None:
    """Only CIDR networks or addresses are trusted proxies."""
    with pytest.raises(ConfigError, match="trusted_proxies"):
        make_settings(trusted_proxies=value)


def test_trusted_proxies_are_normalised(make_settings: Callable[..., Settings]) -> None:
    """Entries become networks; a single address is a /32 or /128."""
    settings = make_settings(trusted_proxies="10.0.0.1, 192.168.5.0/24, fd00::1")
    assert settings.trusted_proxies == ("10.0.0.1/32", "192.168.5.0/24", "fd00::1/128")
    assert len(settings.trusted_proxy_networks) == 3


def test_an_attacker_behind_the_proxy_does_not_lock_out_the_admin(
    runtime: Runtime, proxied: Settings
) -> None:
    """Failed logins of one forwarded client lock that client only."""
    with TestClient(create_app(runtime, proxied), client=(PROXY, 1)) as client:
        for _ in range(12):
            client.get(
                "/api/v1/snapshot",
                headers={**basic("admin", "guess"), "X-Forwarded-For": ATTACKER},
            )
        attacker = client.get(
            "/api/v1/snapshot", headers={**basic("admin", PASSWORD), "X-Forwarded-For": ATTACKER}
        )
        owner = client.get(
            "/api/v1/snapshot", headers={**basic("admin", PASSWORD), "X-Forwarded-For": OWNER}
        )
    assert attacker.status_code == 429
    assert owner.status_code == 200


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("2001:db8:1:2:aaaa::1", "2001:db8:1:2::/64"),
        ("2001:db8:1:2:ffff:ffff:ffff:ffff", "2001:db8:1:2::/64"),
        ("198.51.100.20", "198.51.100.20"),
        ("::ffff:198.51.100.20", "::ffff:198.51.100.20"),
        ("unknown", "unknown"),
    ],
)
def test_limiter_source_groups_ipv6_by_64(source: str, expected: str) -> None:
    """IPv6 clients count per /64; IPv4 and other sources as they are."""
    assert limiter_source(source) == expected


def test_one_ipv6_64_shares_one_lockout(runtime: Runtime, proxied: Settings) -> None:
    """Guesses spread over a /64 lock the whole /64, not each address alone."""
    with TestClient(create_app(runtime, proxied), client=(PROXY, 1)) as client:
        for index in range(12):
            client.get(
                "/api/v1/snapshot",
                headers={
                    **basic("admin", "guess"),
                    "X-Forwarded-For": f"2001:db8:5:6::{index + 1}",
                },
            )
        same = client.get(
            "/api/v1/snapshot",
            headers={**basic("admin", PASSWORD), "X-Forwarded-For": "2001:db8:5:6::99"},
        )
        other = client.get(
            "/api/v1/snapshot",
            headers={**basic("admin", PASSWORD), "X-Forwarded-For": "2001:db8:5:7::1"},
        )
    assert same.status_code == 429
    assert other.status_code == 200
    assert limiter_key("2001:db8:5:6::1", None)[0] == "2001:db8:5:6::/64"


def test_the_username_watch_warns_once_about_many_sources(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Failures of the admin from many sources log one warning per window, never a lockout."""
    now = [0.0]
    watch = UsernameWatch(clock=lambda: now[0])
    with caplog.at_level("WARNING", logger="ovenbird.api.auth"):
        results = [watch.failure(f"203.0.113.{index}") for index in range(WATCH_SOURCES + 5)]
    assert results.count(True) == 1
    assert results.index(True) == WATCH_SOURCES - 1
    assert "guessing the password" in caplog.text
    now[0] += WATCH_WINDOW_S + 1
    assert not watch.failure("203.0.113.200")
    assert sum(watch.failure(f"198.51.100.{index}") for index in range(WATCH_SOURCES)) == 1


def test_a_few_sources_never_warn() -> None:
    """Failures from fewer sources than the threshold, however many, stay quiet."""
    watch = UsernameWatch(clock=lambda: 0.0)
    assert not any(watch.failure(f"10.0.0.{index % 3}") for index in range(200))


def test_a_locked_basic_login_never_reveals_the_password(
    runtime: Runtime, proxied: Settings
) -> None:
    """While its key is locked the right password answers 429 like a wrong one."""
    with TestClient(create_app(runtime, proxied), client=(OWNER, 1)) as client:
        for _ in range(8):
            client.get("/api/v1/snapshot", headers=basic("admin", "guess"))
        right = client.get("/api/v1/snapshot", headers=basic("admin", PASSWORD))
        wrong = client.get("/api/v1/snapshot", headers=basic("admin", "guess"))
    assert right.status_code == wrong.status_code == 429


def test_a_valid_token_is_never_refused_by_the_overflow_key(
    runtime: Runtime, proxied: Settings
) -> None:
    """Many wrong tokens through the proxy do not lock out the valid operate token."""
    with TestClient(create_app(runtime, proxied), client=(PROXY, 1)) as client:
        for index in range(80):
            client.get("/api/v1/snapshot", headers={"Authorization": f"Bearer {index:040d}"})
        guess = client.get("/api/v1/snapshot", headers={"Authorization": f"Bearer {'y' * 40}"})
        valid = client.get("/api/v1/snapshot", headers={"Authorization": f"Bearer {'o' * 40}"})
    assert guess.status_code == 429
    assert valid.status_code == 200


def test_forwarded_for_is_ignored_without_a_trusted_proxy(
    runtime: Runtime, make_settings: Callable[..., Settings], ui_dir: Path
) -> None:
    """From an untrusted peer every forwarded address shares the peer's lockout."""
    secured = make_settings(http_host="0.0.0.0", admin_password=PASSWORD, ui_dir=ui_dir)
    with TestClient(create_app(runtime, secured), client=(PROXY, 1)) as client:
        for index in range(12):
            client.get(
                "/api/v1/snapshot",
                headers={**basic("admin", "guess"), "X-Forwarded-For": f"203.0.113.{index}"},
            )
        other = client.get(
            "/api/v1/snapshot", headers={**basic("admin", PASSWORD), "X-Forwarded-For": OWNER}
        )
    assert other.status_code == 429


def test_the_resolved_client_names_the_actor(proxied: Settings) -> None:
    """Endpoints see the forwarded client as the source and in the audit name."""
    seen: list[tuple[str, str]] = []

    async def endpoint(scope: Scope, receive: Receive, send: Send) -> None:
        """Record the client and the actor, then answer 204."""
        request = Request(scope, receive)
        who = principal(request, proxied)
        seen.append((client_host(request), who.actor.name))
        await send({"type": "http.response.start", "status": 204, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    app = BasicAuthMiddleware(
        endpoint,
        username="admin",
        password=PASSWORD,
        exempt=(),
        trusted_proxies=proxied.trusted_proxy_networks,
    )
    client = TestClient(app, client=(PROXY, 1))
    response = client.get("/", headers={**basic("admin", PASSWORD), "X-Forwarded-For": OWNER})
    assert response.status_code == 204
    assert seen == [(OWNER, f"admin from {OWNER}")]


def test_websocket_slots_count_the_resolved_client(runtime: Runtime, proxied: Settings) -> None:
    """Live connections through the proxy are counted per forwarded client."""
    app = create_app(runtime, proxied)
    with TestClient(app, client=(PROXY, 1)) as client:
        auth = basic("admin", PASSWORD)
        with client.websocket_connect(
            "/api/v1/ws", headers={**auth, "X-Forwarded-For": OWNER}
        ) as ws:
            ws.receive_json()
            assert app.state.broadcaster._per_source == {OWNER: 1}


def test_eviction_keeps_a_pinned_key_with_failures_after_its_lockout() -> None:
    """A full table never forgets the admin key's escalation when its lockout ends (#6)."""
    now = [0.0]
    limiter = FailedAuthLimiter(max_sources=8, clock=lambda: now[0])
    for _ in range(8):
        limiter.failure(("10.0.0.5", "admin"), pinned=True)
    now[0] += 400.0
    assert limiter.retry_after(("10.0.0.5", "admin"), pinned=True) == 0
    for index in range(200):
        limiter.failure((f"10.1.{index // 250}.{index % 250}", f"user{index}"))
    limiter.failure(("10.0.0.5", "admin"), pinned=True)
    assert limiter.retry_after(("10.0.0.5", "admin"), pinned=True) >= 16
    assert len(limiter) <= 8


def test_eviction_keeps_a_key_over_the_threshold() -> None:
    """An unpinned key that reached the free attempts outlives below-threshold keys."""
    now = [0.0]
    limiter = FailedAuthLimiter(max_sources=4, clock=lambda: now[0])
    for _ in range(7):
        limiter.failure(("10.0.0.5", "root"))
    now[0] += 400.0
    for index in range(50):
        limiter.failure((f"10.2.0.{index}", "guest"))
    limiter.failure(("10.0.0.5", "root"))
    assert limiter.retry_after(("10.0.0.5", "root")) >= 8


def test_eviction_forgets_lapsed_keys() -> None:
    """A protected key is forgotten once ``forget_after`` has passed."""
    now = [0.0]
    limiter = FailedAuthLimiter(max_sources=2, clock=lambda: now[0])
    for _ in range(7):
        limiter.failure(("10.0.0.5", "admin"), pinned=True)
    now[0] += 2000.0
    limiter.failure(("10.0.0.6", "a"))
    limiter.failure(("10.0.0.7", "b"))
    assert len(limiter) == 2
    assert limiter.retry_after(("10.0.0.5", "admin"), pinned=True) == 0


def test_a_full_table_of_protected_keys_refuses_new_unpinned_keys() -> None:
    """When every key is protected a new unpinned key is not tracked."""
    limiter = FailedAuthLimiter(free_attempts=0, max_sources=3, clock=lambda: 0.0)
    for index in range(5):
        limiter.failure((f"10.0.0.{index}", "root"))
    assert len(limiter) == 3
    assert limiter.retry_after(("10.0.0.0", "root")) > 0
    assert limiter.retry_after(("10.0.0.4", "root")) == 0


def test_a_new_pinned_key_still_gets_tracked_in_a_full_table() -> None:
    """The configured username is counted even when every other key is protected."""
    limiter = FailedAuthLimiter(free_attempts=0, max_sources=3, clock=lambda: 0.0)
    for index in range(3):
        limiter.failure((f"10.0.0.{index}", "root"))
    limiter.failure(("10.0.0.9", "admin"), pinned=True)
    assert len(limiter) == 3
    assert limiter.retry_after(("10.0.0.9", "admin"), pinned=True) > 0


def test_refusal_audit_quota_is_kept_per_principal() -> None:
    """One principal's refusals do not use up another's quota behind the same proxy (#7)."""
    rows: list[str] = []
    audit = RefusalAudit(sink=lambda actor, _action, _detail: rows.append(actor.name))
    noisy = Actor(f"read token from {PROXY}", PROXY)
    quiet = Actor(f"operate token from {PROXY}", PROXY)
    for _ in range(20):
        audit(noisy, 403, "nope", "/x")
    audit(quiet, 403, "nope", "/x")
    assert rows.count(noisy.name) == 5
    assert rows.count(quiet.name) == 1


def test_refusal_audit_tracks_a_bounded_number_of_principals() -> None:
    """The quota table forgets the oldest principals instead of growing."""
    audit = RefusalAudit(sink=lambda *_: None)
    for index in range(5000):
        audit(Actor(f"anonymous from 10.{index // 256}.0.{index % 256}", None), 403, "x", "/")
    assert len(audit._recent) <= 1024


def test_a_live_ticket_carries_the_principal_of_its_issuer() -> None:
    """A WebSocket opened with a pass counts under the principal that got the pass (#17)."""
    passes = LiveTickets()
    ticket = passes.issue(Role.READ, "read:token")
    assert passes.claim(ticket) == LivePass(Role.READ, "read:token")
    assert passes.claim(ticket) is None
    assert principal_key(Role.READ, Via.TOKEN, OWNER) == principal_key(Role.READ, Via.TOKEN, PROXY)
    assert principal_key(Role.READ, Via.BASIC, OWNER) != principal_key(Role.READ, Via.BASIC, PROXY)


def test_ticket_websockets_count_under_the_token(runtime: Runtime, proxied: Settings) -> None:
    """A pass fetched with the operate token makes the live connection count under the token."""
    app = create_app(runtime, proxied)
    token = {"Authorization": f"Bearer {'o' * 40}"}
    markers = {"Content-Type": "application/json", "X-Ovenbird-Request": "1"}
    with TestClient(app, client=(PROXY, 1)) as client:
        forwarded = {"X-Forwarded-For": OWNER}
        ticket = client.post(
            "/api/v1/live/ticket", headers={**token, **markers, **forwarded}
        ).json()["ticket"]
        with client.websocket_connect(f"/api/v1/ws?ticket={ticket}", headers=forwarded) as ws:
            ws.receive_json()
            assert app.state.broadcaster._per_principal == {"operate:token": 1}
