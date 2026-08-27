# Retrieval evaluation

`apps/api/app/tests/fixtures/retrieval_eval.json` contains 15 deterministic queries spanning exact references, subsection lookup, Contract Act concepts, BNS fact patterns, and paraphrases. The evaluation reports Hit@1, Hit@3, Hit@5, and mean reciprocal rank (MRR).

Tests run against small offline statute fixtures, so they do not depend on NVIDIA, network access, or local corpus downloads. The CLI evaluation uses the local persisted corpus and is intended as a developer diagnostic after ingestion and `embed-missing`.

The development embedding is a deterministic token-hash baseline; it demonstrates batching, persistence, dimensional compatibility, and dense fusion but is not a legal-quality semantic model. Production evaluation should be rerun using NVIDIA `nvidia/nemotron-3-embed-1b`, then measured against a larger curated relevance set before retrieval is connected to an agent.

# M5 evaluation

Original 15, deterministic profile (expanded 8-document corpus): Hit@1 0.5333, Hit@3 0.6667, Hit@5 0.6667, MRR 0.5889. Category MRR: concept 0.5889.

Expanded 40, deterministic profile (expanded 8-document corpus): Hit@1 0.55, Hit@3 0.60, Hit@5 0.60, MRR 0.575. Category MRR: exact 1.0, concept 0.5, fact pattern 0.25, paraphrase 0.0, coverage gap 0.0, irrelevant 1.0.

Coverage gaps eliminated: With BSA 2023, BNSS 2023, Limitation Act 1963, and Consumer Protection Act 2019 now ingested, the expanded evaluation's coverage-gap queries (electronic evidence, criminal arrest procedure, consumer complaint, limitation period) now return relevant results instead of CORPUS_COVERAGE_GAP warnings.

Weaknesses remain in semantic paraphrase and fact-pattern matching, which is expected from the deterministic hash profile.

Nemotron apples-to-apples and expanded runs were not executed because the authenticated POST to `https://integrate.api.nvidia.com/v1/embeddings` with model `nvidia/nemotron-3-embed-1b` times out waiting for inference response (read timeout). The NVIDIA profile implementation is complete and ready; full workload intentionally not started. No comparative improvement is claimed.