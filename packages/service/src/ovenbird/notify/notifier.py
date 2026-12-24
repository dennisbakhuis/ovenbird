"""Notifications: alarm and event messages on every configured channel, and a dead-man ping.

**Channels** (:mod:`ovenbird.notify.channels`): ntfy (``OVENBIRD_NOTIFY_NTFY_URL`` +
``_TOPIC``, optional ``_TOKEN``), Telegram (bot token and chat id) and a Home Assistant
notify service (through the HA connection); each comes from the environment or the
configuration store (``PUT api/v1/config/notify``).
Any combination may be configured. Every raised alarm at or above
``notify_min_severity`` (``warning``) is sent as one message to every configured
channel, its clearing too when the raise was sent. Titles and bodies are in
``notify_language`` (``en`` or ``nl``): the alarm's display name, what ovenbird does and
what the person can do. With ``notify_events`` the hold, wood-stove, pause/resume and
release events are sent as well. :meth:`Notifier.reconfigure` takes changed channels and
these three settings without a restart.

**Per-alarm state.** The notifier keeps, per alarm code, what the phone was last told
(raised or cleared; kept in ``config.db`` so a restart neither repeats nor loses it)
and the one message still to deliver. A raise is sent at once; a clearing only after
the alarm has stayed clear for :data:`CLEAR_HOLD_S`, so a flapping alarm sends one
raise and, once it stays away, one clearing, and never ends as "cleared" while it is
active. A raise is never dropped after a clearing was sent. An alarm that came and
went before its raise could be delivered is sent once as "came and went".
:meth:`Notifier.attach` registers the notifier on the alarm board and replays the
active alarms (and the clearings of alarms that were told raised before a restart).

**Delivery.** Messages wait in a bounded in-memory outbox (one entry per alarm code,
:data:`EVENT_QUEUE_SIZE` events) and are sent off the event loop, critical first. Each
message remembers which channels accepted it: a retry goes only to the channels that
failed, and the message counts as delivered (the phone was told) once every configured
channel accepted it. A failed send is retried with back-off (:data:`RETRY_BASE_S`
doubling up to :data:`RETRY_MAX_S`): warning and critical states until they are
delivered or superseded, info states and events a few times. Rate limits are per
severity (:data:`RATE_LIMITS` per hour, one per attempt whatever the number of
channels; critical has its own budget, so warnings never starve it); an alarm state
over the limit waits, an event over it is dropped and counted.

**Failures** are counted per channel: a send that fails adds to that channel's streak,
an accepted one ends it. When a channel reaches :data:`FAILING_AFTER` failed sends in a
row ``notify_failing`` (warning) is raised on the alarm board (never sent itself),
naming the channel, also while another channel still delivers; it clears once no
configured channel is at that streak any more. :meth:`Notifier.health` is ``failing``
while any configured channel's last send failed, and is the one verdict the status tile
and the trial checklist both read. ``POST api/v1/notifications/test`` sends a test to
every configured channel at once (or to one), at most one per :data:`TEST_SPACING_S` and
:data:`TEST_PER_HOUR` per hour; its outcome (per channel) is kept across restarts.

**Dead-man ping** (:mod:`ovenbird.notify.deadman`): an HTTP ``GET`` every interval
while the service is healthy; the notifier runs it, retargets it when its URL or
interval changes in the app and reports its status. A test sends one ping now (its own
rate limit).

All HTTP goes through a :data:`~ovenbird.notify.transport.Transport` (stdlib
``urllib`` by default, only ``http``/``https``, redirects are not followed); tests
pass a fake. Secrets (ntfy topic and token, the bot token, the chat id, the HA token,
the dead-man URL) never appear in the status or the logs; error texts are redacted
(also a ``/bot<token>`` path) before they are shortened.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from collections import deque
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Final
from urllib.parse import urlsplit

from ovenbird.clock import Clock, Sleep, iso_z
from ovenbird.control.alarms import (
    ENVELOPE_JOURNAL_CODE,
    HOLD_JOURNAL_CODE,
    SEVERITY,
    SEVERITY_RANK,
    AlarmBoard,
    AlarmCode,
    AlarmEvent,
    AlarmEventKind,
    Severity,
)
from ovenbird.notify.channels import CHANNELS, LABELS, NTFY, Channel, build_channels, dispatch
from ovenbird.notify.deadman import DeadmanPing
from ovenbird.notify.text import Language, alarm_text, word
from ovenbird.notify.transport import (
    SEND_DEADLINE_S,
    NotifyError,
    RequestRunner,
    Transport,
    urllib_transport,
)
from ovenbird.stove.request import STOVE_JOURNAL_CODE
from ovenbird.system.privacy import public_name

if TYPE_CHECKING:
    from ovenbird.config import Settings
    from ovenbird.configstore import Actor
    from ovenbird.housecurve.store import CandidateRow
    from ovenbird.system.facts import Facts

LOGGER = logging.getLogger("ovenbird.notify")
CLEAR_HOLD_S: Final = 600.0
RATE_WINDOW_S: Final = 3600.0
RATE_LIMITS: Final = {Severity.CRITICAL: 30, Severity.WARNING: 20, Severity.INFO: 20}
RATE_LIMIT: Final = RATE_LIMITS[Severity.WARNING]
EVENT_QUEUE_SIZE: Final = 50
RETRY_BASE_S: Final = 30.0
RETRY_MAX_S: Final = 900.0
INFO_ATTEMPTS: Final = 5
EVENT_ATTEMPTS: Final = 3
FAILING_AFTER: Final = 3
TEST_SPACING_S: Final = 30.0
TEST_PER_HOUR: Final = 10
TEST_KEY: Final = "notify_test"
STATE_KEY: Final = "notify_state"
DELIVERY_KEY: Final = "notify_delivery"
MAX_ERROR: Final = 200
MIN_SECRET: Final = 4
PRIORITY: Final = {Severity.INFO: 3, Severity.WARNING: 4, Severity.CRITICAL: 5}
TAGS: Final = {Severity.INFO: "information_source", Severity.WARNING: "warning"}
CRITICAL_TAG: Final = "rotating_light"
EVENT_ACTIONS: Final = frozenset({"mode_pause", "mode_resume", "control_release", "hold_release"})
EVENT_JOURNAL_CODES: Final = frozenset(
    {HOLD_JOURNAL_CODE, STOVE_JOURNAL_CODE, ENVELOPE_JOURNAL_CODE}
)
SILENT_CODES: Final = frozenset({AlarmCode.NOTIFY_FAILING.value})
HEALTH_STATES: Final = ("not_configured", "untested", "ok", "failing")
RAISED: Final = "raised"
CLEARED: Final = "cleared"
BRIEF: Final = "brief"
NOT_CONFIGURED: Final = "no notification channel is configured (ntfy, Telegram or Home Assistant)"
DEADMAN: Final = "deadman"
DEADMAN_NOT_CONFIGURED: Final = "the dead-man ping is not configured"
TEST_TARGETS: Final = (*CHANNELS, DEADMAN)
BOT_PATH: Final = re.compile(r"/bot[0-9]+:[^/\s]+")


class ChannelNotConfiguredError(LookupError):
    """A test asked for one channel (or the dead-man ping) that is not configured."""


class TestLimitError(Exception):
    """A test notification was asked for too soon after the last one.

    Parameters
    ----------
    retry_after_s
        Seconds until the next test is allowed.
    """

    def __init__(self, retry_after_s: float) -> None:
        super().__init__(f"a test notification was sent recently; retry in {retry_after_s:.0f} s")
        self.retry_after_s = retry_after_s


@dataclass(slots=True)
class Message:
    """One ntfy message in the outbox.

    Parameters
    ----------
    title
        Title.
    text
        Body text.
    priority
        ntfy priority 1-5.
    tags
        ntfy tags (emoji short codes).
    key
        Alarm code of an alarm state; ``None`` for events and tests.
    state
        ``raised``, ``cleared`` or ``brief`` (came and went) for an alarm state.
    severity
        Severity of the alarm (the rate-limit budget of a raise).
    due
        Monotonic time it may be sent.
    attempts
        Failed attempts so far.
    max_attempts
        Attempts before it is given up; ``None`` retries until delivered or superseded.
    since
        Monotonic time the alarm was raised (for "came and went").
    deferred
        Whether the rate limit has held it back (counted once).
    accepted
        Channels that accepted it; a retry goes to the other configured ones.
    """

    title: str
    text: str
    priority: int = 3
    tags: tuple[str, ...] = ()
    key: str | None = None
    state: str | None = None
    severity: Severity = Severity.INFO
    due: float = 0.0
    attempts: int = 0
    max_attempts: int | None = EVENT_ATTEMPTS
    since: float = 0.0
    deferred: bool = False
    accepted: set[str] = field(default_factory=set)

    @property
    def budget(self) -> Severity:
        """The rate-limit budget: the alarm's severity for a raise, else info."""
        return self.severity if self.state == RAISED else Severity.INFO


@dataclass(slots=True)
class ChannelState:
    """What one channel delivered and how it fails (kept across restarts).

    Parameters
    ----------
    sent
        Messages it accepted since the start.
    failures_in_row
        Failed sends in a row; an accepted send ends the streak.
    failing_since
        Time of the first failure of the streak.
    last_sent
        Time and title of the last message it accepted.
    last_error
        Time and redacted text of its last failed send.
    """

    sent: int = 0
    failures_in_row: int = 0
    failing_since: str | None = None
    last_sent: dict[str, Any] | None = None
    last_error: dict[str, Any] | None = None

    @classmethod
    def from_json(cls, stored: Any) -> ChannelState:
        """Return the state kept in the facts store (a fresh one for anything else)."""
        if not isinstance(stored, dict):
            return cls()
        return cls(
            failures_in_row=int(stored.get("failures_in_row") or 0),
            failing_since=stored.get("failing_since"),
            last_sent=stored.get("last_sent"),
            last_error=stored.get("last_error"),
        )

    def to_json(self) -> dict[str, Any]:
        """Return the part kept across restarts."""
        return {
            "failures_in_row": self.failures_in_row,
            "failing_since": self.failing_since,
            "last_sent": self.last_sent,
            "last_error": self.last_error,
        }


class Notifier:
    """Send messages to the configured channels and dead-man pings; report status and health.

    Parameters
    ----------
    settings
        Settings (channels, severity, events, language, dead-man).
    clock
        Service clock (status times).
    facts
        Keeps the last test, the per-alarm state and the delivery health across restarts.
    transport
        HTTP transport; the stdlib one when omitted.
    healthy
        Returns ``None`` while the service is healthy, else why not (dead-man).
    sleep
        Sleeps between dead-man pings.
    monotonic
        Time source of the outbox, rate limits and back-off.
    """

    def __init__(
        self,
        settings: Settings,
        clock: Clock,
        facts: Facts,
        *,
        transport: Transport | None = None,
        healthy: Callable[[], str | None] | None = None,
        sleep: Sleep | None = None,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self.clock = clock
        self.facts = facts
        self.transport = transport or urllib_transport
        self._runner = RequestRunner()
        self.healthy = healthy
        self._sleep: Callable[[float], Awaitable[None]] = sleep or asyncio.sleep
        self._monotonic = monotonic
        deadman = settings.notify_deadman_url
        self.channels: dict[str, Channel] = build_channels(settings)
        self.language: Language = settings.notify_language
        self.min_severity = Severity(settings.notify_min_severity)
        self.events = settings.notify_events
        self.house_curve = settings.notify_house_curve_proposal
        self.runner: Callable[[], None] | None = None
        self.deadman_runner: Callable[[], None] | None = None
        self.deadman = DeadmanPing(
            None if deadman is None else deadman.get_secret_value(),
            settings.notify_deadman_interval_s,
        )
        self.board: AlarmBoard | None = None
        self.pending: dict[str, Message] = {}
        self.event_queue: deque[Message] = deque()
        self._wake = asyncio.Event()
        self._deadman_wake = asyncio.Event()
        self._sent_times: dict[Severity, deque[float]] = {s: deque() for s in RATE_LIMITS}
        self._test_times: deque[float] = deque()
        self._deadman_tests: deque[float] = deque()
        self._notified = self._load_notified()
        delivery = facts.get(DELIVERY_KEY)
        stored = delivery if isinstance(delivery, dict) else {}
        self.sent = 0
        self.suppressed = 0
        self.dropped = 0
        self.deferred = 0
        self.retries = 0
        self.last_sent: dict[str, Any] | None = stored.get("last_sent")
        self.last_error: dict[str, Any] | None = stored.get("last_error")
        kept = stored.get("channels")
        if isinstance(kept, dict):
            self.states = {name: ChannelState.from_json(kept.get(name)) for name in CHANNELS}
        else:
            self.states = {name: ChannelState() for name in CHANNELS}
            self.states[NTFY] = ChannelState.from_json(stored)

    @property
    def configured(self) -> bool:
        """Whether any channel is configured."""
        return any(channel.configured for channel in self.channels.values())

    def configured_channels(self) -> list[str]:
        """Return the names of the configured channels, in :data:`CHANNELS` order."""
        return [name for name, channel in self.channels.items() if channel.configured]

    @property
    def failures_in_row(self) -> int:
        """The longest failure streak of a configured channel."""
        return max(
            (self.states[name].failures_in_row for name in self.configured_channels()), default=0
        )

    @property
    def failing_since(self) -> str | None:
        """When the oldest failure streak of a configured channel began."""
        since = [
            started
            for name in self.failing_channels()
            if (started := self.states[name].failing_since) is not None
        ]
        return min(since, default=None)

    def failing_channels(self, threshold: int = 1) -> list[str]:
        """Return the configured channels with at least ``threshold`` failed sends in a row."""
        return [
            name
            for name in self.configured_channels()
            if self.states[name].failures_in_row >= threshold
        ]

    def reconfigure(self, settings: Settings) -> None:
        """Take changed channels, severity, events, language and dead-man ping (a hook).

        A channel whose values changed starts afresh (its streak and last outcome
        reset, and queued messages are offered to it again); dropping the last channel
        empties the outbox. Active alarms that were not told yet are offered when the
        notifier becomes configured or the minimum severity is lowered, and the
        delivery loop is started through :attr:`runner` when it was not running. A
        changed dead-man URL or interval retargets the ping, which is sent at once;
        the ping loop is started through :attr:`deadman_runner` once a URL is set, and
        idles while none is.

        Parameters
        ----------
        settings
            The new effective settings.
        """
        self._retarget_deadman(settings)
        was_configured = self.configured
        old_min = self.min_severity
        channels = build_channels(settings)
        for name, channel in channels.items():
            if channel != self.channels.get(name):
                self.states[name] = ChannelState()
                for message in [*self.pending.values(), *self.event_queue]:
                    message.accepted.discard(name)
        self.channels = channels
        self.language = settings.notify_language
        self.min_severity = Severity(settings.notify_min_severity)
        self.events = settings.notify_events
        self.house_curve = settings.notify_house_curve_proposal
        self._store_delivery()
        self._settle_failing()
        if not self.configured:
            self.pending.clear()
            self.event_queue.clear()
            return
        if not was_configured or SEVERITY_RANK[self.min_severity] < SEVERITY_RANK[old_min]:
            self._replay()
        if self.runner is not None:
            self.runner()
        self._wake.set()

    def _retarget_deadman(self, settings: Settings) -> None:
        """Take the dead-man URL and interval of ``settings``, waking the ping loop on a change."""
        url = settings.notify_deadman_url
        target = None if url is None else url.get_secret_value()
        if self.deadman.retarget(target, settings.notify_deadman_interval_s):
            LOGGER.info(
                "dead-man ping %s",
                "set to " + str(self.deadman.status(None)["server"]) if target else "removed",
            )
            self._deadman_wake.set()
        if self.deadman.configured and self.deadman_runner is not None:
            self.deadman_runner()

    @property
    def deadman_configured(self) -> bool:
        """Whether a dead-man URL is configured."""
        return self.deadman.configured

    def secrets(self) -> tuple[str, ...]:
        """Return every channel secret and the dead-man URL, path and query (for redaction)."""
        url = self.deadman.url
        values = [secret for channel in self.channels.values() for secret in channel.secrets()]
        values.append(url)
        if url is not None:
            parts = urlsplit(url)
            values += [
                parts.path.strip("/"),
                parts.query,
                f"{parts.path}?{parts.query}" if parts.query else "",
            ]
        found = {value for value in values if value and len(value) >= MIN_SECRET}
        return tuple(sorted(found, key=len, reverse=True))

    def _load_notified(self) -> set[str]:
        """Return the alarm codes stored as already told raised."""
        stored = self.facts.get(STATE_KEY)
        if not isinstance(stored, dict):
            return set()
        raised = stored.get("raised")
        return {str(code) for code in raised} if isinstance(raised, list) else set()

    def _store_notified(self) -> None:
        """Store the alarm codes told raised."""
        self.facts.set(STATE_KEY, {"raised": sorted(self._notified)})

    def attach(self, board: AlarmBoard) -> None:
        """Listen to ``board`` and replay what the phone has not been told yet.

        Every active alarm at or above the minimum severity that was not told raised
        is offered; an alarm told raised before a restart that is no longer active
        gets its clearing (after :data:`CLEAR_HOLD_S`, so a condition that comes back
        while the service starts is not cleared at all).
        """
        self.board = board
        board.listeners.append(self.on_alarm)
        now = self._monotonic()
        active = {alarm.code.value for alarm in board.active()}
        self._replay()
        for code in sorted(self._notified - active):
            severity = _severity_of(code)
            self._put(self._cleared(code, severity, "", now + CLEAR_HOLD_S))
        if self.failing_channels(FAILING_AFTER):
            self._raise_failing()

    def _replay(self) -> None:
        """Offer every active alarm at or above the minimum that was not told and is not queued."""
        board = self.board
        if board is None:
            return
        now = self._monotonic()
        for alarm in board.active():
            code = alarm.code.value
            if code in SILENT_CODES or not self._qualifies(alarm.severity):
                continue
            if code not in self._notified and code not in self.pending:
                self._put(self._raised(code, alarm.severity, alarm.message, now, alarm.detail))

    def _qualifies(self, severity: Severity) -> bool:
        """Return whether a severity reaches the minimum to notify."""
        return SEVERITY_RANK[severity] >= SEVERITY_RANK[self.min_severity]

    def _raised(
        self,
        code: str,
        severity: Severity,
        detail: str,
        now: float,
        extras: Mapping[str, Any] | None = None,
    ) -> Message:
        """Return the message telling that an alarm is raised.

        Parameters
        ----------
        code
            Alarm code.
        severity
            Severity of the alarm.
        detail
            Detail text of the alarm.
        now
            Current Unix time.
        extras
            The alarm's structured detail (picks the advice, see
            :func:`~ovenbird.notify.text.alarm_text`).
        """
        lang = self.language
        text = alarm_text(code, lang, extras)
        lines = [f"{word(severity.value, lang)}."]
        if text.you:
            lines.append(f"{word('you', lang)} {text.you}")
        if text.now:
            lines.append(f"{word('ovenbird', lang)} {text.now}")
        if detail:
            lines.append(f"{word('details', lang)} {detail}")
        tag = CRITICAL_TAG if severity is Severity.CRITICAL else TAGS[severity]
        return Message(
            f"ovenbird · {text.name}",
            "\n".join(lines),
            PRIORITY[severity],
            (tag,),
            key=code,
            state=RAISED,
            severity=severity,
            due=now,
            max_attempts=INFO_ATTEMPTS if severity is Severity.INFO else None,
            since=now,
        )

    def _cleared(self, code: str, severity: Severity, why: str, due: float) -> Message:
        """Return the message telling that an alarm cleared.

        Parameters
        ----------
        code
            Alarm code.
        severity
            Severity of the alarm.
        why
            Reason it cleared; may be empty.
        due
            Unix time the message may be sent from.
        """
        lang = self.language
        text = alarm_text(code, lang)
        body = f"{word('details', lang)} {why}" if why else word("resolved", lang)
        return Message(
            f"ovenbird · {text.name}: {word('resolved', lang)}",
            body,
            2,
            ("white_check_mark",),
            key=code,
            state=CLEARED,
            severity=severity,
            due=due,
            max_attempts=INFO_ATTEMPTS if severity is Severity.INFO else None,
        )

    def _brief(self, raised: Message, now: float) -> Message:
        """Return the message telling that an alarm came and went within the hold."""
        lang = self.language
        text = alarm_text(raised.key or "", lang)
        minutes = max(1, round((now - raised.since) / 60.0))
        body = word("lasted", lang).format(minutes=minutes) + "\n" + raised.text
        return Message(
            f"ovenbird · {text.name}: {word('brief', lang)}",
            body,
            3,
            ("white_check_mark",),
            key=raised.key,
            state=BRIEF,
            severity=raised.severity,
            due=now,
            max_attempts=INFO_ATTEMPTS if raised.severity is Severity.INFO else None,
            since=raised.since,
        )

    def _put(self, message: Message) -> None:
        """Queue a message, replacing an older one for the same alarm."""
        if not self.configured or message.key is None:
            return
        self.pending[message.key] = message
        self._wake.set()

    def _offer_event(self, message: Message) -> None:
        """Queue a one-off event message, dropping the oldest when full."""
        if not self.configured:
            return
        if len(self.event_queue) >= EVENT_QUEUE_SIZE:
            self.event_queue.popleft()
            self.dropped += 1
        message.due = self._monotonic()
        self.event_queue.append(message)
        self._wake.set()

    def on_alarm(self, event: AlarmEvent) -> None:
        """Turn an alarm transition into the alarm's next message (an alarm-board listener).

        Parameters
        ----------
        event
            Alarm transition to turn into a message.
        """
        lang = self.language
        if event.code in EVENT_JOURNAL_CODES:
            if self.events:
                self._offer_event(
                    Message(
                        f"ovenbird · {word(event.code, lang)}: {word(event.event.value, lang)}",
                        event.message,
                        3,
                        ("information_source",),
                    )
                )
            return
        code = event.code
        if code in SILENT_CODES:
            return
        now = self._monotonic()
        if event.event is AlarmEventKind.RAISED:
            if self._qualifies(event.severity):
                self._put(self._raised(code, event.severity, event.message, now, event.detail))
            return
        if event.event is not AlarmEventKind.CLEARED:
            return
        waiting = self.pending.get(code)
        if code in self._notified:
            self._put(self._cleared(code, event.severity, event.message, now + CLEAR_HOLD_S))
        elif waiting is not None and waiting.state == RAISED:
            self._put(self._brief(waiting, now))

    def on_audit(self, actor: Actor, action: str, detail: Mapping[str, Any]) -> None:
        """Send pause, resume, release and hold-release events when events are on."""
        if not self.events or action not in EVENT_ACTIONS:
            return
        if action == "control_release" and detail.get("phase") != "finished":
            return
        lang = self.language
        reason = detail.get("reason")
        text = word("by", lang).format(who=public_name(actor.name))
        if isinstance(reason, str):
            text += f": {reason}"
        if action == "control_release":
            outcome = word(f"outcome_{detail.get('outcome')}", lang)
            text += f" ({outcome}, {detail.get('duration_s')} s)"
        title = f"ovenbird · {word(action, lang)}"
        self._offer_event(Message(title, text, 3, ("information_source",)))

    def on_house_curve_proposal(self, candidate: CandidateRow) -> None:
        """Send "new house curve proposed" when ``notify_house_curve_proposal`` is on.

        Parameters
        ----------
        candidate
            The credible candidate the learner stored.
        """
        if not self.house_curve:
            return
        lang = self.language
        summary = candidate.summary
        text = word("house_curve_proposed_body", lang).format(
            h=candidate.params.get("h_w_per_k"),
            days=summary.get("days_used"),
            band=summary.get("band_at_minus10_k"),
        )
        title = f"ovenbird · {word('house_curve_proposed', lang)}"
        self._offer_event(Message(title, text, 3, ("information_source",)))

    def _now_iso(self) -> str:
        """Return the current time as ISO text."""
        return iso_z(self.clock().wall)

    def _redact(self, text: str) -> str:
        """Return ``text`` with every secret replaced."""
        for secret in self.secrets():
            text = text.replace(secret, "[redacted]")
        return text

    def _error_text(self, exc: BaseException) -> str:
        """Return an error as short, redacted text."""
        text = BOT_PATH.sub("/bot[redacted]", f"{type(exc).__name__}: {exc}")
        return self._redact(text)[:MAX_ERROR]

    def _store_delivery(self) -> None:
        """Store the delivery state: per channel and overall streak, last error and last sent."""
        self.facts.set(
            DELIVERY_KEY,
            {
                "failures_in_row": self.failures_in_row,
                "failing_since": self.failing_since,
                "last_sent": self.last_sent,
                "last_error": self.last_error,
                "channels": {name: state.to_json() for name, state in self.states.items()},
            },
        )

    def _raise_failing(self) -> None:
        """Raise the alarm for failing delivery, naming the channels at the failure streak."""
        board = self.board
        failing = self.failing_channels(FAILING_AFTER)
        if board is None or not failing:
            return
        failures = max(self.states[name].failures_in_row for name in failing)
        errors = [
            f"{LABELS[name]}: {(self.states[name].last_error or {}).get('error')}"
            for name in failing
        ]
        working = [name for name in self.configured_channels() if name not in failing]
        still = f" ({', '.join(LABELS[n] for n in working)} still delivers)" if working else ""
        error = "; ".join(errors)
        board.raise_alarm(
            AlarmCode.NOTIFY_FAILING,
            f"{failures} messages in a row could not be sent to "
            f"{', '.join(LABELS[n] for n in failing)}{still}: {error}",
            self.clock(),
            {
                "failures": failures,
                "since": self.failing_since,
                "error": error,
                "channels": failing,
            },
        )

    def _settle_failing(self) -> None:
        """Clear ``notify_failing`` once no configured channel is at the failure streak."""
        if self.board is not None and not self.failing_channels(FAILING_AFTER):
            self.board.clear(AlarmCode.NOTIFY_FAILING, self.clock(), "a message was delivered")

    async def _send(self, name: str, message: Message) -> str | None:
        """Send ``message`` on channel ``name``; returns ``None`` when accepted, else the error.

        Parameters
        ----------
        name
            Channel name.
        message
            Message to send.
        """
        channel = self.channels[name]
        state = self.states[name]
        try:
            status = await self._runner.run(
                name, lambda: dispatch(channel, self.transport, message), SEND_DEADLINE_S
            )
            if not 200 <= status < 300:
                raise NotifyError(f"HTTP {status}")
        except Exception as exc:
            error = self._error_text(exc)
            at = self._now_iso()
            state.last_error = {"at": at, "error": error}
            state.failures_in_row += 1
            if state.failing_since is None:
                state.failing_since = at
            self.last_error = {"at": at, "error": f"{LABELS[name]}: {error}", "channel": name}
            LOGGER.warning("%s message %r not sent: %s", LABELS[name], message.title, error)
            self._store_delivery()
            if state.failures_in_row >= FAILING_AFTER:
                self._raise_failing()
            return error
        state.sent += 1
        state.last_sent = {"at": self._now_iso(), "title": message.title}
        state.failures_in_row = 0
        state.failing_since = None
        self._store_delivery()
        self._settle_failing()
        return None

    async def send_channels(self, message: Message) -> dict[str, str | None]:
        """Send ``message`` to every configured channel that has not accepted it yet.

        Parameters
        ----------
        message
            Message to send; the channels that accept it are added to its ``accepted``.

        Returns
        -------
        dict
            Per channel tried ``None`` (accepted) or the redacted error.
        """
        results: dict[str, str | None] = {}
        for name in self.configured_channels():
            if name in message.accepted:
                continue
            results[name] = error = await self._send(name, message)
            if error is None:
                message.accepted.add(name)
        if all(name in message.accepted for name in self.configured_channels()):
            self.sent += 1
            self.last_sent = {"at": self._now_iso(), "title": message.title}
            self._store_delivery()
        return results

    async def deliver(self, message: Message) -> str | None:
        """Send one message now to the channels still missing it.

        Returns ``None`` once every configured channel accepted it, else the redacted
        errors as ``<channel>: <error>`` joined with ``; ``.

        Parameters
        ----------
        message
            Message to send.
        """
        if not self.configured:
            return NOT_CONFIGURED
        results = await self.send_channels(message)
        errors = [f"{LABELS[name]}: {error}" for name, error in results.items() if error]
        return "; ".join(errors) if errors else None

    def _budget_left(self, budget: Severity, now: float) -> bool:
        """Return whether the rate budget of a severity allows another message."""
        times = self._sent_times[budget]
        while times and now - times[0] >= RATE_WINDOW_S:
            times.popleft()
        return len(times) < RATE_LIMITS[budget]

    def _redundant(self, message: Message) -> bool:
        """Return whether the phone already knows what a message says."""
        if message.state == RAISED:
            return message.key in self._notified
        if message.state == CLEARED:
            return message.key not in self._notified
        return False

    def _due(self, now: float) -> Message | None:
        """Return the most urgent message that is due, or ``None``."""
        ready = [m for m in self.pending.values() if m.due <= now]
        ready.extend(m for m in self.event_queue if m.due <= now)
        if not ready:
            return None
        return min(ready, key=lambda m: (-SEVERITY_RANK[m.budget], m.due))

    def _discard(self, message: Message) -> None:
        """Remove a message from its queue."""
        if message.key is not None:
            if self.pending.get(message.key) is message:
                del self.pending[message.key]
        elif message in self.event_queue:
            self.event_queue.remove(message)

    def _delivered(self, message: Message) -> None:
        """Record that a message reached the phone."""
        if message.state == RAISED and message.key is not None:
            self._notified.add(message.key)
            self._store_notified()
        elif message.state == CLEARED and message.key is not None:
            self._notified.discard(message.key)
            self._store_notified()

    async def _attempt(self, message: Message, now: float) -> None:
        """Try to send a due message, keeping it queued when it fails or the budget is spent.

        Parameters
        ----------
        message
            Message to send.
        now
            Current Unix time.
        """
        if message.key is not None and self._redundant(message):
            self._discard(message)
            return
        budget = message.budget
        if not self._budget_left(budget, now):
            if message.key is None:
                self._discard(message)
                self.suppressed += 1
                return
            if not message.deferred:
                message.deferred = True
                self.deferred += 1
            message.due = max(now + 1.0, self._sent_times[budget][0] + RATE_WINDOW_S)
            return
        self._sent_times[budget].append(now)
        error = await self.deliver(message)
        if error is None:
            self._discard(message)
            self._delivered(message)
            return
        message.attempts += 1
        current = message.key is None or self.pending.get(message.key) is message
        if not current:
            return
        if message.max_attempts is not None and message.attempts >= message.max_attempts:
            self._discard(message)
            self.dropped += 1
            return
        self.retries += 1
        delay = min(RETRY_MAX_S, RETRY_BASE_S * 2.0 ** (message.attempts - 1))
        message.due = self._monotonic() + delay

    async def flush(self) -> float | None:
        """Send every due message (critical first); returns seconds until the next is due."""
        while True:
            now = self._monotonic()
            message = self._due(now)
            if message is None:
                break
            await self._attempt(message, now)
        waiting = [m.due for m in self.pending.values()] + [m.due for m in self.event_queue]
        if not waiting:
            return None
        return max(0.0, min(waiting) - self._monotonic())

    async def run(self) -> None:
        """Deliver the outbox forever (a supervised component)."""
        while True:
            self._wake.clear()
            wait = await self.flush()
            try:
                async with asyncio.timeout(wait):
                    await self._wake.wait()
            except TimeoutError:
                pass

    @staticmethod
    def _check_test_rate(times: deque[float], now: float) -> None:
        """Raise when a test (message or ping) was sent too recently."""
        while times and now - times[0] >= RATE_WINDOW_S:
            times.popleft()
        if times and now - times[-1] < TEST_SPACING_S:
            raise TestLimitError(TEST_SPACING_S - (now - times[-1]))
        if len(times) >= TEST_PER_HOUR:
            raise TestLimitError(times[0] + RATE_WINDOW_S - now)

    async def send_test(self, actor: Actor, channel: str | None = None) -> dict[str, Any]:
        """Send a test now: to every configured channel, to one, or one dead-man ping.

        ``POST api/v1/notifications/test``: ``ok`` when every channel tried accepted
        it, ``error`` the failed channels' errors, ``channels`` the outcome per channel
        tried and, for one target, ``channel``. A message test is kept (``last_test``);
        a dead-man test (``channel`` ``deadman``) is one real ping, not sent while the
        service is unhealthy, and shows in the dead-man status only. Messages and pings
        have a rate limit each.

        Parameters
        ----------
        actor
            Who asks for the test.
        channel
            One of :data:`TEST_TARGETS`; ``None`` tests every configured channel.

        Raises
        ------
        ChannelNotConfiguredError
            When the named channel or the dead-man ping is not configured.
        TestLimitError
            Within :data:`TEST_SPACING_S` of the last test or after
            :data:`TEST_PER_HOUR` tests in the last hour.
        """
        if channel == DEADMAN:
            return await self._test_deadman(actor)
        if channel is not None and not self.channels[channel].configured:
            raise ChannelNotConfiguredError(f"{LABELS[channel]} is not configured")
        now = self._monotonic()
        self._check_test_rate(self._test_times, now)
        self._test_times.append(now)
        lang = self.language
        who = public_name(actor.name)
        message = Message(
            f"ovenbird · {word('test_title', lang)}",
            word("test_body", lang).format(who=who),
            3,
            ("white_check_mark",),
        )
        if channel is not None:
            results: dict[str, str | None] = {channel: await self._send(channel, message)}
        else:
            results = await self.send_channels(message) if self.configured else {}
        errors = [f"{LABELS[name]}: {error}" for name, error in results.items() if error]
        error = "; ".join(errors) if errors else None
        if not self.configured:
            error = NOT_CONFIGURED
        result: dict[str, Any] = {
            "at": self._now_iso(),
            "ok": error is None,
            "error": error,
            "by": who,
            "channels": {
                name: {"ok": failed is None, "error": failed} for name, failed in results.items()
            },
        }
        if channel is not None:
            result["channel"] = channel
        self.facts.set(TEST_KEY, result)
        return result

    async def _test_deadman(self, actor: Actor) -> dict[str, Any]:
        """Send one dead-man ping now and return its outcome (see :meth:`send_test`).

        Raises
        ------
        ChannelNotConfiguredError
            When no dead-man URL is configured.
        TestLimitError
            When pings were tested too often.
        """
        if not self.deadman.configured:
            raise ChannelNotConfiguredError(DEADMAN_NOT_CONFIGURED)
        now = self._monotonic()
        self._check_test_rate(self._deadman_tests, now)
        self._deadman_tests.append(now)
        error: str | None = None
        if not await self.ping_once():
            skip = self.deadman.last_skip
            if skip is not None:
                error = f"not sent: the service is not healthy ({skip})"
            else:
                error = (self.deadman.last_error or {}).get("error") or "the ping failed"
        return {
            "at": self._now_iso(),
            "ok": error is None,
            "error": error,
            "by": public_name(actor.name),
            "channel": DEADMAN,
        }

    def last_test(self) -> dict[str, Any] | None:
        """Return the last test's outcome (kept across restarts; the name without address)."""
        stored = self.facts.get(TEST_KEY)
        if not isinstance(stored, dict):
            return None
        return {**stored, "by": public_name(stored.get("by"))}

    def health(self) -> dict[str, Any]:
        """Return whether alarms reach the phone: the one verdict of the tile and the checklist.

        Returns
        -------
        dict
            ``state`` (``not_configured``, ``untested``, ``ok`` or ``failing``),
            ``reason``, ``failing_since`` and ``failures_in_row`` (the oldest and the
            longest streak of a configured channel), ``failing_channels`` (configured
            channels whose last send failed), ``pending`` (alarm states not yet
            delivered) and the dead-man's ``deadman_state`` (``not_configured``,
            ``waiting``, ``ok``, ``failing``, ``skipped``). ``failing`` wins over
            ``untested``: a configured channel that has never been tried (no message
            and no failure since it was set) makes the verdict ``untested``.
        """
        test = self.last_test()
        failing = self.failing_channels()
        untried = [
            name
            for name in self.configured_channels()
            if self.states[name].last_sent is None and self.states[name].failures_in_row == 0
        ]
        state, reason = "ok", None
        if not self.configured:
            state, reason = "not_configured", NOT_CONFIGURED
        elif failing:
            state = "failing"
            reason = "; ".join(
                f"{LABELS[name]}: the last {self.states[name].failures_in_row} sends failed: "
                f"{(self.states[name].last_error or {}).get('error')}"
                for name in failing
            )
        elif test is not None and not test.get("ok") and not self._sent_after(test.get("at")):
            state, reason = "failing", f"the last test failed: {test.get('error')}"
        elif test is None and self.last_sent is None:
            state, reason = "untested", "no test notification sent yet"
        elif untried:
            state = "untested"
            reason = f"nothing sent to {', '.join(LABELS[name] for name in untried)} yet"
        return {
            "state": state,
            "reason": reason,
            "failing_since": self.failing_since,
            "failures_in_row": self.failures_in_row,
            "failing_channels": failing,
            "pending": sorted(self.pending),
            "deadman_state": self.deadman.state(),
        }

    def _sent_after(self, at: Any) -> bool:
        """Return whether the last message was sent after ISO time ``at``."""
        sent = (self.last_sent or {}).get("at")
        return isinstance(sent, str) and isinstance(at, str) and sent > at

    async def ping_once(self) -> bool:
        """Ping the dead-man URL if the service is healthy; ``True`` when a ping succeeded."""
        return await self.deadman.ping(
            self.transport, self._runner, self.healthy, self._now_iso, self._error_text
        )

    def close(self) -> None:
        """Stop the notification thread pool (requests still running are abandoned)."""
        self._runner.close()

    async def run_deadman(self) -> None:
        """Ping every interval forever (a supervised component); idle while no URL is set."""
        while True:
            self._deadman_wake.clear()
            await self.ping_once()
            await self._deadman_pause()

    async def _deadman_pause(self) -> None:
        """Wait for the interval, or until the dead-man URL or interval changes."""
        waits: list[asyncio.Future[Any]] = [asyncio.ensure_future(self._deadman_wake.wait())]
        if self.deadman.configured:
            waits.append(asyncio.ensure_future(self._sleep(self.deadman.interval_s)))
        try:
            await asyncio.wait(waits, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for waiting in waits:
                waiting.cancel()

    def channel_status(self, name: str) -> dict[str, Any]:
        """Return the status of channel ``name`` (no secrets).

        Returns
        -------
        dict
            ``configured``, ``server`` (host), ``target`` (the HA notify service, the
            Telegram chat id's last three characters, ``null`` for ntfy), ``sent``,
            ``last_sent``, ``last_error``, ``failures_in_row``, ``failing_since`` and
            ``failing`` (configured and its last send failed).
        """
        channel = self.channels[name]
        state = self.states[name]
        return {
            "configured": channel.configured,
            "server": channel.server,
            "target": channel.target,
            "sent": state.sent,
            "last_sent": state.last_sent,
            "last_error": state.last_error,
            "failures_in_row": state.failures_in_row,
            "failing_since": state.failing_since,
            "failing": channel.configured and state.failures_in_row > 0,
        }

    def status(self) -> dict[str, Any]:
        """Return the body of ``GET api/v1/notifications/status`` (no secrets).

        ``ntfy`` keeps its former keys: ``configured``, ``server`` and ``token`` are
        ntfy's own, the others describe the notifier as a whole (all channels).
        ``configured`` is true when any channel is; ``channels`` holds one
        :meth:`channel_status` per channel.
        """
        reason = self.healthy() if self.healthy is not None else None
        ntfy = self.channels[NTFY]
        return {
            "configured": self.configured,
            "ntfy": {
                "configured": ntfy.configured,
                "server": ntfy.server,
                "token": ntfy.token is not None,
                "min_severity": self.min_severity.value,
                "events": self.events,
                "language": self.language,
                "sent": self.sent,
                "suppressed": self.suppressed,
                "dropped": self.dropped,
                "deferred": self.deferred,
                "retries": self.retries,
                "queued": len(self.pending) + len(self.event_queue),
                "last_sent": self.last_sent,
                "last_error": self.last_error,
                "last_test": self.last_test(),
                "rate_limit_per_hour": RATE_LIMIT,
                "rate_limits": {severity.value: limit for severity, limit in RATE_LIMITS.items()},
                "clear_hold_s": CLEAR_HOLD_S,
                "test_spacing_s": TEST_SPACING_S,
            },
            "channels": {name: self.channel_status(name) for name in CHANNELS},
            "deadman": self.deadman.status(reason),
            "health": self.health(),
        }


def _severity_of(code: str) -> Severity:
    """Return the severity of an alarm code, a warning when it is unknown."""
    try:
        return SEVERITY[AlarmCode(code)]
    except ValueError:
        return Severity.WARNING
