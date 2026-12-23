"""Rules of access: the operate token, the bind address and simulation mode."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pydantic import SecretStr

from ovenbird.config.network import DEV_BROKER_NAMES, is_loopback, is_simulation_broker
from ovenbird.config.values import MIN_OPERATE_TOKEN

if TYPE_CHECKING:
    from ovenbird.config.settings import Settings


def _check_token(value: SecretStr | None, name: str) -> SecretStr | None:
    """Return a bearer token that is long enough and has no surrounding whitespace.

    Raises
    ------
    ValueError
        When it is too short, or starts or ends with whitespace (a header value is stripped,
        so such a token could never match).
    """
    if value is None:
        return None
    secret = value.get_secret_value()
    if len(secret) < MIN_OPERATE_TOKEN:
        raise ValueError(f"{name} must have at least {MIN_OPERATE_TOKEN} characters")
    if secret != secret.strip():
        raise ValueError(f"{name} must not start or end with whitespace")
    return value


def check_operate_token(value: SecretStr | None) -> SecretStr | None:
    """Return the operate token when it is long enough.

    Raises
    ------
    ValueError
        When it is shorter than :data:`MIN_OPERATE_TOKEN` characters.
    """
    return _check_token(value, "operate_token")


def check_read_token(value: SecretStr | None) -> SecretStr | None:
    """Return the read token when it is long enough (same minimum as the operate token).

    Raises
    ------
    ValueError
        When it is shorter than :data:`MIN_OPERATE_TOKEN` characters.
    """
    return _check_token(value, "read_token")


def check_distinct_credentials(settings: Settings) -> None:
    """Check the read token differs from the operate token and the admin password.

    Raises
    ------
    ValueError
        When the read token equals another credential, which would grant a higher role.
    """
    if settings.read_token is None:
        return
    secret = settings.read_token.get_secret_value()
    for name in ("operate_token", "admin_password"):
        other = getattr(settings, name)
        if other is not None and other.get_secret_value() == secret:
            raise ValueError(f"read_token must differ from {name}")


def check_simulation(settings: Settings) -> None:
    """Check that simulation mode only talks to a loopback or dev-stack broker.

    Raises
    ------
    ValueError
        For another broker, another command broker or the Home Assistant app.
    """
    if not is_simulation_broker(settings.mqtt_host):
        raise ValueError(
            "OVENBIRD_SIMULATION requires a loopback broker or the dev stack's "
            f"{'/'.join(sorted(DEV_BROKER_NAMES))}"
        )
    if any(not is_simulation_broker(entry) for entry in settings.command_brokers):
        raise ValueError(
            "OVENBIRD_SIMULATION forbids command brokers other than loopback or "
            f"{'/'.join(sorted(DEV_BROKER_NAMES))}"
        )
    if settings.ingress_mode:
        raise ValueError("OVENBIRD_SIMULATION cannot run as a Home Assistant app")


def check_bind(settings: Settings) -> None:
    """Refuse a non-loopback bind address without a password (outside ingress and auth off).

    Raises
    ------
    ValueError
        When the HTTP server would be reachable without credentials.
    """
    if (
        not is_loopback(settings.http_host)
        and settings.admin_password is None
        and not settings.ingress_mode
        and not settings.auth_off
    ):
        raise ValueError(
            f"refusing to bind non-loopback address {settings.http_host!r} without "
            "OVENBIRD_ADMIN_PASSWORD"
        )


def check_auth_off(settings: Settings) -> None:
    """Refuse authentication off together with a credential or the Home Assistant app.

    Raises
    ------
    ValueError
        When ``OVENBIRD_AUTH=off`` is combined with an admin password, an operate or read
        token (it is unclear which was meant) or with ingress mode.
    """
    if not settings.auth_off:
        return
    for name in ("admin_password", "operate_token", "read_token"):
        if getattr(settings, name) is not None:
            raise ValueError(
                f"OVENBIRD_AUTH=off cannot be combined with {name}; remove one of them"
            )
    if settings.ingress_mode:
        raise ValueError("OVENBIRD_AUTH=off cannot run as a Home Assistant app")
