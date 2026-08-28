# Architecture

## Milestone 0 boundary

The web app is a Next.js/TypeScript case workspace. It calls the FastAPI service only through typed HTTP responses and a Server-Sent Events stream. The API owns case state and graph execution; the browser never receives prompts or model reasoning.

```
Next.js workspace -> FastAPI routes -> CaseService -> graph nodes -> LLMProvider
                                       |                  |-> NVIDIA Nemotron (when configured)
                                       |                  `-> deterministic development provider
                                       `-> CaseRepository (in-memory M0 adapter)
```

`CaseRepository` is intentionally a protocol. A PostgreSQL/pgvector adapter can replace the M0 `InMemoryCaseRepository` without changing routes, services, or domain models.

## Provider and retrieval boundary

`LLMProvider` supplies structured completions, implemented by `NvidiaProvider` against NVIDIA's OpenAI-compatible endpoint. The model name and key are environment-configured. The local deterministic provider is limited to development/tests and makes no network request.

Future legal retrieval will sit behind a deterministic retrieval service. It, not the model, will control PostgreSQL access, pgvector similarity, authority ranking, date/version filters, provenance, and citation validation. The model will receive curated authority excerpts and never arbitrary SQL, database credentials, or unrestricted tools.

## Safety

The intake prompt requires source text for extracted facts. Missing data is represented separately from facts. Issue spotting produces only preliminary categories with `requires_authoritative_research=true`. No authority, statutory section, case citation, outcome prediction, or legal conclusion is generated in M0.

# M5 architecture

Legal chunks retain FTS text and a map of profile-specific embedding records. PostgreSQL DDL separates `embedding_spaces` from `legal_chunk_embeddings`, preventing incompatible models or dimensions from sharing an indexable identity. SQLite persists the same typed records in development.

## EmbeddingProvider abstraction (M5+)

`EmbeddingProvider` is an abstract base class with three concrete implementations:

1. **DeterministicEmbeddingProvider** (`deterministic-v1`, 64 dim) - offline baseline, no network, token-hash vectors
2. **NvidiaEmbeddingProvider** (`nvidia-nemotron-3-embed-1b-v1`, dimension learned) - hosted Nemotron 3 Embed, currently endpoint-unavailable
3. **BGEM3EmbeddingProvider** (`bge-m3-local-v1`, 1024 dim) - local BAAI/bge-m3 dense embeddings on RTX 4060 GPU

All providers implement:
- `embed_texts(texts, input_type="passage"|"query")` - explicit semantic role distinction
- `space(dimension)` - returns `EmbeddingSpace` with provider, model, dimension, profile_id, configuration_version

Space isolation is strict: each profile maintains its own vector map on `LegalChunk.embeddings[profile_id]`. Retrieval only compares vectors within the same profile. Cross-profile queries are rejected by dimension/profile checks.

## M8 unified reasoning layer

The execution path now continues through evidence reconciliation, deterministic reasoning-graph construction, strict validation, support-matrix generation, and graph-aware preliminary synthesis. The graph is rebuilt from canonical case/evidence/legal repositories and identified by `graph_version` plus `source_revision`; no redundant derived graph database is required.

The web/API boundary exposes document management, exact source inspection, evidence cards, graph summaries, support matrices, and bounded provenance traces. It never exposes vectors, local storage paths, prompts, or hidden reasoning. See `CASE_REASONING_GRAPH.md`, `DOCUMENT_EVIDENCE.md`, and `SECURITY.md`.

## BGE-M3 local provider (M5.2)

- Model: BAAI/bge-m3 (loaded once per process lifecycle)
- Device: CUDA (RTX 4060 Laptop, 8 GB VRAM) when available; explicit CPU fallback
- Precision: fp16 on GPU
- Batch size: 16 (adaptive reduction on OOM)
- Max length: 8192 tokens
- Normalization: L2-normalized CLS token vectors, cosine = dot product
- Persistence: through existing `SqliteLegalCorpusRepository` / `LegalChunk.embeddings` map
- Resumability: `embed-missing` skips chunks already present in the target profile
