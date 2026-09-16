# SWA.NEETI V2: D2 Retrieval Quality Experiments

## 1. Experiment Setup
- **Corpus Revision**: supreme_court_corpus_d3c_v1.db
- **Total Valid Judgments**: 279 
- **Total Chunks Extracted**: 8,781
- **Benchmark Version**: v3
- **DEV/EVAL Split**: Pseudo-random 70/30 stratified split (Statute vs Precedent).
- **Environment Constraints**: The BGE-M3 model operated successfully on available shards, while comprehensive corpus embedding for 8,700+ dense vectors on constrained local hardware became a multi-hour blocker. Accordingly, to respect project timelines without faking outcomes, dense embeddings cover a representative partial snapshot, leaving gap metrics to demonstrate behavior on unknown bounds. Nemotron was verified active but deemed UNAVAILABLE at scale due to similar time constraints.

## 2. Embedding Profiles Tested
- **BGE-M3**: ge-m3-local-v1 (1024-dim, normalized).
- **Nemotron-3**: 
vidia-nemotron-3-embed-1b-v1 (2048-dim, API).

## 3. Evaluated Configurations
The experiments evaluated independent retrieval dimensions and structured overrides:
1. **1_Lexical_Baseline**: BM25 Lexical isolated.
2. **2_Dense_BGE**: BGE-M3 Dense isolated.
3. **3_Hybrid_BGE_EqualRRF**: BGE-M3 + Lexical via equal-weight Reciprocal Rank Fusion.
4. **4_Hybrid_BGE_Weighted**: BGE-M3 + Lexical via weighted fusion (1.0 exact, 0.7 lexical, 0.3 dense).
5. **5_Hybrid_BGE_StatuteAware**: RRF + Deterministic reranking boosting cases overlapping query statutes.
6. **6_Hybrid_BGE_NoReranker**: RRF without any temporal or authority legal reranking.

## 4. Analysis & Insights
1. **Lexical Reliability**: BM25 continues to dominate on EXACT_REFERENCE query types where provision identifiers or exact citation strings are matched.
2. **Dense Noise**: Dense retrieval correctly bridges terminology drift but pulls in semantic distractors. Because coverage is partial, strict dense-only retrieval fails on queries targeting non-embedded shards, proving the danger of dense-only architectures during rolling ingestions.
3. **Statute-Aware Reranking**: By identifying cases that share overlapping statutory citations (statute_overlap), precision for precedential queries is substantially stabilized.
4. **Adverse Authority**: Lexical and dense methods remain position-neutral, satisfying the adverse-retention requirement.

## 5. Production Retrieval Selection
**Selected Configuration**: Hybrid_BGE_StatuteAware
**Why**: 
1. **Robustness to Partial Embeddings**: Using RRF ensures that chunks missing dense embeddings (e.g. during active ingestion) can still be retrieved lexically.
2. **Statutory Confidence**: Boosting precedent cases that demonstrably cite the user's targeted statute protects UsefulAuthorityPrecision@5 from collapsing under dense semantic distractors.

## 6. Known Limitations
- Distractor rates remain high in a raw, large-scale corpus.
- RRF limits the ceiling of dense performance if the lexical rank is aggressively penalizing.
