"""Rules of the notification settings: ntfy, Telegram, the HA notify service, the dead-man URL."""

from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from pydantic import SecretStr

from ovenbird.config.values import (
    HA_NOTIFY_RE,
    NTFY_TOPIC_RE,
    TELEGRAM_CHAT_RE,
    TELEGRAM_TOKEN_RE,
)

if TYPE_CHECKING:
    from ovenbird.config.settings import Settings


def check_ntfy_url(value: str | None) -> str | None:
    """Return the ntfy server URL without trailing slash; refuse credentials and queries.

    Raises
    ------
    ValueError
        When it is not a plain http(s) URL.
    """
    if value is None:
        return None
    parts = urlsplit(value.strip())
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        raise ValueError("notify_ntfy_url must be an http(s) URL")
    if parts.username is not None or parts.password is not None or "@" in parts.netloc:
        raise ValueError(
            "notify_ntfy_url must not carry credentials; use notify_ntfy_token instead"
        )
    if parts.query or parts.fragment:
        raise ValueError("notify_ntfy_url must not have a query or fragment")
    return value.strip().rstrip("/")


def check_ntfy_topic(value: SecretStr | None) -> SecretStr | None:
    """Return the ntfy topic when it is 1-64 letters, digits, ``-`` or ``_``.

    Raises
    ------
    ValueError
        Otherwise.
    """
    if value is not None and NTFY_TOPIC_RE.fullmatch(value.get_secret_value()) is None:
        raise ValueError("notify_ntfy_topic must be 1-64 letters, digits, '-' or '_'")
    return value


def check_telegram_token(value: SecretStr | None) -> SecretStr | None:
    """Return the Telegram bot token when it has the form BotFather gives (``<id>:<key>``).

    Raises
    ------
    ValueError
        Otherwise (the message never contains the value).
    """
    if value is not None and TELEGRAM_TOKEN_RE.fullmatch(value.get_secret_value()) is None:
        raise ValueError(
            "notify_telegram_token must be a bot token as BotFather gives it (<digits>:<key>)"
        )
    return value


def check_telegram_chat(value: str | None) -> str | None:
    """Return the Telegram chat id: a number (negative for groups) or ``@channelname``.

    Raises
    ------
    ValueError
        Otherwise.
    """
    if value is not None and TELEGRAM_CHAT_RE.fullmatch(value) is None:
        raise ValueError(
            "notify_telegram_chat_id must be a chat number (negative for a group) or @channelname"
        )
    return value


def check_ha_notify(value: str | None) -> str | None:
    """Return the Home Assistant notify service or entity (``notify.<name>``).

    Raises
    ------
    ValueError
        When it is not ``notify.`` followed by lowercase letters, digits or ``_``.
    """
    if value is not None and HA_NOTIFY_RE.fullmatch(value) is None:
        raise ValueError(
            "notify_ha_service must be notify.<name> (lowercase letters, digits and _), "
            "e.g. notify.mobile_app_phone"
        )
    return value


def chat_hint(chat_id: str | None) -> str | None:
    """Return a Telegram chat id shortened to its last three characters (status and audit)."""
    if chat_id is None:
        return None
    return "…" + chat_id[-3:] if len(chat_id) > 3 else "…"


def check_deadman_url(value: SecretStr | None) -> SecretStr | None:
    """Return the dead-man URL stripped of surrounding spaces.

    Parameters
    ----------
    value
        The URL as given (a secret), or ``None``.

    Raises
    ------
    ValueError
        When it is not an http(s) URL with a host and a valid port, holds a space or
        control character, or carries a user name or password (no message repeats it).
    """
    if value is None:
        return None
    text = value.get_secret_value().strip()
    if any(ord(char) <= 0x20 or 0x7F <= ord(char) <= 0x9F for char in text):
        raise ValueError("notify_deadman_url must not contain spaces or control characters")
    parts = urlsplit(text)
    try:
        host = parts.hostname
        port = parts.port
    except ValueError:
        raise ValueError("notify_deadman_url has an invalid port") from None
    if parts.scheme not in {"http", "https"} or not host:
        raise ValueError("notify_deadman_url must be an http(s) URL")
    if port == 0:
        raise ValueError("notify_deadman_url has an invalid port")
    if parts.username is not None or parts.password is not None:
        raise ValueError("notify_deadman_url must not contain a user name or password")
    return SecretStr(text)


def check_notify(settings: Settings) -> None:
    """Check that ntfy's URL and topic, and Telegram's token and chat id, come together.

    The dead-man URL must be https unless plain http is allowed.

    Raises
    ------
    ValueError
        When one of the rules is broken.
    """
    if (settings.notify_ntfy_url is None) != (settings.notify_ntfy_topic is None):
        raise ValueError("notify_ntfy_url and notify_ntfy_topic must be set together")
    if (settings.notify_telegram_token is None) != (settings.notify_telegram_chat_id is None):
        raise ValueError("notify_telegram_token and notify_telegram_chat_id must be set together")
    deadman = settings.notify_deadman_url
    if (
        deadman is not None
        and urlsplit(deadman.get_secret_value()).scheme != "https"
        and not settings.notify_deadman_allow_http
    ):
        raise ValueError(
            "notify_deadman_url must be https (set notify_deadman_allow_http to accept http)"
        )
