# FaultLens

<<<<<<< HEAD
**Understand failures. Find the cause. Restore reliability.**

Network monitoring with explainable, evidence-backed root-cause analysis. It runs ICMP, DNS and HTTP(S) checks
against targets you register, opens incidents, correlates them with deterministic rules and your declared
dependencies, and shows what was observed, what was inferred, what contradicts it and what to verify.
No LLM, no paid API, no network scanning, no automatic remediation.

## Quick start (macOS)

```bash
bash scripts/setup.sh      # .venv, npm packages, .env with random tokens
bash scripts/dev.sh        # API :8000 and UI :5173
grep ADMIN_TOKEN .env      # paste into the sign-in screen at http://localhost:5173
```

### See a diagnosis in two minutes

In two more terminals, from the project folder:

```bash
.venv/bin/python -m scripts.lab          # fake DNS resolver + web service on 127.0.0.1
.venv/bin/python -m scripts.seed_lab     # registers four clearly labelled "Lab" devices
curl -X POST http://127.0.0.1:18080/lab/dns/servfail     # break DNS
# wait about 30 s, open "Root cause"
curl -X POST http://127.0.0.1:18080/lab/dns/ok           # recover
```

## Tests

```bash
.venv/bin/pytest
cd frontend && npm test && npm run build
```

## Documentation

| File | Contents |
|---|---|
| [docs/SETUP_MACOS.md](docs/SETUP_MACOS.md) | Setup, real-network use, remote agent, Docker, troubleshooting |
| [docs/ANALYSIS.md](docs/ANALYSIS.md) | Original project status, idea evaluation, MVP scope, limitations |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Design, diagrams, database schema, rules, security |
| [docs/API.md](docs/API.md) | REST endpoints (live docs at http://localhost:8000/docs) |
| [docs/ROADMAP.md](docs/ROADMAP.md) | 20-week plan: MVP, v2, later |

## Layout

```
agent/        probes (ICMP, DNS, HTTP), runner, remote agent
backend/app/  api, core, models, schemas, services, engine (rules)
frontend/     React + TypeScript app
scripts/      setup, dev, failure lab
tests/        backend tests (frontend tests are in frontend/src/test)
```
=======
### See the failure. Understand the cause. Restore reliability.

FaultLens is a network observability and explainable root-cause analysis platform designed to help IT teams monitor network infrastructure, detect failures, correlate events, and identify the probable causes behind connectivity and service disruptions.

Instead of simply displaying alerts when something goes wrong, FaultLens aims to help users understand **why it went wrong**, what evidence supports the diagnosis, and which troubleshooting steps they should investigate next.

---

## The Problem

Network troubleshooting can become complicated when monitoring data, alerts, and diagnostic tools are scattered across different systems.

IT administrators often have to:

- Monitor multiple devices and network services independently.
- Investigate connectivity issues manually.
- Correlate different alerts to identify a common underlying problem.
- Distinguish between the actual root cause and its resulting symptoms.
- Decide which troubleshooting steps to perform next.

Traditional monitoring tools can indicate that a service is unavailable, but understanding the underlying cause often requires additional investigation.

## Our Solution

FaultLens aims to bring network monitoring, event correlation, and explainable diagnostics into a unified platform.

Its core workflow:

**Monitor → Detect → Correlate → Diagnose → Guide**

Key planned capabilities:

- **Network Monitoring:** Monitor enrolled devices and essential network services.
- **Failure Detection:** Identify connectivity issues, service failures, and abnormal network behaviour.
- **Event Correlation:** Connect related failures across network components.
- **Root-Cause Analysis:** Rank probable causes using dependency relationships, diagnostic rules, and collected evidence.
- **Evidence-Based Explanations:** Show why a particular cause is suspected, including supporting and contradictory observations.
- **Guided Troubleshooting:** Recommend safe diagnostic checks to help administrators investigate incidents.

## How FaultLens Works

1. Monitoring agents collect network and service health information.
2. Telemetry is securely transmitted to the backend.
3. The event processing engine identifies failures and related events.
4. The diagnostic engine evaluates dependencies and available evidence.
5. Probable root causes are ranked and presented with explanations.
6. Administrators can review recommended diagnostic steps.

## Example Scenario

Consider a network where:

- The default gateway is reachable.
- Internal services are responding normally.
- DNS resolution checks are failing.
- External websites are inaccessible.

A conventional monitoring system might report several individual failures.

FaultLens aims to correlate these observations and identify a DNS resolver failure as a probable common cause, presenting the supporting evidence and suggesting further checks.

The diagnosis remains a hypothesis until verified by the administrator.

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React, TypeScript, Tailwind CSS |
| Data Visualization | Recharts, React Flow |
| Backend | Python, FastAPI |
| Database | PostgreSQL, TimescaleDB |
| Background Processing | Redis |
| Monitoring Agent | Python |
| Network Diagnostics | ICMP, DNS, HTTP |
| Analysis Engine | Custom Rule Engine, NetworkX, Scikit-learn |
| DevOps | Docker, Linux, GitHub Actions |

*Technology choices may evolve as development progresses.*

## System Architecture

```text
        MONITORED NETWORK
                |
        +-------+-------+
        |               |
     Agent 1         Agent 2
        |               |
        +-------+-------+
                |
        Telemetry Ingestion
                |
          FastAPI Backend
                |
        +-------+-------+
        |               |
   Event Engine     Data Storage
        |           PostgreSQL
   Correlation      TimescaleDB
        |
   Root-Cause Analysis
        |
   Evidence & Recommendations
        |
      React Dashboard
        |
    IT Administrator
```

## Project Structure

```text
FaultLens/
│
├── frontend/              # React frontend
│   └── src/
│       ├── components/
│       ├── pages/
│       ├── hooks/
│       ├── services/
│       └── types/
│
├── backend/               # FastAPI backend
│   └── app/
│       ├── api/
│       ├── core/
│       ├── models/
│       ├── schemas/
│       ├── services/
│       └── engine/
│
├── agent/                 # Network monitoring agent
│   ├── collectors/
│   ├── checks/
│   └── config/
│
├── infrastructure/        # Infrastructure configuration
│   └── docker/
│
├── docs/                  # Technical documentation
│
├── tests/                 # Automated tests
│
├── docker-compose.yml
├── .gitignore
└── README.md
```

## Development Roadmap

The project is planned in five phases over approximately 20 weeks.

- [ ] **Phase 1 — Planning and Architecture**
  - Requirements and system design
  - Database schema
  - API specification

- [ ] **Phase 2 — Backend and Monitoring**
  - FastAPI backend
  - Agent registration
  - ICMP, DNS, and HTTP monitoring
  - Telemetry ingestion and storage

- [ ] **Phase 3 — Dashboard and Visualization**
  - Device management
  - Network health dashboard
  - Historical metrics
  - Network topology visualization

- [ ] **Phase 4 — Intelligent Diagnostics**
  - Event correlation
  - Dependency analysis
  - Anomaly detection
  - Explainable root-cause analysis
  - Guided troubleshooting

- [ ] **Phase 5 — Testing and Deployment**
  - Security improvements
  - Automated testing
  - Docker-based deployment
  - Documentation and demonstration

## Engineering Principles

FaultLens is being designed around a few important principles:

- **Evidence over assumptions:** Every diagnosis should have supporting evidence.
- **Explainability:** Users should understand why a cause is suspected.
- **Security first:** Monitor only explicitly authorized devices and networks.
- **Human control:** Diagnostic recommendations should not execute disruptive changes automatically.
- **Reliability:** Monitoring and diagnosis should be tested against controlled failure scenarios.

## Project Goals

The long-term goal is to build a practical infrastructure observability platform that makes network troubleshooting more structured, understandable, and efficient.

FaultLens also serves as an opportunity to explore and apply concepts from:

- Computer Networks
- Operating Systems and Linux
- Database Management Systems
- Data Structures and Algorithms
- Backend and Full-Stack Development
- Distributed Systems
- Data Analysis and Anomaly Detection
- Software Engineering and DevOps

## Current Status

**Status:** Initial planning and development.

FaultLens is currently in its early development stage. Features described above represent the intended product direction and will be marked complete as they are implemented, tested, and validated.

## License

To be decided.

---

**FaultLens — See the failure. Understand the cause. Restore reliability.**
>>>>>>> origin/main
