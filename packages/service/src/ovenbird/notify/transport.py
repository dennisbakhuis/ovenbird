"""HTTP for notifications: one request type and the stdlib transport.

All HTTP goes through a :data:`Transport` (stdlib ``urllib`` by default, only
``http``/``https``, redirects are not followed, a total wall-clock deadline per request);
tests pass a fake.
"""

from __future__ import annotations

import asyncio
import functools
import http.client
import socket
import threading
import urllib.request
from collections.abc import Callable, Mapping
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any, Final
from urllib.parse import urlsplit

from ovenbird import __version__

TIMEOUT_S: Final = 10.0
SEND_DEADLINE_S: Final = TIMEOUT_S + 5.0
TOTAL_DEADLINE_S: Final = SEND_DEADLINE_S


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


class _Watch:
    """Closes the sockets of one request when its wall-clock deadline passes."""

    def __init__(self, deadline_s: float) -> None:
        """Start the watch with a deadline of ``deadline_s`` seconds from now."""
        self._lock = threading.Lock()
        self._sockets: list[socket.socket] = []
        self._expired = False
        self._timer = threading.Timer(deadline_s, self._expire)
        self._timer.daemon = True

    def start(self) -> None:
        """Start counting."""
        self._timer.start()

    def stop(self) -> None:
        """Stop counting."""
        self._timer.cancel()

    @property
    def expired(self) -> bool:
        """Whether the deadline passed."""
        with self._lock:
            return self._expired

    def add(self, sock: socket.socket) -> None:
        """Watch ``sock``; it is shut down at once when the deadline already passed."""
        with self._lock:
            self._sockets.append(sock)
            expired = self._expired
        if expired:
            _shutdown(sock)

    def _expire(self) -> None:
        """Shut down every watched socket, which ends a blocked read."""
        with self._lock:
            self._expired = True
            sockets = list(self._sockets)
        for sock in sockets:
            _shutdown(sock)


def _shutdown(sock: socket.socket) -> None:
    """Shut down both directions of ``sock``, ignoring a socket that is already gone."""
    try:
        sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        return


class _WatchedHTTP(http.client.HTTPConnection):
    """Plain connection that registers its socket with a :class:`_Watch`."""

    def __init__(self, *args: Any, watch: _Watch, **kwargs: Any) -> None:
        """Create the connection and remember the watch its socket joins."""
        super().__init__(*args, **kwargs)
        self._watch = watch

    def connect(self) -> None:
        """Connect and register the socket."""
        super().connect()
        self._watch.add(self.sock)


class _WatchedHTTPS(http.client.HTTPSConnection):
    """TLS connection that registers its socket with a :class:`_Watch`."""

    def __init__(self, *args: Any, watch: _Watch, **kwargs: Any) -> None:
        """Create the connection and remember the watch its socket joins."""
        super().__init__(*args, **kwargs)
        self._watch = watch

    def connect(self) -> None:
        """Connect and register the socket."""
        super().connect()
        self._watch.add(self.sock)


class _WatchedHTTPHandler(urllib.request.HTTPHandler):
    """HTTP handler that opens watched connections."""

    def __init__(self, watch: _Watch) -> None:
        """Create the handler with the watch its connections join."""
        super().__init__()
        self._watch = watch

    def http_open(self, req: Any) -> Any:
        """Open ``req`` over a watched connection."""
        return self.do_open(functools.partial(_WatchedHTTP, watch=self._watch), req)


class _WatchedHTTPSHandler(urllib.request.HTTPSHandler):
    """HTTPS handler that opens watched connections."""

    def __init__(self, watch: _Watch) -> None:
        """Create the handler with the watch its connections join."""
        super().__init__()
        self._watch = watch

    def https_open(self, req: Any) -> Any:
        """Open ``req`` over a watched connection."""
        return self.do_open(
            functools.partial(_WatchedHTTPS, watch=self._watch),
            req,
            context=self._context,  # type: ignore[attr-defined]
        )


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
    watch = _Watch(TOTAL_DEADLINE_S)
    opener = urllib.request.build_opener(
        _NoRedirect, _WatchedHTTPHandler(watch), _WatchedHTTPSHandler(watch)
    )
    watch.start()
    try:
        with opener.open(req, timeout=TIMEOUT_S) as response:
            response.read(4096)
            return int(response.status)
    except OSError, http.client.HTTPException:
        if watch.expired:
            raise NotifyError(f"no answer within {TOTAL_DEADLINE_S:g} s") from None
        raise
    finally:
        watch.stop()


class RequestRunner:
    """Runs blocking notification HTTP, one worker thread per key.

    Every key (a channel name or ``deadman``) has its own single-thread pool, so a
    request that hangs holds only its own key's thread and never delays another channel
    or the dead-man ping. One request per key is in flight at a time: a request that
    outlived its deadline keeps its thread until the transport closes its socket, so a
    new one for the same key is refused instead of queued.
    """

    def __init__(self) -> None:
        """Start without workers; each key gets its own on first use."""
        self._executors: dict[str, ThreadPoolExecutor] = {}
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
        executor = self._executors.get(key)
        if executor is None:
            executor = self._executors[key] = ThreadPoolExecutor(
                max_workers=1, thread_name_prefix=f"notify-{key}"
            )
        future = executor.submit(call)
        self._in_flight[key] = future
        try:
            async with asyncio.timeout(deadline_s):
                return await asyncio.wrap_future(future)
        except TimeoutError:
            raise NotifyError(f"no answer within {deadline_s:g} s") from None

    def close(self) -> None:
        """Stop the pools without waiting for requests still running."""
        for executor in self._executors.values():
            executor.shutdown(wait=False, cancel_futures=True)


def host_of(url: str | None) -> str | None:
    """Return the host of ``url`` (for the status: never the path, topic or token)."""
    if url is None:
        return None
    return urlsplit(url).hostname
