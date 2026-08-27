# Legal versioning

Legal text is never overwritten. A `LegalDocument` has one or more `LegalDocumentVersion` records, each with source and content hashes, ingestion time, optional effective-from/to, publication, commencement, repeal, and supersession fields.

For M1, the verified India Code downloads are honestly marked as currently acquired official text. The system does not infer full amendment history from a PDF. `historical_coverage` and `version_confidence` expose that limitation rather than fabricating dates or relationships.

Date-aware retrieval must filter a version only where its effective boundary is known. An unknown boundary is not evidence that a version was effective. The PostgreSQL schema allows multiple versions of the same legal path and supports future `supersedes`, `repeals`, `amends`, and `corresponds_to` relationships.

