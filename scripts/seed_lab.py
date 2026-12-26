"""Register the local lab as devices, through the public API.   python -m scripts.seed_lab

Creates entries clearly named "Lab ..." that point only at 127.0.0.1.
Delete them from the Devices page when you are done.
"""
import sys

import httpx

from backend.app.core.config import get_settings

COMMON = {"authorized": True, "description": "Local failure lab (scripts/lab.py), loopback only"}
FAST = {"interval_seconds": 10, "timeout_seconds": 1, "retries": 0}
DEVICES = [
    {"name": "Lab gateway (loopback stand-in)", "host": "127.0.0.1", "device_type": "gateway",
     "checks": [{"check_type": "icmp", **FAST}]},
    {"name": "Lab DNS server", "host": "127.0.0.1", "device_type": "dns_server",
     "checks": [{"check_type": "dns", "target": "app.lab.test", "resolver": "127.0.0.1:15353", **FAST}]},
    {"name": "Lab intranet (by IP)", "host": "127.0.0.1", "device_type": "server",
     "checks": [{"check_type": "http", "target": "http://127.0.0.1:18080/", **FAST}]},
    {"name": "Lab website (by name)", "host": "app.lab.test", "device_type": "web_service",
     "checks": [{"check_type": "http", "target": "http://app.lab.test:18080/",
                 "resolver": "127.0.0.1:15353", **FAST}]},
]


def main() -> None:
    token = get_settings().admin_token
    if not token:
        sys.exit("ADMIN_TOKEN is not set. Run scripts/setup.sh first.")
    with httpx.Client(base_url="http://127.0.0.1:8000", headers={"Authorization": f"Bearer {token}"},
                      trust_env=False) as client:
        for device in DEVICES:
            response = client.post("/api/devices", json={**COMMON, **device})
            if response.status_code not in (201, 409):
                sys.exit(f"{device['name']}: {response.status_code} {response.text}")
            print(("created " if response.status_code == 201 else "exists  ") + device["name"])


if __name__ == "__main__":
    main()
