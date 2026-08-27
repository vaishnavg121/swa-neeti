# Ingestion pipeline

```
acquire -> raw artifact -> extract -> normalize -> parse hierarchy -> validate -> chunk -> persist -> optional embed
```

`LegalSourceAdapter` acquires an official file; `LocalFileAdapter` supports an intentionally supplied downloaded artifact. Extraction is separate from legal parsing: `PlainTextExtractor` and `PdfTextExtractor` produce text, then `IndianStatuteTextParser` recognises parts, chapters, sections/articles, subsections, clauses, provisos, and explanations.

The parser handles India Code PDF tables of contents by reusing the same legal path when the full body repeats a heading. Exact extracted text is retained on every node. Chunking is legal-boundary based: sections/articles and child legal units are chunks, with a retrieval context made from document, ancestor headings, and the exact text. There is no default fixed-token splitting.

Validation rejects zero sections/articles, duplicate paths in a parsed version, empty nodes, orphaned nodes, suspiciously short extractions, and non-monotonic sequences. Persistence occurs only after validation. Parsing remains complete when embeddings are skipped; an embedding failure produces a failed run before the parsed corpus is written.

Useful commands: `ingest`, `list-documents`, `inspect-document`, `inspect-section`, `validate-corpus`, and `corpus-stats`. The CLI uses SQLite for local developer inspection; Postgres DDL is in `app/legal/migrations/001_legal_corpus.sql`.

