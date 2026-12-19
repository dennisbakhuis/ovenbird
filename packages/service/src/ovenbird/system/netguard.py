"""Which addresses the service may contact for the HeishaMon board.

The board lives on the private network, so private ranges (10/8, 172.16/12, 192.168/16,
fc00::/7) are fine. Loopback, link-local (169.254/16, the cloud metadata range, and
fe80::/10), multicast and unspecified addresses are not, including their IPv4-mapped
IPv6 spellings. The check is made on every address a host name resolves to, at the time
of the request.
"""

from __future__ import annotations

import ipaddress
import re
import socket
from collections.abc import Callable
from typing import Any, Final

type Address = ipaddress.IPv4Address | ipaddress.IPv6Address
type Resolver = Callable[..., list[Any]]

NUMERIC_PART: Final = re.compile(r"(0x[0-9a-f]*|[0-9]+)", re.IGNORECASE)


class BlockedAddressError(OSError):
    """The host resolves to an address the service must not contact."""


def is_blocked(address: Address) -> bool:
    """Return whether ``address`` is loopback, link-local, multicast or unspecified.

    Parameters
    ----------
    address
        An IPv4 or IPv6 address; an IPv4-mapped IPv6 address is judged as its IPv4 address.
    """
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
        address = address.ipv4_mapped
    return (
        address.is_loopback
        or address.is_link_local
        or address.is_multicast
        or address.is_unspecified
    )


def is_numeric_shorthand(host: str) -> bool:
    """Return whether ``host`` is made only of numbers and dots but is not a dotted quad.

    Parameters
    ----------
    host
        A host name or address as entered; ``2852039166``, ``0xa9fea9fe``, ``169.254.43518``
        and ``0251.0376.0251.0376`` are shorthand that C resolvers turn into an address.
    """
    parts = host.split(".")
    return all(NUMERIC_PART.fullmatch(part) for part in parts) and not is_dotted_quad(host)


def is_dotted_quad(host: str) -> bool:
    """Return whether ``host`` is a plain decimal IPv4 address."""
    try:
        return isinstance(ipaddress.ip_address(host), ipaddress.IPv4Address)
    except ValueError:
        return False


def checked_addresses(host: str, port: int, resolver: Resolver = socket.getaddrinfo) -> list[str]:
    """Resolve ``host`` and return its addresses, all of them checked.

    Parameters
    ----------
    host
        Host name or address.
    port
        Port, only passed to the resolver.
    resolver
        ``getaddrinfo``-compatible lookup.

    Raises
    ------
    BlockedAddressError
        When the host does not resolve or any resolved address is not allowed.
    """
    try:
        infos = resolver(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as error:
        raise BlockedAddressError(f"{host} does not resolve") from error
    found: list[str] = []
    for info in infos:
        text = str(info[4][0]).split("%", 1)[0]
        if is_blocked(ipaddress.ip_address(text)):
            raise BlockedAddressError(f"{host} resolves to {text}, which is not allowed")
        if text not in found:
            found.append(text)
    if not found:
        raise BlockedAddressError(f"{host} does not resolve")
    return found
