"""System endpoints: the about and access pages, the API contract and the diagnostics bundle.

``GET system/about``, ``GET system/access`` and ``GET openapi.json`` are open to every
role; ``GET diagnostics`` (JSON or a zip, as an attachment) needs ``admin``.
"""

from __future__ import annotations

import asyncio
from typing import Annotated, Final, Literal

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse, Response

from ovenbird.api.auth import Role, Via, scope_via
from ovenbird.api.deps import SupervisionDeps, bound, from_ingress, principal, require_role
from ovenbird.api.models.access import SystemAccess
from ovenbird.api.models.base import JsonObject, returns
from ovenbird.api.models.supervision import (
    SystemAbout,
    SystemHeishamon,
    SystemHeishamonSettings,
)
from ovenbird.insight.lifetime import lifetime_totals
from ovenbird.payloads import Json
from ovenbird.system.access import access_body
from ovenbird.system.board import board_body
from ovenbird.system.boardsettings import BoardSettingsReader
from ovenbird.system.diagnostics import DEFAULT_ITEMS, MAX_ITEMS, bundle, to_zip

NO_STORE: Final = {"Cache-Control": "no-store"}
NO_CACHE: Final = {"Cache-Control": "no-cache"}


async def about(deps: SupervisionDeps, request: Request) -> Json:
    """``GET system/about``: version, uptime, connections and the control state."""
    body = deps.supervision.about()
    if principal(request, deps.settings).role is not Role.ADMIN:
        body["admin_password_short"] = False
    return body


async def access(deps: SupervisionDeps, request: Request) -> JSONResponse:
    """``GET system/access``: the login, the tokens, the publish gates and the API paths.

    Read-only: every value is set in the environment, and each part names its
    variables. No secret is returned; the admin user name only to an admin.
    """
    who = require_role(request, deps.settings, Role.READ)
    via = Via.INGRESS if from_ingress(request, deps.settings) else scope_via(request.scope)
    body = access_body(deps.settings, deps.supervision.control, role=who.role.value, via=via.value)
    return JSONResponse(body, headers=NO_STORE)


async def openapi_document(deps: SupervisionDeps, request: Request) -> Response:
    """``GET openapi.json``: the API v1 contract, the document ``docs/openapi.json`` holds.

    Built once per process in a worker thread from a scratch app with default settings,
    so it is the same for every installation. The contract module builds this app, so
    it is imported here, at the first request, not when the router module loads.
    """
    from ovenbird.api.openapi import FAILURE_RETRY_S, ContractUnavailableError, served_document

    require_role(request, deps.settings, Role.READ)
    data_dir = deps.settings.data_dir
    try:
        body = await asyncio.to_thread(served_document, data_dir if data_dir.is_dir() else None)
    except ContractUnavailableError as exc:
        return JSONResponse(
            {"detail": str(exc)},
            status_code=503,
            headers={**NO_CACHE, "Retry-After": str(int(FAILURE_RETRY_S))},
        )
    return Response(body, media_type="application/json", headers=NO_CACHE)


async def heishamon(deps: SupervisionDeps) -> Json:
    """``GET system/heishamon``: the board's health and the pump's lifetime counters."""
    supervision = deps.supervision
    effective = supervision.current()
    now = supervision.now()
    lifetime = await asyncio.to_thread(lifetime_totals, effective.history_path)
    return {
        "board": board_body(supervision.runtime.board, effective.board_limits(), now),
        "lifetime": lifetime,
    }


async def heishamon_settings(
    deps: SupervisionDeps, request: Request, reader: BoardSettingsReader
) -> Json:
    """``GET system/heishamon/settings``: the board's own options (admin; expert view).

    Parameters
    ----------
    deps
        Supervision dependencies (settings, supervision facade).
    request
        Incoming request; it needs the admin role.
    reader
        Fetches and caches the board's settings page.
    """
    require_role(request, deps.settings, Role.ADMIN)
    supervision = deps.supervision
    host = supervision.current().heishamon_host
    return await asyncio.to_thread(reader.read, host, supervision.now().wall.timestamp())


async def diagnostics(
    deps: SupervisionDeps,
    request: Request,
    output: Annotated[Literal["json", "zip"], Query(alias="format")] = "json",
    items: Annotated[int, Query(ge=1, le=MAX_ITEMS)] = DEFAULT_ITEMS,
) -> Response:
    """``GET diagnostics``: the redacted diagnostics bundle as a download.

    Parameters
    ----------
    deps
        Supervision dependencies (settings, supervision facade).
    request
        Incoming request; it needs the admin role.
    output
        Download format: ``json`` or ``zip``.
    items
        Number of newest journal items per section in the bundle.
    """
    supervision = deps.supervision
    require_role(request, deps.settings, Role.ADMIN)
    facts = await asyncio.to_thread(supervision.history_facts, supervision.now())
    body = bundle(supervision, items, facts)
    name = "ovenbird-diagnostics-" + body["generated_at"].replace(":", "-")
    if output == "zip":
        return Response(
            await asyncio.to_thread(to_zip, body),
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{name}.zip"'},
        )
    return JSONResponse(
        body, headers={"Content-Disposition": f'attachment; filename="{name}.json"'}
    )


def build_system_router(deps: SupervisionDeps) -> APIRouter:
    """Return the system routes without prefix (the caller adds ``/api/v1``)."""
    router = APIRouter()
    router.get("/system/about", **returns(SystemAbout))(bound(about, deps))
    router.get("/system/access", **returns(SystemAccess))(bound(access, deps))
    router.get("/openapi.json", **returns(JsonObject))(bound(openapi_document, deps))
    router.get("/system/heishamon", **returns(SystemHeishamon))(bound(heishamon, deps))
    reader = BoardSettingsReader()

    async def board_settings(request: Request) -> Json:
        """``GET system/heishamon/settings``: the board's own options (admin)."""
        return await heishamon_settings(deps, request, reader)

    router.get("/system/heishamon/settings", **returns(SystemHeishamonSettings))(board_settings)
    router.get("/diagnostics", response_model=None)(bound(diagnostics, deps))
    return router
