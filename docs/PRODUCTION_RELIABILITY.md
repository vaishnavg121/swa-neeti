# Production reliability

## December 18 incident

The handoff reports an inference timeout, a missed Render health check, an API restart, and a persisted `INTERRUPTED` run. The original Render log is needed to establish what caused the missed health check. The source shows two independent failure paths: PostgreSQL requests could block the main event loop, and the browser stopped recovery when its first case status request after a dropped stream failed. The same browser logic could leave a saved, interrupted case on the reconnecting screen indefinitely.

The live frontend's Content Security Policy identified `https://swa-neeti-api.onrender.com` as its API. At the start of this work, both health endpoints returned HTTP 200. Runtime health reported Cloudflare, 8 statutes, 7,119 statute chunks, 20 judgments, and 1,194 judgment chunks. The reported BGE-M3 profile identifies the configured vector space. Authenticated retrieval traces establish whether a particular research run searched that space successfully.

## Database and research lifecycle

- After token verification, PostgreSQL work runs in a four-worker executor with a five-connection pool. The repository submits complete synchronous units of work. Transaction-local role and user state stay on one checked-out connection and one thread.
- A case-scoped database lock covers analysis registration. The analysis usage reservation and run record commit together. A client-supplied start key identifies an individual start intent across retries, and concurrent requests can attach to the current run. Provider calls execute outside the transaction.
- A running job renews a 45-second database lease every 10 seconds. The maintenance loop and case read path recover expired leases, and a settling worker checks its lease before storing a checkpoint or publishing a terminal result. Usage refunds and terminal persistence share a transaction. The additive migration gives existing workers a bounded grace period during rollout.
- Validated checkpoints are held separately from the stream. Losing an HTTP connection leaves the job running. A process kill leaves the last checkpoint available and an expired run becomes `INTERRUPTED`. A deliberate retry uses a fresh run and keeps existing documents attached.
- `/health` answers without contacting dependencies. `/health/runtime` reports database status, maximum event-loop lag, active analyses, the corpus and the Render commit when available. Checkout, long transaction, request and model timings omit case content.

## Browser recovery

The workspace reads the authoritative case state after a stream ends, including when it has received a terminal event. If the run is active it attaches through `GET /analysis/events`. It tracks the run ID and sequence, retries transient status errors with jitter, respects `Retry-After`, and tries again on browser wake or reconnect. The bounded automatic retry window ends with a **Check connection** action. Starting or retrying analysis is a separate action. Permanent access failures end recovery, and navigation cancels requests and timers from the previous workspace.

## Reproduction

Use a disposable PostgreSQL database on loopback. The browser test runner resets the selected test database's `swaneeti` schema. Use a separate database from any ongoing test run.

```powershell
$env:SWANEETI_TEST_DATABASE_URL = 'postgresql://postgres@127.0.0.1:55443/swaneeti_restart_test'
.\run_e2e.ps1 -Restart -Runs 1
```

The Chromium scenario uses two independent synthetic accounts, an actual PostgreSQL lock, and abrupt termination of the API process. It checks whether health stays available while the lock is held, waits for repeated status errors, restarts the API, then checks interruption, persisted facts, the attached document, a single replacement run, and quota accounting. It writes measurements and traces to the isolated run directory printed by the script. `.\run_e2e.ps1 -Accounts -Runs 1` covers session renewal and ownership. `.\run_e2e.ps1 -Runs 2` starts each deterministic run from fresh case storage.

The passing restart run measured 25 liveness requests at 2–9 ms, with a 3-ms median, while case creation waited 6.536 seconds on PostgreSQL. The event-loop watchdog observed a 14.2-ms maximum lag. The browser showed interruption 44.654 seconds after the process was killed, retained the draft, checkpoint and document, and completed one replacement run. The final usage ledger showed one charge. See [the sanitized measurements](../artifacts/reliability_report.json).

## Release verification

PR #4 merged as `a8298c4e58d15ecf002f8b5a5c23c987b458e46b`. Render reported that commit, a ready database, `live-cloudflare`, and the loaded corpus. Vercel reported the matching GitHub deployment as ready and assigned the public alias to it. The public sign-in page returned HTTP 200 and displayed the Google sign-in control. Four public `/health` calls took 618, 141, 119, and 101 ms. The server's maximum observed event-loop lag was 1.11 seconds in one process sample. These checks do not exercise authenticated production analysis, storage uploads, or the live BGE-M3 ranking path. [PR #4](https://github.com/vaishnavg121/swa-neeti/pull/4) · [Production CI](https://github.com/vaishnavg121/swa-neeti/actions/runs/50295280991)

For deployment verification and rollback, see [Deployment](DEPLOYMENT.md).
