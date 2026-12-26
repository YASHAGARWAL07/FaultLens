from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.api.common import (device_out, failing_ids, get_or_404, incidents_out, results_out)
from backend.app.core.security import (admin_access, agent_access, current_role, limit_manual_runs,
                                       read_access)
from backend.app.database import get_db, utcnow
from backend.app.models import Device, DiagnosticFinding, Incident, MonitoringCheck, MonitoringResult
from backend.app.schemas.schemas import IncidentOut, ResultOut, TelemetryIn
from backend.app.services import stats
from backend.app.services.monitoring import execute, persist, spec
from agent.checks.base import CheckResult

router = APIRouter(prefix="/api")
Hours = Query(24, ge=1, le=720)


@router.get("/session", tags=["auth"])
def session(role: str = Depends(current_role)):
    return {"role": role}


def local_ids(db: Session, *conditions) -> list[int]:
    return list(db.scalars(select(MonitoringCheck.id).join(Device).where(
        MonitoringCheck.enabled, Device.is_active, MonitoringCheck.runner == "local", *conditions)))


async def run_and_report(db: Session, ids: list[int]) -> list[ResultOut]:
    if not ids:
        raise HTTPException(409, "No enabled local checks on an active device to run")
    result_ids = await execute(ids)
    db.expire_all()
    return results_out(db, select(MonitoringResult).where(MonitoringResult.id.in_(result_ids)))


manual = [Depends(admin_access), Depends(limit_manual_runs)]


@router.post("/monitoring/run", response_model=list[ResultOut], dependencies=manual, tags=["monitoring"])
async def run_all(db: Session = Depends(get_db)):
    return await run_and_report(db, local_ids(db))


@router.post("/devices/{device_id}/run", response_model=list[ResultOut], dependencies=manual, tags=["monitoring"])
async def run_device(device_id: int, db: Session = Depends(get_db)):
    get_or_404(db, Device, device_id, "Device")
    return await run_and_report(db, local_ids(db, Device.id == device_id))


@router.post("/checks/{check_id}/run", response_model=list[ResultOut], dependencies=manual, tags=["monitoring"])
async def run_one(check_id: int, db: Session = Depends(get_db)):
    get_or_404(db, MonitoringCheck, check_id, "Check")
    return await run_and_report(db, local_ids(db, MonitoringCheck.id == check_id))


@router.get("/results", response_model=list[ResultOut], dependencies=[Depends(read_access)], tags=["monitoring"])
def results(device_id: int | None = None, check_id: int | None = None, check_type: str | None = None,
            status: str | None = None, hours: int = Hours, limit: int = Query(100, ge=1, le=1000),
            db: Session = Depends(get_db)):
    query = select(MonitoringResult).where(MonitoringResult.timestamp >= utcnow() - timedelta(hours=hours))
    if device_id:
        query = query.where(MonitoringResult.device_id == device_id)
    if check_id:
        query = query.where(MonitoringResult.check_id == check_id)
    if status:
        query = query.where(MonitoringResult.status == status)
    if check_type:
        query = query.where(MonitoringResult.check_id.in_(
            select(MonitoringCheck.id).where(MonitoringCheck.check_type == check_type)))
    return results_out(db, query.order_by(MonitoringResult.timestamp.desc()).limit(limit))


@router.get("/metrics", dependencies=[Depends(read_access)], tags=["monitoring"])
def metrics(device_id: int | None = None, hours: int = Hours, db: Session = Depends(get_db)):
    return {"availability": stats.availability(db, hours, device_id),
            "series": stats.timeseries(db, hours, device_id)}


@router.get("/dashboard", dependencies=[Depends(read_access)], tags=["dashboard"])
def dashboard(hours: int = Hours, db: Session = Depends(get_db)):
    failing = failing_ids(db)
    devices = [device_out(d, failing) for d in db.scalars(select(Device))]
    health = {key: sum(d.health == key for d in devices)
              for key in ("healthy", "unhealthy", "degraded", "unknown", "inactive")}
    count = lambda model, *where: db.scalar(select(func.count()).select_from(model).where(*where))
    return {
        "total_devices": len(devices), "health": health,
        "active_incidents": count(Incident, Incident.status == "open"),
        "active_findings": count(DiagnosticFinding, DiagnosticFinding.status == "active"),
        "availability": stats.availability(db, hours), "series": stats.timeseries(db, hours),
        "recent": results_out(db, select(MonitoringResult).order_by(MonitoringResult.timestamp.desc()).limit(10)),
    }


@router.get("/incidents", response_model=list[IncidentOut], dependencies=[Depends(read_access)], tags=["incidents"])
def incidents(status: str | None = None, device_id: int | None = None,
              limit: int = Query(200, ge=1, le=1000), db: Session = Depends(get_db)):
    query = select(Incident)
    if status:
        query = query.where(Incident.status == status)
    if device_id:
        query = query.where(Incident.device_id == device_id)
    return incidents_out(db, query.order_by(Incident.status, Incident.started_at.desc()).limit(limit))


@router.get("/incidents/{incident_id}", dependencies=[Depends(read_access)], tags=["incidents"])
def incident(incident_id: int, db: Session = Depends(get_db)):
    row = get_or_404(db, Incident, incident_id, "Incident")
    events = select(MonitoringResult).where(
        MonitoringResult.check_id == row.check_id, MonitoringResult.timestamp >= row.started_at)
    if row.resolved_at:
        events = events.where(MonitoringResult.timestamp <= row.resolved_at)
    return {"incident": incidents_out(db, select(Incident).where(Incident.id == incident_id))[0],
            "events": results_out(db, events.order_by(MonitoringResult.timestamp.desc()).limit(100))}


@router.get("/agent/checks", dependencies=[Depends(agent_access)], tags=["agent"])
def agent_checks(db: Session = Depends(get_db)):
    return [spec(c) for c in db.scalars(select(MonitoringCheck).join(Device).where(
        MonitoringCheck.enabled, Device.is_active, MonitoringCheck.runner == "agent"))]


@router.post("/telemetry", status_code=202, dependencies=[Depends(agent_access)], tags=["agent"])
def telemetry(data: TelemetryIn, db: Session = Depends(get_db)):
    outcomes, seen = [], set()
    for item in data.results:
        check = db.get(MonitoringCheck, item.check_id)
        key = (item.check_id, item.timestamp)
        duplicate = key in seen or db.scalar(select(MonitoringResult.id).where(
            MonitoringResult.check_id == item.check_id, MonitoringResult.timestamp == item.timestamp))
        if not check or check.runner != "agent" or duplicate:
            continue
        seen.add(key)
        result = CheckResult(item.status, item.latency_ms, item.error_code, item.error_message, item.details)
        outcomes.append((item.check_id, None, result, item.timestamp))
    stored = persist(sorted(outcomes, key=lambda o: o[3])) if outcomes else []
    return {"accepted": len(stored), "rejected": len(data.results) - len(stored)}
