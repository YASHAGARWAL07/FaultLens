import os
from urllib.parse import urlsplit


def load() -> dict:
    server = os.environ.get("FAULTLENS_SERVER", "http://127.0.0.1:8000").rstrip("/")
    token = os.environ.get("FAULTLENS_AGENT_TOKEN", "")
    parts = urlsplit(server)
    if not token:
        raise SystemExit("Set FAULTLENS_AGENT_TOKEN to the server's AGENT_TOKEN")
    if parts.scheme != "https" and parts.hostname not in ("127.0.0.1", "localhost", "::1"):
        raise SystemExit("Remote servers must use https:// so the token and telemetry are encrypted")
    return {"server": server, "token": token}
