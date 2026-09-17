# Phase K0: Deterministic Browser Acceptance Harness

## Overview
This document outlines the testing architecture finalized in Milestone K0, establishing two distinct browser testing modes:
1. **Deterministic Acceptance**: 100% network-independent, highly reliable product flow testing using a mocked LLM boundary. This is the canonical test suite for UI work.
2. **Live NVIDIA Smoke**: A separate, constrained suite intended exclusively for verifying that the production orchestration and network layer integrate correctly with actual remote NVIDIA endpoints.

## 1. Deterministic Acceptance
This mode runs the entire real application stack but substitutes external model requests with deterministic fixtures.

### What is REAL?
- The Next.js frontend
- The FastAPI backend (orchestrator, SSE routes)
- SQLite Persistence (CaseApplicationService, Idempotency storage)
- Business Logic (fact revisions, clarification/follow-up processing)
- Request/Response validation schemas (Pydantic/F3 structure)

### What is MOCKED?
- The LLMProvider boundary. The backend utilizes the DeterministicProvider loaded with specific JSON fixtures mirroring exact F1/F2/F3 schemas.

### Environment & Execution
Use the deterministic environment variable explicitly:
pnpm test:e2e

Test Total: 12/12 fully integrated deterministic tests with 0 skipped tests.
- Re-activated originally skipped document/follow-up tests by ensuring Playwright passes state correctly (e.g. using test.describe.serial) or by executing isolated setup blocks.

## 2. Live NVIDIA Smoke
This mode runs a small, bounded test against actual network LLM models.

### Execution
pnpm test:e2e:live

Constraints:
- Must not be required for standard deterministic acceptance (avoids failing builds due to rate limits or API latency).
- Specifically asserts that paid_model_call_count = 0 and validates the ModelCallRecord to ensure 0 openrouter/gemini routes were triggered.
- Uses extended network timeouts.

## Server Orchestration
- The webServer block has been removed from playwright.config.js.
- The orchestration script handles explicit backend/frontend process spawning, health-check polling (/health and :3001), and guaranteed teardown upon test completion.
