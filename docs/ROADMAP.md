# Roadmap

- **M0 — Foundation + intake vertical slice:** typed case state, structured intake, missing material facts, preliminary issue spotting, SSE workspace, provider boundary.
- **M1 — Legal corpus ingestion (current):** official source registry, hierarchical central-law ingestion, provenance, version metadata, chunking, and persistence foundations.
- **M2 — Hybrid retrieval (current):** exact-reference parsing, temporal/metadata filters, lexical and dense candidate paths, RRF fusion, deterministic authority-aware reranking, provenance-preserving packets, and evaluation.
- **M3 — Research loop (current):** bounded planner, restricted M2 authority search, authority-linked issue analysis, support validation, gap handling, sufficiency loop, and research SSE events.
- **M3.1 — Research loop hardening:** typed gap taxonomy (RETRIEVAL/SUPPORT/FACT/CORPUS_COVERAGE), deterministic retry policy, per-question branch state, gap deduplication, centralized corpus coverage service, branch-aware termination.
- **M4 — Legal reasoning (completed):** grounded primary/opposing interpretations, conservative contradictions, material-fact analysis, conditional case-turn scenarios, balanced assessments, and UI/streaming support.
- **M5 — Next:** evidence ingestion and consequence/remedy exploration, subject to a separate milestone.
- **M6 — Citation verification + evaluation:** grounding controls, source checks, benchmark framework.
- **M7 — Document upload:** agreements, notices, WhatsApp exports, orders, statements, and related processing.

Document upload is deliberately deferred: the core grounding and legal reasoning system should work before evidence-file ingestion expands the surface area.

# Milestone 4

Completed: bounded adversarial arguments, conservative contradictions, authority-linked material facts, conditional case-turn scenarios, balanced assessments, SSE events, and workspace views.

# Milestone 5

Partially completed: All four previously blocked Acts (BSA 2023, BNSS 2023, Limitation Act 1963, Consumer Protection Act 2019) successfully ingested from official India Code PDFs. Corpus validation passes, ingestion is idempotent, CorpusCoverageService dynamically reflects new domains. Deterministic evaluation runs on expanded 8-document corpus (7,417 chunks, 100% coverage). M3/M3.1 and M4 regressions pass. Backend test suite passes (32/32).

Blocked: NVIDIA embedding smoke test. Authenticated POST to `https://integrate.api.nvidia.com/v1/embeddings` with model `nvidia/nemotron-3-embed-1b` connects successfully but times out waiting for inference response (read timeout after 60-120s). Reproduced with both `httpx` and `openai.OpenAI` clients, with multiple API keys. Other models on same endpoint respond immediately (404/410). NVIDIA coverage remains 0/7,417. Nemotron evaluations not executed.

M6 has not started.