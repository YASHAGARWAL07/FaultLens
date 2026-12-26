import networkx as nx
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.common import device_out, failing_ids, get_or_404
from backend.app.core.security import admin_access, read_access
from backend.app.database import get_db
from backend.app.models import Device, DeviceDependency, DiagnosticFinding
from backend.app.schemas.schemas import DependencyIn, FindingOut
from backend.app.services.diagnostics import refresh_findings
from backend.app.services.monitoring import write_lock

router = APIRouter(prefix="/api")


@router.get("/diagnostics", response_model=list[FindingOut], dependencies=[Depends(read_access)],
            tags=["diagnostics"])
def findings(status: str | None = None, limit: int = Query(100, ge=1, le=500), db: Session = Depends(get_db)):
    query = select(DiagnosticFinding)
    if status:
        query = query.where(DiagnosticFinding.status == status)
    return list(db.scalars(query.order_by(
        DiagnosticFinding.status, DiagnosticFinding.last_seen_at.desc()).limit(limit)))


@router.get("/diagnostics/{finding_id}", response_model=FindingOut, dependencies=[Depends(read_access)],
            tags=["diagnostics"])
def finding(finding_id: int, db: Session = Depends(get_db)):
    return get_or_404(db, DiagnosticFinding, finding_id, "Finding")


@router.post("/diagnostics/run", response_model=list[FindingOut], dependencies=[Depends(admin_access)],
             tags=["diagnostics"])
def run_diagnostics(db: Session = Depends(get_db)):
    """Re-evaluate stored evidence. Sends no network traffic."""
    with write_lock:
        refresh_findings(db)
        db.commit()
    return findings("active", 100, db)


@router.get("/topology", dependencies=[Depends(read_access)], tags=["topology"])
def topology(db: Session = Depends(get_db)):
    failing = failing_ids(db)
    nodes = [device_out(d, failing).model_dump(include={"id", "name", "host", "device_type", "health"})
             for d in db.scalars(select(Device).order_by(Device.id))]
    edges = [{"device_id": e.device_id, "depends_on_id": e.depends_on_id, "source": "configured"}
             for e in db.scalars(select(DeviceDependency))]
    return {"nodes": nodes, "edges": edges}


@router.post("/dependencies", status_code=201, dependencies=[Depends(admin_access)], tags=["topology"])
def add_dependency(data: DependencyIn, db: Session = Depends(get_db)):
    with write_lock:
        get_or_404(db, Device, data.device_id, "Device")
        get_or_404(db, Device, data.depends_on_id, "Device")
        if data.device_id == data.depends_on_id:
            raise HTTPException(422, "A device cannot depend on itself")
        if db.get(DeviceDependency, (data.device_id, data.depends_on_id)):
            raise HTTPException(409, "That dependency already exists")
        graph = nx.DiGraph((e.device_id, e.depends_on_id) for e in db.scalars(select(DeviceDependency)))
        graph.add_edge(data.device_id, data.depends_on_id)
        if not nx.is_directed_acyclic_graph(graph):
            raise HTTPException(422, "That dependency would create a cycle")
        db.add(DeviceDependency(**data.model_dump()))
        db.flush()
        refresh_findings(db)
        db.commit()
    return data


@router.delete("/dependencies/{device_id}/{depends_on_id}", status_code=204,
               dependencies=[Depends(admin_access)], tags=["topology"])
def remove_dependency(device_id: int, depends_on_id: int, db: Session = Depends(get_db)):
    with write_lock:
        db.delete(get_or_404(db, DeviceDependency, (device_id, depends_on_id), "Dependency"))
        db.flush()
        refresh_findings(db)
        db.commit()
    return Response(status_code=204)
