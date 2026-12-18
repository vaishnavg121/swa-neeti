"""Measure the API pipeline on localhost with synthetic cases and NVIDIA Build."""

import argparse
import asyncio
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.live.cases import CONSUMER, LOAN, TENANCY

CASES = {"tenancy": TENANCY, "loan": LOAN, "consumer": CONSUMER}


async def measure(client, label, intake):
    started = time.monotonic()

    def elapsed():
        return round((time.monotonic() - started) * 1000)

    result = {"case": label}
    try:
        response = await client.post("/api/cases", json={"intake": intake})
        response.raise_for_status()
        case_id = response.json()["case_id"]
        result["create_ms"] = elapsed()
        async with client.stream("POST", f"/api/cases/{case_id}/analyze/stream") as stream:
            stream.raise_for_status()
            result["stream_ack_ms"] = elapsed()
            async for line in stream.aiter_lines():
                if not line.startswith("data: "):
                    continue
                event = json.loads(line[6:])
                result.setdefault("first_event_ms", elapsed())
                if event["type"] == "facts_extracted":
                    result["intake_event_ms"] = elapsed()
                if event["type"] == "stage_status" and event["stage"] == "reasoning_graph":
                    persisted = await client.get(f"/api/cases/{case_id}")
                    persisted.raise_for_status()
                    snapshot = persisted.json()["case"]
                    if (snapshot["status"] == "analyzing" and (snapshot.get("reasoning_graph_summary") or {}).get("valid")
                            and any(item.get("authority_support") for item in snapshot.get("issue_analyses", []))):
                        result["grounded_checkpoint_ms"] = elapsed()
                if event["type"] in {"analysis_completed", "analysis_failed"}:
                    result["terminal_ms"] = elapsed()
        response = await client.get(f"/api/cases/{case_id}")
        response.raise_for_status()
        state = response.json()["case"]
        result.update(status=state["run"]["status"], failure_type=state["run"].get("failure_type"),
                      full_state_ms=elapsed(), direct_answer=bool(state.get("case_answer")),
                      authority_count=len(state.get("retrieved_authorities", [])))
        result["answer_available_by_ms"] = result["full_state_ms"] if result["direct_answer"] else None
        response = await client.get(f"/api/cases/{case_id}/analysis/diagnostics")
        response.raise_for_status()
        diagnostics = response.json().get("diagnostics") or {}
        for key in ("stage_timeline", "queue_ms", "duration_ms", "counts"):
            if key in diagnostics:
                result[key] = diagnostics[key]
        fields = ("role", "model", "provider", "attempts", "latency_ms", "input_tokens", "output_tokens",
                  "finish_reason", "validation_status", "failure_type", "fallback_used")
        result["model_calls"] = [{key: call.get(key) for key in fields} for call in diagnostics.get("model_calls", [])]
    except (httpx.HTTPError, KeyError, ValueError) as exc:
        result.update(status="FAILED", error=type(exc).__name__, failed_ms=elapsed())
    return result


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cases", nargs="+", choices=CASES, default=["tenancy", "loan"])
    args = parser.parse_args()
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    with tempfile.TemporaryDirectory(prefix="swaneeti-latency-") as data:
        environment = {**os.environ, "SWANEETI_ENV": "local", "SWANEETI_DATA_DIR": data,
                       "SWANEETI_E2E_MODE": "", "SWANEETI_WARMUP": "0", "LEGAL_AGENT_PROVIDER": "nvidia",
                       "LEGAL_EMBEDDING_PROFILE": "none", "SUPABASE_URL": " ", "SUPABASE_SECRET_KEY": " ",
                       "DATABASE_URL": " ", "ANALYSIS_DEADLINE_SECONDS": "240"}
        started = time.monotonic()
        process = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port), "--no-access-log"],
                                   cwd=ROOT / "apps" / "api", env=environment,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}", timeout=250) as client:
                async with asyncio.timeout(20):
                    while True:
                        if process.poll() is not None:
                            raise RuntimeError("Isolated benchmark API exited on startup.")
                        try:
                            if (await client.get("/health", timeout=1)).is_success:
                                break
                        except httpx.RequestError:
                            pass
                        await asyncio.sleep(0.1)
                output = {"provider": "NVIDIA Build", "retrieval": "lexical",
                          "initial_liveness_ms": round((time.monotonic() - started) * 1000), "samples": []}
                for index, name in enumerate(args.cases):
                    result = await measure(client, name, CASES[name])
                    result["temperature"] = "warm" if index else "cold"
                    output["samples"].append(result)
                    args.output.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
                    print(name, result["temperature"], result["status"], result.get("full_state_ms"), flush=True)
        finally:
            process.terminate()
            process.wait(timeout=10)


if __name__ == "__main__":
    asyncio.run(main())
