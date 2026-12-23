"""The access page (``GET api/v1/system/access``): login, tokens, publish gates and API paths.

Every value is set in the environment (or, in the Home Assistant app, its options), so the
body names each variable next to its value. Secrets are only reported as ``set`` or
``unset``; the admin user name is given to an admin caller only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

from ovenbird.config import ENV_PREFIX
from ovenbird.control.guard import PublishGuard, broker_listed
from ovenbird.payloads import API_VERSION

if TYPE_CHECKING:
    from ovenbird.config import Settings
    from ovenbird.control.loop import ControlLoop

API_BASE: Final = "api/v1/"
OPENAPI_PATH: Final = API_BASE + "openapi.json"
WEBSOCKET_PATH: Final = API_BASE + "ws"
TICKET_PATH: Final = API_BASE + "live/ticket"
LOGIN_FIELDS: Final = ("auth", "admin_username", "admin_password", "trusted_proxies", "ingress")
TOKEN_FIELDS: Final = {"operate": "operate_token", "read": "read_token"}
GATE_FIELDS: Final = ("control_mode", "allow_commands", "command_brokers", "simulation")


def env_name(field: str) -> str:
    """Return the environment variable of the setting ``field``."""
    return ENV_PREFIX + field.upper()


def set_or_unset(value: object) -> str:
    """Return ``set`` when ``value`` is present, else ``unset``."""
    return "unset" if value is None else "set"


def access_body(
    settings: Settings,
    loop: ControlLoop | None,
    *,
    role: str,
    via: str,
) -> dict[str, Any]:
    """Return the body of ``GET api/v1/system/access``.

    Parameters
    ----------
    settings
        The installation's settings (every value here is environment only).
    loop
        The control loop, whose publish guard is the live one; without a loop the
        guard is built from ``settings``.
    role
        The caller's role; only ``admin`` sees the admin user name.
    via
        How the caller got its role.

    Returns
    -------
    dict
        ``login``, ``env_tokens``, ``gates``, ``api`` and ``caller``.
    """
    guard = loop.guard if loop is not None else PublishGuard.from_settings(settings)
    mode = settings.control_mode
    effective = loop.effective_mode.value if loop is not None else mode
    return {
        "login": {
            "auth": settings.auth,
            "admin_configured": settings.admin_password is not None
            or settings.ingress_mode
            or settings.auth_off,
            "admin_password": set_or_unset(settings.admin_password),
            "admin_username": settings.admin_username if role == "admin" else None,
            "ingress": settings.ingress_mode,
            "trusted_proxies": list(settings.trusted_proxies),
            "env": {field: env_name(field) for field in LOGIN_FIELDS},
        },
        "env_tokens": {
            **{
                name: set_or_unset(getattr(settings, field)) for name, field in TOKEN_FIELDS.items()
            },
            "env": {name: env_name(field) for name, field in TOKEN_FIELDS.items()},
        },
        "gates": {
            "control_mode": mode,
            "effective_mode": effective,
            "allow_commands": settings.allow_commands,
            "command_brokers": list(settings.command_brokers),
            "broker_listed": broker_listed(guard.host, guard.port, guard.allowlist),
            "simulation": settings.simulation,
            "publishing": loop is not None and guard.permits,
            "refusals": list(guard.refusals()),
            "env": {field: env_name(field) for field in GATE_FIELDS},
        },
        "api": {
            "version": API_VERSION,
            "base_path": API_BASE,
            "openapi_path": OPENAPI_PATH,
            "websocket_path": WEBSOCKET_PATH,
            "ticket_path": TICKET_PATH,
        },
        "caller": {"role": role, "via": via},
    }
