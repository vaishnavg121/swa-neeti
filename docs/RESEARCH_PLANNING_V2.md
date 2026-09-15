# Phase C2: Issue-Directed Research Planning & Ontology-Guided Statute Retrieval

## 1. Architectural Philosophy
Swa.Neeti v2 research shifts from generic, document-level similarity matching to **issue-directed, ontology-guided research planning**. 
The system does not jump straight from "raw user input" to "find cases." Instead, it creates a deterministic path:
1. **Case State Projection** (Bounded context)
2. **Issue Proposal** (Hypothesis generation)
3. **Research Questions** (Source-directed queries)
4. **Statute-First Retrieval** (Query execution)
5. **Relevance Classification** (Validation and evaluation)
6. **Precedent Handoff** (C3 seeding)

## 2. Research Context Builder
Instead of dumping the entire `CaseState` into LLM prompts, `ResearchContextBuilder` deterministically projects only what is needed. 
- `for_case`: Projects the entire case for initial issue hypothesis generation.
- `for_issue`: Projects the case scoped for answering a single active issue.

## 3. Issue Lifecycle
Issues are proposed by LLMs as `CandidateLegalIssue` and undergo deterministic validation:
- `CANDIDATE`: Initial proposal.
- `ACTIVE`: Validated, de-duplicated (via `semantic_key`), and materially tied to the case.
- `SUPERSEDED`: Replaced by a more specific or accurate issue.

## 4. Legal Requirements vs. Factual Gaps
A critical distinction in C2 is separating missing facts from missing legal research.
- **Factual Gap**: "When was repayment due?" -> Clarification needed from user/evidence.
- **Research Gap**: "What limitation provision governs this claim?" -> ResearchQuestion generated.

## 5. Statute-First Planner
`StatutePlanner` converts `ResearchQuestion`s into bounded `ResearchQuery` variants (max 4).
- **Exact Reference First**: If the user or context mentions a specific section or act, an `EXACT_REFERENCE` query is generated and prioritized.
- **Legal Concept / Fact Pattern**: Used for broader semantic retrieval.

## 6. Relevance classification & Validation
Before LLM relevance is assessed, candidates are deterministically validated for existence in the authoritative corpus (`corpus.get_chunk_provenance`).
Then, `RelevanceEvaluator` assigns `HIGH`, `MEDIUM`, `LOW`, or `REJECT` along with a concise `why_relevant` explanation.

## 7. Precedent Handoff (C3)
C2 generates `PrecedentResearchSeed` objects for each issue that has validated statutory provisions. This ensures that C3 (Precedent Retrieval) is seeded with statutory overlap, rather than raw intake similarity.

## 8. Sufficiency Integration
C2 respects the C1 `ResearchSufficiencyService`. If statute research concludes but precedent research is required (deferred to C3), the sufficiency status accurately reflects `PARTIAL` rather than prematurely declaring `RESEARCH_COMPLETE`.
