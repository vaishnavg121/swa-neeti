# Swa.Neeti

Swa.Neeti is a provenance-first legal research workspace for Indian civil disputes. You describe what happened; it separates what you said from what your documents show and from what the law says, researches a curated corpus of central statutes and Supreme Court judgments, and gives a preliminary, source-cited assessment that you can question, correct and re-run.

It is preliminary research support, not legal advice. Use synthetic or anonymised facts: live analysis sends the case text to hosted AI models.

It runs in two ways. On your own computer it has one user, keeps cases in local files and uses free NVIDIA Build models, which are licensed for testing only. Online it has accounts, private cases in a database and models that may serve the public; see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## What it does

- **Intake**: organises your description into parties, events, amounts and the documents you mention. Every fact is labelled as your statement until a document supports it.
- **Clarifications**: asks only questions that could change the analysis. "I don't know" is a valid answer; it is recorded as unknown and never treated as a fact.
- **Research**: plans research questions per issue and retrieves statutes and judgments from the local corpus (hybrid keyword + BGE-M3 dense retrieval).
- **Reasoning**: arguments for and against your position, with each proposition linked to the authority it relies on, and research gaps stated plainly.
- **Conversation**: ask about the case, add a fact, correct a fact (the old version is kept in a correction history), or ask "what if" without changing the record.
- **Evidence**: upload PDFs with selectable text, .txt or .md files; passages are linked to your facts.
- **Truthful status**: runs happen in the background and survive a page refresh. A failed or interrupted run says so and offers Retry; it is never shown as ready.

## Quick start (Windows, PowerShell)

Prerequisites: Python 3.12+, Node 20+ and pnpm. The first start downloads the legal corpus (about 20 MB) and checks it against [corpus-manifest.json](apps/api/corpus-manifest.json).

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r apps\api\requirements.txt
# Optional but recommended: semantic retrieval with local BGE-M3 (CPU)
.\.venv\Scripts\python.exe -m pip install -r apps\api\requirements-retrieval.txt --extra-index-url https://download.pytorch.org/whl/cpu
Copy-Item .env.example apps\api\.env   # then set NVIDIA_API_KEY in apps\api\.env
```

Start everything:

```powershell
.\start.ps1
```

This builds the web app on first run, starts the API on port 8000 and the app on http://localhost:3000, and opens your browser. Press Ctrl+C to stop. Logs go to `.logs\`.

No key, or want to try it offline? `.\start.ps1 -Mode deterministic` uses a scripted model and a separate data folder (`.swaneeti_data_offline`). After pulling changes, use `.\start.ps1 -Rebuild`.

## Testing

| Check | Command | Needs key |
| --- | --- | --- |
| Backend tests (unit + integration) | `cd apps\api; ..\..\.venv\Scripts\python.exe -m pytest app\tests -q` | No |
| Web typecheck, lint, build | `cd apps\web; pnpm typecheck; pnpm lint; pnpm build` | No |
| Browser acceptance (24 tests, run twice from clean data) | `.\run_e2e.ps1` | No |
| Sign-in and private cases in the browser (9 tests, needs an empty PostgreSQL database in `SWANEETI_TEST_DATABASE_URL`) | `.\run_e2e.ps1 -Accounts` | No |
| Legal corpus | `cd apps\api; ..\..\.venv\Scripts\python.exe -m app.legal.corpus_release verify` | No |
| Live smoke in the browser | `.\start.ps1`, then follow the manual script below | Yes |

Manual live script (about five minutes):

1. New case: "I paid a refundable security deposit of Rs 60,000 for a flat in Pune. I vacated on 31 January 2026 and the landlord refunded only Rs 27,000, deducting Rs 15,000 for repainting, Rs 12,000 for a wardrobe that was already damaged and Rs 6,000 for an electricity bill I paid myself."
2. Watch the progress panel; the run takes 30 to 120 seconds. Refresh the page mid-run: it re-attaches instead of starting again.
3. Answer one clarification and mark another "I don't know". Facts shows the answer as your statement; the other is listed under "Not yet known".
4. In "Ask about this case" send "Correction: the deposit was Rs 65,000, not Rs 60,000". Facts shows the old figure under Correction history.
5. Ask "What if the landlord says I damaged the walls?": the answer is conditional and the case is not changed.
6. Click Re-run analysis. Open a source chip: the inspector shows the exact stored text.

## Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| `start.ps1` says the key is missing | Put `NVIDIA_API_KEY=...` in `apps\api\.env` (not the repo root), or use `-Mode deterministic`. |
| Status "Analysis failed: authentication" | The key is wrong or revoked. Create a new one at build.nvidia.com and restart. |
| "Analysis failed: rate limited" or "model unavailable" | NVIDIA's free endpoints are busy. Wait a minute and press Retry analysis; fallbacks are already tried automatically. |
| Status "Interrupted" | The API restarted during a run. Your last finished results are still shown; press Retry analysis. |
| "Retrieval: keyword only" at startup, weak sources | torch/transformers are not installed. Install `apps\api\requirements-retrieval.txt`. |
| First analysis after start is slow | The embedding model loads at startup (about 30 s). Wait for the API to finish warming up, or set `SWANEETI_WARMUP=1`. |
| Port 8000 or 3000 already in use | Another copy is running. Close it, or `Get-NetTCPConnection -LocalPort 8000` to find the process. |
| The app loads but every request fails | The web app was built for a different API address. Set `NEXT_PUBLIC_API_BASE_URL` and run `.\start.ps1 -Rebuild`. |
| Upload rejected | Only PDFs with selectable text, .txt and .md are supported; scanned images need OCR, which is not available. |
| Need to see what a run did | `GET http://127.0.0.1:8000/api/cases/<id>/analysis/diagnostics` lists every stage and model call with timings and failure types (no prompts or case text). |

## Configuration

All settings are environment variables, read from `apps\api\.env`. See [.env.example](.env.example) for the full list: key, retrieval profile, run and per-role deadlines, data and corpus paths, CORS origins and log level.

## Architecture

```
apps/web    Next.js 15 workspace (React 19, Tailwind)
apps/api    FastAPI service
  app/agent         analysis graph: intake, open questions, issues, research loop,
                    adversarial arguments, reasoning map, synthesis; role router
                    with deadlines, fallbacks and per-call diagnostics
  app/services      case lifecycle: background runs, follow-ups, clarifications
  app/domain        append-only case assertion log and run ledger (SQLite, or PostgreSQL online)
  app/legal         corpus, hybrid retrieval, case law, document evidence
config/     model routing policies (free endpoints only)
data/legal  curated corpus (statutes and Supreme Court judgments)
tests/e2e   Playwright acceptance suite
docs/       design notes, API contract (docs/openapi-v2.json)
```

## Limitations

- Not legal advice. Outputs are preliminary research to discuss with a lawyer.
- The corpus covers 8 central statutes (including the Indian Contract Act, the Consumer Protection Act 2019, BNS, BNSS and BSA) and 20 Supreme Court judgments. It has no state rent-control or tenancy statutes, and the assessment says so when coverage is missing.
- Retrieval can surface loosely related provisions. The workspace separates authorities the analysis relied on from those merely retrieved.
- Free NVIDIA endpoints can be slow or rate limited; runs are bounded by deadlines and fail honestly rather than hang.

See [SECURITY.md](SECURITY.md) for data handling.
