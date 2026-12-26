# Project analysis

## 1. What the original ZIP contained

| Status | Items |
|---|---|
| Implemented and working | `GET /`, `GET /health` (kept with identical responses) |
| Partially implemented | `database.py` and `models/device.py`: written but never imported, so no table was created |
| Planned only | README features; empty folders `api, core, schemas, services, engine, agent/*, frontend/src/*, tests, docs, infrastructure/docker` |
| Missing | Dependency file, frontend project, `docker-compose.yml` (listed in README), tests, env config, authentication |
| Needed correction | `.gitignore` empty (would have committed `.venv` and databases); SQLite path depended on the current directory; DB URL not configurable; no git commits yet |

No security flaw was exploitable in the original because it exposed no data or write operations.

## 2. Is the idea worthwhile?

Yes as a focused tool, not as a general monitoring platform. Correlation and dependencies are **not new**:

- Zabbix has [trigger dependencies](https://www.zabbix.com/documentation/current/en/manual/config/triggers/dependencies), [event correlation](https://www.zabbix.com/documentation/current/en/manual/events/event_correlation) and cause/symptom ranking of problems.
- PRTG [dependencies](https://www.paessler.com/manuals/prtg/dependencies) pause child sensors when a parent is down, to avoid false alarms.
- Datadog [Watchdog RCA](https://docs.datadoghq.com/watchdog/rca/) derives causal chains for application (APM) anomalies and requires APM.
- Nagios, LibreNMS, Checkmk and Uptime Kuma cover checks and alerting to varying depth (from general knowledge; not re-checked).

**Possible differentiator:** each diagnosis is a readable argument (supporting, contradicting and missing evidence,
verification steps) that works with a handful of checks and no tuning. This is a presentation and usability bet,
not a technical moat. It should be tested with real administrators.

**Users:** small IT teams, schools and colleges, small MSPs, homelab owners.
**Commercial options:** open core with a paid hosted or multi-site edition; MSP per-site licensing. Demand is unvalidated.

**Risks**
- One vantage point cannot separate "target down" from "path from monitor down".
- Hand-declared dependencies go stale.
- Rules cover only patterns someone wrote; wrong confident answers would destroy trust.
- Competing on breadth (SNMP, traps, hundreds of integrations) is unrealistic.

**Recommended improvements, in priority order**
1. A second vantage point (two agents) to confirm failures. This improves diagnosis more than any ML.
2. Operator feedback per finding ("confirmed" / "wrong") to measure rule accuracy.
3. Change log next to the incident timeline (what changed just before the failure).
4. Notifications (webhook, email) with flap damping.
5. SNMP interface status, then assisted topology discovery that the user must approve.

**Postpone:** anomaly detection, scikit-learn, TimescaleDB, Redis, WebSockets, microservices, auto-remediation.

## 3. MVP scope

In: device and check CRUD, ICMP/DNS/HTTP probes with retries, local scheduler, one remote agent, history and
availability, incidents, dependency graph, rule-based diagnosis, dashboard with seven pages, token roles.

Out: user accounts, notifications, SNMP, discovery, anomaly detection, multi-tenant, PostgreSQL migrations.

## 4. Verification status

| Verified | How |
|---|---|
| API, roles, validation, CRUD, telemetry, probes, rules | `pytest` with real local DNS/HTTP servers (Python 3.13, Linux) |
| Frontend workflows | 5 Vitest tests with a stubbed API, on Node 22 and 26 |
| Whole application | Browser run: sign in, register, run, delete, DNS outage, diagnosis, dependency, recovery, 390 px layout |
| Remote agent | Ran against a local server; telemetry accepted and stored |

**Not verified:** anything on macOS (the macOS ping arguments are only unit-tested); Docker image builds
(only `docker compose config`); the GitHub Actions workflow; a real network with real failures; load or long-run behaviour.

## 5. Known limitations

- Single server process: the scheduler and rate limiter live in memory.
- Static shared tokens: no user accounts, expiry or per-user audit. No built-in TLS.
- Behind the Docker nginx proxy all clients share one sign-in rate limit, so one user's wrong tokens can lock out others for a minute.
- No schema migrations (tables are created on start). Add Alembic before changing models with data you care about.
- Deleting a device or check deletes its history.
- Flapping services open repeated incidents.
- Registered private and loopback addresses are allowed by design, so anyone with the admin token can probe
  what the server can reach. Link-local, metadata, multicast and broadcast addresses are blocked.
- DNS checks query A, then AAAA only if there is no A answer.
- Charts are aggregated in Python; large histories will need SQL aggregation.
- The frontend ships as one bundle of about 950 kB.

## 6. Next steps

Run it on your own network for a week, record every wrong or unhelpful finding, turn each into a test case, and
fix the rule. Then add Alembic, notifications and the second vantage point ([ROADMAP](ROADMAP.md)).
