"""Execute one check specification with retries. Used by the server and remote agents."""
import logging

from agent.checks.base import CheckResult
from agent.checks.dns import check_dns
from agent.checks.http import check_http
from agent.checks.icmp import check_icmp

log = logging.getLogger("faultlens.collector")


async def _once(spec: dict) -> CheckResult:
    kind, timeout = spec["check_type"], float(spec["timeout_seconds"])
    if kind == "icmp":
        return await check_icmp(spec["target"], timeout)
    if kind == "dns":
        return await check_dns(spec["target"], spec.get("resolver"), timeout)
    if kind == "http":
        return await check_http(spec["target"], timeout, spec.get("resolver"), spec.get("expected_status"))
    return CheckResult("unknown", error_code="unsupported", error_message=f"Unsupported check {kind}")


async def run_check(spec: dict) -> CheckResult:
    attempts = 1 + int(spec.get("retries", 0))
    for attempt in range(1, attempts + 1):
        try:
            result = await _once(spec)
        except Exception as exc:  # a broken probe must not be reported as a broken target
            log.exception("probe crashed")
            result = CheckResult("unknown", error_code="probe_error", error_message=type(exc).__name__)
        if result.status != "down":
            break
    result.error_message = result.error_message and result.error_message[:500]
    result.details = {**result.details, "attempts": attempt}
    return result
