# FaultLens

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
