"""End to end with real probes against the local lab: fail DNS, diagnose, recover."""
from tests.conftest import ADMIN


def test_dns_outage_lifecycle(client, lab):
    resolver = f"127.0.0.1:{lab.dns_port}"
    fast = {"timeout_seconds": 0.5, "retries": 0}
    for body in [
        {"name": "intranet", "device_type": "server",
         "checks": [{"check_type": "http", "target": f"http://127.0.0.1:{lab.http_port}/", **fast}]},
        {"name": "resolver", "device_type": "dns_server",
         "checks": [{"check_type": "dns", "target": "app.lab.test", "resolver": resolver, **fast}]},
        {"name": "website", "device_type": "web_service", "checks": [
            {"check_type": "http", "target": f"http://app.lab.test:{lab.http_port}/", "resolver": resolver, **fast}]},
    ]:
        response = client.post("/api/devices", json={"host": "127.0.0.1", "authorized": True, **body}, headers=ADMIN)
        assert response.status_code == 201, response.text

    def cycle():
        response = client.post("/api/monitoring/run", headers=ADMIN)
        assert response.status_code == 200
        return response.json()

    def get(path):
        return client.get(path, headers=ADMIN).json()

    assert [r["status"] for r in cycle()] == ["up"] * 3
    lab.dns_mode = "servfail"
    cycle()
    assert get("/api/incidents") == []  # one failure is below the threshold
    assert get("/api/dashboard")["health"]["degraded"] == 2
    cycle()
    assert len(get("/api/incidents?status=open")) == 2
    finding, = get("/api/diagnostics?status=active")
    assert finding["rule_id"] == "dns_failure" and len(finding["body"]["affected_devices"]) == 2
    assert finding["body"]["supporting"] and finding["body"]["recommendations"]
    detail = get(f"/api/incidents/{get('/api/incidents')[0]['id']}")
    assert len(detail["events"]) == 2

    lab.dns_mode = "ok"
    cycle()
    assert get("/api/incidents?status=open") == []
    assert get("/api/diagnostics?status=active") == []
    assert get(f"/api/diagnostics/{finding['id']}")["status"] == "cleared"
    dashboard = get("/api/dashboard")
    assert dashboard["health"]["healthy"] == 3
    assert dashboard["availability"] == round(100 * 8 / 12, 2)  # 3 up, 1 up + 2 down twice, 3 up
    assert any(point["availability"] is not None for point in dashboard["series"])
