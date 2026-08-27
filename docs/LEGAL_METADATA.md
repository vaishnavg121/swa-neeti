# Legal metadata

`app/legal/models.py` is the canonical M1 legal schema.

| Model | Purpose |
| --- | --- |
| `LegalSource` | Publisher, source type, jurisdiction, authority class/rank, official status, and base URL. |
| `LegalDocument` | Stable identity for an Act, Constitution, rule, judgment, or other legal document. |
| `LegalDocumentVersion` | Version identity, effective/date bounds, source and content hashes, provenance URL, historical coverage, and confidence. |
| `LegalNode` | Exact legal hierarchy node: part, chapter, section/article, subsection, clause, proviso, explanation, etc. |
| `LegalChunk` | Retrieval-ready derivative retaining node, path, effective dates, source, authority, exact text, and context separately. |
| `LegalCitationRef` | Stable deterministic citation identity; never LLM-generated. |
| `IngestionRun` / `IngestionError` | Outcome, statistics, and safe failure record. |

Every chunk is traceable: `chunk -> node -> version -> document -> source`. `legal_path` is stable and human-readable (for example `bns-2023/section-318`). It is unique **within a version**, so historical versions can share the same legal path without overwriting each other.

M2 adds persisted optional `embedding` and `embedding_model` fields. Vectors from different models are visible in corpus statistics and must not be silently mixed by a production retriever.

Unknown dates remain `null`. `is_effective_on()` returns false if an effective-from date is unknown, avoiding a false assertion that text was in force.
# M5 metadata

Official identifiers and canonical government URLs are recorded for all target registry entries. The Constitution artifact records its 1 May 2024 consolidation date. Where a current artifact does not establish historical coverage, historical applicability remains unknown.
