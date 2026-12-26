"""DNS resolution check, via the system resolver or one explicit resolver."""
import asyncio
import socket
import time

import dns.asyncresolver
import dns.exception
import dns.resolver

from agent.checks.base import CheckResult, as_ip, parse_resolver, system_resolve


class ResolutionError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


async def resolve(name: str, resolver: str | None, timeout: float) -> list[str]:
    """Resolve a name, raising ResolutionError with a classified code."""
    if as_ip(name):
        return [name]
    try:
        if not resolver:
            return await system_resolve(name, timeout)
        host, port = parse_resolver(resolver)
        client = dns.asyncresolver.Resolver(configure=False)
        client.nameservers, client.port = [host], port
        client.timeout = client.lifetime = timeout
        try:
            answer = await client.resolve(name, "A", search=False)
        except dns.resolver.NoAnswer:
            answer = await client.resolve(name, "AAAA", search=False)
        return [record.address for record in answer]
    except (TimeoutError, asyncio.TimeoutError, dns.exception.Timeout):
        raise ResolutionError("timeout", f"No DNS answer within {timeout:g}s")
    except dns.resolver.NXDOMAIN:
        raise ResolutionError("nxdomain", f"The resolver says {name} does not exist")
    except dns.resolver.NoAnswer:
        raise ResolutionError("no_answer", f"{name} has no A or AAAA record")
    except dns.resolver.NoNameservers as exc:
        text = str(exc)
        if "REFUSED" in text or "Connection refused" in text:
            raise ResolutionError("refused", "The resolver refused the query")
        raise ResolutionError("servfail", "The resolver returned a server failure")
    except socket.gaierror as exc:
        if exc.errno == socket.EAI_AGAIN:
            raise ResolutionError("temporary_failure", "System resolver temporary failure")
        if exc.errno in (socket.EAI_NONAME, getattr(socket, "EAI_NODATA", -5)):
            # getaddrinfo cannot reliably distinguish a missing record from a broken resolver.
            raise ResolutionError("name_not_resolved", f"System resolver could not resolve {name}")
        raise ResolutionError("resolution_failed", str(exc))
    except ConnectionRefusedError:
        raise ResolutionError("refused", "Connection to the resolver was refused")
    except (OSError, dns.exception.DNSException, ValueError) as exc:
        raise ResolutionError("resolution_failed", str(exc) or type(exc).__name__)


async def check_dns(name: str, resolver: str | None, timeout: float) -> CheckResult:
    details = {"query": name, "resolver": resolver or "system"}
    started = time.perf_counter()
    try:
        addresses = await resolve(name, resolver, timeout)
    except ResolutionError as exc:
        return CheckResult("down", None, exc.code, str(exc), details)
    latency = (time.perf_counter() - started) * 1000
    return CheckResult("up", round(latency, 2), details={**details, "addresses": addresses})
