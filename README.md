<div align="center">

# Swa.Neeti

**Understand your case. Trace the reasoning.**

A legal research workspace for everyday disputes under Indian law, where every conclusion shows the facts and the law it stands on.

[**Try it live**](https://swa-neeti.vercel.app) · [Watch the demo](#demo) · [How it works](#how-it-works) · [Run it yourself](#run-it-on-your-own-computer)

<a name="demo"></a>

</div>

https://github.com/user-attachments/assets/dce2b29b-d538-4c71-8112-26a03fbc88fc

<div align="center">

<sub>75-second demo, sound on · recorded with an invented case · <a href="docs/media/swa-neeti-demo.mp4">download the MP4</a></sub>

</div>

---

## Why I built this

When a landlord keeps a deposit or a friend refuses to repay a loan, most people in India do one of two things: pay for a consultation they may not need, or ask a chatbot. The chatbot answers in a confident paragraph, and that paragraph hides everything that matters. Which statute is it relying on? Is it treating my claim as a proven fact? Did it invent a section number? What did it not know?

I built Swa.Neeti to make all of that visible. You describe what happened in your own words. Swa.Neeti keeps **what you said**, **what your documents show** and **what the law says** apart, researches real statutes and Supreme Court judgments, and gives you a preliminary assessment where every point links to the exact text it relies on. When it does not know something, it says so.

> Swa.Neeti is preliminary research support, not legal advice. It helps you understand your situation and prepare for a conversation with a lawyer.

## What you can do

| | |
|---|---|
| **Get the answer first** | A short, plain answer at the top: what your matter is likely to be treated as, what it turns on, what each side can argue and what you can do next. |
| **Describe it like you'd tell a friend** | Plain language in, structured case out: parties, dates, amounts and the documents you mention. |
| **See arguments on both sides** | Points in your favour and against you, side by side, each tied to the provision or judgment it rests on. |
| **Answer only what matters** | Swa.Neeti asks just the questions that could change the outcome. "I don't know" is a valid answer and is never treated as a fact. |
| **Know where every fact came from** | Each fact is labelled: your statement, your answer, or a document. A statement stays a statement until evidence backs it. |
| **Correct without losing history** | Fix a detail ("the deposit was ₹65,000, not ₹60,000") and the old version is kept in a correction history. Nothing is silently overwritten. |
| **Ask "what if"** | Explore a scenario ("what if the landlord says I damaged the walls?") without changing the case record. |
| **Add evidence** | Upload agreements, receipts and messages (PDF with selectable text, TXT, Markdown). Passages are matched to your facts. |
| **Read the actual law** | One click on any source opens the exact stored text of the section or judgment, with its version. |

<p align="center"><img src="docs/media/swa-neeti-workspace.png" alt="A Swa.Neeti case opening with its answer: how the matter is likely to be treated, what it turns on, and what each side can argue" width="100%"></p>

## How it works

The core rule is simple: **language models propose, deterministic services validate.** Models are good at reading messy descriptions and drafting arguments. They are not trusted to decide what the law says.

```
 Your story ─► Intake ─► Open questions ─► Issues ─► Research loop ─► Arguments ─► Reasoning graph ─► Assessment
               facts,     only what could    legal     plan, retrieve,   for and      typed graph,       with sources
               amounts,   change the         issues    check relevance,  against      strict checks,     and gaps
               documents  outcome                      stop when enough  you          support matrix     stated plainly
```

1. **Intake** turns your text into parties, events, amounts and documents. Every fact starts as "your statement".
2. **Open questions** lists only what could change the analysis.
3. **Issue spotting** names the preliminary legal issues to research.
4. **Research** plans questions per issue and searches the legal corpus with hybrid retrieval: exact references ("Section 73"), full-text search and BGE-M3 semantic vectors, merged by reciprocal rank fusion and re-ranked by authority and in-force dates. A relevance check keeps or drops each passage, and the loop stops when an issue is covered or a gap is clear.
5. **Arguments** builds the strongest points on each side, with contradictions and material facts.
6. **Reasoning graph** reconciles your statements with your documents, links facts to legal requirements to authorities, and validates the whole graph. A model can only cite text that retrieval actually returned; anything unsupported is dropped or reported as a gap.
7. **Assessment** is written from the validated graph only.

Each case is an append-only log with a ledger of analysis runs, so every result can be traced back to the facts and sources it used. Runs happen in the background and survive a page refresh. If a stage fails, the run continues with what was validated and tells you which part is missing. It never shows a failed run as finished.

## The legal library

Eight central Acts and twenty Supreme Court judgments, about 8,300 searchable passages, built from official sources:

The Constitution of India · Indian Contract Act, 1872 · Consumer Protection Act, 2019 · Limitation Act, 1963 · Information Technology Act, 2000 · Bharatiya Nyaya Sanhita, 2023 · Bharatiya Nagarik Suraksha Sanhita, 2023 · Bharatiya Sakshya Adhiniyam, 2023

The library is published as a versioned release and checked against [`corpus-manifest.json`](apps/api/corpus-manifest.json) every time the server starts. More in [docs/LEGAL_CORPUS.md](docs/LEGAL_CORPUS.md).

## Built with

| Layer | Technology |
|---|---|
| Web app | Next.js 15, React 19, TypeScript, Tailwind CSS, hosted on **Vercel** |
| API and research engine | Python, FastAPI, background job runner, hosted on **Render** |
| Accounts and data | **Supabase**: Google sign-in, PostgreSQL with row-level security, private file storage |
| Models and search | **Cloudflare Workers AI**: GLM 4.7 Flash with GPT-OSS 120B and Gemma fallbacks (picked by benchmark), BGE-M3 embeddings |
| Local development | Free NVIDIA Build models, SQLite, local BGE-M3 |

The whole online version runs on free plans. Per-user and daily limits keep it there. Setup is in [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md), and how cases are kept private is in [SECURITY.md](SECURITY.md).

```
apps/web    Next.js workspace and public site
apps/api    FastAPI service
  app/agent       analysis pipeline, model routing with deadlines and fallbacks
  app/services    case lifecycle: background runs, follow-ups, clarifications
  app/domain      append-only case log and run ledger (SQLite or PostgreSQL)
  app/legal       corpus, hybrid retrieval, judgments, evidence, validation
config/     model routing policies chosen from benchmarks
tests/e2e   Playwright acceptance tests
docs/       design notes, benchmarks, API contract
```

## Run it on your own computer

You need Python 3.12+, Node 22+ and pnpm. The first start downloads the legal library (about 20 MB). These commands are for Windows PowerShell.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r apps\api\requirements.txt
# Optional, for semantic search with local BGE-M3 (CPU):
.\.venv\Scripts\python.exe -m pip install -r apps\api\requirements-retrieval.txt --extra-index-url https://download.pytorch.org/whl/cpu
Copy-Item .env.example apps\api\.env   # then add a free NVIDIA_API_KEY from build.nvidia.com
.\start.ps1
```

`start.ps1` builds the web app on first run, starts the API on port 8000 and the app on http://localhost:3000, and opens your browser. No key yet? `.\start.ps1 -Mode deterministic` runs fully offline with a scripted model. After pulling changes, use `.\start.ps1 -Rebuild`.

<details>
<summary><b>Tests</b></summary>

| Check | Command |
|---|---|
| Backend tests | `cd apps\api; ..\..\.venv\Scripts\python.exe -m pytest app\tests -q` |
| Web typecheck, lint, build | `cd apps\web; pnpm typecheck; pnpm lint; pnpm build` |
| Browser acceptance (24 tests) | `.\run_e2e.ps1` |
| Accounts and private cases (needs an empty PostgreSQL in `SWANEETI_TEST_DATABASE_URL`) | `.\run_e2e.ps1 -Accounts` |
| Legal library integrity | `cd apps\api; ..\..\.venv\Scripts\python.exe -m app.legal.corpus_release verify` |

</details>

<details>
<summary><b>Troubleshooting</b></summary>

| Symptom | Fix |
|---|---|
| `start.ps1` says the key is missing | Put `NVIDIA_API_KEY=...` in `apps\api\.env` (not the repo root), or use `-Mode deterministic`. |
| "Analysis failed: authentication" | The key is wrong or revoked. Create a new one at build.nvidia.com and restart. |
| "Rate limited" or "model unavailable" | The free endpoints are busy. Wait a minute and press Retry; fallbacks are already tried. |
| Status "Interrupted" | The API restarted during a run. Your last results are still shown; press Retry. |
| "Retrieval: keyword only" | Install `apps\api\requirements-retrieval.txt` for semantic search. |
| Port 8000 or 3000 in use | Another copy is running. Close it, or find it with `Get-NetTCPConnection -LocalPort 8000`. |
| Every request fails | The web app was built for another API address. Set `NEXT_PUBLIC_API_BASE_URL` and run `.\start.ps1 -Rebuild`. |
| Upload rejected | Only PDFs with selectable text, .txt and .md are supported for now. |

All settings are environment variables in `apps\api\.env`; see [.env.example](.env.example).

</details>

## Honest limitations

- It is not legal advice, and it says so on every assessment.
- State laws (like rent control and tenancy Acts) and High Court judgments are not in the library yet. When a case needs them, the assessment says the coverage is missing instead of guessing.
- Scanned PDFs and photos cannot be read yet.
- The free server sleeps when idle, so the first request after a break can take about a minute.

## What's next

1. **Wider legal coverage**: state rent-control and tenancy laws, High Court judgments and more central Acts.
2. **Scanned documents**: OCR for photos of agreements, receipts and notices.
3. **Export**: the assessment as a PDF or Word file to take to a lawyer or legal aid clinic.
4. **Visual reasoning map**: an interactive view from each fact to the law it touches.
5. **Collaboration and search**: share a case with a lawyer or family member, and search across your cases.
6. **Measured quality**: a larger benchmark of real dispute patterns, tracked release by release.

The full plan is in [docs/ROADMAP.md](docs/ROADMAP.md).

---

<div align="center">
<sub>Built by <a href="https://github.com/vaishnavg121">Venkatanaga Vaishnav Gadamsetty</a> · Preliminary research support for Indian law, not legal advice</sub>
</div>
