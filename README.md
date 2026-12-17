# Swa.Neeti

**Understand your case. Trace the reasoning.**

Swa.Neeti is a provenance-first legal research workspace for Indian civil disputes. You describe what happened in plain words. It keeps apart what you said, what your documents show and what the law says, researches a curated corpus of central statutes and Supreme Court judgments, and gives a preliminary, source-cited assessment that you can question, correct and re-run.

> Preliminary research support, not legal advice. Use invented or anonymised facts: live analysis sends the case text to hosted AI models.

**Live app:** [swa-neeti.vercel.app](https://swa-neeti.vercel.app) (invite-only while in early testing)

## Demo video

**In about a minute:** [![Swa.Neeti in about a minute](docs/media/ad-poster.png)](docs/media/swa-neeti-ad.mp4)

[Watch the one-minute overview with music (MP4)](docs/media/swa-neeti-ad.mp4)

**Full walkthrough:** [![Swa.Neeti demo: a 3.5 minute walkthrough](docs/media/demo-poster.png)](docs/media/swa-neeti-demo.mp4)

[Watch the walkthrough (MP4, 1080p, 3.5 minutes)](docs/media/swa-neeti-demo.mp4). It follows one invented security-deposit dispute from the first description to a re-run analysis. It was recorded on a local copy in offline demo mode, so the model output is scripted; the screens, steps and checks are the real app.

## The idea: LLMs propose, deterministic services validate

A general chatbot gives a fluent paragraph and hides what matters: where each claim came from, whether a statement is a fact or an allegation, whether a citation really supports the conclusion, and what is still missing. Swa.Neeti is built so that every one of those is visible.

- **Models draft**: facts from your description, legal issues, research questions, arguments for and against, and the final write-up.
- **Code decides what counts**: retrieval, citation checks, the reasoning graph and its validation are deterministic. A model can only cite text that retrieval actually returned; an unsupported proposition is dropped or shown as a research gap.
- **Nothing is overwritten**: a case is an append-only log of assertions with a ledger of analysis runs. Corrections keep the old version, and every result points back to the facts and sources it used.

## How an analysis runs

```
Your description ─► 1 Intake ─► 2 Open questions ─► 3 Issue spotting ─► 4 Research loop ─► 5 Arguments ─► 6 Reasoning graph ─► 7 Synthesis
                     facts,       only questions       preliminary         plan, retrieve,     for and         typed graph,         preliminary
                     parties,     that could change    issues, each        judge relevance,    against your    strict validation,   assessment with
                     amounts      the outcome          needing research    stop when enough    position        support matrix       sources and gaps
```

1. **Intake** turns your text into parties, events, amounts and documents you mention. Each fact is labelled "your statement" until a document supports it.
2. **Open questions** lists only what could change the analysis. "I don't know" is recorded as unknown and never treated as a fact.
3. **Issue spotting** names the preliminary legal issues. Each is marked as needing authoritative research.
4. **Research loop** plans questions per issue and retrieves from the corpus with hybrid search: exact references ("Section 73"), full-text keyword search and BGE-M3 dense vectors, merged by reciprocal rank fusion and re-ranked with authority and in-force dates. A relevance step keeps or drops each passage, and the loop stops when the issue is covered or a gap is clear.
5. **Arguments** builds the strongest points on both sides, contradictions and material facts, each linked to the passage it relies on.
6. **Reasoning graph** reconciles your facts with uploaded documents, builds a typed graph from facts to requirements to authorities, validates it strictly and produces a support matrix.
7. **Synthesis** writes the preliminary assessment from the validated graph only.

Every stage after intake degrades instead of failing the whole run: a model failure is recorded, the run continues with what was validated, and the screen says which parts are missing. Runs happen in the background, survive a page refresh, and are bounded by deadlines. A failed or interrupted run says so and offers Retry; it is never shown as ready.

## What you can do in the workspace

![The case workspace with a preliminary assessment](docs/media/workspace.png)

- **Clarify**: answer the open questions, or mark them unknown or "prefer not to say".
- **Converse**: ask about the case, add a fact, correct a fact (kept in a correction history), or ask "what if" without changing the record. Answers cite their sources.
- **Add evidence**: PDFs with selectable text, .txt or .md files. Passages are linked to your facts.
- **Inspect sources**: open any statute or judgment to see the exact stored text and version.
- **Re-run**: use corrections and new evidence. Earlier results stay until the new run finishes.

## Legal corpus

8 central statutes (including the Indian Contract Act 1872, the Consumer Protection Act 2019, the Bharatiya Nyaya Sanhita, Bharatiya Nagarik Suraksha Sanhita and Bharatiya Sakshya Adhiniyam) and 20 Supreme Court judgments, about 8,300 searchable passages. The corpus is built from official sources, published as a GitHub release and checked against [corpus-manifest.json](apps/api/corpus-manifest.json) when the API starts. See [docs/LEGAL_CORPUS.md](docs/LEGAL_CORPUS.md).

## Running it online (free plans)

| Part | Service | Role |
| --- | --- | --- |
| Web app | Vercel | Next.js 15, React 19, Tailwind |
| API and research jobs | Render (free, Singapore) | FastAPI; long analyses run in the background |
| Accounts, database, files | Supabase | Google sign-in, PostgreSQL case store, private document bucket |
| Models and search vectors | Cloudflare Workers AI (free) | GLM 4.7 Flash, with GPT-OSS 120B and Gemma fallbacks chosen by benchmark; BGE-M3 embeddings |

Per-user and daily limits keep it inside the free allowances. Setup, variables and the order of work are in [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) and [docs/ACCOUNT_SETUP.md](docs/ACCOUNT_SETUP.md).

On your own computer it runs with one user, keeps cases in local files and uses free NVIDIA Build models (licensed for testing only), or a scripted offline mode with no key at all.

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

## Code map

```
apps/web    Next.js 15 workspace (React 19, Tailwind) and the public site
apps/api    FastAPI service
  app/agent         analysis graph: intake, open questions, issues, research loop,
                    adversarial arguments, reasoning graph, synthesis; role router
                    with deadlines, fallbacks and per-call diagnostics
  app/services      case lifecycle: background runs, follow-ups, clarifications
  app/domain        append-only case assertion log and run ledger (SQLite locally, PostgreSQL online)
  app/legal         corpus, hybrid retrieval, case law, document evidence, validation
config/     model routing policies, chosen from benchmarks (free endpoints only)
data/legal  curated corpus (statutes and Supreme Court judgments)
tests/e2e   Playwright acceptance suite
docs/       design notes, benchmarks, API contract (docs/openapi-v2.json)
```

More detail: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/LEGAL_RETRIEVAL.md](docs/LEGAL_RETRIEVAL.md), [docs/CASE_REASONING_GRAPH.md](docs/CASE_REASONING_GRAPH.md), [docs/MODEL_ROUTING_V2.md](docs/MODEL_ROUTING_V2.md).

## Limitations

- Not legal advice. Outputs are preliminary research to discuss with a lawyer.
- The corpus has no state rent-control or tenancy statutes and no High Court judgments. The assessment says so when coverage is missing.
- Retrieval can surface loosely related provisions. The workspace separates authorities the analysis relied on from those merely retrieved.
- Scanned PDFs and photos are not read yet (no OCR).
- Free model endpoints can be slow or rate limited; runs are bounded by deadlines and fail honestly rather than hang. The free Render instance sleeps when idle, so the first request after a break can take about 50 seconds.

## Where it goes next

See [docs/ROADMAP.md](docs/ROADMAP.md). In short:

1. **Wider legal coverage**: state rent-control and tenancy laws, High Court judgments, more central Acts.
2. **Scanned documents**: OCR for image PDFs and photos of agreements and receipts.
3. **Export**: the assessment as PDF or Word, to take to a lawyer.
4. **Visual reasoning map**: an interactive graph from each fact to the law it touches.
5. **Collaboration and search**: share a case with a lawyer or family member, search across your cases, compare similar matters.
6. **Measured quality**: a larger benchmark of real dispute patterns to track retrieval and reasoning release by release.

See [SECURITY.md](SECURITY.md) for data handling.
