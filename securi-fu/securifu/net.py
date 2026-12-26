"""Requests to addresses that a customer typed in. They may only leave for the public internet."""

import http.client
import ipaddress
import socket
import ssl
from urllib.parse import urlsplit

from .canon import loads
from .house import Refused


GATEWAY, UNICAST = ipaddress.ip_network("64:ff9b::/96"), ipaddress.ip_network("2000::/3")


def public(address):
    """Whether an address belongs to the public internet. Some IPv6 addresses stand for an IPv4 one behind a gateway. Then that one counts."""
    found = ipaddress.ip_address(address.split("%")[0])
    if found.version == 6 and (found.ipv4_mapped or found in GATEWAY):
        found = ipaddress.ip_address(found.packed[-4:])
    return found.is_global and not found.is_multicast and (found.version == 4 or found in UNICAST)


class _Pinned(http.client.HTTPSConnection):
    """Connects to the address that was checked, and still checks the certificate for the name."""

    def __init__(self, host, port, address):
        super().__init__(host, port, timeout=10, context=ssl.create_default_context())
        self.address = address

    def connect(self):
        line = socket.create_connection((self.address, self.port), self.timeout)
        self.sock = self._context.wrap_socket(line, server_hostname=self.host)


def check_url(url, inside=False):
    """A plain https address of a public host. `inside` allows private hosts, for an installation of your own."""
    parts = urlsplit(url if isinstance(url, str) else "")
    try:
        port = parts.port
    except ValueError:
        port = -1
    local = inside and parts.hostname in ("localhost", "127.0.0.1")
    if (parts.scheme != "https" and not (local and parts.scheme == "http")) or not parts.hostname or parts.username or parts.password or parts.fragment or len(url) > 500 or port == -1:
        raise Refused("This has to be a plain https address.")
    if not inside and port not in (None, 443):
        raise Refused("Only the usual https port is allowed.")
    return parts


def ask(url, data=None, headers=None, inside=False, limit=1_000_000):
    """One request without redirects. Returns the JSON object of the answer."""
    parts = check_url(url, inside)
    port = parts.port or (443 if parts.scheme == "https" else 80)
    try:
        found = {item[4][0] for item in socket.getaddrinfo(parts.hostname, port, type=socket.SOCK_STREAM)}
        if not found or (not inside and not all(public(address) for address in found)):
            raise Refused(f"{parts.hostname} does not lead to a public address.")
        line = _Pinned(parts.hostname, port, sorted(found)[0]) if parts.scheme == "https" else http.client.HTTPConnection(parts.hostname, port, timeout=10)
        try:
            line.request("POST" if data is not None else "GET", (parts.path or "/") + (f"?{parts.query}" if parts.query else ""), data, {"Accept": "application/json", "User-Agent": "securifu/4", **(headers or {})})
            answer = line.getresponse()
            raw = answer.read(limit + 1)
        finally:
            line.close()
    except (OSError, http.client.HTTPException):
        raise Refused(f"{parts.hostname} did not answer.", 502) from None
    if answer.status != 200 or len(raw) > limit:
        raise Refused(f"{parts.hostname} answered with {answer.status}.", 502)
    try:
        out = loads(raw, limit)
    except ValueError:
        out = None
    if not isinstance(out, dict):
        raise Refused(f"{parts.hostname} sent something that we cannot read.", 502)
    return out
