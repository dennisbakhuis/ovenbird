"""API keys made in the app: creation, revocation, and the in-memory lookup that authenticates.

A key is a named bearer secret with the role ``read`` or ``operate`` (never ``admin``) and
a purpose (``api`` or ``mcp``, which only changes the help the app shows). The secret is
``ovb_`` and 43 URL-safe characters (256 random bits); it is returned once, by
:meth:`ApiKeys.create`, and never stored: ``config.db`` keeps its SHA-256 and its first
:data:`PREFIX_CHARS` characters for display. Authentication never reads SQLite: a request
hashes the presented token and looks the digest up in a dictionary of the keys that are not
revoked, which :meth:`ApiKeys.reload` refreshes after every change. An expired or revoked key
is refused. When a key was last used (and from where) is written at most once a minute per
key.
"""

from __future__ import annotations

import hashlib
import logging
import secrets
import sqlite3
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any, Final

from ovenbird.configstore.store import (
    ApiKeyRow,
    ConfigStore,
    KeyLimitError,
    KeyNameTakenError,
)

LOGGER = logging.getLogger("ovenbird.configstore.keys")
SECRET_PREFIX: Final = "ovb_"  # noqa: S105
SECRET_BYTES: Final = 32
PREFIX_CHARS: Final = 8
ID_BYTES: Final = 12
MAX_ACTIVE_KEYS: Final = 32
MAX_NAME: Final = 64
MAX_EXPIRY_DAYS: Final = 3650
DAY_S: Final = 86400.0
TOUCH_INTERVAL_S: Final = 60.0
MAX_LISTED_REVOKED: Final = 100
ROLES: Final = ("read", "operate")
PURPOSES: Final = ("api", "mcp")
RESERVED_IN_NAME: Final = " from "
FIELDS: Final = frozenset({"name", "role", "purpose", "expires_in_days"})


class KeyRefusedError(Exception):
    """A key request that cannot be carried out.

    Parameters
    ----------
    status
        HTTP status (``404``, ``409``, ``422``).
    code
        Machine-readable reason.
    message
        Human-readable reason.
    """

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message

    def to_json(self) -> dict[str, Any]:
        """Return the ``detail`` body of the refusal."""
        return {"code": self.code, "message": self.message}


@dataclass(frozen=True, slots=True)
class KeyRequest:
    """A validated request for a new key.

    Parameters
    ----------
    name
        Name, 1 to 64 printable characters without surrounding spaces.
    role
        ``read`` or ``operate``.
    purpose
        ``api`` or ``mcp``.
    expires_in_days
        Days until it stops working; ``None`` for never.
    """

    name: str
    role: str
    purpose: str
    expires_in_days: int | None

    @classmethod
    def parse(cls, body: dict[str, Any]) -> KeyRequest:
        """Validate the body of ``POST auth/keys``.

        Parameters
        ----------
        body
            The JSON object of the request.

        Raises
        ------
        KeyRefusedError
            ``422`` for an unknown field or an invalid name, role, purpose or expiry.
        """
        unknown = sorted(set(body) - FIELDS)
        if unknown:
            raise KeyRefusedError(422, "unknown_field", f"unknown field: {', '.join(unknown)}")
        name = body.get("name")
        if (
            not isinstance(name, str)
            or not 1 <= len(name) <= MAX_NAME
            or name != name.strip()
            or not name.isprintable()
        ):
            raise KeyRefusedError(
                422,
                "name_invalid",
                f"name must be 1 to {MAX_NAME} printable characters without leading or "
                "trailing spaces",
            )
        if RESERVED_IN_NAME in name.casefold():
            raise KeyRefusedError(
                422,
                "name_invalid",
                "name must not contain the word from between spaces: the audit names a key "
                "as key <name> from <address>",
            )
        role = body.get("role")
        if role not in ROLES:
            raise KeyRefusedError(
                422, "role_invalid", "role must be read or operate (a key is never admin)"
            )
        purpose = body.get("purpose", "api")
        if purpose not in PURPOSES:
            raise KeyRefusedError(422, "purpose_invalid", "purpose must be api or mcp")
        days = body.get("expires_in_days")
        if days is not None and (type(days) is not int or not 1 <= days <= MAX_EXPIRY_DAYS):
            raise KeyRefusedError(
                422,
                "expiry_invalid",
                f"expires_in_days must be a whole number from 1 to {MAX_EXPIRY_DAYS}, or null",
            )
        return cls(str(name), str(role), str(purpose), days)


def digest(token: bytes) -> str:
    """Return the SHA-256 hex digest a key's secret is stored as."""
    return hashlib.sha256(token).hexdigest()


def new_secret() -> str:
    """Return a new key secret: ``ovb_`` and 43 URL-safe characters (256 random bits)."""
    return SECRET_PREFIX + secrets.token_urlsafe(SECRET_BYTES)


class ApiKeys:
    """The API keys of ``config.db`` and the in-memory lookup that authenticates them.

    Parameters
    ----------
    store
        The configuration store holding the ``api_key`` table.
    clock
        Wall clock (unix seconds) for creation, expiry and use.
    monotonic
        Monotonic clock that throttles the "last used" writes.
    max_active
        Most keys that are not revoked.
    """

    def __init__(
        self,
        store: ConfigStore,
        *,
        clock: Callable[[], float] = time.time,
        monotonic: Callable[[], float] = time.monotonic,
        max_active: int = MAX_ACTIVE_KEYS,
    ) -> None:
        self.store = store
        self.max_active = max_active
        self._clock = clock
        self._monotonic = monotonic
        self._by_hash: dict[str, ApiKeyRow] = {}
        self._touched: dict[str, float] = {}
        self.reload()

    def now(self) -> float:
        """Return the wall-clock time keys are judged by."""
        return self._clock()

    def reload(self) -> None:
        """Refresh the lookup from the store: every key that is not revoked."""
        self._by_hash = {row.hash: row for row in self.store.api_keys() if row.revoked_at is None}
        live = {row.id for row in self._by_hash.values()}
        self._touched = {key: at for key, at in self._touched.items() if key in live}

    def lookup(self, token: bytes) -> ApiKeyRow | None:
        """Return the valid key whose secret is ``token``, or ``None``.

        The token is hashed and looked up by digest, and the stored digest is compared in
        constant time; a revoked key is not in the lookup and an expired one is refused.
        """
        presented = digest(token)
        row = self._by_hash.get(presented)
        if row is None or not secrets.compare_digest(row.hash, presented):
            return None
        if row.expired(self.now()):
            return None
        return row

    def touch_due(self, key_id: str) -> bool:
        """Whether a use of ``key_id`` should be written now (at most once a minute); marks it."""
        now = self._monotonic()
        last = self._touched.get(key_id)
        if last is not None and now - last < TOUCH_INTERVAL_S:
            return False
        self._touched[key_id] = now
        return True

    def record_use(self, key_id: str, source: str | None) -> None:
        """Write when and from where ``key_id`` was used; a database error is only logged."""
        try:
            self.store.touch_api_key(key_id, self.now(), source)
        except sqlite3.Error:
            LOGGER.warning("could not record the use of an API key", exc_info=True)

    def rows(self) -> list[ApiKeyRow]:
        """Return the keys to list: every key not revoked and the newest revoked ones."""
        stored = self.store.api_keys()
        active = [row for row in stored if row.revoked_at is None]
        revoked = sorted(
            (row for row in stored if row.revoked_at is not None),
            key=lambda row: row.revoked_at or 0.0,
            reverse=True,
        )[:MAX_LISTED_REVOKED]
        return sorted([*active, *revoked], key=lambda row: (row.created_at, row.id), reverse=True)

    def get(self, key_id: str) -> ApiKeyRow | None:
        """Return the stored key ``key_id``, revoked or not."""
        return next((row for row in self.store.api_keys() if row.id == key_id), None)

    def create(self, request: KeyRequest, actor: str) -> tuple[ApiKeyRow, str]:
        """Store a new key and return it with its secret, which is never available again.

        Parameters
        ----------
        request
            The validated request.
        actor
            Audit name of the admin who makes it.

        Returns
        -------
        tuple
            The stored key and its secret.

        Raises
        ------
        KeyRefusedError
            ``409`` when :attr:`max_active` keys are not revoked or the name is taken
            (compared after Unicode normalisation and case folding).
        """
        secret = new_secret()
        now = self.now()
        expires = None if request.expires_in_days is None else now + request.expires_in_days * DAY_S
        row = ApiKeyRow(
            id=secrets.token_urlsafe(ID_BYTES),
            name=request.name,
            role=request.role,
            purpose=request.purpose,
            hash=digest(secret.encode("ascii")),
            prefix=secret[:PREFIX_CHARS],
            created_at=now,
            created_by=actor,
            expires_at=expires,
        )
        try:
            self.store.insert_api_key(row, self.max_active)
        except KeyLimitError:
            raise KeyRefusedError(
                409,
                "key_limit",
                f"at most {self.max_active} keys can be in use: revoke one first",
            ) from None
        except KeyNameTakenError:
            raise KeyRefusedError(
                409, "name_taken", "a key that is not revoked already has this name"
            ) from None
        self.reload()
        self._snapshot()
        return row, secret

    def revoke(self, key_id: str, actor: str) -> ApiKeyRow:
        """Revoke ``key_id`` at once: the lookup forgets it before this returns.

        Parameters
        ----------
        key_id
            The key.
        actor
            Audit name of the admin who revokes it.

        Returns
        -------
        ApiKeyRow
            The revoked key.

        Raises
        ------
        KeyRefusedError
            ``404`` for an unknown key, ``409`` for one already revoked.
        """
        found = self.get(key_id)
        if found is None:
            raise KeyRefusedError(404, "not_found", "no such key")
        at = self.now()
        if not self.store.revoke_api_key(key_id, at, actor):
            raise KeyRefusedError(409, "revoked", "the key is already revoked")
        self.reload()
        self._snapshot()
        return replace(found, revoked_at=at, revoked_by=actor)

    def _snapshot(self) -> None:
        """Write ``config.snapshot.db``; a failure is logged, the change stands and goes on.

        The key is already stored (or revoked) and in effect, so a full disk must not stop
        the answer, the closing of a revoked key's connections or the audit row.
        """
        try:
            self.store.snapshot()
        except OSError, sqlite3.Error:
            LOGGER.warning(
                "the API key change is stored and in effect, but config.snapshot.db could not "
                "be written",
                exc_info=True,
            )
