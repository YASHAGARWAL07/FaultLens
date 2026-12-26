"""ICMP echo using the operating system's ping (no root privileges needed)."""
import asyncio
import re
import shutil
import sys

from agent.checks.base import CheckResult, as_ip, is_forbidden_ip
from agent.checks.dns import ResolutionError, resolve

TIME_RE = re.compile(r"time[=<]\s*([0-9.]+)\s*ms")


def ping_command(ip: str, timeout: float) -> list[str] | None:
    ipv6 = ":" in ip
    if sys.platform == "darwin":
        if ipv6:
            binary = shutil.which("ping6")  # macOS ping6 has no per-reply timeout flag
            return [binary, "-n", "-c", "1", ip] if binary else None
        binary, wait = shutil.which("ping"), str(int(timeout * 1000))  # milliseconds
    else:
        binary, wait = shutil.which("ping"), str(max(1, round(timeout)))  # seconds
    return [binary, "-n", "-c", "1", "-W", wait, ip] if binary else None


async def check_icmp(host: str, timeout: float) -> CheckResult:
    try:
        ip = host if as_ip(host) else (await resolve(host, None, timeout))[0]
    except ResolutionError as exc:
        return CheckResult("down", None, "dns_resolution_failed", str(exc), {"dns_error": exc.code})
    details = {"address": ip}
    if is_forbidden_ip(ip):
        return CheckResult("unknown", None, "blocked_target", "Target address is not allowed", details)
    command = ping_command(ip, timeout)
    if command is None:
        return CheckResult("unknown", None, "ping_unavailable", "No ping program found", details)
    process = await asyncio.create_subprocess_exec(
        *command, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    try:
        stdout, stderr = await asyncio.wait_for(process.communicate(), timeout + 1)
    except (TimeoutError, asyncio.TimeoutError):
        process.kill()
        await process.wait()
        return CheckResult("down", None, "timeout", f"No echo reply within {timeout:g}s", details)
    output, errors = stdout.decode(errors="replace"), stderr.decode(errors="replace").strip()
    if process.returncode == 0:
        match = TIME_RE.search(output)
        return CheckResult("up", float(match.group(1)) if match else None, details=details)
    lowered = (output + errors).lower()
    if "not permitted" in lowered or "permission denied" in lowered:
        return CheckResult("unknown", None, "permission_denied", errors or "ping not permitted", details)
    if "unreachable" in lowered or "no route" in lowered:
        return CheckResult("down", None, "unreachable", "Destination or network unreachable", details)
    return CheckResult("down", None, "timeout", f"No echo reply within {timeout:g}s", details)
