"""Bodies of the API key routes (:mod:`ovenbird.api.keys_api`): list, create and revoke.

No body ever carries a stored key's secret or its hash; the secret is in the answer to its
creation only.
"""

from __future__ import annotations

from typing import Literal

from ovenbird.api.models.base import ApiModel

type KeyRoleName = Literal["read", "operate"]
type KeyPurposeName = Literal["api", "mcp"]
type KeyStateName = Literal["active", "expired", "revoked"]


class ApiKeyEntry(ApiModel):
    """One API key as listed: who made it, when it was used, whether it still works."""

    id: str
    name: str
    role: KeyRoleName
    purpose: KeyPurposeName
    prefix: str
    state: KeyStateName
    created_at: str
    created_by: str
    expires_at: str | None
    last_used_at: str | None
    last_used_from: str | None
    revoked_at: str | None
    revoked_by: str | None


class EnvironmentToken(ApiModel):
    """A bearer token from the service's environment: shown, never managed in the app."""

    source: Literal["environment"]
    role: KeyRoleName
    variable: str
    set: bool


class ApiKeyList(ApiModel):
    """``GET auth/keys``: the keys (newest first) and the environment tokens."""

    keys: list[ApiKeyEntry]
    environment: list[EnvironmentToken]
    active: int
    max_active: int


class ApiKeyCreated(ApiModel):
    """``POST auth/keys``: the new key and its secret, shown this once."""

    key: ApiKeyEntry
    secret: str


class ApiKeyRevoked(ApiModel):
    """``DELETE auth/keys/{id}``: the revoked key."""

    key: ApiKeyEntry
