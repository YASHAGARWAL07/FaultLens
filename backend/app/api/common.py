from fastapi import HTTPException
from sqlalchemy import select

from backend.app.models import Device, Incident, MonitoringCheck, MonitoringResult
from backend.app.schemas.schemas import DeviceOut, IncidentOut, ResultOut
from backend.app.services.stats import device_health


def get_or_404(db, model, key, label: str):
    row = db.get(model, key)
    if not row:
        raise HTTPException(404, f"{label} not found")
    return row


def failing_ids(db) -> set[int]:
    return set(db.scalars(select(Incident.check_id).where(Incident.status == "open")))


def device_out(device: Device, failing: set[int]) -> DeviceOut:
    out = DeviceOut.model_validate(device)
    out.health = device_health(device, failing)
    return out


def results_out(db, query) -> list[ResultOut]:
    rows = db.execute(query.add_columns(MonitoringCheck.check_type, MonitoringCheck.target, Device.name)
                      .join(MonitoringCheck, MonitoringCheck.id == MonitoringResult.check_id)
                      .join(Device, Device.id == MonitoringResult.device_id))
    output = []
    for result, check_type, target, name in rows:
        item = ResultOut.model_validate(result)
        item.check_type, item.target, item.device_name = check_type, target, name
        output.append(item)
    return output


def incidents_out(db, query) -> list[IncidentOut]:
    output = []
    for incident, name in db.execute(query.add_columns(Device.name).join(Device, Device.id == Incident.device_id)):
        item = IncidentOut.model_validate(incident)
        item.device_name = name
        output.append(item)
    return output
