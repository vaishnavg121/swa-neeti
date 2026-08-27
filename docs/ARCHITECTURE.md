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
