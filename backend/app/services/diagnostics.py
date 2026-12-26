"""Bridge between stored monitoring state and the pure rule engine."""
from datetime import timedelta

from sqlalchemy import select

from backend.app.database import utcnow
from backend.app.engine.rules import Observation, diagnose
from backend.app.models import (Device, DeviceDependency, DiagnosticFinding, Incident,
                                MonitoringCheck, MonitoringResult)


def observations(db) -> list[Observation]:
    now = utcnow()
    open_incidents = {i.check_id: i for i in db.scalars(select(Incident).where(Incident.status == "open"))}
    items = []
    checks = db.scalars(select(MonitoringCheck).join(Device).where(MonitoringCheck.enabled, Device.is_active))
    for check in checks:
        incident = open_incidents.get(check.id)
        # A failure stays evidence until a success is observed; a success expires.
        stale = not check.last_run_at or now - check.last_run_at > freshness(check)
        if not incident and (check.last_status != "up" or stale):
            continue
        result = db.scalar(select(MonitoringResult).where(
            MonitoringResult.check_id == check.id,
            MonitoringResult.status == ("down" if incident else "up"),
        ).order_by(MonitoringResult.timestamp.desc()).limit(1))
        if not result:
            continue
        details = result.details or {}
        items.append(Observation(
            check_id=check.id, device_id=check.device_id, device_name=check.device.name,
            device_type=check.device.device_type, host=check.device.host, check_type=check.check_type,
            target=check.target, resolver=check.resolver, state="failed" if incident else "ok",
            observed_at=result.timestamp, error_code=result.error_code, error_message=result.error_message,
            dns_error=details.get("dns_error"), uses_hostname=bool(details.get("uses_hostname")),
            failing_since=incident.started_at if incident else None, stale=stale,
            incident_id=incident.id if incident else None))
    return items


def freshness(check: MonitoringCheck) -> timedelta:
    return timedelta(seconds=max(check.interval_seconds * 3, 300))


def refresh_findings(db) -> None:
    """Upsert active findings; clear those whose evidence has disappeared."""
    db.flush()
    edges = [(d.device_id, d.depends_on_id) for d in db.scalars(select(DeviceDependency))]
    active = {f.fingerprint: f for f in
              db.scalars(select(DiagnosticFinding).where(DiagnosticFinding.status == "active"))}
    now = utcnow()
    for finding in diagnose(observations(db), edges):
        body = {
            "reasoning": finding.reasoning, "supporting": finding.supporting,
            "contradicting": finding.contradicting, "missing": finding.missing,
            "recommendations": finding.recommendations,
            "affected_devices": [{"id": i, "name": n} for i, n in
                                 sorted({(o.device_id, o.device_name) for o in finding.failures})],
            "incident_ids": sorted(o.incident_id for o in finding.failures if o.incident_id),
        }
        row = active.pop(finding.fingerprint, None)
        if row is None:
            row = DiagnosticFinding(fingerprint=finding.fingerprint, rule_id=finding.rule_id, first_seen_at=now)
            db.add(row)
        row.title, row.device_id = finding.title[:300], finding.device_id
        row.confidence, row.body, row.last_seen_at = finding.confidence, body, now
    for row in active.values():
        row.status, row.cleared_at = "cleared", now
    db.flush()
