"""API key endpoints: list, create and revoke the keys made in the app (admin only).

``GET auth/keys`` lists the keys without their secrets, plus the environment tokens as
read-only entries. ``POST auth/keys`` makes a key and answers ``201`` with its secret, the
only time it is shown. ``DELETE auth/keys/{id}`` revokes a key at once: the lookup forgets
it, its live connections close with ``4001`` and its outstanding WebSocket passes are
dropped; the row stays for the record. Every state-changing request follows the request
rules of :mod:`ovenbird.api.deps`, and creation and revocation are audited (``key_create``,
``key_revoke``) with the name, role, purpose and prefix, never the secret. Refusals answer
``{"detail": {"code", "message"}}``.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Final

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from ovenbird.api.auth import Role
from ovenbird.api.deps import RefusalAudit, read_json, require_role
from ovenbird.api.models.base import returns
from ovenbird.api.models.keys import ApiKeyCreated, ApiKeyList, ApiKeyRevoked
from ovenbird.clock import iso_from_unix
from ovenbird.config import Settings
from ovenbird.configstore import ConfigManager
from ovenbird.configstore.keys import ApiKeys, KeyRefusedError, KeyRequest
from ovenbird.configstore.store import ApiKeyRow

NO_STORE: Final = {"Cache-Control": "no-store"}
CREATE_AUDIT: Final = "key_create"
REVOKE_AUDIT: Final = "key_revoke"


def _iso(ts: float | None) -> str | None:
    """Return the ISO time of ``ts``, ``None`` for none."""
    return None if ts is None else iso_from_unix(ts)


def key_entry(row: ApiKeyRow, now: float) -> dict[str, Any]:
    """Return the listed form of a key: no secret, no hash.

    Parameters
    ----------
    row
        The stored key.
    now
        Wall-clock time its expiry is judged at.
    """
    state = "revoked" if row.revoked_at is not None else "expired" if row.expired(now) else "active"
    return {
        "id": row.id,
        "name": row.name,
        "role": row.role,
        "purpose": row.purpose,
        "prefix": row.prefix,
        "state": state,
        "created_at": iso_from_unix(row.created_at),
        "created_by": row.created_by,
        "expires_at": _iso(row.expires_at),
        "last_used_at": _iso(row.last_used_at),
        "last_used_from": row.last_used_from,
        "revoked_at": _iso(row.revoked_at),
        "revoked_by": row.revoked_by,
    }


def audit_detail(row: ApiKeyRow) -> dict[str, Any]:
    """Return what the audit keeps of a key: never the secret or its hash."""
    return {
        "id": row.id,
        "name": row.name,
        "role": row.role,
        "purpose": row.purpose,
        "prefix": row.prefix,
        "expires_at": _iso(row.expires_at),
    }


def refused(exc: KeyRefusedError) -> JSONResponse:
    """Return the JSON answer of a refused key request."""
    return JSONResponse({"detail": exc.to_json()}, status_code=exc.status, headers=NO_STORE)


def build_keys_router(
    settings: Settings,
    config: ConfigManager,
    keys: ApiKeys,
    audit: RefusalAudit,
    on_revoke: Callable[[ApiKeyRow], None],
) -> APIRouter:
    """Return the ``api/v1/auth/keys`` routes.

    Parameters
    ----------
    settings
        Settings (roles, request rules, the environment tokens).
    config
        Configuration manager that writes the audit rows.
    keys
        The key store and lookup.
    audit
        Records refused state-changing requests.
    on_revoke
        Ends what a revoked key still holds open (live connections, passes).

    Returns
    -------
    APIRouter
        Routes without prefix (the caller adds ``/api/v1``).
    """
    router = APIRouter()

    @router.get("/auth/keys", **returns(ApiKeyList))
    async def list_keys(request: Request) -> JSONResponse:
        """List the API keys (newest first, no secrets) and the environment tokens."""
        require_role(request, settings, Role.ADMIN)
        now = keys.now()
        rows = keys.rows()
        body = {
            "keys": [key_entry(row, now) for row in rows],
            "environment": [
                {
                    "source": "environment",
                    "role": "operate",
                    "variable": "OVENBIRD_OPERATE_TOKEN",
                    "set": settings.operate_token is not None,
                },
                {
                    "source": "environment",
                    "role": "read",
                    "variable": "OVENBIRD_READ_TOKEN",
                    "set": settings.read_token is not None,
                },
            ],
            "active": sum(1 for row in rows if row.revoked_at is None),
            "max_active": keys.max_active,
        }
        return JSONResponse(body, headers=NO_STORE)

    @router.post("/auth/keys", status_code=201, **returns(ApiKeyCreated, encoder=True))
    async def create_key(request: Request) -> JSONResponse:
        """Make an API key and return its secret, which is never shown again."""
        who = require_role(request, settings, Role.ADMIN, audit)
        body = await read_json(request)
        try:
            row, secret = keys.create(KeyRequest.parse(body), who.actor.name)
        except KeyRefusedError as exc:
            return refused(exc)
        config.audit(who.actor, CREATE_AUDIT, audit_detail(row))
        answer = {"key": key_entry(row, keys.now()), "secret": secret}
        return JSONResponse(answer, status_code=201, headers=NO_STORE)

    @router.delete("/auth/keys/{key_id}", **returns(ApiKeyRevoked, encoder=True))
    async def revoke_key(key_id: str, request: Request) -> JSONResponse:
        """Revoke an API key at once and close what it holds open; the row is kept."""
        who = require_role(request, settings, Role.ADMIN, audit)
        await read_json(request)
        try:
            row = keys.revoke(key_id, who.actor.name)
        except KeyRefusedError as exc:
            return refused(exc)
        on_revoke(row)
        config.audit(who.actor, REVOKE_AUDIT, audit_detail(row))
        return JSONResponse({"key": key_entry(row, keys.now())}, headers=NO_STORE)

    return router
