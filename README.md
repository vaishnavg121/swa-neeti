# Swa Neeti — Legal Research & Case Reasoning Engine

Milestone 0 delivers a safe intake-to-analysis vertical slice. It extracts only facts supported by the user's text, asks materially useful follow-up questions, and identifies **preliminary** issue categories. It does not search law or state legal conclusions.

## Quick start

```powershell
# Backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r apps/api/requirements.txt
uvicorn app.main:app --app-dir apps/api --reload --port 8000

# Frontend (a separate terminal)
pnpm --dir apps/web install
pnpm --dir apps/web dev
```

Copy `.env.example` to `.env`. With `NVIDIA_API_KEY` set, `LEGAL_AGENT_PROVIDER=auto` selects NVIDIA Nemotron. Without it, the safe deterministic development provider keeps the vertical slice usable.

## Commands

| Task | Command |
| --- | --- |
| Backend dev | `uvicorn app.main:app --app-dir apps/api --reload` |
| Frontend dev | `pnpm --dir apps/web dev` |
| Backend tests | `.\.venv\Scripts\python.exe -m pytest` |
| Frontend lint | `pnpm --dir apps/web lint` |
| Frontend typecheck | `pnpm --dir apps/web typecheck` |
| Frontend build | `pnpm --dir apps/web build` |

See [architecture documentation](docs/ARCHITECTURE.md) for boundaries and roadmap.

## M1 corpus tools

From `apps/api`, use `python -m app.cli legal` with `ingest`, `list-documents`, `inspect-document`, `inspect-section`, `validate-corpus`, or `corpus-stats`. See [corpus setup](docs/LEGAL_CORPUS.md) for official-source bootstrap instructions.
