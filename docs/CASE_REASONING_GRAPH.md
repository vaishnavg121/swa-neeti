# Case reasoning graph

M8 adds a deterministic relational layer over `CaseState`; it is not a generic knowledge graph and does not replace canonical state. `CaseReasoningGraphBuilder` rebuilds version `m8-v1` from the current case state, case-scoped evidence repository, statute corpus, and case-law corpus. `source_revision` hashes the serialized state and attached document hashes. Derived graph state is therefore not persisted.

## Typed model

Node types are case facts, missing facts, candidate document facts, evidence chunks, documents, issues, research questions, statute provisions, judgments, judgment paragraphs, legal propositions, arguments, contradictions, research gaps, material facts, and hypothetical case-turn scenarios. A graph ID is `<node-type>:<canonical-id>` and never replaces the underlying fact, chunk, legal-node, judgment, paragraph, issue, or argument ID.

Edges use explicit relations: `CONTAINS`, `SUPPORTED_BY`, `CONTRADICTED_BY`, `MENTIONED_BY`, `DERIVED_FROM`, `RAISES_ISSUE`, `RELEVANT_TO`, `GOVERNED_BY`, typed statute/precedent support, `CITES`, argument direction, dependencies, blocking, materiality, and conditional change. Every edge carries its originating component and object IDs, evidence/authority IDs where applicable, a deterministic rule ID, categorical confidence, timestamp, and validation status.

Candidate document facts remain candidates. Resolved judgment citations alone create `CITES` edges. Evidence may support facts but cannot act as legal authority; statutes and precedents may support law but cannot prove factual events. Case-turn scenarios always remain hypothetical.

## Validation and queries

`CaseReasoningGraphValidator` fails closed on unknown or cross-case identities, missing provenance, wrong authority types, untraceable evidence quotes, unknown statutes/judgments/paragraphs, unsupported legal propositions, candidate promotion, or a scenario represented as fact. Fabricated graph nodes and edges are expected to remain zero.

`CaseGraphQueryService` exposes typed operations for fact support and contradiction, issue evidence and authority, arguments, unresolved dependencies, case turns, and provenance. Traversal is deterministic, cycle-safe, and bounded by depth and node count (defaults: depth 3, 100 nodes). It does not accept arbitrary graph query text.

## Reconciliation and support matrices

`DocumentFactReconciler` classifies candidates as corroborating, contradicting, potentially resolving a missing fact, new/unverified, duplicate, or ambiguous. Explicit ISO dates are normalized while original text remains intact. Duplicate document hashes are not independent corroboration. Conflicts become unresolved contradiction nodes rather than truth decisions.

For each issue, `SupportMatrixService` groups established and candidate facts, supporting/contradicting evidence, missing facts, statutes, precedent, research gaps, arguments, and case turns. Evidence sufficiency is qualitative (`sufficient_for_preliminary_analysis`, `partial`, `conflicting`, or `insufficient`) and is not a proof or outcome probability.

## API and frontend

The API exposes graph summaries, per-issue support matrices, and bounded provenance traces; full internal graph payloads, vectors, paths, prompts, and hidden reasoning are not returned. The Next.js reasoning map expands the support matrix by issue and visibly separates facts, evidence, law, precedent, arguments, uncertainties, and conditional case turns. Deleting or adding evidence marks the analysis stale.
