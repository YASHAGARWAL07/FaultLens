import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from backend.app.api.common import device_out, failing_ids, get_or_404
from backend.app.core.config import get_settings
from backend.app.core.security import admin_access, read_access
from backend.app.database import get_db, utcnow
from backend.app.models import Device, MonitoringCheck
from backend.app.schemas.schemas import CheckCreate, CheckOut, DeviceCreate, DeviceOut, DeviceUpdate
from backend.app.services.diagnostics import refresh_findings
from backend.app.services.monitoring import reset_state, write_lock

router = APIRouter(prefix="/api", tags=["devices"])
log = logging.getLogger("faultlens.audit")


def build_check(device: Device, data: CheckCreate) -> MonitoringCheck:
    settings = get_settings()
    values = data.model_dump()
    values["target"] = values["target"] or device.host  # ICMP defaults to the device itself
    for key in ("interval_seconds", "timeout_seconds", "retries"):
        if values[key] is None:
            values[key] = getattr(settings, f"default_{key}")
    return MonitoringCheck(**values)


def ensure_unique_name(db: Session, name: str, ignore_id: int | None = None):
    other = db.scalar(select(Device).where(Device.name == name))
    if other and other.id != ignore_id:
        raise HTTPException(409, "A device with this name already exists")


@router.get("/devices", response_model=list[DeviceOut], dependencies=[Depends(read_access)])
def list_devices(search: str | None = Query(None, max_length=100), device_type: str | None = None,
                 is_active: bool | None = None, db: Session = Depends(get_db)):
    query = select(Device).order_by(Device.name)
    if search:
        query = query.where(or_(Device.name.icontains(search, autoescape=True),
                                Device.host.icontains(search, autoescape=True)))
    if device_type:
        query = query.where(Device.device_type == device_type)
    if is_active is not None:
        query = query.where(Device.is_active == is_active)
    failing = failing_ids(db)
    return [device_out(d, failing) for d in db.scalars(query)]


@router.post("/devices", response_model=DeviceOut, status_code=201, dependencies=[Depends(admin_access)])
def create_device(data: DeviceCreate, db: Session = Depends(get_db)):
    with write_lock:
        ensure_unique_name(db, data.name)
        device = Device(**data.model_dump(exclude={"authorized", "checks"}))
        device.checks = [build_check(device, c) for c in data.checks]
        db.add(device)
        db.commit()
        log.info("device registered id=%s host=%s", device.id, device.host)
        return device_out(device, set())


@router.get("/devices/{device_id}", response_model=DeviceOut, dependencies=[Depends(read_access)])
def get_device(device_id: int, db: Session = Depends(get_db)):
    return device_out(get_or_404(db, Device, device_id, "Device"), failing_ids(db))


@router.patch("/devices/{device_id}", response_model=DeviceOut, dependencies=[Depends(admin_access)])
def update_device(device_id: int, data: DeviceUpdate, db: Session = Depends(get_db)):
    with write_lock:
        device = get_or_404(db, Device, device_id, "Device")
        changes = data.model_dump(exclude_unset=True, exclude={"authorized"})
        host_changed = "host" in changes and changes["host"] != device.host
        if host_changed and not data.authorized:
            raise HTTPException(422, "Confirm authorization to monitor the new host")
        if "name" in changes:
            ensure_unique_name(db, changes["name"], device.id)
        old_host = device.host
        for key, value in changes.items():
            setattr(device, key, value)
        if host_changed:
            device.authorized_at = utcnow()
        for check in device.checks:
            follows = host_changed and check.check_type == "icmp" and check.target == old_host
            if follows:
                check.target = device.host
            if follows or host_changed or changes.get("is_active") is False:
                reset_state(db, check, "Device configuration changed")
        db.flush()
        refresh_findings(db)
        db.commit()
        log.info("device updated id=%s fields=%s", device.id, sorted(changes))
        return device_out(device, failing_ids(db))


@router.delete("/devices/{device_id}", status_code=204, dependencies=[Depends(admin_access)])
def delete_device(device_id: int, db: Session = Depends(get_db)):
    with write_lock:
        db.delete(get_or_404(db, Device, device_id, "Device"))
        db.flush()
        refresh_findings(db)
        db.commit()
        log.info("device deleted id=%s", device_id)
    return Response(status_code=204)


@router.post("/devices/{device_id}/checks", response_model=CheckOut, status_code=201,
             dependencies=[Depends(admin_access)])
def add_check(device_id: int, data: CheckCreate, db: Session = Depends(get_db)):
    with write_lock:
        device = get_or_404(db, Device, device_id, "Device")
        if len(device.checks) >= 20:
            raise HTTPException(422, "A device can have at most 20 checks")
        check = build_check(device, data)
        device.checks.append(check)
        db.commit()
        return check


@router.put("/checks/{check_id}", response_model=CheckOut, dependencies=[Depends(admin_access)])
def replace_check(check_id: int, data: CheckCreate, db: Session = Depends(get_db)):
    with write_lock:
        check = get_or_404(db, MonitoringCheck, check_id, "Check")
        fresh = build_check(check.device, data)
        if fresh.check_type != check.check_type:
            raise HTTPException(422, "The check type cannot change; delete it and add a new one")
        evidence_changed = any(getattr(fresh, k) != getattr(check, k)
                               for k in ("target", "resolver", "expected_status", "runner"))
        for key in CheckCreate.model_fields:
            setattr(check, key, getattr(fresh, key))
        if evidence_changed or not check.enabled:
            reset_state(db, check, "Check configuration changed")
        db.flush()
        refresh_findings(db)
        db.commit()
        return check


@router.delete("/checks/{check_id}", status_code=204, dependencies=[Depends(admin_access)])
def delete_check(check_id: int, db: Session = Depends(get_db)):
    with write_lock:
        db.delete(get_or_404(db, MonitoringCheck, check_id, "Check"))
        db.flush()
        refresh_findings(db)
        db.commit()
    return Response(status_code=204)
