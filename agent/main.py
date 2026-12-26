"""Remote collector: python -m agent.main

Pulls the checks assigned to runner="agent", runs them, pushes the results.
It only makes outbound requests and never changes anything on the network.
"""
import asyncio
import logging
import time
from dataclasses import asdict
from datetime import datetime, timezone

import httpx

from agent.collectors.runner import run_check
from agent.config.settings import load

log = logging.getLogger("faultlens.agent")


async def main() -> None:
    config = load()
    headers = {"Authorization": f"Bearer {config['token']}"}
    last_run: dict[int, float] = {}
    pending: list[dict] = []
    async with httpx.AsyncClient(base_url=config["server"], headers=headers, timeout=15) as client:
        while True:
            try:
                response = await client.get("/api/agent/checks")
                response.raise_for_status()
                due = [s for s in response.json()
                       if time.monotonic() - last_run.get(s["id"], -1e9) >= s["interval_seconds"]]
                results = await asyncio.gather(*(run_check(s) for s in due))
                now = datetime.now(timezone.utc).isoformat()
                for spec, result in zip(due, results):
                    last_run[spec["id"]] = time.monotonic()
                    pending.append({"check_id": spec["id"], "timestamp": now, **asdict(result)})
                if pending:
                    sent = await client.post("/api/telemetry", json={"results": pending[:200]})
                    if sent.status_code == 422:  # retrying an invalid batch would block all later ones
                        log.error("server rejected a batch as invalid; dropping it: %s", sent.text[:300])
                    else:
                        sent.raise_for_status()
                    del pending[:200]
            except httpx.HTTPError as exc:
                log.warning("server communication failed: %s", exc)
                del pending[:-1000]  # bounded buffer while the server is away
            await asyncio.sleep(5)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    asyncio.run(main())
