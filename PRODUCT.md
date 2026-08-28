# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS v4, shadcn/ui primitives (implied by component patterns). API: FastAPI (Python) on separate port. Live mode not yet configured.

## Users

**Primary**: Legal professionals (lawyers, paralegals, legal researchers) and law students in India who need to analyze case descriptions and get structured, grounded legal analysis with authoritative citations.

**Secondary**: Individuals with potential legal disputes who want preliminary understanding of their case structure, missing facts, and applicable legal issues before consulting counsel.

**Situation**: User has a natural-language case description (e.g., "I transferred ₹3 lakh to a friend who promised to return it in three months...") and needs immediate structured analysis: established facts, missing facts, preliminary legal issues, evidence gaps, and authoritative legal research.

**Job**: Transform unstructured case intake into a complete legal research workspace with facts, issues, evidence, arguments, and verified authority citations — all traceable to source.

## Product Purpose

Swa Neeti (सवा नीति) is a legal case workspace that ingests a plain-language case description and produces a structured, evidence-grounded legal analysis. It extracts facts, identifies missing facts, spots preliminary legal issues, runs bounded authoritative legal research against a curated Indian legal corpus (statutes + Supreme Court case law), and presents a reasoning graph with support matrices — never fabricating citations, statutes, or case law.

**Success means**: The user receives a complete, traceable analysis where every legal proposition links to an authoritative source chunk, every fact traces to the original intake or uploaded evidence, and the reasoning graph validates without cross-case leakage or unsupported promotions.

## Positioning

The meaningfully different mechanism: **Grounded case reasoning with zero fabrication guarantees**. Unlike general LLM legal tools, Swa Neeti:
- Runs a deterministic multi-stage agent pipeline (intake → missing facts → issues → research → synthesis)
- Retrieves only from a curated Indian legal corpus (8 central statutes + Supreme Court judgments)
- Enforces provenance validation at the reasoning graph layer (invalid edges rejected, orphan references flagged)
- Maintains strict case isolation — no evidence or authority leaks between cases
- Exposes the full reasoning trace (facts → evidence → authority → arguments → synthesis) for audit

A neighboring product could not truthfully copy the combination of: deterministic agent orchestration, curated Indian legal corpus with BGE-M3 embeddings, provenance-validated reasoning graph, and zero-fabrication safety counters.

## Operating Context

**Workflows**:
1. **Case creation**: User submits intake text → case created with `draft` status
2. **Analysis streaming**: SSE stream emits real-time events (facts extracted → missing facts → issues spotted → research planned → authorities retrieved → issues analyzed → sufficiency checked → graph built → validated → synthesis)
3. **Document upload**: PDF/TXT/Markdown evidence uploaded → chunked → embedded (BGE-M3) or lexical fallback → candidate facts extracted → reconciled against case facts
4. **Evidence review**: Evidence cards show exact text chunks with relations (supports/contradicts/mentions/unclear)
5. **Reasoning graph**: Validated graph with nodes (facts, issues, evidence, statutes, precedents, arguments) and edges (supports, contradicts, cites, resolves)
6. **Support matrices**: Per-issue view organizing factual support, legal authority, arguments, and gaps

**Environments**: Local development (FastAPI + Next.js), production deployment target not yet established.

**Documents/Materials**: User-provided case intake (text), uploaded evidence documents (PDF, TXT, Markdown up to 50MB), curated legal corpus (statutes + case law).

## Capabilities and Constraints

**Confirmed capabilities**:
- Natural language case intake → structured facts, parties, events, evidence
- Missing fact identification with materiality scoring
- Preliminary legal issue spotting (marked as requiring authoritative research)
- Bounded legal research planning with statute + case law search queries
- Lexical + dense (BGE-M3) retrieval against Indian legal corpus
- Adversarial reasoning (primary/opposing arguments, contradictions, case turns)
- Reasoning graph construction with identity validation, provenance, case isolation
- Graph validation (rejects unknown nodes/edges, cross-case leaks, unsupported citations)
- Support matrix generation per issue
- Preliminary synthesis with claim validation against graph
- SSE streaming analysis with typed events
- Document upload, chunking, candidate fact extraction, reconciliation

**Technical constraints**:
- Corpus covers 8 Indian central statutes (Constitution of India; BNS 2023; BNSS 2023; BSA 2023; Indian Contract Act 1872; IT Act 2000; Limitation Act 1963; Consumer Protection Act 2019) and Supreme Court case law — no High Court judgments, tribunal decisions, or state-level legislation unless uploaded
- Dense indexing requires local BGE-M3 (transformers + torch); falls back to lexical-only with warning
- 50MB upload limit per document
- No authentication/authorization in current build (single-user local)
- SQLite persistence for corpus, case law, evidence; in-memory for case state

**Explicitly undecided**:
- Production deployment target (Vercel, Docker, Railway, etc.)
- Multi-user / authentication model
- Extended corpus coverage (High Courts, tribunals, state legislation, subordinate legislation)
- Internationalization beyond Indian legal system
- Real-time collaboration features

## Brand Commitments

**Name**: Swa Neeti (Devanagari: सवा नीति) — "One's own policy/justice" or "Self-governance"

**Voice**: Professional, precise, trustworthy. No marketing fluff. "Grounded case reasoning" is the tagline.

**Visual identity (current)**:
- Accent: Sky-400 (#38bdf8) — used for primary actions, active tabs, links
- Background: Slate-950 (#020617) with radial gradient accent (Sky-500 at top-left)
- Text: Slate-100/200/300 hierarchy
- Borders: Slate-800/700
- Semantic colors: Amber (missing facts/warnings), Violet (issues), Rose (contradictions), Sky (authorities), Green (not currently used)
- Typography: System font stack (Arial, Helvetica, sans-serif) — no custom font loaded
- Components: Rounded-2xl cards, border-based tabs, dashed borders for empty states

**Identity constraints**: Must preserve "never fabricates" promise in all UI. Legal safety counters (14 categories) must remain visibly zero.

## Evidence on Hand

**Real content**:
- Indian legal corpus (8 central statutes, full text, hierarchical):
  - Constitution of India
  - Bharatiya Nyaya Sanhita, 2023 (BNS)
  - Bharatiya Nagarik Suraksha Sanhita, 2023 (BNSS)
  - Bharatiya Sakshya Adhiniyam, 2023 (BSA)
  - Indian Contract Act, 1872
  - Information Technology Act, 2000
  - Limitation Act, 1963
  - Consumer Protection Act, 2019
- Supreme Court of India judgments (official registry: 19+ curated judgments with paragraph-level provenance)
- BGE-M3 embeddings (1024-dim) for dense retrieval when local model available

**Absences future work must not fabricate**:
- No testimonials, case studies, or customer logos
- No pricing, licensing, or deployment claims
- No High Court judgments, tribunal decisions, or state-level legislation unless explicitly added to corpus
- No user-generated content beyond case intake and uploaded evidence

## Product Principles

1. **Zero fabrication over completeness**: Better to show "research incomplete" with gaps than to invent statutes, cases, or citations.
2. **Provenance before polish**: Every legal proposition, fact, and argument must trace to a source chunk before visual refinement.
3. **Case isolation as invariant**: No evidence, authority, or reasoning node crosses case boundaries — ever.
4. **Deterministic pipeline over creative generation**: The agent stages (intake, issues, research, synthesis) follow fixed schemas and validation; creativity is in retrieval strategy, not output invention.
5. **Auditability by design**: The reasoning graph, support matrices, and SSE event log exist so any conclusion can be traced to its source.

## Accessibility & Inclusion

**Known gaps**: Current dark theme uses system font stack (Arial/Helvetica) without custom font loading — may not meet all readability preferences. Color-only semantics (amber/violet/rose/sky) should be paired with icons or patterns for color-blind users. No explicit WCAG audit performed.

**Required standard**: WCAG 2.1 AA target for any public-facing release.