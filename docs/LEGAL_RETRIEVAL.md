# Legal retrieval (M2)

```
typed query -> deterministic query analysis -> metadata/temporal filters
             -> exact lookup + lexical search + dense search
             -> Reciprocal Rank Fusion -> deterministic reranking
             -> provenance-preserving retrieval packet
```

`LegalSearchQuery` carries jurisdiction, date, document and type filters, exact references, concepts, and result limit. `parse_query()` recognises BNS and Contract Act forms such as `BNS Section 318`, `BNS 318(4)`, `Contract Act s. 10`, and `Article 21`; this does not require an LLM.

Exact matches are given an explicit score of 5 (6 for an explicitly requested subsection) before fuzzy signals. A directly referenced section is preferred over its child context. Metadata and effective-date filtering occur before retrieval scoring. A version outside known effective bounds is excluded; unknown bounds are represented as `UNKNOWN_VERSION_COVERAGE` rather than silently assumed valid.

## Hybrid retrieval

Lexical scoring is a deterministic term-overlap baseline over `retrieval_context`. Dense search uses the configured embedding provider; SQLite performs a bounded cosine comparison over persisted vectors, while PostgreSQL DDL reserves `vector` and `tsvector` representations for pgvector/FTS.

The lists are combined with Reciprocal Rank Fusion: `score(d) = Σ 1 / (60 + rank_i(d))`. This avoids assuming lexical and cosine scores are comparable. The deterministic reranker then uses RRF, exact-reference signal, lexical/dense relevance, temporal status, and a small authority adjustment. Authority is applied only to results with a relevance signal, so it cannot elevate unrelated law.

Every result carries source URL, source/document/version/node/chunk IDs, authority metadata, temporal status, raw scores, and hierarchy context. A dense-only hit without lexical corroboration or an explicit reference is withheld to avoid confident results for irrelevant questions. Coverage warnings make clear that an absent result is not proof that Indian law is absent.

## CLI and API

From `apps/api`:

```powershell
python -m app.cli legal embed-missing --database ..\..\data\legal\corpus.sqlite3
python -m app.cli legal search "BNS Section 318" --database ..\..\data\legal\corpus.sqlite3
python -m app.cli legal inspect-ranking "agreement free consent" --database ..\..\data\legal\corpus.sqlite3
python -m app.cli legal evaluate --database ..\..\data\legal\corpus.sqlite3
```

`POST /api/legal/search` accepts the typed query model for development inspection only; it is deliberately not wired into the user-facing M0 case analysis.
# M5 retrieval profiles

Dense retrieval explicitly selects one embedding profile. Lexical retrieval, exact references, filters, RRF, and authority-aware reranking remain active. Article forms such as `Article 21` and `Article 19(1)(a)` and named references for BSA, BNSS, IT Act, Limitation Act, Consumer Protection Act, BNS, Contract Act, and the Constitution are parsed centrally.
