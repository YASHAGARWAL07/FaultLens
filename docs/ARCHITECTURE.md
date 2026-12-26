# Architecture

## Design decisions

| Decision | Reason |
|---|---|
| Modular monolith | One process to run and debug; modules already separate probes, storage and rules |
| Rules are pure functions | Same evidence gives the same answer; testable without a network |
| Diagnose only confirmed failures (open incidents) | A single lost packet should not produce a root cause |
| Qualitative confidence | There is no data to justify percentages |
| Dependencies only from the user | Guessed topology would corrupt the diagnosis |
| `unknown` is separate from `down` | A broken probe is not a broken target |
| Polling, no WebSockets | Checks run every 10 s or slower |
| System `ping` | No root privileges |
| SQLite, portable types | Zero setup; SQLAlchemy models move to PostgreSQL by changing `DATABASE_URL` (add driver and migrations) |

Later: PostgreSQL (more than one user or process), TimescaleDB (results reach tens of millions), Redis (scheduler
moves out of process).

## System

```mermaid
flowchart LR
  UI[React dashboard] -->|REST, bearer token| API[FastAPI]
  API --> Auth[Roles and rate limit]
  API --> DB[(SQLite)]
  SCH[Scheduler] --> PR[Probes: ICMP, DNS, HTTP]
  AG[Remote agent] -->|outbound HTTPS| API
  AG --> PR2[Same probe code]
  SCH --> INC[Incident service]
  API --> INC
  INC --> DB
  INC --> RCA[Rule engine]
  GRAPH[Declared dependencies, NetworkX] --> RCA
  RCA --> DB
  PR --> T[Authorized targets]
  PR2 --> T
```

## Database

```mermaid
erDiagram
  devices ||--o{ monitoring_checks : has
  devices ||--o{ monitoring_results : produces
  devices ||--o{ incidents : affected_by
  devices ||--o{ device_dependencies : depends
  devices |o--o{ diagnostic_findings : suspected_in
  monitoring_checks ||--o{ monitoring_results : records
  monitoring_checks ||--o{ incidents : opens
  devices { int id PK
    string name UK
    string host
    string device_type
    bool is_active
    datetime authorized_at }
  monitoring_checks { int id PK
    int device_id FK
    string check_type
    string target
    string resolver
    string runner
    int interval_seconds
    float timeout_seconds
    int retries
    string last_status
    int consecutive_failures }
  monitoring_results { int id PK
    int check_id FK
    int device_id FK
    datetime timestamp
    string status
    float latency_ms
    string error_code
    json details }
  incidents { int id PK
    int check_id FK
    string severity
    string status
    datetime started_at
    datetime resolved_at }
  diagnostic_findings { int id PK
    string fingerprint
    string rule_id
    string confidence
    string status
    json body }
  device_dependencies { int device_id PK
    int depends_on_id PK }
```

Constraints: one result per check and time; one open incident per check; one active finding per fingerprint
(partial unique indexes); no self-dependency (cycles are refused by the API). Results are purged after
`RETENTION_DAYS`. Findings keep an evidence snapshot, so they stay readable after results are purged.

## Monitoring data flow

```mermaid
flowchart TD
  A[Due enabled check on active device] --> B[Probe with timeout and retries]
  B --> C[Store result]
  C --> D{status}
  D -->|unknown| E[No state change]
  D -->|down, N in a row| F[Open or update incident]
  D -->|up| G[Resolve incident]
  F --> H[Re-run diagnosis]
  G --> H
  H --> I[Upsert active findings, clear the rest]
```

## Agent communication

```mermaid
sequenceDiagram
  participant A as Agent
  participant S as Server
  loop every 5 s
    A->>S: GET /api/agent/checks (AGENT_TOKEN)
    S-->>A: checks with runner=agent
    A->>A: run the due checks
    A->>S: POST /api/telemetry (batch of up to 200)
    S->>S: validate time window, ownership, duplicates
    S-->>A: accepted / rejected counts
  end
  Note over A: Keeps up to 1000 results while the server is unreachable
```

## Diagnosis workflow

```mermaid
flowchart TD
  O[Confirmed failures and fresh successes] --> R1{Failing device upstream of other failures?}
  R1 -->|yes| U[upstream_failure / gateway_unreachable]
  R1 -->|no| R2{Gateway failing?}
  R2 --> R3{Nothing succeeds?}
  R3 --> R4{Name resolution failing?}
  R4 --> R5{Record missing?}
  R5 --> R6[Per device: filtered ping, host down, service fault]
```

Each rule removes the failures it explains; later rules see only the rest.

| Rule | Fires when | Confidence |
|---|---|---|
| `upstream_failure`, `gateway_unreachable` | A device fails every check and configured dependants fail | strong: two check types and several dependent failures; limited if a dependant still works |
| `gateway_unreachable` (no dependencies) | Gateway and other targets fail | moderate if nothing works, else limited |
| `monitoring_path` | No check anywhere succeeds | limited |
| `dns_failure` | Lookups or name-based HTTP fail at resolution | strong: lookup + web impact + gateway up, no contradiction; limited if the same resolver also succeeds |
| `name_not_found` | NXDOMAIN or no record | moderate |
| `icmp_filtered` | Ping fails, service works | moderate |
| `host_unreachable` | Ping fails | moderate with failing services, else limited |
| `service_failure` | Services fail, host not shown down | strong if ping works and one error type |

A success counts as evidence for 3 intervals (at least 5 minutes). A failure counts until a success is seen, and is
marked stale if old.

## Security

- Every `/api` route needs a bearer token: admin (all), viewer (read), agent (telemetry only). Tokens come from
  `.env`, are at least 16 characters and are compared in constant time. Failed attempts are rate limited.
- The UI keeps the token in `sessionStorage` (cleared when the tab closes).
- CORS is limited to configured origins.
- Targets are single validated hosts with an explicit authorization confirmation. No ranges or scanning.
- HTTP probes connect to the vetted resolved IP, follow no redirects, ignore proxy settings and read no body.
- `ping` is run without a shell.
- Monitoring is read-only; recommendations are text for a person to carry out.
- Before exposing beyond localhost: TLS reverse proxy, real user accounts, secret rotation.
