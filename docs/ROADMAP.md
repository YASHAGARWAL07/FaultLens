# Roadmap (20 weeks)

**Status:** the MVP code for weeks 1–9 and much of 11–12 exists. Those weeks are for learning the code,
validating it on your network and hardening it, not rebuilding it.

- **MVP (weeks 1–10):** monitoring, incidents, evidence-backed diagnosis, topology.
- **Version 2 (weeks 11–20):** migrations, notifications, second vantage point, baseline anomaly detection, deployment.
- **Future:** SNMP, assisted discovery, multi-site and multi-tenant, SSO, TimescaleDB, mobile, approved-only remediation.

## Week by week

| Week | Work |
|---|---|
| 1 | Set up on macOS, run tests and the lab, commit the baseline, enable CI |
| 2 | Inventory your authorized network; fix device-management friction |
| 3 | Validate ICMP/DNS/HTTP on macOS against `ping`, `dig`, `curl` |
| 4 | Run for a week; tune intervals, thresholds, retention |
| 5 | Dashboard usability with one or two IT users; accessibility pass |
| 6 | Incident acknowledge and notes; flap damping |
| 7 | Correlation: add time-window grouping; write cases from real incidents |
| 8 | Rule accuracy: operator feedback on findings |
| 9 | Topology editing and layout; stale-dependency warnings |
| 10 | MVP release: bug fixes, docs, demo recording |
| 11 | Alembic and PostgreSQL |
| 12 | User accounts with hashed passwords and roles; audit log |
| 13 | Webhook and email notifications |
| 14 | Multiple identified agents with per-agent tokens |
| 15 | Use agreement between vantage points in rules |
| 16 | Baselines: rolling median and MAD for latency |
| 17 | Anomaly evaluation; keep it only if precision is acceptable |
| 18 | Security review, dependency audit, load test |
| 19 | Deployment: TLS proxy, backups, images built in CI |
| 20 | Documentation, v2 release, demonstration |

## Phase detail

### 1. Foundation (week 1) — built
- **Objective / features:** reproducible project with config, logging, health.
- **Tech:** FastAPI, SQLAlchemy, Vite, GitHub Actions.
- **Tasks:** run setup; read the architecture; push to GitHub.
- **Output:** green CI. **Testing:** `pytest`, `npm test`. **Done when:** a fresh clone runs with `setup.sh`.

### 2. Device management (week 2) — built
- **Objective / features:** accurate inventory; CRUD, search, authorization confirmation.
- **Tech:** Pydantic, React forms.
- **Tasks:** register real devices; decide naming and types.
- **Output:** inventory. **Testing:** CRUD and validation tests. **Done when:** every monitored device is listed once.

### 3. Monitoring engine (weeks 3–4) — built
- **Objective / features:** trustworthy probes with timeouts and retries.
- **Tech:** asyncio, ping, dnspython, httpx.
- **Tasks:** compare with command-line tools; unplug and block things deliberately.
- **Output:** verified probes on macOS. **Testing:** failure tests plus manual comparison. **Done when:** no false `down` in 48 h of healthy operation.

### 4. Telemetry pipeline (week 4) — built
- **Objective / features:** reliable history, retention, agent ingestion.
- **Tech:** SQLAlchemy, REST.
- **Tasks:** measure database growth; run the agent from a second machine over TLS.
- **Output:** a week of data. **Testing:** duplicate, late and invalid telemetry. **Done when:** no gaps unexplained by downtime.

### 5. Dashboard (week 5) — built
- **Objective / features:** status understandable at a glance.
- **Tech:** React, Tailwind, Recharts.
- **Tasks:** user walkthroughs; keyboard and contrast checks.
- **Output:** issue list closed. **Testing:** Vitest workflows. **Done when:** a new user finds the failing device unaided.

### 6. Incidents (week 6) — basic version built
- **Objective / features:** manageable incidents; add acknowledge, notes, flap damping.
- **Tech:** same stack.
- **Tasks:** new fields, endpoints, UI.
- **Output:** incident lifecycle. **Testing:** state-transition tests. **Done when:** a flapping service yields one incident.

### 7. Event correlation (week 7) — basic version built
- **Objective / features:** group failures by dependency, resolver and time.
- **Tech:** NetworkX.
- **Tasks:** add a time window so unrelated old failures are not grouped.
- **Output:** fewer, better findings. **Testing:** table-driven engine tests. **Done when:** recorded incidents group as an operator would.

### 8. Root-cause analysis (week 8) — built
- **Objective / features:** explainable findings; feedback buttons.
- **Tech:** pure Python rules.
- **Tasks:** record verdicts; turn mistakes into tests.
- **Output:** accuracy figures from real use. **Testing:** one test per mistake. **Done when:** no "strong" finding has been judged wrong over two weeks.

### 9. Topology (week 9) — built
- **Objective / features:** clear declared dependencies.
- **Tech:** React Flow.
- **Tasks:** draggable saved positions; review reminders.
- **Output:** maintained map. **Testing:** cycle and deletion tests. **Done when:** the map matches the real network.

### 10. Anomaly detection (weeks 16–17) — v2
- **Objective / features:** flag unusual latency before failure.
- **Tech:** median/MAD first; scikit-learn only if that is measurably inadequate.
- **Tasks:** needs at least 3–4 weeks of history; label results separately from failures.
- **Output:** optional warnings. **Testing:** replay recorded data. **Done when:** precision is acceptable to the operator, else remove it.

### 11. Security and testing (weeks 12, 18) — partly built
- **Objective / features:** safe for a shared network.
- **Tech:** password hashing, Playwright in CI, dependency audit.
- **Tasks:** user accounts, audit log, threat model.
- **Output:** review report. **Testing:** authorization matrix, SSRF cases, load. **Done when:** no open high-severity issue.

### 12. Deployment and documentation (weeks 10, 19–20) — partly built
- **Objective / features:** repeatable install and recovery.
- **Tech:** Docker Compose, Linux, TLS reverse proxy.
- **Tasks:** build and run images; backup and restore drill.
- **Output:** v2 release. **Testing:** install on a clean Linux host. **Done when:** someone else installs it from the docs.
