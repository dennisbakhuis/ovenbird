"""HTTP for notifications: one request type and the stdlib transport.

All HTTP goes through a :data:`Transport` (stdlib ``urllib`` by default, only
``http``/``https``, redirects are not followed); tests pass a fake.
"""

from __future__ import annotations

import asyncio
import urllib.request
from collections.abc import Callable, Mapping
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any, Final
from urllib.parse import urlsplit

from ovenbird import __version__

TIMEOUT_S: Final = 10.0
SEND_DEADLINE_S: Final = TIMEOUT_S + 5.0


@dataclass(frozen=True, slots=True)
class HttpRequest:
    """One outgoing HTTP request.

    Parameters
    ----------
    method
        ``GET`` or ``POST``.
    url
        Full URL (``http`` or ``https``).
    body
        Request body.
    headers
        Request headers.
    """

    method: str
    url: str
    body: bytes | None = None
    headers: Mapping[str, str] | None = None


type Transport = Callable[[HttpRequest], int]


class NotifyError(Exception):
    """Sending failed (transport error or a non-2xx status)."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Redirect handler that never follows a redirect."""

    def redirect_request(
        self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str
    ) -> None:
        """Refuse every redirect.

        Parameters
        ----------
        req
            Original request.
        fp
            Response file.
        code
            Redirect status code.
        msg
            Status message.
        headers
            Response headers.
        newurl
            Redirect target.
        """
        return None  # noqa: RET501


OPENER: Final = urllib.request.build_opener(_NoRedirect)


def urllib_transport(request: HttpRequest) -> int:
    """Send ``request`` with the standard library (redirects not followed); returns the status.

    Raises
    ------
    NotifyError
        For a URL that is not ``http``/``https``.
    OSError
        For network errors and HTTP error statuses (a redirect included).
    """
    if urlsplit(request.url).scheme not in {"http", "https"}:
        raise NotifyError("only http and https URLs are used")
    headers = {"User-Agent": f"ovenbird/{__version__}", **dict(request.headers or {})}
    req = urllib.request.Request(  # noqa: S310
        request.url, data=request.body, headers=headers, method=request.method
    )
    with OPENER.open(req, timeout=TIMEOUT_S) as response:
        response.read(4096)
        return int(response.status)


class RequestRunner:
    """Runs blocking notification HTTP on its own small thread pool.

    One request per key is in flight at a time: a request that outlived its deadline
    keeps its thread until the socket gives up, so a new one for the same key is
    refused instead of taking another thread.

    Parameters
    ----------
    workers
        Threads of the pool.
    """

    def __init__(self, workers: int = 2) -> None:
        self._executor = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="notify")
        self._in_flight: dict[str, Future[int]] = {}

    async def run(self, key: str, call: Callable[[], int], deadline_s: float) -> int:
        """Run ``call`` in the pool and return its status.

        Parameters
        ----------
        key
            What is being sent (a channel name or ``deadman``).
        call
            The blocking request.
        deadline_s
            Seconds to wait for the answer.

        Raises
        ------
        NotifyError
            When the previous request for ``key`` is still running or no answer came in time.
        """
        previous = self._in_flight.get(key)
        if previous is not None and not previous.done():
            raise NotifyError("previous request still running")
        future = self._executor.submit(call)
        self._in_flight[key] = future
        try:
            async with asyncio.timeout(deadline_s):
                return await asyncio.wrap_future(future)
        except TimeoutError:
            raise NotifyError(f"no answer within {deadline_s:g} s") from None

    def close(self) -> None:
        """Stop the pool without waiting for requests still running."""
        self._executor.shutdown(wait=False, cancel_futures=True)


def host_of(url: str | None) -> str | None:
    """Return the host of ``url`` (for the status: never the path, topic or token)."""
    if url is None:
        return None
    return urlsplit(url).hostname
