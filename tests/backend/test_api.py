from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from backend.app.database import SessionLocal
from backend.app.models import Incident, MonitoringCheck, MonitoringResult
from tests.conftest import ADMIN, AGENT, VIEWER


def make(client, **overrides):
    body = {"name": "srv", "host": "127.0.0.1", "device_type": "server", "authorized": True, **overrides}
    return client.post("/api/devices", json=body, headers=ADMIN)


def test_original_endpoints_unchanged(client):
    assert client.get("/").json() == {"message": "Welcome to FaultLens", "status": "running"}
    assert client.get("/health").json() == {"status": "healthy", "service": "FaultLens API"}
    assert client.get("/health/ready").json()["database"] == "ok"


def test_authentication_and_roles(client):
    assert client.get("/api/devices").status_code == 401
    assert client.get("/api/devices", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert client.get("/api/devices", headers=VIEWER).status_code == 200
    assert client.get("/api/devices", headers=AGENT).status_code == 403
    assert client.post("/api/monitoring/run", headers=VIEWER).status_code == 403
    assert client.get("/api/session", headers=VIEWER).json() == {"role": "viewer"}


def test_failed_logins_are_rate_limited(client):
    for _ in range(10):
        client.get("/api/session", headers={"Authorization": "Bearer nope"})
    assert client.get("/api/session", headers=ADMIN).status_code == 429


def test_device_crud_and_search(client):
    created = make(client, checks=[{"check_type": "icmp"}])
    assert created.status_code == 201
    device = created.json()
    assert device["health"] == "unknown" and device["checks"][0]["target"] == "127.0.0.1"
    assert make(client).status_code == 409  # duplicate name
    url = f"/api/devices/{device['id']}"
    assert client.patch(url, json={"name": "renamed"}, headers=ADMIN).json()["name"] == "renamed"
    assert len(client.get("/api/devices?search=renam", headers=ADMIN).json()) == 1
    assert client.get("/api/devices?search=%25", headers=ADMIN).json() == []
    assert client.get("/api/devices?is_active=false", headers=ADMIN).json() == []
    assert client.patch(url, json={"host": "10.0.0.9"}, headers=ADMIN).status_code == 422
    moved = client.patch(url, json={"host": "10.0.0.9", "authorized": True}, headers=ADMIN).json()
    assert moved["checks"][0]["target"] == "10.0.0.9"
    assert client.delete(url, headers=ADMIN).status_code == 204
    assert client.get(url, headers=ADMIN).status_code == 404
    with SessionLocal() as db:
        assert db.scalar(select(MonitoringCheck)) is None  # cascade


def test_unsafe_or_invalid_targets_are_rejected(client):
    for host in ["169.254.169.254", "224.0.0.1", "0.0.0.0", "-c 100", "10.0.0.0/24", "999.1.1.1", "a b"]:
        assert make(client, host=host).status_code == 422, host
    assert make(client, authorized=False).status_code == 422
    for check in [{"check_type": "http", "target": "file:///etc/passwd"},
                  {"check_type": "http", "target": "http://user:pw@example.test/"},
                  {"check_type": "http", "target": "http://169.254.169.254/"},
                  {"check_type": "dns"},
                  {"check_type": "dns", "target": "a.test", "resolver": "not-an-ip"},
                  {"check_type": "icmp", "interval_seconds": 1}]:
        assert make(client, checks=[check]).status_code == 422, check


def test_dependency_cycles_are_refused(client):
    a, b = make(client, name="a").json()["id"], make(client, name="b").json()["id"]
    add = lambda x, y: client.post("/api/dependencies", json={"device_id": x, "depends_on_id": y}, headers=ADMIN)
    assert add(b, a).status_code == 201
    assert add(a, b).status_code == 422
    assert add(a, a).status_code == 422
    assert add(b, a).status_code == 409
    assert client.get("/api/topology", headers=ADMIN).json()["edges"][0]["source"] == "configured"
    assert client.delete(f"/api/dependencies/{b}/{a}", headers=ADMIN).status_code == 204


def test_agent_telemetry_is_validated_stored_and_deduplicated(client):
    device = make(client, checks=[{"check_type": "icmp", "runner": "agent"}]).json()
    check_id = device["checks"][0]["id"]
    assert client.get("/api/agent/checks", headers=AGENT).json()[0]["id"] == check_id
    assert client.post(f"/api/checks/{check_id}/run", headers=ADMIN).status_code == 409
    now = datetime.now(timezone.utc)
    items = [{"check_id": check_id, "timestamp": (now - timedelta(seconds=s)).isoformat(),
              "status": "down", "error_code": "timeout"} for s in (20, 10)]
    send = lambda results: client.post("/api/telemetry", json={"results": results}, headers=AGENT)
    assert send(items).json() == {"accepted": 2, "rejected": 0}
    assert send(items).json() == {"accepted": 0, "rejected": 2}
    assert send([{**items[0], "timestamp": "2001-01-01T00:00:00Z"}]).status_code == 422
    assert client.post("/api/telemetry", json={"results": items}, headers=ADMIN).status_code == 403
    assert len(client.get("/api/results", headers=ADMIN).json()) == 2
    with SessionLocal() as db:
        assert db.scalar(select(Incident)).failure_count == 2
        assert len(list(db.scalars(select(MonitoringResult)))) == 2
