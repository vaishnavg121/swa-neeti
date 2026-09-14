# Legal Retrieval Architecture v2

## Principles

1. **Retrieval is Deterministic**
   The corpus is authoritative. The system cannot invent facts or "fall back" implicitly to assumptions. If a legal concept requires evidence law and the corpus lacks it, the retrieval must explicitly yield a `CORPUS_COVERAGE_GAP`.

2. **Embedding Profiles are Strict**
   An embedding model's dimensions and spatial properties define a specific topological profile. Stored embeddings must EXACTLY match the requested profile. If the environment requests `bge-m3` but the vectors were ingested as `nemotron-embed`, the retrieval will yield a `PROFILE_MISMATCH` and degrade gracefully (lexical-only or failure) rather than crashing or performing invalid cosine similarity.

3. **Separate Retriever Interfaces**
   Retrieval is no longer a monolithic task. Different authority types have different scoring properties:
   - **Statutes**: Exact references, hierarchy navigation. Use `StatuteRetriever` -> `StatuteCandidate`.
   - **Precedent**: Factual overlap, court hierarchy, legal effect. Use `PrecedentRetriever` -> `PrecedentCandidate`.
   - **Evidence**: Grounded in the client's documents. Use `EvidenceRetriever`.

4. **Sufficiency over "Completion"**
   The agent graph reaching the end of its loop does not mean research is complete. Completion is now a deterministic property based on the corpus capabilities and retrieved outcomes.
   - `SUFFICIENT`: Authorities explicitly cover the needed domains.
   - `INSUFFICIENT`: Open questions or gaps remain.
   - `CORPUS_COVERAGE_GAP`: The question is answerable, but the required domain (e.g. maritime law) is un-ingested.

## Deterministic Corpus Pathing

Historically, `corpus.sqlite3` suffered from pathing bugs depending on the startup CWD. This has been resolved via `LegalCorpusLocation.get_absolute_path()`, mapping deterministically to `<swaneeti_data_dir>/legal/corpus.sqlite3` irrespective of execution root.

## Diagnostic Feedback

All responses emit a robust diagnostic packet, warning the caller explicitly about:
- Incomplete historical coverage.
- Unknown passage roles or unestablished binding status.
- Exact reference failures.
- Profile mismatches.

