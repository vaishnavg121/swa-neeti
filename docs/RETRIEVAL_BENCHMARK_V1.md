# Swa.Neeti Retrieval Benchmark v1

## 1. Goal
The purpose of this benchmark is to provide a deterministic, metrics-driven evaluation harness for Phase D experiments (e.g. embedding changes, rerankers). It establishes a rigid ground-truth dataset tying qualitative legal queries to explicit, validated corpus chunk IDs (statutes and precedents).

## 2. Methodology
- **Ground Truth**: Curation is mapped manually to exact chunk IDs (e.g. `bns-2023-318` or `judg-karnataka-naseer`).
- **Graded Relevance**: 
  - 3 = HIGHLY_RELEVANT
  - 2 = RELEVANT
  - 1 = ACCEPTABLE
  - 0 = IRRELEVANT (Explicit Distractors)
- **UsefulAuthorityPrecision@5**: A bespoke legal metric. It counts the proportion of the top 5 results that score a 2 (RELEVANT) or 3 (HIGHLY_RELEVANT). Weak citations do not contribute to this score.

## 3. Metrics Computed
- **Recall@K (1, 3, 5)**: Has the system surfaced *any* acceptable authority?
- **Precision@K (1, 3, 5)**: Are the top results relevant?
- **MRR (Mean Reciprocal Rank)**: How quickly is the *first* relevant result found?
- **NDCG@5**: Normalized Discounted Cumulative Gain, factoring in the graded 0-3 scales.
- **Duplicate Rates (Before/After Dedup)**: Identifies if chunks from the same document flood the ranking.
- **Corpus Gap Detection**: True/False measure of whether the system successfully refused to answer out-of-domain queries.

## 4. Current Limitations
- **Corpus Size**: The precedent corpus is extremely small (curated list of 20-30 Supreme Court cases). As such, the number of viable benchmark questions is limited.
- **Corpus-Limited Benchmark**: Because of the above, we do NOT fabricate irrelevant questions to artificially inflate precision. The benchmark contains explicit gaps (e.g. Consumer Protection cases applied to criminal questions) to ensure false-positives are caught.

## 5. Execution
To run the benchmark (simulated pipeline against metrics):
```bash
$env:PYTHONPATH="apps/api"; python -m app.legal.evaluate_retrieval_v2
```
