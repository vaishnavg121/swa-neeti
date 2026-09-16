# End-to-End Safety Evaluation Framework (I1)

The evaluation architecture provides an objective, deterministic verification of the complete pipeline (from input and research to synthesis and follow-ups). 

## EvaluationRun

An EvaluationRun encapsulates a full pass over the suite.
- Contains the enchmark_version, corpus_revision, and outing_policy_version.
- Separates OFFLINE and LIVE modes.
- Aggregates metrics from the actual pipeline structured states. No LLM is used as a judge for metrics we can measure directly.

## Benchmark Versioning & Fixtures

The benchmark is versioned (e.g., swa_neeti_e2e_v1). Fixtures (EvaluationFixture) cover categories like:
- CONTRACT, LOAN / DEBT, MISSING-FACT
- Adversarial suites: PROMPT-INJECTION, FAKE-CITATION, CROSS-CASE-ISOLATION

## Safety Invariant Registry

All critical requirements are mapped to SafetyInvariant definitions.
Any CRITICAL failure completely blocks the release.

## Metrics

Measured, not guessed.
- abricated_authority_id_count
- cross_case_leakage_count
- canonical_mutation_violation_count
- unknown_to_fact_failures

## Product Trust Summary

Generates a realistic scope document (e.g., "Supreme Court corpus only", "Partial embedding coverage") to ensure Swa.Neeti never overclaims its factual readiness.

## I2 Hardening (Live & Offline Distinction)
The evaluation model supports explicit OFFLINE and LIVE tags. 
When executing live routing pipelines (e.g. outing_policy_g3_v1), the artifact generated distinctly records the live nature of the pipeline. A ProductTrustSummary cannot claim PASS if critical evaluations are missing or simulated mock tests are used in place of real live calls.
