import asyncio
import ipaddress
import socket
import time
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any
from urllib.parse import urljoin, urlparse

import httpcore
from httpcore._backends.anyio import AnyIOBackend
from httpcore._backends.base import AsyncNetworkStream

from app.core.config import settings

dns_timing_ctx: ContextVar[dict[str, Any] | None] = ContextVar("dns_timing_ctx", default=None)


class SsrfError(ValueError):
    """Raised when a URL or resolved IP violates SSRF security policy."""


class SsrfConnectError(httpcore.ConnectError):
    """Raised inside the transport layer when a resolved IP violates SSRF policy."""


_ALWAYS_BLOCKED_METADATA_HOSTS = {
    "metadata.google.internal",
    "metadata.goog",
    "169.254.169.254",
    "100.100.100.200",
}

_BLOCKED_HOSTNAMES = {
    "localhost",
    "localhost.localdomain",
    "ip6-localhost",
    "ip6-loopback",
    *_ALWAYS_BLOCKED_METADATA_HOSTS,
}

_BLOCKED_NETWORKS = [
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("100.64.0.0/10"),      # Carrier-grade NAT / cloud internal
    ipaddress.ip_network("127.0.0.0/8"),        # Loopback
    ipaddress.ip_network("169.254.0.0/16"),     # Link-local & AWS/GCP/Azure metadata
    ipaddress.ip_network("172.16.0.0/12"),      # RFC1918
    ipaddress.ip_network("192.0.0.0/24"),
    ipaddress.ip_network("192.0.2.0/24"),
    ipaddress.ip_network("192.168.0.0/16"),     # RFC1918
    ipaddress.ip_network("198.18.0.0/15"),      # Benchmarking
    ipaddress.ip_network("198.51.100.0/24"),
    ipaddress.ip_network("203.0.113.0/24"),
    ipaddress.ip_network("224.0.0.0/4"),        # Multicast
    ipaddress.ip_network("240.0.0.0/4"),        # Reserved
    ipaddress.ip_network("255.255.255.255/32"),
    # IPv6
    ipaddress.ip_network("::/128"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("::ffff:0:0/96"),      # IPv4-mapped IPv6
    ipaddress.ip_network("64:ff9b::/96"),       # NAT64
    ipaddress.ip_network("100::/64"),
    ipaddress.ip_network("fc00::/7"),           # Unique local address
    ipaddress.ip_network("fe80::/10"),          # Link-local
    ipaddress.ip_network("ff00::/8"),           # Multicast
]


@dataclass(frozen=True)
class ValidatedTarget:
    normalized_url: str
    hostname: str
    port: int
    resolved_ips: list[str]
    dns_time_ms: float


def is_ip_public(ip_str: str) -> bool:
    """Returns True only if IP is globally routable and not in any blocked/internal range."""
    try:
        # Strip IPv6 zone ID if present (e.g. fe80::1%eth0)
        clean_ip = ip_str.split("%")[0]
        ip_obj = ipaddress.ip_address(clean_ip)
    except ValueError:
        return False

    # Unwrap IPv4-mapped IPv6 addresses and validate the underlying IPv4
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
        if not is_ip_public(str(ip_obj.ipv4_mapped)):
            return False

    if (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    ):
        return False

    for net in _BLOCKED_NETWORKS:
        if ip_obj in net:
            return False

    return True


def validate_url_syntax(raw_url: str) -> str:
    """Validates URL scheme, hostname, port, and blocks embedded credentials or obfuscated hosts."""
    if not raw_url or not isinstance(raw_url, str):
        raise SsrfError("URL is required.")

    url = raw_url.strip()
    if any(ch in url for ch in ("\r", "\n", "\t", " ")):
        raise SsrfError("URL contains illegal whitespace or control characters.")

    parsed = urlparse(url)
    scheme = (parsed.scheme or "").lower()
    if scheme not in {"http", "https"}:
        raise SsrfError("Only http:// and https:// URLs are permitted.")

    if parsed.username or parsed.password:
        raise SsrfError("URLs must not contain embedded authentication credentials.")

    hostname = (parsed.hostname or "").strip().lower().rstrip(".")
    if not hostname:
        raise SsrfError("URL must include a valid hostname.")

    if hostname in _ALWAYS_BLOCKED_METADATA_HOSTS:
        raise SsrfError(f"Blocked cloud metadata hostname: {hostname}")

    if not settings.ALLOW_PRIVATE_MONITORING_URLS:
        if hostname in _BLOCKED_HOSTNAMES or hostname.endswith(
            (".localhost", ".local", ".internal", ".arpa")
        ):
            raise SsrfError(f"Blocked internal or restricted hostname: {hostname}")

        # Check literal IP (also catches decimal/hex/octal IPv4 obfuscation if parsed by ipaddress)
        parsed_ip = None
        try:
            parsed_ip = ipaddress.ip_address(hostname)
        except ValueError:
            parsed_ip = None

        if parsed_ip is not None:
            if not is_ip_public(hostname):
                raise SsrfError(
                    f"Target IP address {hostname} is in a restricted network range."
                )
        elif hostname.isdigit() or hostname.startswith("0x"):
            # Block integer/hex/octal IPv4 notations like http://2130706433 or 0x7f000001
            raise SsrfError("Numeric or hexadecimal IP hostnames are not permitted.")

    # Validate port range
    try:
        port = parsed.port
    except ValueError as exc:
        raise SsrfError("Invalid port specified in URL.") from exc
    if port is not None and not (1 <= port <= 65535):
        raise SsrfError("URL port must be between 1 and 65535.")

    return url


async def resolve_and_validate_host(
    hostname: str,
    port: int,
    allow_private: bool | None = None,
) -> tuple[list[str], float]:
    """Asynchronously resolves DNS and validates every returned A/AAAA record."""
    allow_priv = settings.ALLOW_PRIVATE_MONITORING_URLS if allow_private is None else allow_private
    loop = asyncio.get_running_loop()
    dns_start = time.perf_counter()
    try:
        infos = await loop.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise SsrfError(f"DNS resolution failed for {hostname}: {exc}") from exc
    dns_ms = round((time.perf_counter() - dns_start) * 1000.0, 2)

    ips: list[str] = []
    for info in infos:
        sockaddr = info[4]
        if not sockaddr:
            continue
        ip_str = str(sockaddr[0])
        if ip_str not in ips:
            ips.append(ip_str)

    if not ips:
        raise SsrfError(f"DNS returned no addresses for {hostname}")

    if not allow_priv:
        for ip_str in ips:
            if not is_ip_public(ip_str):
                raise SsrfError(
                    f"Resolved IP address {ip_str} for {hostname} is in a restricted/private range."
                )

    return ips, dns_ms


async def validate_url_and_dns(
    raw_url: str,
    allow_private: bool | None = None,
) -> ValidatedTarget:
    """Full SSRF validation: syntax check + async DNS resolution + IP policy enforcement."""
    normalized = validate_url_syntax(raw_url)
    parsed = urlparse(normalized)
    hostname = (parsed.hostname or "").strip().lower().rstrip(".")
    port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)

    ips, dns_ms = await resolve_and_validate_host(hostname, port, allow_private=allow_private)
    return ValidatedTarget(
        normalized_url=normalized,
        hostname=hostname,
        port=port,
        resolved_ips=ips,
        dns_time_ms=dns_ms,
    )


def resolve_redirect_url(current_url: str, location: str) -> str:
    """Resolves a relative or absolute Location header and validates SSRF syntax."""
    target = urljoin(current_url, location.strip())
    return validate_url_syntax(target)


class SsrfSafeNetworkBackend(AnyIOBackend):
    """
    Custom httpcore network backend that resolves DNS once, enforces SSRF IP rules on
    every resolved address, and connects directly to the validated IP (preventing DNS rebinding).
    """

    def __init__(self, allow_private: bool | None = None) -> None:
        super().__init__()
        self.allow_private = allow_private

    async def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options=None,
    ) -> AsyncNetworkStream:
        allow_priv = (
            settings.ALLOW_PRIVATE_MONITORING_URLS
            if self.allow_private is None
            else self.allow_private
        )
        try:
            ips, dns_ms = await resolve_and_validate_host(host, port, allow_private=allow_priv)
        except SsrfError as exc:
            raise SsrfConnectError(str(exc)) from exc

        ctx = dns_timing_ctx.get()
        if ctx is not None:
            ctx["dns_time_ms"] = dns_ms
            ctx["resolved_ip"] = ips[0]

        # Connect directly to the validated IP so no second DNS lookup occurs (DNS rebinding safe)
        tcp_start = time.perf_counter()
        stream = await super().connect_tcp(
            host=ips[0],
            port=port,
            timeout=timeout,
            local_address=local_address,
            socket_options=socket_options,
        )
        if ctx is not None:
            ctx["connect_time_ms"] = round((time.perf_counter() - tcp_start) * 1000.0, 2)
        return stream
