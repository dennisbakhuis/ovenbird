"""The API v1 contract as OpenAPI, written to ``docs/openapi.json`` at build time.

``make api-schema`` runs this module to regenerate the file from the response models,
and a test fails when the committed file differs. The running service has no FastAPI
schema route (``openapi_url=None``); ``GET api/v1/openapi.json`` serves this same
document instead (:func:`served_document`), built once from a scratch app that reads
no environment, so it never depends on the installation. The UI's ``npm run
api-types`` turns it into TypeScript. The schema is stable: keys are sorted,
``info.version`` is the API version (not the release), the generated ``title`` of
every schema is dropped (the docstrings stay as descriptions) and the WebSocket
messages of :mod:`ovenbird.api.models.ws` are added as components.

Usage::

    python -m ovenbird.api.openapi [--check] [PATH]
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final, cast

from fastapi import FastAPI
from fastapi.routing import APIRoute, APIWebSocketRoute, iter_route_contexts
from pydantic import TypeAdapter
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource

from ovenbird.api.app import API_PREFIX, create_app
from ovenbird.api.models.base import REF_PREFIX
from ovenbird.api.models.supervision import KEPT_MODELS
from ovenbird.api.models.ws import ServerMessage
from ovenbird.config import Settings
from ovenbird.configstore import ConfigManager
from ovenbird.payloads import API_VERSION
from ovenbird.pump.settings import PumpSettings
from ovenbird.runtime import Runtime
from ovenbird.service import build_control
from ovenbird.weather import OpenMeteoProvider, WeatherService
from ovenbird_core import Instant

LOGGER = logging.getLogger(__name__)
FAILURE_RETRY_S: Final = 60.0
CONTRACT_TIME: Final = 1_800_000_000.0
UNAVAILABLE_DETAIL: Final = "the API contract could not be built; try again in a minute"
DEFAULT_PATH: Final = Path(__file__).resolve().parents[5] / "docs" / "openapi.json"
REF_TEMPLATE: Final = REF_PREFIX + "{model}"
NUMPY_SECTION: Final = re.compile(
    r"\n*^(?:Parameters|Other Parameters|Returns|Yields|Raises|Warns|See Also|Notes|Examples)"
    r"\n-{3,}\n",
    re.MULTILINE,
)
EMPTY_SIGNALS: Final[dict[str, Any]] = {
    "ha": {"enabled": False, "link_up": False},
    "room": [],
    "liveness": [],
    "crosscheck": [],
    "power": [],
    "energy": [],
}


async def _no_sleep(_: float) -> None:
    """Skip a wait, so the contract app never delays."""


def _no_network(_: str) -> bytes:
    """Refuse any forecast fetch."""
    raise OSError("the contract app never fetches a forecast")


class ContractSettings(Settings):
    """Settings from the given values and the defaults only: no environment, no options file."""

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """Return only the keyword-argument source.

        Parameters
        ----------
        settings_cls
            Settings class being built.
        init_settings
            Keyword-argument source, the only one kept.
        env_settings
            Environment source (dropped).
        dotenv_settings
            Dotenv source (dropped).
        file_secret_settings
            Secrets-directory source (dropped).
        """
        return (init_settings,)


class ContractUnavailableError(RuntimeError):
    """The served contract could not be built; it is tried again after a minute."""


class OtherThreads(logging.Filter):
    """Drops the log records of one thread.

    Parameters
    ----------
    thread
        Identifier of the thread whose records are dropped.
    """

    def __init__(self, thread: int) -> None:
        super().__init__()
        self.thread = thread

    def filter(self, record: logging.LogRecord) -> bool:
        """Keep a record unless the muted thread logged it."""
        return record.thread != self.thread


def contract_clock() -> Instant:
    """Return the fixed instant the contract app runs at, so the document never varies."""
    return Instant(CONTRACT_TIME, datetime.fromtimestamp(CONTRACT_TIME, UTC))


@contextmanager
def contract_app(data_dir: Path) -> Iterator[FastAPI]:
    """Yield the application with every optional router, on a scratch data directory.

    The settings are the defaults: the environment, the options file and the Home
    Assistant supervisor are never read, so the contract is the same everywhere. The
    scratch configuration store is closed when the block ends.
    """
    settings = ContractSettings(
        data_dir=data_dir, ui_dir=data_dir / "ui", http_port=0, ingress=False
    )
    clock = contract_clock
    manager = ConfigManager.open(settings, clock, locked={})
    try:
        runtime = Runtime(clock=clock)
        loop, _ = build_control(manager.settings, runtime, None, sleep=_no_sleep, hold=manager.hold)
        history = manager.settings.history_path
        pumps = PumpSettings(runtime, loop.guard, loop.adapter, manager, history)
        weather = WeatherService(
            manager.settings, clock, OpenMeteoProvider(_no_network), history_path=history
        )
        yield create_app(
            runtime,
            manager.settings,
            control=loop,
            config=manager,
            pumps=pumps,
            weather=weather,
            signals=lambda: EMPTY_SIGNALS,
        )
    finally:
        manager.close()


def routes(app: FastAPI) -> list[tuple[str, str, Any]]:
    """Return ``(method, path, response model)`` of every API route; ``WS`` for the WebSocket."""
    found: list[tuple[str, str, Any]] = []
    for context in iter_route_contexts(app.routes):
        route = context.original_route
        path = context.path or ""
        if not path.startswith(API_PREFIX):
            continue
        if isinstance(route, APIRoute):
            found += [
                (method, path, route.response_model) for method in sorted(route.methods or ())
            ]
        elif isinstance(route, APIWebSocketRoute):
            found.append(("WS", path, None))
    return found


def untitled(node: Any, *, names: bool = False) -> None:
    """Drop pydantic's generated ``title`` of every schema below ``node`` (in place).

    ``names`` marks a ``properties`` object, whose keys are field names, not keywords.
    """
    if isinstance(node, dict):
        if not names and isinstance(node.get("title"), str):
            del node["title"]
        for key, value in node.items():
            untitled(value, names=not names and key == "properties")
    elif isinstance(node, list):
        for item in node:
            untitled(item)


def trim_descriptions(paths: dict[str, Any]) -> None:
    """Cut every operation description at its first numpy section (in place).

    FastAPI copies the whole route docstring into the description; the ``Parameters``
    and ``Returns`` sections are for readers of the code, not of the contract.
    """
    for operations in paths.values():
        for operation in operations.values():
            description = operation.get("description") if isinstance(operation, dict) else None
            if not isinstance(description, str):
                continue
            trimmed = NUMPY_SECTION.split(description, maxsplit=1)[0].rstrip()
            if trimmed:
                operation["description"] = trimmed
            else:
                del operation["description"]


def component(schemas: dict[str, Any], name: str, kind: Any) -> None:
    """Add ``kind`` (and the models it uses) to ``schemas`` as the component ``name``.

    The WebSocket messages and the objects passed through from the facts store
    (:data:`~ovenbird.api.models.supervision.KEPT_MODELS`) are not, or not always,
    reached from a route's response model.

    Raises
    ------
    ValueError
        When a component of that name exists with another schema.
    """
    schema = TypeAdapter[Any](cast(Any, kind)).json_schema(
        mode="serialization", ref_template=REF_TEMPLATE
    )
    for sub, body in [*schema.pop("$defs", {}).items(), (name, schema)]:
        if schemas.setdefault(sub, body) != body:
            raise ValueError(f"the schema of {sub} differs from the one the routes use")


def contract(scratch_root: Path | None = None) -> dict[str, Any]:
    """Return the OpenAPI document of API v1, WebSocket messages included.

    Parameters
    ----------
    scratch_root
        Folder the scratch data directory is made in; the system's temporary folder
        when ``None``.
    """
    with (
        tempfile.TemporaryDirectory(prefix="ovenbird-openapi-", dir=scratch_root) as scratch,
        contract_app(Path(scratch)) as app,
    ):
        document = app.openapi()
    document["info"]["version"] = str(API_VERSION)
    schemas = document.setdefault("components", {}).setdefault("schemas", {})
    component(schemas, "ServerMessage", ServerMessage)
    for model in KEPT_MODELS:
        component(schemas, model.__name__, model)
    trim_descriptions(document["paths"])
    untitled(document["paths"])
    untitled(schemas)
    return document


def render(document: dict[str, Any]) -> str:
    """Return the stable text form: sorted keys, two-space indent, final newline."""
    return json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


_served: dict[str, bytes | float] = {}
_served_lock = threading.Lock()


def served_document(
    scratch_root: Path | None = None, *, clock: Callable[[], float] = time.monotonic
) -> bytes:
    """Return the rendered contract for ``GET api/v1/openapi.json``, built once per process.

    The scratch app logs as a real one would (store migrations, the publish guard); its
    records are dropped from the root handlers while it is built, so the service log
    never shows them as the service's own. A failed build is logged and remembered for
    :data:`FAILURE_RETRY_S`, so repeated requests answer at once instead of rebuilding
    under the lock. Blocking: call it in a worker thread.

    Parameters
    ----------
    scratch_root
        Folder for the scratch data directory (the service's data directory, which is
        always writable); the system's temporary folder when ``None``.
    clock
        Monotonic clock the failure is remembered by.

    Returns
    -------
    bytes
        The UTF-8 text of :func:`render`, equal to the committed ``docs/openapi.json``.

    Raises
    ------
    ContractUnavailableError
        When the document could not be built, now or within the last minute.
    """
    with _served_lock:
        cached = _served.get("document")
        if isinstance(cached, bytes):
            return cached
        failed = _served.get("failed_at")
        if isinstance(failed, float) and clock() - failed < FAILURE_RETRY_S:
            raise ContractUnavailableError(UNAVAILABLE_DETAIL)
        mute = OtherThreads(threading.get_ident())
        handlers = list(logging.getLogger().handlers)
        for handler in handlers:
            handler.addFilter(mute)
        failure: Exception | None = None
        body = b""
        try:
            body = render(contract(scratch_root)).encode()
        except Exception as exc:
            failure = exc
        finally:
            for handler in handlers:
                handler.removeFilter(mute)
        if failure is not None:
            _served["failed_at"] = float(clock())
            LOGGER.warning(
                "the API contract for GET api/v1/openapi.json could not be built; "
                "tried again in %.0f s",
                FAILURE_RETRY_S,
                exc_info=failure,
            )
            raise ContractUnavailableError(UNAVAILABLE_DETAIL) from failure
        _served["document"] = body
        return body


def main(argv: list[str] | None = None) -> int:
    """Write the schema, or with ``--check`` report whether the file is current."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("path", nargs="?", type=Path, default=DEFAULT_PATH)
    parser.add_argument("--check", action="store_true", help="fail when the file differs")
    args = parser.parse_args(argv)
    text = render(contract())
    path: Path = args.path
    if args.check:
        current = path.read_text(encoding="utf-8") if path.exists() else ""
        if current != text:
            print(f"{path} is stale; run make api-schema", file=sys.stderr)
            return 1
        return 0
    path.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
