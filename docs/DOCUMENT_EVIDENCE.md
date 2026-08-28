# Document evidence

PDF, plain-text, and Markdown uploads are validated, extracted, chunked with exact page/line provenance, and scoped to one case. Browser upload uses raw request bodies plus a sanitized filename header; the 50 MB limit and media/signature checks run server-side. Textless PDFs are marked `ocr_required`; M8 does not perform OCR.

The production evidence profile is local BGE-M3 (`bge-m3-local-v1`, 1024 dimensions) when its runtime packages and weights are installed. If that local runtime is unavailable, upload remains usable with lexical retrieval and returns an explicit warning; no hosted fallback receives private evidence. Dense retrieval compares only the configured profile and matching dimensions.

Candidate facts are heuristically extracted as untrusted candidates and reconciled without promotion. Fact-to-evidence relations come only from validated `FactEvidenceLink` records. Source inspection always displays exact extracted text separately from system analysis. Deletion cascades through versions, chunks, candidate facts, and evidence links and marks dependent analysis stale.

SQLite remains the local development store. PostgreSQL DDL is provided for durable evidence objects and isolated embedding profiles. Uploaded files, extracted runtime evidence, databases, and model caches are ignored and must not be committed.
