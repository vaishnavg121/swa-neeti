# Swa.Neeti Domain Model v2

## Overview

The Swa.Neeti v2 architecture establishes a clean, typed, and tested foundation enforcing the following core principles:

1. **Proposition-Centric**: Every claim, fact, or legal statement is a `Proposition` that can be supported, contradicted, or superseded.
2. **Provenance-First**: Every proposition traces back to its exact source (user input, document, or legal authority) via a `ProvenanceRef`.
3. **Versioned**: Canonical facts maintain their history through `FactVersion`s, allowing corrections without destructive overwriting.
4. **Ontology-Constrained**: LLMs may propose, but they do not directly mutate canonical truth without passing through deterministic validators.

## The Three Layers

Swa.Neeti v2 cleanly separates the domain into three layers:

### 1. Domain Ontology
Defines what entity and relation types are legal. 
- Enums: `PropositionKind`, `FactStatus`, `AssertionSource`, `EvidenceRelation`, etc.
- Base Types: `Proposition`, `ProvenanceRef`

### 2. Canonical Case State (`CanonicalCase`)
The source of truth for the case. It contains:
- User assertions
- Documents and evidence chunks
- Clarification questions and user answers
- Accepted facts and their version history
- Explicit contradictions and corrections

**Core Invariants**:
- An `Assertion` does not automatically become an `AcceptedFact`.
- An `UNKNOWN`, `DECLINED`, or `AMBIGUOUS` clarification answer never creates a fact.
- A `Correction` explicitly supersedes an old `FactVersion` and creates a new one.

### 3. Derived Reasoning State (`DerivedReasoning`)
Recomputable state derived from the canonical case and external research. It contains:
- Candidate legal issues and requirements
- Retrieved legal authorities
- Generated legal propositions
- Arguments (Pro/Contra)
- Assessments (which can be `INSUFFICIENT_RESEARCH`)
- Scenario overlays (Hypotheticals)

**Core Invariants**:
- Hypothetical scenarios form an overlay and **never** mutate canonical facts.
- Legal authorities cannot be used as case-specific factual evidence, and vice-versa.
- Evidence relations like `MENTIONS` or `UNCLEAR` do not count as `SUPPORTS`.

## Entity Definitions

- **Assertion**: A raw claim made by a user or system.
- **Proposition**: A normalized, supportable statement (factual, evidentiary, legal, derived).
- **Fact**: A canonical factual slot (often tied to a `semantic_key` like `loan.amount`) containing a history of `FactVersion`s.
- **EvidenceChunk**: A raw text span from a document.
- **ClarificationQuestion**: A stable semantic query whose wording can change without losing its `semantic_key` identity.
- **LegalAuthority**: A source of law (Statute, Provision, Judgment, Paragraph).
- **Argument**: A directed logical structure linking premise propositions to a conclusion proposition, backed by authority references.
- **Assessment**: An evaluation of an issue's status based on arguments and unresolved requirements.
- **ScenarioOverlay**: An isolated reasoning context built on assumptions that do not pollute the base case.

## Relation Definitions (`RelationType`)

- `ASSERTS`: Links an entity to a proposition it claims.
- `DERIVED_FROM`: Provenance link.
- `SUPPORTS` / `CONTRADICTS` / `MENTIONS`: Evidence to proposition links.
- `SUPERSEDES`: Links a new fact version to the one it replaces.
- `RAISES`: E.g., a fact raises an issue.
- `REQUIRES` / `DEPENDS_ON` / `SATISFIES`: Logic links between issues, requirements, and propositions.
- `GOVERNED_BY`: Links a proposition to its authoritative source.
- `CONTAINS` / `INTERPRETS` / `CITES`: Document and authority links.
- `ESTABLISHES` / `DISCUSSES` / `APPLIES` / `DISTINGUISHES`: How an authority treats a legal proposition.
- `RESOLVES` / `ATTACKS`: Argument dynamics.

## Lifecycle Diagrams

### Fact Correction Lifecycle
```
[User Input] --> Correction(target=FactA, previous=v1, proposed=PropB)
                     |
                     v
               FactA.versions:
                 - v1 (status=ACCEPTED, superseded_by=CorrectionID)
                 - v2 (status=ACCEPTED, proposition=PropB) <-- Active Version
```

### Clarification Lifecycle
```
ClarificationQuestion(status=OPEN)
       |
       v
[User Answers "I don't know"]
       |
       v
ClarificationAnswer(disposition=UNKNOWN)
       |
       +--> (Validator rejects Fact creation)
       |
       v
ClarificationQuestion(status=UNKNOWN)
```

## Extension Strategy
New entity types should inherit from `BaseModel` and reside in their respective layers. New logic must be exposed as deterministic service functions in `services_v2.py` and enforce fail-closed validation.

## What A1 Intentionally Does NOT Implement
- A full cutover of the existing Swa.Neeti pipeline. V2 models coexist as a typed domain contract alongside the legacy V1 `CaseState`.
- Persistence mapping (PostgreSQL/Neo4j). Models use `UUID`s to prepare for relational mapping in Phase B.
- LLM prompt generation or retrieval engine rewrites.
