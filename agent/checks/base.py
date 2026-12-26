"""Shared probe types and target-safety rules."""
import asyncio
import ipaddress
import re
import socket
from dataclasses import dataclass, field

HOSTNAME_RE = re.compile(
    r"^(?=.{1,253}$)[A-Za-z0-9_]([A-Za-z0-9_-]{0,61}[A-Za-z0-9_])?"
    r"(\.[A-Za-z0-9_]([A-Za-z0-9_-]{0,61}[A-Za-z0-9_])?)*\.?$"
)


@dataclass
class CheckResult:
    status: str  # "up" | "down" | "unknown" (unknown = the check itself could not run)
    latency_ms: float | None = None
    error_code: str | None = None
    error_message: str | None = None
    details: dict = field(default_factory=dict)


def as_ip(value: str):
    try:
        return ipaddress.ip_address(value)
    except ValueError:
        return None


def is_forbidden_ip(value: str) -> bool:
    """Addresses that are never legitimate monitoring targets (includes cloud metadata)."""
    ip = as_ip(value.split("%")[0])
    if ip is None:
        return False
    ip = getattr(ip, "ipv4_mapped", None) or ip
    return ip.is_multicast or ip.is_unspecified or ip.is_link_local or str(ip) == "255.255.255.255"


def validate_host(value: str) -> str:
    """Accept one IP address or hostname; reject ranges, flags and forbidden addresses."""
    value = value.strip()
    if as_ip(value) is None:
        # All-numeric dotted strings that are not valid IPs are typos, not hostnames.
        if not HOSTNAME_RE.match(value) or re.fullmatch(r"[0-9.]+", value):
            raise ValueError("Enter a single valid IP address or hostname")
    elif is_forbidden_ip(value):
        raise ValueError("Multicast, broadcast, unspecified and link-local addresses are not allowed")
    return value


def parse_resolver(value: str) -> tuple[str, int]:
    """'ip', 'ip:port' or '[ipv6]:port' -> (ip, port)."""
    value = value.strip()
    host, port = value, 53
    if value.startswith("["):
        host, _, rest = value[1:].partition("]")
        if rest:
            port = int(rest.removeprefix(":"))
    elif value.count(":") == 1:
        host, raw = value.split(":")
        port = int(raw)
    if as_ip(host) is None or not 0 < port < 65536 or is_forbidden_ip(host):
        raise ValueError("Resolver must be an allowed IP address, optionally followed by :port")
    return host, port


async def system_resolve(name: str, timeout: float) -> list[str]:
    loop = asyncio.get_running_loop()
    infos = await asyncio.wait_for(
        loop.getaddrinfo(name, None, type=socket.SOCK_STREAM), timeout
    )
    return list(dict.fromkeys(info[4][0] for info in infos))
