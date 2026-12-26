"""Health and availability calculations."""
from datetime import timedelta

from sqlalchemy import case, func, select

from backend.app.database import utcnow
from backend.app.models import Device, MonitoringCheck, MonitoringResult
from backend.app.services.diagnostics import freshness


def device_health(device: Device, failing_check_ids: set[int]) -> str:
    """unhealthy: confirmed failure. degraded: unconfirmed failure. unknown: missing or old data."""
    if not device.is_active:
        return "inactive"
    checks = [c for c in device.checks if c.enabled]
    if any(c.id in failing_check_ids for c in checks):
        return "unhealthy"
    if any(c.last_status == "down" for c in checks):
        return "degraded"
    now = utcnow()
    if not checks or any(c.last_status != "up" or now - c.last_run_at > freshness(c) for c in checks):
        return "unknown"
    return "healthy"


def availability(db, hours: int, device_id: int | None = None) -> float | None:
    """Successful observations / (successful + failed). 'unknown' results are excluded."""
    query = select(func.count(), func.sum(case((MonitoringResult.status == "up", 1), else_=0))).where(
        MonitoringResult.timestamp >= utcnow() - timedelta(hours=hours), MonitoringResult.status != "unknown")
    if device_id:
        query = query.where(MonitoringResult.device_id == device_id)
    total, up = db.execute(query).one()
    return round(100 * up / total, 2) if total else None


def timeseries(db, hours: int, device_id: int | None = None, buckets: int = 48) -> list[dict]:
    end = utcnow()
    start = end - timedelta(hours=hours)
    width = (end - start) / buckets
    query = select(MonitoringResult.timestamp, MonitoringResult.status, MonitoringResult.latency_ms,
                   MonitoringCheck.check_type).join(
        MonitoringCheck, MonitoringCheck.id == MonitoringResult.check_id).where(
        MonitoringResult.timestamp >= start, MonitoringResult.status != "unknown")
    if device_id:
        query = query.where(MonitoringResult.device_id == device_id)
    data = [{"total": 0, "up": 0, "icmp": [], "dns": [], "http": []} for _ in range(buckets)]
    for timestamp, status, latency, kind in db.execute(query):
        slot = data[min(buckets - 1, max(0, int((timestamp - start) / width)))]
        slot["total"] += 1
        slot["up"] += status == "up"
        if status == "up" and latency is not None:
            slot[kind].append(latency)
    mean = lambda values: round(sum(values) / len(values), 2) if values else None
    return [{
        "time": (start + width * index).isoformat(),
        "availability": round(100 * s["up"] / s["total"], 2) if s["total"] else None,
        "icmp": mean(s["icmp"]), "dns": mean(s["dns"]), "http": mean(s["http"]),
    } for index, s in enumerate(data)]
