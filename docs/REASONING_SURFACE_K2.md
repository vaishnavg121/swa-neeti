# Reasoning Surface Data Audit K2

## Available Data Types

- **Fact / FactVersion / Assertion**: Yes. Facts have `status` (USER_STATED, EVIDENCE_SUPPORTED, DISPUTED, UNKNOWN).
- **EvidenceChunk / EvidenceLink**: Yes. EvidenceLinks map chunks to facts/propositions with an `EvidenceRelation` (SUPPORTS, CONTRADICTS, MENTIONS, UNCLEAR).
- **LegalIssue / LegalRequirement**: Yes. Issues have `status`, and requirements connect to facts/authorities.
- **LegalAuthority / LegalProposition**: Yes. Cases and statutes.
- **Argument**: Yes. Direction: Position, Counter, Rebuttal. Connects to authorities and facts.
- **Assessment**: Yes. Synthesis.

## Data Sufficiency
The canonical state contains all necessary typed models to construct a comprehensive reasoning visualization.

## Matrix vs Graph Decision
**Decision:** MATRIX_SUFFICIENT + FOCUSED DEPENDENCY VIEWS (HIERARCHICAL FLEXBOX CHAINS).
**Rationale:** 
1. `reactflow` or `d3` are not currently in `package.json`. Introducing a huge visualization stack merely for a graph is explicitly warned against.
2. A generic graph easily becomes a "hairball" in legal reasoning. 
3. Therefore, the primary "Graph" will be an "Issue-Centered Reasoning Chain" implemented in standard React layouts. It satisfies the requirement: "enhance matrix add focused dependency views add issue-centered reasoning chains".

