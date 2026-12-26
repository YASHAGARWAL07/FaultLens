# API

Base URL `http://localhost:8000`. Interactive docs with request and response schemas: `/docs`.
Send `Authorization: Bearer <token>` on every `/api` route. Errors are `{"detail": "..."}`;
401 bad token, 403 wrong role, 404 missing, 409 conflict, 422 invalid, 429 rate limited.

```bash
curl -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" http://localhost:8000/api/devices \
  -d '{"name":"gateway","host":"192.168.1.1","device_type":"gateway","authorized":true,"checks":[{"check_type":"icmp"}]}'
```

| Method and path | Role | Purpose |
|---|---|---|
| `GET /` | public | Welcome |
| `GET /health` | public | Liveness |
| `GET /health/ready` | public | Database readiness |
| `GET /api/devices` | viewer | List; `search`, `device_type`, `is_active` |
| `POST /api/devices` | admin | Register, optionally with checks |
| `GET /api/devices/{device_id}` | viewer | Details, health, checks |
| `PATCH /api/devices/{device_id}` | admin | Update |
| `DELETE /api/devices/{device_id}` | admin | Delete with history |
| `POST /api/devices/{device_id}/checks` | admin | Add check |
| `PUT /api/checks/{check_id}` | admin | Replace check settings |
| `DELETE /api/checks/{check_id}` | admin | Delete check |
| `GET /api/session` | any | Role of this token |
| `POST /api/monitoring/run` | admin | Run all local checks now |
| `POST /api/devices/{device_id}/run` | admin | Run one device |
| `POST /api/checks/{check_id}/run` | admin | Run one check |
| `GET /api/results` | viewer | History; `device_id`, `check_id`, `check_type`, `status`, `hours`, `limit` |
| `GET /api/metrics` | viewer | Availability and time series |
| `GET /api/dashboard` | viewer | Overview figures |
| `GET /api/incidents` | viewer | List; `status`, `device_id` |
| `GET /api/incidents/{incident_id}` | viewer | Incident and its events |
| `GET /api/agent/checks` | agent | Checks for the agent |
| `POST /api/telemetry` | agent | Submit results |
| `GET /api/diagnostics` | viewer | Findings; `status` |
| `GET /api/diagnostics/{finding_id}` | viewer | One finding |
| `POST /api/diagnostics/run` | admin | Re-evaluate stored evidence |
| `GET /api/topology` | viewer | Devices and dependencies |
| `POST /api/dependencies` | admin | Add dependency |
| `DELETE /api/dependencies/{device_id}/{depends_on_id}` | admin | Remove dependency |

Admin tokens can do everything viewer routes allow. The viewer role cannot change anything.
