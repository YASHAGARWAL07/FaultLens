"""Run checks, store results, maintain incidents."""
import asyncio
import logging
import threading
from datetime import datetime, timedelta

from sqlalchemy import delete, select

from agent.checks.base import CheckResult
from agent.collectors.runner import run_check
from backend.app.core.config import get_settings
from backend.app.database import SessionLocal, utcnow
from backend.app.models import Device, Incident, MonitoringCheck, MonitoringResult
from backend.app.services.diagnostics import refresh_findings

log = logging.getLogger("faultlens.monitoring")
write_lock = threading.Lock()  # serialises state updates from scheduler, API and telemetry
_running: set[int] = set()


def spec(check: MonitoringCheck) -> dict:
    return {key: getattr(check, key) for key in (
        "id", "check_type", "target", "resolver", "expected_status",
        "timeout_seconds", "retries", "interval_seconds")}


def severity_for(device_type: str, check_type: str) -> str:
    if device_type in ("gateway", "router", "dns_server", "firewall", "switch"):
        return "critical"
    return "high" if check_type in ("http", "dns") else "medium"


def open_incident(db, check_id: int) -> Incident | None:
    return db.scalar(select(Incident).where(Incident.check_id == check_id, Incident.status == "open"))


def close_incident(db, check_id: int, reason: str, when: datetime | None = None) -> None:
    incident = open_incident(db, check_id)
    if incident:
        incident.status, incident.resolution = "resolved", reason
        incident.resolved_at = when or utcnow()


def reset_state(db, check: MonitoringCheck, reason: str) -> None:
    """Configuration changed or monitoring stopped: old evidence no longer applies."""
    close_incident(db, check.id, reason)
    check.last_status = check.last_run_at = check.first_failure_at = None
    check.consecutive_failures = check.consecutive_successes = 0


def apply_result(db, check: MonitoringCheck, result: CheckResult, timestamp: datetime) -> MonitoringResult:
    settings = get_settings()
    row = MonitoringResult(
        check_id=check.id, device_id=check.device_id, timestamp=timestamp, status=result.status,
        latency_ms=result.latency_ms, error_code=result.error_code,
        error_message=result.error_message, details=result.details)
    db.add(row)
    if check.last_run_at and timestamp <= check.last_run_at:
        return row  # late telemetry: keep for history, do not rewind live state
    check.last_run_at, check.last_status = timestamp, result.status
    if result.status == "unknown":
        return row  # the probe could not run: no evidence either way
    incident = open_incident(db, check.id)
    if result.status == "down":
        check.consecutive_successes = 0
        check.consecutive_failures += 1
        check.first_failure_at = check.first_failure_at or timestamp
        if incident:
            incident.failure_count += 1
            incident.last_failure_at = timestamp
        elif check.consecutive_failures >= settings.failure_threshold:
            db.add(Incident(
                device_id=check.device_id, check_id=check.id,
                title=f"{check.check_type.upper()} check failing for {check.target} on {check.device.name}"[:300],
                severity=severity_for(check.device.device_type, check.check_type),
                started_at=check.first_failure_at, last_failure_at=timestamp,
                failure_count=check.consecutive_failures))
    else:
        check.consecutive_failures, check.first_failure_at = 0, None
        check.consecutive_successes += 1
        if incident and check.consecutive_successes >= settings.recovery_threshold:
            close_incident(db, check.id, "Check recovered", timestamp)
    db.flush()
    return row


def persist(outcomes: list[tuple[int, dict | None, CheckResult, datetime]]) -> list[int]:
    """Store (check_id, spec-that-was-run, result, time) tuples, then re-diagnose."""
    with write_lock, SessionLocal() as db:
        rows = []
        for check_id, ran, result, timestamp in outcomes:
            check = db.get(MonitoringCheck, check_id)
            # Skip results for checks deleted, disabled or edited while the probe was in flight.
            if not check or not check.enabled or not check.device.is_active:
                continue
            if ran and any(ran[k] != getattr(check, k) for k in ("target", "resolver", "expected_status")):
                continue
            rows.append(apply_result(db, check, result, timestamp))
            db.flush()
        refresh_findings(db)
        db.commit()
        return [row.id for row in rows]


async def execute(check_ids: list[int]) -> list[int]:
    with SessionLocal() as db:
        specs = [spec(c) for c in db.scalars(select(MonitoringCheck).where(MonitoringCheck.id.in_(check_ids)))
                 if c.id not in _running]
    _running.update(s["id"] for s in specs)
    gate = asyncio.Semaphore(20)

    async def one(item):
        async with gate:
            result = await run_check(item)
            return item["id"], item, result, utcnow()

    try:
        outcomes = await asyncio.gather(*(one(s) for s in specs))
        return await asyncio.to_thread(persist, outcomes) if outcomes else []
    finally:
        _running.difference_update(s["id"] for s in specs)


def due_check_ids() -> list[int]:
    now = utcnow()
    with SessionLocal() as db:
        checks = db.scalars(select(MonitoringCheck).join(Device).where(
            MonitoringCheck.enabled, Device.is_active, MonitoringCheck.runner == "local"))
        return [c.id for c in checks
                if not c.last_run_at or now - c.last_run_at >= timedelta(seconds=c.interval_seconds)]


def purge_old_results() -> None:
    cutoff = utcnow() - timedelta(days=get_settings().retention_days)
    with write_lock, SessionLocal() as db:
        db.execute(delete(MonitoringResult).where(MonitoringResult.timestamp < cutoff))
        db.commit()


async def scheduler() -> None:
    ticks = 0
    while True:
        try:
            if ticks % 1800 == 0:
                await asyncio.to_thread(purge_old_results)
            ids = due_check_ids()
            if ids:
                await execute(ids)
        except Exception:
            log.exception("scheduler cycle failed")
        ticks += 1
        await asyncio.sleep(2)
