# Legal Reasoning Engine (V2)

Phase F introduces the Legal Reasoning Engine, which explicitly evaluates case facts against retrieved legal authorities to produce deterministic issue analyses.

## Architecture: Issue -> Requirement -> Fact + Law

The core philosophy of the V2 reasoning engine is that legal conclusions (e.g. Issue Analysis) must be derived systematically from fine-grained Legal Requirements.

**LegalIssue**: A distinct legal question to be resolved (e.g., "Is the claim barred by limitation?").
  ? **LegalRequirement**: The constituent elements or rules that must be satisfied to resolve the issue (e.g., "Action filed within 3 years of cause of action").
      ? **Factual Dependencies**: Links to canonical facts (e.g., "Date of default").
      ? **Legal Dependencies**: Links to authoritative rules (e.g., "Limitation Act, 1963").

## Factual Dependencies & Epistemic States

Requirements map directly to the \DerivedFactualState\. Epistemic state strictly governs requirement evaluation:
- \SUPPORTED\: Requirement fact is proven by evidence.
- \CONTRADICTED\ / \DISPUTED\: Evidence conflicts. Requirement is flagged as \DISPUTED\.
- \UNCERTAIN\: User asserted fact, unverified by evidence. Requirement is flagged as \UNCERTAIN\.

## Legal Dependencies & Authority

Requirements trace their provenance to \CandidateLegalProposition\ nodes, which trace back to explicit authorities (Statutes or Precedents). 
- If a requirement lacks legal authority, its status degrades to \INSUFFICIENT_RESEARCH\.
- If a requirement is supported by a precedent, but opposed by an adverse precedent, its status becomes \UNCERTAIN\ (mixed authority).

## Deterministic Evaluator (\RequirementEvaluator\)

The \RequirementEvaluator\ acts as a deterministic reasoning gatekeeper. It strictly guarantees that:
1. Research coverage gaps automatically yield \INSUFFICIENT_RESEARCH\.
2. Disputed facts yield \DISPUTED\ requirement evaluations.
3. Only safe, unambiguous conditions are upgraded to \SATISFIED\.

## Issue Analysis Aggregation (\IssueAnalyzer\)

The \IssueAnalyzer\ projects Requirement Evaluations into a structured \IssueAnalysis\.
- **SUPPORTED**: All REQUIRED requirements are SATISFIED.
- **NOT_SUPPORTED**: At least one REQUIRED requirement is UNSATISFIED.
- **MIXED / UNCERTAIN**: One or more REQUIRED requirements are DISPUTED or UNCERTAIN.
- **INSUFFICIENT_RESEARCH**: The underlying research is incomplete.

## Conditional Reasoning & Scenarios

When facts are disputed, the system can generate \ConditionalReasoningBranch\ structures (e.g. "If the date was X -> Satisfied, If the date was Y -> Unsatisfied"). 
These remain isolated from the canonical IssueAnalysis to prevent premature conclusion generation.

## Persistence & Staleness

All reasoning outputs (Requirements, Evaluations, Analyses) are **Derived State**. They are persisted in the \AnalysisRunResult\ and tagged with the \input_case_revision\.
If the canonical case is modified (e.g., user adds a new fact), the \case_revision\ increments, and the cached Analysis Run instantly becomes stale. 
The LLM cannot alter the canonical truth; it merely assists in projecting it.



## F2B: Grounded Argument Population Pipeline

The F2B pipeline takes the structural rules established in F2 and implements a bounded, deterministic LLM context pipeline to populate the argument tree. 

- **ArgumentContextBuilder**: Compiles a strict contextual snapshot containing only relevant epistemic_states, explicitly mapping DISPUTED and UNKNOWN boundaries. It exposes material CORPUS_COVERAGE_GAP research gaps so that the LLM cannot confidently invent arguments when case law is missing.
- **ID Validation**: ArgumentValidator ensures that LLM-generated arguments reference strictly provided act_ids and legal_proposition_ids. Hallucinated source IDs are automatically rejected.
- **Counterarguments & Rebuttals**: Bounded explicitly. The LLM is given the primary argument and adverse authority, and directed to target a specific AttackType (e.g. FACTUAL_CONTRADICTION, DISTINGUISHABILITY). Max depth is strictly limited to 3 (Argument -> Counterargument -> Rebuttal).
- **ArgumentStatusResolver**: The strength/status of an argument is *not* determined by the LLM. It is deterministically derived from its premises. If an argument depends on a DISPUTED fact, its status is CONDITIONAL. If it ignores a research gap, its status is INSUFFICIENT_RESEARCH. If there is adverse authority, it becomes PARTIALLY_SUPPORTED or UNCERTAIN.
- **Deduplication**: ArgumentDeduplicator computes signatures over (Type, Requirements, Facts, Authorities) to collapse similar logical claims, ignoring semantic wording differences.
- **Metrics Evaluator**: The pipeline calculates 
equirement_grounding_rate, abricated_fact_id_count, etc., to continuously benchmark the model's adherence to epistemic boundaries.

### F3 Input Contract

F3 will receive the full ArgumentSet (which is safely persisted in the AnalysisRunResult without mutating the canonical case). F3 will synthesize these grounded trees into cohesive document-level or case-level summaries, relying securely on the deterministic validity of the F2 graph.



## F3: Grounded Preliminary Synthesis

F3 converts the mathematically grounded logic of F1 and F2 into a user-readable PreliminaryAssessment. 

**Critical Boundary**: F3 performs ZERO new reasoning. It is explicitly forbidden from discovering new law, inventing facts, resolving disputed dependencies, or producing final legal outcomes/predictions.

- **SynthesisContextBuilder**: Packages derived IssueAnalysis and ArgumentSet states safely, avoiding flattening epistemic nuances (e.g. USER_ASSERTED vs SUPPORTED vs DISPUTED).
- **SynthesisClaim and SourceRef**: The model outputs SynthesisClaim objects rather than giant markdown essays. Every claim must provide deterministic references (act_ids, uthority_ids). SourceRef safely abstracts factual/legal metadata without exposing raw instruction blocks to the LLM.
- **SynthesisValidator**: 
  - Validates all generated IDs against the allowed context array (fails closed on hallucination).
  - Explicitly enforces **status boundary limitations**: if a claim relies on a DISPUTED fact or UNCERTAIN requirement, it cannot assert SUPPORTED status. 
  - Prevents outcome prediction when CORPUS_COVERAGE_GAP is present.
  - Generates validation warnings for dverse_authority_omission.
- **Deterministic Fallback**: If the LLM call fails, hallucinated, or times out, a fallback renderer compiles the IssueAssessmentSummary structurally from F2 states (sacrificing prose fluidity to guarantee safety and uptime).
- **Persistence**: PreliminaryAssessment is persisted atomically within AnalysisRunResult, subject to the same case_revision staleness logic as F1 and F2.
