# Swa.Neeti

**Swa.Neeti is a provenance-first Indian legal research system that separates user assertions, documentary evidence, and legal authority, then builds issue-directed research, adversarial arguments, and a source-grounded preliminary assessment.**

![Build Status](https://img.shields.io/badge/build-passing-brightgreen) ![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)

---

## 1. Why it exists
Typical LLMs act as "AI lawyers" by immediately synthesizing legal conclusions from a user's unverified prompt, frequently leading to hallucination, conflation of facts with law, and hidden chains-of-thought.
Swa.Neeti exists to solve this by enforcing a **strict deterministic boundary**: LLMs propose discrete, testable legal claims, but a deterministic orchestration layer maps these claims into a canonical graph of requirements, statutes, precedents, and evidence.

## 2. What it does
- **Intake & Clarification**: Interactively extracts user facts and prompts for missing documents.
- **Source Separation**: Explicitly separates what the user *claims* from what the documents *show* and what the law *states*.
- **Legal Research**: Resolves local artifacts (Supreme Court cases, statutes) dynamically.
- **Adversarial Synthesis**: Generates competing arguments (primary vs. counter) based on the evidence.

## 3. Architecture
```mermaid
flowchart TD
    UI[User / UI]
    API[Typed API]
    Orch[Case Orchestrator]
    State[(Canonical Case State)]
    Res[Evidence & Legal Research]
    Req[Requirements & Arguments]
    Eval[Preliminary Assessment]

    UI --> API
    API --> Orch
    Orch --> State
    State --> Res
    Res --> Req
    Req --> Eval
```

## 4. Current Model Runtime
Swa.Neeti uses a **Role-Routed Provider architecture** currently pointed completely to **free-tier NVIDIA hosted endpoints** (e.g., `nemotron-3.5-lightning-30b-a3b` and `nemotron-3-embed-1b`). No Gemini, OpenRouter, or paid subscriptions are required for the default production runtime. All endpoints were verified as free at the recorded verification date.

## 5. Quick Start

**1. Environment Setup**
Copy `.env.example` to `.env`:
```powershell
# Obtain a free key from https://build.nvidia.com/
NVIDIA_API_KEY=your_key_here
```

**2. Backend**
```powershell
cd apps/api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn app.main:app --port 8000
```

**3. Frontend**
```powershell
cd apps/web
pnpm install
pnpm build
pnpm start
```
Open http://localhost:3000.

## 6. Testing & Demo Workflow
Run the deterministic acceptance tests to exercise the full system without using live LLM endpoints:
```powershell
.\run_e2e.ps1
```

## 7. Limitations & Privacy
- **Not Legal Advice**: Swa.Neeti is a preliminary research system.
- **Privacy**: Swa.Neeti is configured for hosted free model endpoints. **Do not submit real, confidential, or legally privileged client information.**
- **Corpus Coverage**: The integrated legal corpus represents a subset of Indian case law designed for demonstration and architectural validation.

## 8. License
MIT License. See `LICENSE` and `SECURITY.md` for more info.
