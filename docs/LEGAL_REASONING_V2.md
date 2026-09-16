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
