"""The notification channels: ntfy, Telegram and a Home Assistant notify service.

Each channel turns a message into one :class:`~ovenbird.notify.transport.HttpRequest`:

- **ntfy** (``OVENBIRD_NOTIFY_NTFY_URL`` + ``_TOPIC``, optional ``_TOKEN``): ``POST <url>``
  with JSON ``topic``, ``title``, ``message``, ``priority``, ``tags``; the token as
  ``Authorization: Bearer``.
- **Telegram** (``notify_telegram_token`` + ``notify_telegram_chat_id``):
  ``POST https://api.telegram.org/bot<token>/sendMessage`` with JSON ``chat_id`` and
  ``text`` (the title, a blank line, the body; plain text, no ``parse_mode``).
- **Home Assistant** (``notify_ha_service`` with the HA connection ``ha_url`` and
  ``ha_token``): ``POST <ha>/api/services/notify/<name>`` with JSON ``title`` and
  ``message``, the HA token as ``Authorization: Bearer``.

A channel is configured only when every value it needs is present. Its status names the
server host and a target without secrets: never the ntfy topic, the bot token, the full
chat id or a token.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar, Final
from urllib.parse import quote

from ovenbird.config.validation.notify import chat_hint
from ovenbird.hacheck import rest_url
from ovenbird.notify.transport import HttpRequest, host_of

if TYPE_CHECKING:
    from ovenbird.config import Settings
    from ovenbird.notify.notifier import Message

NTFY: Final = "ntfy"
TELEGRAM: Final = "telegram"
HOME_ASSISTANT: Final = "home_assistant"
CHANNELS: Final = (NTFY, TELEGRAM, HOME_ASSISTANT)
LABELS: Final = {NTFY: "ntfy", TELEGRAM: "Telegram", HOME_ASSISTANT: "Home Assistant"}
TELEGRAM_API: Final = "https://api.telegram.org"
TELEGRAM_MAX_TEXT: Final = 4096
CHAT_NUMBER: Final = re.compile(r"-?[0-9]+")
JSON_HEADERS: Final = {"Content-Type": "application/json"}


def _json(body: dict[str, object]) -> bytes:
    """Return ``body`` as UTF-8 JSON."""
    return json.dumps(body, ensure_ascii=False).encode("utf-8")


@dataclass(frozen=True, slots=True)
class NtfyChannel:
    """The ntfy channel.

    Parameters
    ----------
    url
        ntfy server URL.
    topic
        Topic (a secret).
    token
        Optional access token (a secret).
    """

    url: str | None
    topic: str | None
    token: str | None

    name: ClassVar[str] = NTFY

    @property
    def configured(self) -> bool:
        """Whether the server and the topic are set."""
        return self.url is not None and self.topic is not None

    @property
    def server(self) -> str | None:
        """Host of the ntfy server."""
        return host_of(self.url)

    @property
    def target(self) -> str | None:
        """Nothing: the topic is a secret."""
        return None

    def secrets(self) -> tuple[str | None, ...]:
        """Return the values that must never appear in a status, log or error."""
        return (self.topic, self.token)

    def request(self, message: Message) -> HttpRequest:
        """Return the ntfy request for ``message``."""
        assert self.url is not None
        body: dict[str, object] = {
            "topic": self.topic,
            "title": message.title,
            "message": message.text,
            "priority": message.priority,
            "tags": list(message.tags),
        }
        headers = dict(JSON_HEADERS)
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return HttpRequest("POST", self.url, _json(body), headers)


@dataclass(frozen=True, slots=True)
class TelegramChannel:
    """The Telegram channel: a bot writes to one chat.

    Parameters
    ----------
    token
        Bot token (a secret; it is part of the request URL).
    chat_id
        Chat the bot writes to (a number, negative for a group, or ``@channelname``).
    """

    token: str | None
    chat_id: str | None

    name: ClassVar[str] = TELEGRAM

    @property
    def configured(self) -> bool:
        """Whether the bot token and the chat id are set."""
        return self.token is not None and self.chat_id is not None

    @property
    def server(self) -> str | None:
        """Host of the Bot API."""
        return host_of(TELEGRAM_API) if self.configured else None

    @property
    def target(self) -> str | None:
        """The chat id shortened to its last three characters."""
        return chat_hint(self.chat_id)

    def secrets(self) -> tuple[str | None, ...]:
        """Return the token (also URL-quoted) and the chat id, which never appear in full."""
        quoted = None if self.token is None else quote(self.token, safe="")
        return (self.token, quoted, self.chat_id)

    def request(self, message: Message) -> HttpRequest:
        """Return the ``sendMessage`` request for ``message`` (plain text)."""
        assert self.token is not None
        assert self.chat_id is not None
        chat: int | str = int(self.chat_id) if CHAT_NUMBER.fullmatch(self.chat_id) else self.chat_id
        text = f"{message.title}\n\n{message.text}"[:TELEGRAM_MAX_TEXT]
        return HttpRequest(
            "POST",
            f"{TELEGRAM_API}/bot{self.token}/sendMessage",
            _json({"chat_id": chat, "text": text}),
            dict(JSON_HEADERS),
        )


@dataclass(frozen=True, slots=True)
class HomeAssistantChannel:
    """The Home Assistant channel: a ``notify.*`` service called through the HA connection.

    Parameters
    ----------
    url
        HA base URL (``ha_url``; http(s) or ws(s), a path prefix allowed).
    token
        HA long-lived access token (a secret).
    service
        Notify service, ``notify.<name>``.
    """

    url: str | None
    token: str | None
    service: str | None

    name: ClassVar[str] = HOME_ASSISTANT

    @property
    def configured(self) -> bool:
        """Whether the service and the HA URL and token are all set."""
        return self.url is not None and self.token is not None and self.service is not None

    @property
    def server(self) -> str | None:
        """Host of Home Assistant."""
        return host_of(self.url) if self.configured else None

    @property
    def target(self) -> str | None:
        """The notify service."""
        return self.service

    def secrets(self) -> tuple[str | None, ...]:
        """Return the HA token."""
        return (self.token,)

    def request(self, message: Message) -> HttpRequest:
        """Return the service call for ``message``."""
        assert self.url is not None
        assert self.service is not None
        name = self.service.removeprefix("notify.")
        headers = {**JSON_HEADERS, "Authorization": f"Bearer {self.token}"}
        return HttpRequest(
            "POST",
            f"{rest_url(self.url)}services/notify/{name}",
            _json({"title": message.title, "message": message.text}),
            headers,
        )


type Channel = NtfyChannel | TelegramChannel | HomeAssistantChannel


def _secret(value: object) -> str | None:
    """Return the text of a secret setting, ``None`` when unset."""
    if value is None:
        return None
    reveal = getattr(value, "get_secret_value", None)
    return str(reveal() if reveal is not None else value)


def build_channels(settings: Settings) -> dict[str, Channel]:
    """Return every channel (configured or not) from ``settings``, in :data:`CHANNELS` order."""
    return {
        NTFY: NtfyChannel(
            settings.notify_ntfy_url,
            _secret(settings.notify_ntfy_topic),
            _secret(settings.notify_ntfy_token),
        ),
        TELEGRAM: TelegramChannel(
            _secret(settings.notify_telegram_token), settings.notify_telegram_chat_id
        ),
        HOME_ASSISTANT: HomeAssistantChannel(
            settings.ha_url, _secret(settings.ha_token), settings.notify_ha_service
        ),
    }
