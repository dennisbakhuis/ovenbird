"""Body of ``GET system/access``: the login, the tokens, the publish gates and the API paths.

Everything here is read-only and set in the environment; each part names the variables
(``env``) so the UI can show how to change it. No secret is ever part of it: a password
or token is only ``set`` or ``unset``.
"""

from __future__ import annotations

from typing import Literal

from ovenbird.api.models.base import ApiModel
from ovenbird.api.models.control import ModeName

type RoleName = Literal["read", "operate", "admin"]
type ViaName = Literal["ingress", "basic", "token", "key", "ticket", "anonymous", "open"]
type SetName = Literal["set", "unset"]


class LoginEnv(ApiModel):
    """The environment variables of the login."""

    auth: str
    admin_username: str
    admin_password: str
    trusted_proxies: str
    ingress: str


class AccessLogin(ApiModel):
    """How requests log in.

    ``auth`` is ``off`` with ``OVENBIRD_AUTH=off`` (local clients are admin without a
    login); ``admin_configured`` is whether an admin exists (a password, ingress or
    authentication off); ``admin_username`` is only given to an admin caller.
    """

    auth: Literal["on", "off"]
    admin_configured: bool
    admin_password: SetName
    admin_username: str | None
    ingress: bool
    trusted_proxies: list[str]
    env: LoginEnv


class EnvTokensEnv(ApiModel):
    """The environment variables of the two bearer tokens."""

    operate: str
    read: str


class AccessEnvTokens(ApiModel):
    """The bearer tokens set in the environment: only whether each is set."""

    operate: SetName
    read: SetName
    env: EnvTokensEnv


class GatesEnv(ApiModel):
    """The environment variables of the publish gates."""

    control_mode: str
    allow_commands: str
    command_brokers: str
    simulation: str


class AccessGates(ApiModel):
    """The conditions without which no command reaches the pump.

    ``control_mode`` is the installation's mode (the ceiling) and ``effective_mode`` the
    one the loop runs in (``shadow`` while paused); ``broker_listed`` is whether the
    connected broker is one of ``command_brokers``; ``publishing`` is whether commands
    may be published now, and ``refusals`` says why not.
    """

    control_mode: ModeName
    effective_mode: ModeName
    allow_commands: bool
    command_brokers: list[str]
    broker_listed: bool
    simulation: bool
    publishing: bool
    refusals: list[str]
    env: GatesEnv


class AccessApi(ApiModel):
    """Where the API lives, relative to the page (it also works behind a path prefix)."""

    version: int
    base_path: str
    openapi_path: str
    websocket_path: str
    ticket_path: str


class AccessCaller(ApiModel):
    """The role of the caller and how it was granted, as in ``auth/me``."""

    role: RoleName
    via: ViaName


class SystemAccess(ApiModel):
    """``GET system/access``: the login, the tokens, the publish gates and the API paths."""

    login: AccessLogin
    env_tokens: AccessEnvTokens
    gates: AccessGates
    api: AccessApi
    caller: AccessCaller
