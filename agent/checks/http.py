"""HTTP/HTTPS availability check.

The name is resolved first (so DNS failures are classified separately), then the
connection is pinned to the vetted IP address. Redirects are never followed.
"""
import ssl
import time
from urllib.parse import urlsplit

import httpx

from agent.checks.base import CheckResult, as_ip, is_forbidden_ip
from agent.checks.dns import ResolutionError, resolve


def validate_url(url: str) -> str:
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError("URL must start with http:// or https:// and include a host")
    if parts.username or parts.password:
        raise ValueError("Credentials are not allowed in URLs")
    if is_forbidden_ip(parts.hostname):
        raise ValueError("That address is not allowed")
    _ = parts.port  # raises ValueError when out of range
    return url.strip()


def _classify(exc: Exception) -> tuple[str, str]:
    text = str(exc) or type(exc).__name__
    cause: BaseException | None = exc
    while cause is not None:
        if isinstance(cause, ssl.SSLError):
            return "tls_error", text
        if isinstance(cause, ConnectionRefusedError):
            return "connection_refused", "Connection refused"
        cause = cause.__cause__ or cause.__context__
    if "CERTIFICATE" in text.upper() or "SSL" in text.upper():
        return "tls_error", text
    if "refused" in text.lower() or "all connection attempts failed" in text.lower():
        return "connection_refused", "Connection refused or could not be established"
    if isinstance(exc, httpx.ConnectTimeout):
        return "connect_timeout", "Timed out while connecting"
    if isinstance(exc, httpx.TimeoutException):
        return "read_timeout", "Connected, but the response timed out"
    return "connection_error", text


async def check_http(url: str, timeout: float, resolver: str | None = None,
                     expected_status: int | None = None) -> CheckResult:
    parts = urlsplit(url)
    host = parts.hostname or ""
    details: dict = {"url": url, "uses_hostname": as_ip(host) is None, "resolver": resolver or "system"}
    started = time.perf_counter()
    try:
        addresses = await resolve(host, resolver, timeout)
    except ResolutionError as exc:
        details["dns_error"] = exc.code
        return CheckResult("down", None, "dns_resolution_failed", str(exc), details)

    error: tuple[str, str] = ("connection_error", "No usable address")
    for ip in addresses[:4]:
        if is_forbidden_ip(ip):
            return CheckResult("unknown", None, "blocked_target", "Name resolves to a disallowed address", details)
        netloc = f"[{ip}]" if ":" in ip else ip
        if parts.port:
            netloc += f":{parts.port}"
        headers = {"Host": parts.netloc, "User-Agent": "FaultLens/1.0"}
        try:
            async with httpx.AsyncClient(timeout=timeout, follow_redirects=False, trust_env=False) as client:
                request = client.build_request(
                    "GET", parts._replace(netloc=netloc).geturl(), headers=headers,
                    extensions={"sni_hostname": host},
                )
                response = await client.send(request, stream=True)  # status only; body not downloaded
                await response.aclose()
        except (httpx.HTTPError, OSError, ssl.SSLError) as exc:
            error = _classify(exc)
            details["address"] = ip
            continue
        latency = round((time.perf_counter() - started) * 1000, 2)
        details.update(address=ip, status_code=response.status_code)
        ok = (response.status_code == expected_status) if expected_status else response.status_code < 400
        if ok:
            return CheckResult("up", latency, details=details)
        return CheckResult("down", latency, "unexpected_status", f"HTTP {response.status_code}", details)
    return CheckResult("down", None, error[0], error[1], details)
