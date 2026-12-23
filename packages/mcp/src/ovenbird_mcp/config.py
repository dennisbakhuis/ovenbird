"""Settings of the MCP server, read from the environment."""

import ipaddress
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Final
from urllib.parse import urlsplit

DEFAULT_TIMEOUT_S: Final = 15.0
ACTIONS_ON: Final = frozenset({"on", "true", "1", "yes"})
LAN_SUFFIXES: Final = (".local", ".lan", ".home.arpa", ".internal")
URL_ENV: Final = "OVENBIRD_URL"
TOKEN_ENV: Final = "OVENBIRD_TOKEN"  # noqa: S105
ACTIONS_ENV: Final = "OVENBIRD_MCP_ACTIONS"
TIMEOUT_ENV: Final = "OVENBIRD_MCP_TIMEOUT_S"


class ConfigError(ValueError):
    """The environment does not describe a usable setup."""


@dataclass(frozen=True, slots=True)
class EnvVar:
    """One environment variable the server reads, described for people.

    Parameters
    ----------
    name
        The variable.
    required
        Whether the server refuses to start without it.
    default
        What an unset variable means, as text; ``None`` when there is no default.
    description
        What it does.
    """

    name: str
    required: bool
    default: str | None
    description: str


ENVIRONMENT: Final = (
    EnvVar(
        URL_ENV,
        required=True,
        default=None,
        description=(
            "Where ovenbird runs, e.g. http://ovenbird.local:8080: http or https, without a "
            "user name or password. Plain http only to this machine or a private network "
            "when a key is set."
        ),
    ),
    EnvVar(
        TOKEN_ENV,
        required=False,
        default=None,
        description=(
            "The API key, created in Advanced → Access & API: a read key for questions, an "
            "operate key with the action tools. Sent as Authorization: Bearer on every "
            "request, also when ovenbird's login is off, where it still limits the "
            "assistant to the key's role. A read or operate token from ovenbird's "
            "environment works too."
        ),
    ),
    EnvVar(
        ACTIONS_ENV,
        required=False,
        default="off",
        description=(
            "on registers the action tools (boost, away, pause and resume, wood stove); "
            "they need an operate key."
        ),
    ),
    EnvVar(
        TIMEOUT_ENV,
        required=False,
        default=f"{DEFAULT_TIMEOUT_S:g}",
        description="Seconds every request to ovenbird may take.",
    ),
)


@dataclass(frozen=True)
class Settings:
    """What the server needs to reach ovenbird.

    Parameters
    ----------
    url
        Base URL of ovenbird without a trailing slash.
    token
        API key or token (read or operate) sent as the bearer on every request, also
        when ovenbird's login is off (it then caps the role); ``None`` for no header.
    actions
        Whether the state-changing tools are registered.
    timeout_s
        Timeout of every request, in seconds.
    """

    url: str
    token: str | None = field(default=None, repr=False)
    actions: bool = False
    timeout_s: float = DEFAULT_TIMEOUT_S

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> Settings:
        """Build the settings from environment variables and validate them.

        Parameters
        ----------
        env
            The environment, normally ``os.environ``.

        Returns
        -------
        Settings
            The validated settings.

        Raises
        ------
        ConfigError
            When the URL is missing or bad, the timeout is not positive, or a token would
            travel over plain http to a public host.
        """
        url = parse_url(env.get(URL_ENV, ""))
        token = env.get(TOKEN_ENV, "").strip() or None
        if token and not token_may_travel(url):
            raise ConfigError(
                "OVENBIRD_URL uses plain http to a host that is not on this machine or a "
                "private network, and OVENBIRD_TOKEN is set: use an https URL"
            )
        return cls(
            url=url,
            token=token,
            actions=env.get(ACTIONS_ENV, "").strip().lower() in ACTIONS_ON,
            timeout_s=parse_timeout(env.get(TIMEOUT_ENV, "")),
        )


def parse_url(raw: str) -> str:
    """Return ``raw`` as a base URL without a trailing slash.

    Parameters
    ----------
    raw
        The value of ``OVENBIRD_URL``.

    Returns
    -------
    str
        The cleaned URL.

    Raises
    ------
    ConfigError
        When it is empty, not http or https, has no host, or carries credentials.
    """
    text = raw.strip()
    if not text:
        raise ConfigError("OVENBIRD_URL is required, e.g. http://ovenbird.local:8080")
    parts = urlsplit(text)
    if parts.username is not None or parts.password is not None:
        raise ConfigError("OVENBIRD_URL must not carry a user name or password; use OVENBIRD_TOKEN")
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ConfigError(f"OVENBIRD_URL must be an http or https URL with a host, got {text!r}")
    return text.rstrip("/")


def parse_timeout(raw: str) -> float:
    """Return the request timeout in seconds.

    Parameters
    ----------
    raw
        The value of ``OVENBIRD_MCP_TIMEOUT_S``; empty means the default.

    Returns
    -------
    float
        Seconds, above zero.

    Raises
    ------
    ConfigError
        When it is not a positive number.
    """
    if not raw.strip():
        return DEFAULT_TIMEOUT_S
    try:
        value = float(raw)
    except ValueError:
        value = 0.0
    if not value > 0:
        raise ConfigError("OVENBIRD_MCP_TIMEOUT_S must be a number of seconds above zero")
    return value


def token_may_travel(url: str) -> bool:
    """Whether a bearer token may be sent to ``url``.

    Parameters
    ----------
    url
        The validated base URL.

    Returns
    -------
    bool
        True for https, and for http to loopback, a private or link-local address, a
        single-label name or a LAN name (``.local``, ``.lan``, ``.home.arpa``, ``.internal``).
    """
    parts = urlsplit(url)
    if parts.scheme == "https":
        return True
    host = (parts.hostname or "").lower()
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return host == "localhost" or "." not in host or host.endswith(LAN_SUFFIXES)
    return address.is_loopback or address.is_private or address.is_link_local
