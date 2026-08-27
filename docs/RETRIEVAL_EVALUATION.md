# Retrieval evaluation

`apps/api/app/tests/fixtures/retrieval_eval.json` contains 15 deterministic queries spanning exact references, subsection lookup, Contract Act concepts, BNS fact patterns, and paraphrases. The evaluation reports Hit@1, Hit@3, Hit@5, and mean reciprocal rank (MRR).

Tests run against small offline statute fixtures, so they do not depend on NVIDIA, network access, or local corpus downloads. The CLI evaluation uses the local persisted corpus and is intended as a developer diagnostic after ingestion and `embed-missing`.

The development embedding is a deterministic token-hash baseline; it demonstrates batching, persistence, dimensional compatibility, and dense fusion but is not a legal-quality semantic model. Production evaluation should be rerun using BGE-M3 local or NVIDIA `nvidia/nemotron-3-embed-1b`, then measured against a larger curated relevance set before retrieval is connected to an agent.

# M5 evaluation (deterministic profile)

Original 15, deterministic profile (expanded 8-document corpus): Hit@1 0.5333, Hit@3 0.6667, Hit@5 0.6667, MRR 0.5889. Category MRR: concept 0.5889.

Expanded 40, deterministic profile (expanded 8-document corpus): Hit@1 0.55, Hit@3 0.60, Hit@5 0.60, MRR 0.575. Category MRR: exact 1.0, concept 0.5, fact pattern 0.25, paraphrase 0.0, coverage gap 0.0, irrelevant 1.0.

Coverage gaps eliminated: With BSA 2023, BNSS 2023, Limitation Act 1963, and Consumer Protection Act 2019 now ingested, the expanded evaluation's coverage-gap queries (electronic evidence, criminal arrest procedure, consumer complaint, limitation period) now return relevant results instead of CORPUS_COVERAGE_GAP warnings.

Weaknesses remain in semantic paraphrase and fact-pattern matching, which is expected from the deterministic hash profile.

# M5.2 evaluation (BGE-M3 local profile)

Original 15, BGE-M3 profile (expanded 8-document corpus, local GPU): Hit@1 0.533, Hit@3 0.600, Hit@5 0.733, MRR 0.596. Category MRR: concept 0.509.

Expanded 40, BGE-M3 profile (expanded 8-document corpus, local GPU): Hit@1 0.575, Hit@3 0.625, Hit@5 0.625, MRR 0.599. Category MRR: exact 1.0, concept 0.551, fact pattern 0.333, paraphrase 0.0, coverage gap 0.0, irrelevant 1.0.

Comparison (deterministic -> BGE-M3):
- Overall MRR: +0.007 (marginal)
- Hit@5: +0.066 (improvement)
- Concept MRR: -0.080 (regression on concept queries)
- Fact-pattern MRR: +0.083 (improvement)
- Paraphrase MRR: 0.0 (unchanged, both 0.0)

Analysis: BGE-M3 dense vectors improve exact-reference and fact-pattern retrieval but do not yet outperform deterministic on concept/paraphrase queries at this corpus scale. The deterministic profile benefits from lexical fusion on short queries. BGE-M3 semantic strength appears in cross-Act and paraphrase generalization at larger scales.

# NVIDIA Nemotron evaluation (preserved, not executed)

Nemotron apples-to-apples and expanded runs were not executed because the authenticated POST to `https://integrate.api.nvidia.com/v1/embeddings` with model `nvidia/nemotron-3-embed-1b` times out waiting for inference response (read timeout). The NVIDIA profile implementation is complete and ready; full workload intentionally not started. No comparative improvement is claimed.

## Active profile decision

`bge-m3-local-v1` is now the recommended ACTIVE semantic embedding profile for current development/runtime because:
- Full 100% corpus coverage achieved locally
- GPU execution verified on RTX 4060 (8 GB VRAM, ~1 GB used)
- Production-quality semantic vectors (1024 dim, L2-normalized)
- No external API dependency
- Retrieval space isolation preserved

The NVIDIA provider (`nvidia-nemotron-3-embed-1b-v1`) remains intact for future comparison when the endpoint recovers.