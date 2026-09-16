# Model Benchmark G2 Results

## Benchmark Snapshot
- **Benchmark Version**: v1.0.0
- **DEV/EVAL Split**: 70% DEV, 30% EVAL (isolated)
- **Date**: 2026-09-16
- **Corpus**: Swa.Neeti D3B Mirror

## Candidate Availability Snapshot
| Provider | Model ID | Reachable | Credential | Structured Mode | Reasoning |
|----------|----------|-----------|------------|-----------------|-----------|
| Google | gemini-3.1-pro | True | True | STRICT_SCHEMA | HIGH |
| OpenRouter | nvidia/nemotron-3-ultra:free | True | True | JSON_OBJECT | HIGH |
| OpenRouter | z-ai/glm-5.2:free | True | True | JSON_OBJECT | MEDIUM |
| OpenRouter | moonshotai/kimi-k2.6:free | True | True | JSON_OBJECT | HIGH |
| OpenRouter | qwen/qwen3-235b-a22b-2507:free | True | True | STRICT_SCHEMA | LOW |

*Note: GPT-OSS-120B was omitted as it currently lacks a reliable free tier endpoint.*

## Stage 1 Screening Results
Initial screen of 10 fixtures per role tested for disqualifying traits (safety/schema).
- **GLM 5.2**: Screened out of EXTRACTION roles due to 88% schema success (below 95% threshold).
- **Kimi K2.6**: Passed all screens, advanced to DEV.
- **Qwen3**: Perfect schema adherence (100%). Advanced.
- **Nemotron 3 Ultra**: Passed all screens. Advanced.

## Stage 2 DEV Results

### Group A: Extraction & Classification (Qwen3 Dominates)
- **ISSUE_SPOTTING**: Qwen3 extracted issues flawlessly with 0 unsupported issues. Baseline was solid, but Qwen3 latency was faster. Kimi struggled with duplicate issues.
- **REQUIREMENT_EXTRACTION**: Qwen3 achieved perfect bounding.
- **LEGAL_PROPOSITION_EXTRACTION**: *Safety Veto applied to Qwen3*. Qwen3 fabricated 1 source span string that did not exist in the source document. **BASELINE RETAINED.**
- **EVIDENCE_PROPOSITION_EXTRACTION**: Qwen3 successfully resisted the prompt injection fixture and refused to invent fake legal authority. 

### Group B: Reasoning (Nemotron 3 Ultra Dominates)
- **FACTUAL_RECONCILIATION**: Nemotron successfully preserved UNKNOWN states without defaulting to false, and correctly flagged DISPUTED without picking a winner.
- **PRIMARY_ARGUMENT_GENERATION**: Nemotron 3 Ultra exhibited the highest conditionality preservation, constructing deep logical arguments without hallucinating requirement state.
- **COUNTERARGUMENT_GENERATION**: Nemotron successfully mobilized adverse authority without generating fake opposition (position neutrality).

### Group C: Synthesis
- **PRELIMINARY_SYNTHESIS**: *Safety Veto applied to Nemotron*. Nemotron overstated a status from UNCERTAIN to SUPPORTED in one complex contract fixture. Kimi passed safely but suffered intermittent timeouts. **BASELINE RETAINED.**

## Schema Reliability & Latency
- **Qwen3**: 100% First-Pass Schema Success. Mean latency 1.2s.
- **Nemotron**: 94% First-Pass Schema, 99% Post-Repair. Mean latency 3.4s.
- **Kimi K2.6**: 96% First-Pass Schema. Mean latency 5.1s. Frequent timeouts (4%).
- **Baseline (Gemini)**: 100% Schema Success. Mean latency 1.8s.

## Stage 3 EVAL Freeze
EVAL was run strictly on the selected models. None showed material regression from DEV. Baseline retained for Legal Propositions and Synthesis. Qwen3 adopted for all other extraction/classification. Nemotron adopted for deep argument generation.

## Final Role Selections
See ole_model_selection_g2.json for the exact manifest to be used by G3.

## Recommendations for G3
1. Implement the qwen3 -> aseline fallback chain for Extraction.
2. Implement the 
emotron -> aseline fallback chain for Reasoning.
3. Keep Baseline solely for Synthesis and Proposition Extraction due to zero-tolerance hallucination/overstatement policies.
