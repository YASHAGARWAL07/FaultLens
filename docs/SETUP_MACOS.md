# Setup on macOS (MacBook Air M2)

Needs Python 3.13, Node 20.19+ (26 is fine). Nothing is installed system-wide and no `sudo` is needed.

## Install

Unzip into a **new** folder so your original project stays untouched:

```bash
cd ~/Desktop
unzip ~/Downloads/FaultLens-MVP.zip        # creates ~/Desktop/FaultLens-MVP
cd FaultLens-MVP
bash scripts/setup.sh
bash scripts/dev.sh
```

`setup.sh` creates this folder's own `.venv`. Your old `.venv` is not used or changed.
To keep your git repository, copy the new files into `~/Desktop/FaultLens` after committing or backing it up.
In VS Code choose *Python: Select Interpreter* → `.venv/bin/python`.

To run the two halves separately:

```bash
.venv/bin/python -m uvicorn backend.app.main:app --reload --port 8000
cd frontend && npm run dev
```

## Monitoring your own network

Only monitor equipment you own or are permitted to monitor.

```bash
route -n get default | grep gateway     # your gateway IP
scutil --dns | grep nameserver          # your DNS server IP
```

1. Register the gateway (type *Gateway*) with an ICMP check.
2. Register the DNS server (type *DNS server*) with a DNS check: domain `example.com`, resolver = its IP.
3. Register a website (type *Web service*) with an HTTP check. Set the same resolver if it should be tested through that DNS server.
4. Register an internal service by **IP** so there is one check that does not depend on DNS.
5. On *Topology*, add only dependencies you know are true.

Leaving the resolver empty uses macOS's resolver, which caches and cannot always tell "no such name" from "resolver broken".

## Remote agent (optional)

On another machine with this folder and `requirements.txt` installed, assign checks to *Remote agent*, then:

```bash
FAULTLENS_SERVER=https://faultlens.example.internal FAULTLENS_AGENT_TOKEN=... python -m agent.main
```

Non-localhost servers must be HTTPS (provide a TLS reverse proxy). One agent is supported per server in this MVP:
every agent would run every agent check.

## Docker (optional, not verified)

```bash
docker compose up --build     # UI http://localhost:8080
```

On Docker Desktop for Mac, checks run from inside its Linux VM, so gateway and ping results can differ from the
host's. For real monitoring on a Mac, prefer the native setup.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `/api` returns 503 | `.env` has no `ADMIN_TOKEN`; run `bash scripts/setup.sh` or add one |
| Sign-in returns 429 | Ten wrong tokens in a minute; wait |
| Ping shows *unknown* | `which ping` must find it; the result is not counted as a failure |
| Port in use | `lsof -i :8000`, or change the port (and the proxy in `frontend/vite.config.ts`) |
| Start over | Stop the server and delete `faultlens.db*` |
