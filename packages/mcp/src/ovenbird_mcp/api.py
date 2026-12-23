"""A small client of the ovenbird HTTP API that turns failures into tool errors."""

from typing import Any, Final

import httpx2
from mcp.server.mcpserver.exceptions import ToolError

from ovenbird_mcp.config import Settings

API_PREFIX: Final = "/api/v1/"
MAX_DETAIL_CHARS: Final = 300
BODY_HEADERS: Final = {"Content-Type": "application/json", "X-Ovenbird-Request": "1"}


class OvenbirdApi:
    """Calls ovenbird with the configured key and a timeout on every request.

    The key goes out as the bearer whenever it is set, whatever ovenbird's login mode:
    with the login off it still limits the assistant to the key's role.

    Parameters
    ----------
    settings
        URL, token and timeout.
    transport
        Optional httpx transport, for tests.
    """

    def __init__(
        self, settings: Settings, transport: httpx2.AsyncBaseTransport | None = None
    ) -> None:
        self.settings = settings
        headers = {"Accept": "application/json"}
        if settings.token:
            headers["Authorization"] = f"Bearer {settings.token}"
        self.client = httpx2.AsyncClient(
            base_url=settings.url + API_PREFIX,
            headers=headers,
            timeout=httpx2.Timeout(settings.timeout_s),
            follow_redirects=False,
            transport=transport,
        )

    async def get(self, path: str, **params: object) -> Any:
        """GET ``path`` below ``api/v1`` and return the decoded JSON.

        Parameters
        ----------
        path
            Path relative to ``api/v1``, without a leading slash.
        **params
            Query parameters; ``None`` values are left out.

        Returns
        -------
        Any
            The decoded JSON body.

        Raises
        ------
        ToolError
            On any failure, with a message meant for the assistant.
        """
        query = {key: value for key, value in params.items() if value is not None}
        return await self._send("GET", path, params=query)

    async def send(self, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        """Send a state-changing request with the headers the request rules demand.

        Parameters
        ----------
        method
            ``POST``, ``PUT`` or ``DELETE``.
        path
            Path relative to ``api/v1``.
        body
            JSON object; an empty object when ``None``.

        Returns
        -------
        Any
            The decoded JSON body.

        Raises
        ------
        ToolError
            On any failure, with a message meant for the assistant.
        """
        return await self._send(method, path, json=body or {}, headers=BODY_HEADERS)

    async def _send(self, method: str, path: str, **kwargs: Any) -> Any:
        """Make one request and map every failure to a ``ToolError``."""
        try:
            response = await self.client.request(method, path, **kwargs)
        except httpx2.TimeoutException as exc:
            raise ToolError(
                f"ovenbird at {self.settings.url} did not answer within "
                f"{self.settings.timeout_s:g} s"
            ) from exc
        except httpx2.HTTPError as exc:
            raise ToolError(
                f"could not connect to ovenbird at {self.settings.url}: {type(exc).__name__}"
            ) from exc
        if response.status_code >= 400 or 300 <= response.status_code < 400:
            raise ToolError(self._describe_failure(response))
        try:
            return response.json()
        except ValueError as exc:
            raise ToolError(
                f"ovenbird answered {response.status_code} but the body is not JSON; "
                f"is OVENBIRD_URL {self.settings.url} the ovenbird service?"
            ) from exc

    def _describe_failure(self, response: httpx2.Response) -> str:
        """Return a sentence for a failed response."""
        status = response.status_code
        detail = error_detail(response)
        suffix = f": {detail}" if detail else ""
        if 300 <= status < 400:
            return (
                f"ovenbird redirected the request ({status}); redirects are not followed, "
                "check OVENBIRD_URL"
            )
        if status == 401:
            hint = (
                "the key in OVENBIRD_TOKEN is wrong, expired or revoked; create a new one in "
                "Advanced → Access & API"
                if self.settings.token
                else "OVENBIRD_TOKEN is not set but this ovenbird needs a key; create one in "
                "Advanced → Access & API"
            )
            return f"ovenbird refused the key (401): {hint}{suffix}"
        if status == 403:
            return (
                "ovenbird forbids this (403): either the key's role is too low (reads need "
                "a read key or higher, actions an operate key; get_access shows the role) "
                "or, with authentication off, this machine is not on ovenbird's local "
                f"network{suffix}"
            )
        if status == 429:
            wait = response.headers.get("retry-after")
            after = f", retry after {wait} s" if wait else ""
            return f"ovenbird has locked out this client (429){after}{suffix}"
        return f"ovenbird answered {status}{suffix}"


def error_detail(response: httpx2.Response) -> str:
    """Return the ``detail`` of an error body as short text.

    Parameters
    ----------
    response
        A failed response.

    Returns
    -------
    str
        The detail, empty when there is none.
    """
    try:
        body = response.json()
    except ValueError:
        return ""
    detail = body.get("detail") if isinstance(body, dict) else None
    return render_detail(detail)[:MAX_DETAIL_CHARS]


def render_detail(detail: object) -> str:
    """Render a string, object or validation-error list detail as text."""
    if detail is None:
        return ""
    if isinstance(detail, str):
        return detail
    if isinstance(detail, dict):
        return str(detail.get("message") or detail.get("code") or detail)
    if isinstance(detail, list):
        return "; ".join(
            str(item.get("msg", item)) if isinstance(item, dict) else str(item) for item in detail
        )
    return str(detail)
