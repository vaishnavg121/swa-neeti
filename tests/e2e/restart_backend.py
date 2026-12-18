"""Isolated Playwright fixture. Run only with a loopback disposable PostgreSQL DB."""

import asyncio
import json
import os
import sys
from urllib.parse import urlparse


def database_url() -> str:
    url = os.environ["DATABASE_URL"]
    parsed = urlparse(url)
    if parsed.hostname not in {"127.0.0.1", "localhost", "::1"} or not parsed.path.endswith("_test"):
        raise RuntimeError("The restart fixture requires a loopback PostgreSQL database ending in _test.")
    return url


def lock_writes():
    import psycopg

    with psycopg.connect(database_url()) as conn:
        conn.execute("LOCK TABLE swaneeti.cases IN ACCESS EXCLUSIVE MODE")
        print("locked", flush=True)
        conn.execute("SELECT pg_sleep(6.5)")


def ledger(case_a, case_b):
    import psycopg

    with psycopg.connect(database_url()) as conn:
        rows = conn.execute(
            "SELECT case_id::text, status, events_json, result_snapshot "
            "FROM swaneeti.analysis_runs WHERE case_id IN (%s, %s) ORDER BY seq",
            (case_a, case_b),
        ).fetchall()
        charges = conn.execute(
            "SELECT count(*) FROM swaneeti.usage_events WHERE kind = 'analysis' "
            "AND owner_id IN (SELECT owner_id FROM swaneeti.cases WHERE case_id IN (%s, %s))",
            (case_a, case_b),
        ).fetchone()[0]
    print(json.dumps({"charges": charges, "runs": [
        {"case": case_id, "status": status, "checkpoint": bool(snapshot),
         "sequences": [ev["sequence"] for ev in json.loads(events or "[]")]}
        for case_id, status, events, snapshot in rows
    ]}))


def serve(port, delay_seconds):
    import uvicorn

    database_url()
    if os.environ.get("SWANEETI_E2E_MODE") != "deterministic" or os.environ.get("SWANEETI_ENV") == "production":
        raise RuntimeError("Deterministic development mode is required.")

    from app.providers.deterministic import DeterministicProvider
    from app.runtime import get_runtime

    class PausedProvider(DeterministicProvider):
        async def structured(self, *, system_prompt, user_prompt, schema):
            from app.agent.nodes import MissingFactsOutput

            if schema is MissingFactsOutput:
                await asyncio.sleep(float(delay_seconds))
            return await super().structured(system_prompt=system_prompt, user_prompt=user_prompt, schema=schema)

    get_runtime()._provider = PausedProvider()
    uvicorn.run("app.main:app", host="127.0.0.1", port=int(port), access_log=False)


if __name__ == "__main__":
    command, *args = sys.argv[1:]
    {"lock": lock_writes, "ledger": ledger, "serve": serve}[command](*args)
