"""System endpoints: the about page and the diagnostics bundle.

``GET system/about`` is open to every role; ``GET diagnostics`` (JSON or a zip, as an
attachment) needs ``admin``.
"""

from __future__ import annotations

import asyncio
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse, Response

from ovenbird.api.auth import Role
from ovenbird.api.deps import SupervisionDeps, bound, principal, require_role
from ovenbird.api.models.base import returns
from ovenbird.api.models.supervision import (
    SystemAbout,
    SystemHeishamon,
    SystemHeishamonSettings,
)
from ovenbird.insight.lifetime import lifetime_totals
from ovenbird.payloads import Json
from ovenbird.system.board import board_body
from ovenbird.system.boardsettings import BoardSettingsReader
from ovenbird.system.diagnostics import DEFAULT_ITEMS, MAX_ITEMS, bundle, to_zip


async def about(deps: SupervisionDeps, request: Request) -> Json:
    """``GET system/about``: version, uptime, connections and the control state."""
    body = deps.supervision.about()
    if principal(request, deps.settings).role is not Role.ADMIN:
        body["admin_password_short"] = False
    return body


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
    router.get("/system/heishamon", **returns(SystemHeishamon))(bound(heishamon, deps))
    reader = BoardSettingsReader()

    async def board_settings(request: Request) -> Json:
        """``GET system/heishamon/settings``: the board's own options (admin)."""
        return await heishamon_settings(deps, request, reader)

    router.get("/system/heishamon/settings", **returns(SystemHeishamonSettings))(board_settings)
    router.get("/diagnostics", response_model=None)(bound(diagnostics, deps))
    return router
