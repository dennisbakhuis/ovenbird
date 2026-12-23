"""WebSocket fan-out: per-client coalescing outboxes and slow-client disconnects.

Each client owns a :class:`Channel` holding at most one pending message per type
(``snapshot``, ``health``, ``decision``, ``config``); a newer message replaces an unsent
one. A client whose
pending messages are replaced too often, or whose send does not complete in time,
is disconnected.

Slots are shared out: admins may use every slot, the operate role all but the
:data:`ADMIN_RESERVED_SLOTS`, the read role also leaves :data:`OPERATE_RESERVED_SLOTS`
free. Below admin (and with authentication off) a client address and a principal
(:func:`~ovenbird.api.auth.scope_principal`: one bearer token wherever it connects from)
hold at most eight connections each. Every connection is closed with
:data:`RECONNECT_CLOSE` after at most :data:`MAX_LIFETIME_S` (a little less, at random, so
clients do not all return at once); the UI reconnects at once. Revoking an API key closes
the connections of its principal with :data:`REVOKED_CLOSE` (:meth:`Broadcaster.close_principal`);
a connection opened with a key that expires ends at the expiry (the reconnect is refused).
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import random as randomness
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Final

from starlette.websockets import WebSocket, WebSocketDisconnect

from ovenbird.api.auth import (
    CLIENT_SCOPE_KEY,
    PRINCIPAL_SCOPE_KEY,
    UNKNOWN_CLIENT,
    Role,
    Via,
    principal_key,
    scope_key,
    scope_role,
    scope_via,
)
from ovenbird.clock import iso_z
from ovenbird.payloads import Json
from ovenbird.runtime import Runtime
from ovenbird_core import Instant

LOGGER = logging.getLogger("ovenbird.api.ws")
SNAPSHOT_INTERVAL_S: Final = 5.0
HEALTH_INTERVAL_S: Final = 1.0
SEND_TIMEOUT_S: Final = 10.0
MAX_OVERWRITES: Final = 3
MAX_CLIENTS: Final = 32
MAX_CLIENTS_PER_SOURCE: Final = 8
MAX_CLIENTS_PER_PRINCIPAL: Final = 8
ADMIN_RESERVED_SLOTS: Final = 4
OPERATE_RESERVED_SLOTS: Final = 4
MAX_LIFETIME_S: Final = 3600.0
LIFETIME_JITTER: Final = 0.1
TRY_AGAIN_LATER: Final = 1013
RECONNECT_CLOSE: Final = 4000
REVOKED_CLOSE: Final = 4001


def encode(kind: str, data: Json) -> str:
    """Serialise one server message."""
    return json.dumps({"type": kind, "data": data}, separators=(",", ":"), ensure_ascii=False)


@dataclass(eq=False)
class Channel:
    """Bounded, coalescing outbox of one client.

    Parameters
    ----------
    max_overwrites
        A message type replaced this many times in a row without being sent marks
        the client as slow.
    """

    max_overwrites: int = MAX_OVERWRITES
    pending: dict[str, str] = field(default_factory=dict)
    overwrites: int = 0
    slow: bool = False
    wakeup: asyncio.Event = field(default_factory=asyncio.Event)

    def offer(self, kind: str, text: str) -> bool:
        """Queue ``text`` as the latest message of ``kind``.

        Returns
        -------
        bool
            ``False`` once the client is considered slow.
        """
        if kind in self.pending:
            self.overwrites += 1
            if self.overwrites >= self.max_overwrites:
                self.slow = True
        self.pending[kind] = text
        self.wakeup.set()
        return not self.slow

    async def take(self) -> list[str]:
        """Wait for pending messages and return them in their queueing order."""
        while not self.pending:
            self.wakeup.clear()
            await self.wakeup.wait()
        messages = list(self.pending.values())
        self.pending.clear()
        self.overwrites = 0
        return messages


class Broadcaster:
    """Push snapshots and health changes to every connected client.

    Parameters
    ----------
    runtime
        Source of snapshots and health.
    snapshot_interval
        Minimum seconds between snapshot broadcasts.
    health_interval
        Seconds between health evaluations.
    send_timeout
        A send taking longer disconnects the client.
    max_clients
        Further connections are refused.
    max_per_source
        Connections one client address may hold at once.
    admin_reserved
        Slots only the admin role may use.
    max_per_principal
        Connections one principal below admin may hold at once.
    operate_reserved
        Slots, besides the admin ones, the read role leaves free.
    max_lifetime
        Seconds after which a connection is closed so that the client reconnects.
    jitter
        Source of the lifetime jitter in ``[0, 1)``.
    """

    def __init__(
        self,
        runtime: Runtime,
        *,
        snapshot_interval: float = SNAPSHOT_INTERVAL_S,
        health_interval: float = HEALTH_INTERVAL_S,
        send_timeout: float = SEND_TIMEOUT_S,
        max_clients: int = MAX_CLIENTS,
        max_per_source: int = MAX_CLIENTS_PER_SOURCE,
        admin_reserved: int = ADMIN_RESERVED_SLOTS,
        max_per_principal: int = MAX_CLIENTS_PER_PRINCIPAL,
        operate_reserved: int = OPERATE_RESERVED_SLOTS,
        max_lifetime: float = MAX_LIFETIME_S,
        jitter: Callable[[], float] = randomness.random,
    ) -> None:
        self.runtime = runtime
        self.snapshot_interval = snapshot_interval
        self.health_interval = health_interval
        self.send_timeout = send_timeout
        self.max_clients = max_clients
        self.max_per_source = max_per_source
        self.admin_reserved = admin_reserved
        self.max_per_principal = max_per_principal
        self.operate_reserved = operate_reserved
        self.max_lifetime = max_lifetime
        self._jitter = jitter
        self._per_source: dict[str, int] = {}
        self._per_principal: dict[str, int] = {}
        self._revocable: dict[str, set[asyncio.Event]] = {}
        self.channels: set[Channel] = set()
        self.disconnected_slow = 0
        self._sent_version = -1
        self._sent_health: Json | None = None

    def publish_changes(self, now: float, last_snapshot: float) -> float:
        """Queue a health message on change and a snapshot when due.

        Parameters
        ----------
        now
            Current monotonic time.
        last_snapshot
            Monotonic time of the previous snapshot broadcast.

        Returns
        -------
        float
            Monotonic time of the latest snapshot broadcast.
        """
        health = self.runtime.health()
        if health != self._sent_health:
            self._sent_health = health
            self._fan_out("health", encode("health", health))
        due = now - last_snapshot >= self.snapshot_interval
        if due and self.runtime.version != self._sent_version:
            self._sent_version = self.runtime.version
            self._fan_out("snapshot", encode("snapshot", self.runtime.snapshot()))
            return now
        return last_snapshot

    def publish_decision(self, decision: Json) -> None:
        """Queue a controller decision for every client."""
        self._fan_out("decision", encode("decision", decision))

    def publish_config(self, version: int | None, applied_at: Instant) -> None:
        """Queue the notice that a configuration version is in effect."""
        data = {"version": version, "applied_at": iso_z(applied_at.wall)}
        self._fan_out("config", encode("config", data))

    def _fan_out(self, kind: str, text: str) -> None:
        """Offer one encoded message to every client's channel."""
        for channel in list(self.channels):
            channel.offer(kind, text)

    def close_principal(self, principal: str) -> int:
        """Close every live connection of ``principal`` with :data:`REVOKED_CLOSE`.

        Returns
        -------
        int
            How many connections were told to close.
        """
        events = self._revocable.get(principal, set())
        for event in events:
            event.set()
        return len(events)

    async def run(self) -> None:
        """Evaluate changes forever."""
        last_snapshot = -float("inf")
        tick = min(self.health_interval, self.snapshot_interval)
        while True:
            last_snapshot = self.publish_changes(time.monotonic(), last_snapshot)
            await asyncio.sleep(tick)

    async def serve(self, websocket: WebSocket) -> None:
        """Handle one client from accept to disconnect.

        Parameters
        ----------
        websocket
            Accepted-on-entry client connection to serve.
        """
        await websocket.accept()
        source = _client(websocket)
        role = scope_role(websocket.scope)
        via = scope_via(websocket.scope)
        principal = websocket.scope.get(PRINCIPAL_SCOPE_KEY) or principal_key(role, via, source)
        capped = role is not Role.ADMIN or via is Via.OPEN
        if not self._admit(role, capped, source, principal):
            await websocket.close(TRY_AGAIN_LATER, "too many clients")
            return
        _take(self._per_source, source)
        _take(self._per_principal, principal)
        lifetime = self.max_lifetime * (1.0 - LIFETIME_JITTER * self._jitter())
        key = scope_key(websocket.scope)
        if key is not None and key.expires_at is not None:
            lifetime = max(0.0, min(lifetime, key.expires_at - time.time()))
        expired = False
        channel = Channel()
        revoked = asyncio.Event()
        self._revocable.setdefault(principal, set()).add(revoked)
        sender: asyncio.Task[bool] | None = None
        receiver: asyncio.Task[None] | None = None
        watcher: asyncio.Task[bool] | None = None
        try:
            channel.offer("snapshot", encode("snapshot", self.runtime.snapshot()))
            channel.offer("health", encode("health", self.runtime.health()))
            self.channels.add(channel)
            sender = asyncio.create_task(self._send_loop(websocket, channel))
            receiver = asyncio.create_task(_drain_incoming(websocket))
            watcher = asyncio.create_task(revoked.wait())
            done, _ = await asyncio.wait(
                {sender, receiver, watcher}, timeout=lifetime, return_when=asyncio.FIRST_COMPLETED
            )
            expired = not done
        finally:
            self.channels.discard(channel)
            _give_back(self._per_source, source)
            _give_back(self._per_principal, principal)
            watchers = self._revocable.get(principal)
            if watchers is not None:
                watchers.discard(revoked)
                if not watchers:
                    del self._revocable[principal]
            for task in (sender, receiver, watcher):
                if task is None:
                    continue
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await task
        assert sender is not None
        if revoked.is_set():
            with contextlib.suppress(Exception):
                await websocket.close(REVOKED_CLOSE, "access revoked")
            return
        if expired:
            with contextlib.suppress(Exception):
                await websocket.close(RECONNECT_CLOSE, "connection lifetime reached")
            return
        timed_out = (
            sender.done()
            and not sender.cancelled()
            and sender.exception() is None
            and sender.result()
        )
        if channel.slow or timed_out:
            self.disconnected_slow += 1
            LOGGER.warning("disconnected a slow WebSocket client")
            with contextlib.suppress(Exception):
                await websocket.close(TRY_AGAIN_LATER, "client too slow")

    def _admit(self, role: Role, capped: bool, source: str, principal: str) -> bool:
        """Whether a new connection fits its role's share and its source and principal caps.

        Parameters
        ----------
        role
            Role of the connection.
        capped
            Whether the per-source and per-principal caps apply.
        source
            Client address.
        principal
            Principal key.
        """
        limit = self.max_clients
        if role is not Role.ADMIN:
            limit -= self.admin_reserved
        if role is Role.READ:
            limit -= self.operate_reserved
        if len(self.channels) >= limit:
            return False
        if not capped:
            return True
        return (
            self._per_source.get(source, 0) < self.max_per_source
            and self._per_principal.get(principal, 0) < self.max_per_principal
        )

    async def _send_loop(self, websocket: WebSocket, channel: Channel) -> bool:
        """Send pending messages until the client is slow; returns ``True`` when it was."""
        while True:
            if channel.slow:
                return True
            messages = await channel.take()
            for text in messages:
                try:
                    await asyncio.wait_for(websocket.send_text(text), self.send_timeout)
                except TimeoutError:
                    return True
            if channel.slow:
                return True


def _client(websocket: WebSocket) -> str:
    """Return the client address the middleware resolved, else the connection's peer."""
    resolved = websocket.scope.get(CLIENT_SCOPE_KEY)
    if isinstance(resolved, str):
        return resolved
    return websocket.client.host if websocket.client else UNKNOWN_CLIENT


def _take(counts: dict[str, int], key: str) -> None:
    """Count one more connection under ``key``."""
    counts[key] = counts.get(key, 0) + 1


def _give_back(counts: dict[str, int], key: str) -> None:
    """Give back one connection counted under ``key``."""
    remaining = counts.get(key, 0) - 1
    if remaining > 0:
        counts[key] = remaining
    else:
        counts.pop(key, None)


async def _drain_incoming(websocket: WebSocket) -> None:
    """Read and discard client messages until the client disconnects."""
    with contextlib.suppress(WebSocketDisconnect):
        while True:
            message = await websocket.receive()
            if message["type"] == "websocket.disconnect":
                return
