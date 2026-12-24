"""Notification settings (``notify_*``): the channels, what is sent, and the dead-man check."""

from __future__ import annotations

from typing import Any

from pydantic import Field, SecretStr, field_validator

from ovenbird.config.fromcore import FeatureSettings
from ovenbird.config.validation.notify import (
    check_deadman_url,
    check_ha_notify,
    check_ntfy_topic,
    check_ntfy_url,
    check_telegram_chat,
    check_telegram_token,
)
from ovenbird.config.values import NotifyLanguage, NotifySeverity


class NotifySettings(FeatureSettings):
    """Alarm notifications and the dead-man check (``notify_*``)."""

    notify_ntfy_url: str | None = None
    notify_ntfy_topic: SecretStr | None = None
    notify_ntfy_token: SecretStr | None = None
    notify_telegram_token: SecretStr | None = None
    notify_telegram_chat_id: str | None = None
    notify_ha_service: str | None = None
    notify_min_severity: NotifySeverity = "warning"
    notify_events: bool = False
    notify_house_curve_proposal: bool = False
    notify_deadman_url: SecretStr | None = None
    notify_deadman_interval_s: float = Field(default=300.0, ge=60.0, le=3600.0)
    notify_deadman_allow_http: bool = False
    notify_language: NotifyLanguage = "en"

    @field_validator(
        "notify_ntfy_topic",
        "notify_ntfy_token",
        "notify_deadman_url",
        "notify_ntfy_url",
        mode="before",
    )
    @classmethod
    def _empty_notify_secret_is_unset(cls, value: Any) -> Any:
        """Treat an empty secret as unset."""
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator(
        "notify_telegram_token", "notify_telegram_chat_id", "notify_ha_service", mode="before"
    )
    @classmethod
    def _channel_text(cls, value: Any) -> Any:
        """Strip a channel value, treat an empty one as unset and take a chat number as text."""
        if isinstance(value, str):
            return value.strip() or None
        if isinstance(value, int) and not isinstance(value, bool):
            return str(value)
        return value

    @field_validator("notify_ntfy_url")
    @classmethod
    def _valid_ntfy_url(cls, value: str | None) -> str | None:
        """Check the ntfy server URL."""
        return check_ntfy_url(value)

    @field_validator("notify_ntfy_topic")
    @classmethod
    def _valid_ntfy_topic(cls, value: SecretStr | None) -> SecretStr | None:
        """Check the ntfy topic."""
        return check_ntfy_topic(value)

    @field_validator("notify_telegram_token")
    @classmethod
    def _valid_telegram_token(cls, value: SecretStr | None) -> SecretStr | None:
        """Check the Telegram bot token."""
        return check_telegram_token(value)

    @field_validator("notify_telegram_chat_id")
    @classmethod
    def _valid_telegram_chat(cls, value: str | None) -> str | None:
        """Check the Telegram chat id."""
        return check_telegram_chat(value)

    @field_validator("notify_ha_service")
    @classmethod
    def _valid_ha_service(cls, value: str | None) -> str | None:
        """Check the Home Assistant notify service."""
        return check_ha_notify(value)

    @field_validator("notify_deadman_url")
    @classmethod
    def _valid_deadman_url(cls, value: SecretStr | None) -> SecretStr | None:
        """Check the dead-man ping URL."""
        return check_deadman_url(value)
