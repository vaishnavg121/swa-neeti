# Swa.Neeti Design System

## 1. Product Design Intent

Swa.Neeti is a grounded Indian legal research and case reasoning workspace. It transforms plain-language case descriptions into structured, provenance-validated analyses against a curated corpus of 8 central statutes and Supreme Court judgments.

**Core positioning**: Investigative, authoritative, calm, premium — not an AI lawyer, not a chatbot clone, not a law-firm marketing site. Every legal proposition traces to a source chunk; every fact traces to intake or evidence; the reasoning graph validates without cross-case leakage.

**Zero-fabrication UX**: "Research incomplete" with explicit gaps is preferred over invented citations. Uncertainty is a normal product state, not an error.

## 2. Core Design Principles

1. **Provenance before polish** — Source identity and category are visible before visual refinement
2. **Case isolation as invariant** — No evidence, authority, or reasoning node crosses case boundaries
3. **Deterministic pipeline over creative generation** — Fixed schemas, validated stages; creativity in retrieval, not output
4. **Auditability by design** — Reasoning graph, support matrices, SSE event log enable full traceability
5. **Conversation over dashboard** — Persistent thread per case; central reading column is primary
6. **Restrained legal character** — Editorial/judicial aesthetic; no SaaS dashboard tropes, no cliché law-firm gold

## 3. Brand Personality

Intelligent, authoritative, calm, investigative, judicial, modern, trustworthy, sophisticated, evidence-oriented, scholarly without feeling academic, distinctly legal, subtly Indian, serious without bureaucracy.

User perception target: "This system is carefully examining my case."

## 4. Color System

All values as OKLCH (lightness chroma hue) with hex fallbacks.

### Shell & Surfaces (Dark-First)
| Token | OKLCH | Hex | Role |
|-------|-------|-----|------|
| `--shell-bg` | 0.06 0.005 255 | #0a0d13 | App shell background |
| `--surface-base` | 0.09 0.008 255 | #11161f | Primary cards, panels |
| `--surface-elevated` | 0.11 0.01 255 | #181f2a | Modals, drawers, inspector |
| `--surface-document` | 0.94 0.015 85 | #f2efe8 | Warm document/evidence reading surface (light) |
| `--surface-document-dark` | 0.16 0.012 55 | #2a261f | Dark-mode document surface |

### Text Hierarchy
| Token | OKLCH | Hex |
|-------|-------|-----|
| `--text-primary` | 0.92 0 0 | #e9edf4 |
| `--text-secondary` | 0.70 0.005 255 | #a5adb8 |
| `--text-muted` | 0.50 0.005 255 | #6b7280 |
| `--text-on-document` | 0.18 0.01 55 | #2d281e |

### Borders & Dividers
| Token | OKLCH | Hex |
|-------|-------|-----|
| `--border-subtle` | 0.18 0.01 255 | #2a303e |
| `--border-default` | 0.22 0.015 255 | #343e4e |

### Accent & Semantic Colors
| Token | OKLCH | Hex | Purpose |
|-------|-------|-----|---------|
| `--accent` | 0.62 0.18 220 | #38bdf8 | Primary actions, active state, links |
| `--accent-muted` | 0.55 0.12 220 | #2a9bd8 | Hover/pressed |
| `--semantic-fact` | 0.60 0.15 220 | #38bdf8 | User facts, established facts |
| `--semantic-evidence` | 0.65 0.18 90 | #b8a43a | Document evidence, extracted chunks |
| `--semantic-statute` | 0.65 0.18 155 | #34d399 | Statutory provisions, sections |
| `--semantic-precedent` | 0.65 0.18 275 | #a855f7 | Supreme Court judgments |
| `--semantic-analysis` | 0.62 0.15 220 | #60a5fa | Synthesized analysis, arguments |
| `--semantic-missing` | 0.72 0.18 40 | #fbbf24 | Missing facts, questions |
| `--semantic-contradiction` | 0.62 0.22 15 | #f87171 | Contradictions, conflicts |
| `--semantic-uncertainty` | 0.68 0.15 45 | #fcd34d | Uncertainty, research gaps |
| `--error` | 0.58 0.22 20 | #ef4444 | Errors, critical failures |
| `--success` | 0.62 0.18 145 | #22c55e | Completion, valid states |

**Non-color cues required**: Every semantic state includes label, icon, or layout marker.

## 5. Light/Dark and Surface Philosophy

**Dark-first application shell** (`--shell-bg`, `--surface-base`) for long conversation comfort and reduced visual fatigue.

**Warm document surfaces** (`--surface-document` light, `--surface-document-dark` dark) for evidence, statute, and precedent reading — paper-like contrast for extended legal text.

**No mechanical inversion** — Dark and light themes composed separately. Section backgrounds never flip theme family mid-page.

**Surface elevation**: 3 levels only — base, elevated, document. No layered glassmorphism stacks.

## 6. Typography

### Display / Identity (Serif)
**Face**: `Crimson Pro` (self-hosted via `next/font`, `font-display: swap`)
- Swa.Neeti wordmark
- Landing hero headline
- Major editorial section headlines
- Key legal moments (citation headers, judgment names)
- Weight: 600 for headlines, 400 for body serif use
- **Italic descender clearance**: `leading-[1.15]` minimum, `pb-1` reserve on wrapping elements

### Interface / Conversation (Sans)
**Face**: `Geist` (via `next/font`) — `Geist Variable` for UI, `Geist Mono` for code/metadata
- All conversation messages
- Navigation, controls, metadata, forms
- Sidebar, composer, Research Activity
- Citations inline in messages

### Type Scale (Desktop / Mobile clamp)
| Role | Desktop | Mobile |
|------|---------|--------|
| Display / Hero | `clamp(2.5rem, 5vw, 4rem)` | `clamp(2rem, 7vw, 3rem)` |
| H1 Section | `clamp(1.75rem, 3vw, 2.25rem)` | `clamp(1.5rem, 4vw, 2rem)` |
| H2 Subsection | `1.25rem` | `1.125rem` |
| Body / Message | `1rem / 1.6` leading | `0.9375rem / 1.6` |
| Small / Metadata | `0.8125rem` | `0.75rem` |
| Micro / Labels | `0.6875rem` uppercase tracking-[0.12em] | same |

### Legal Reading Width
`max-w-[70ch]` for prose; `max-w-[85ch]` for statute/precedent blocks with generous leading.

### Metadata / Citations
`Geist Mono` at `0.75rem`, `--text-muted`, tabular-nums for dates/paragraphs.

## 7. Spacing, Radius, Borders, Elevation

### Spacing Scale (Base: 4px)
`space-1: 4px`, `space-2: 8px`, `space-3: 12px`, `space-4: 16px`, `space-5: 20px`, `space-6: 24px`, `space-8: 32px`, `space-10: 40px`, `space-12: 48px`, `space-16: 64px`

**Rhythm**: One spacing rhythm throughout; more space above headings than below (1.5:1 ratio).

### Radius Philosophy
**Single radius scale**: `--radius-base: 12px` (cards, panels), `--radius-sm: 8px` (inputs, buttons), `--radius-full: 9999px` (pills: tags, status badges only). **No mixed systems** — buttons are not pills if cards are rounded.

### Borders
1px solid `--border-default` for structural cards; 1px `--border-subtle` for internal dividers. No heavy borders.

### Elevation (3 levels)
| Level | Box Shadow | Use |
|-------|------------|-----|
| 1 (base) | `0 1px 3px rgba(0,0,0,0.3)` | Cards, inline panels |
| 2 (elevated) | `0 8px 30px rgba(0,0,0,0.4)` | Modals, drawers, inspector |
| 3 (overlay) | `0 20px 50px rgba(0,0,0,0.5)` | Full-screen sheets |

Tint shadows to background hue (`255deg`). No pure-black drop shadows.

## 8. Iconography and Legal Artwork

### Icon Library
`@phosphor-icons/react` (strokeWidth: 1.5 globally). One family only.

### Legal Artwork Direction (Landing Hero + Key Moments)
**Treatment**: Monochrome sculptural/engraved line art (stone, bronze, etched copper). Not photorealistic, not fantasy, not glowing AI goddess.

**Composition**: Lady Justice (blindfolded, sculptural crop) integrated with law books, architectural columns, balanced scales, document fragments, subtle jurisprudence network geometry. Restrained — supports composition, does not dominate.

**Technical**: SVG hero artwork (generated via image tool, embedded as inline SVG for color adaptation). No stock photography, no clip art.

### Indian Legal Visual Identity
- Supreme Court of India architectural geometry (columns, dome abstraction) as subtle background rhythm
- Constitutional document texture (faint parchment grain) on document surfaces
- Devanagari micro-detail in brand mark only (not scattered)
- No tricolor gradients, no Ashoka Chakra repetition, no government seal mimicry

## 9. Swa.Neeti Brand Mark / Wordmark

**Wordmark**: `Crimson Pro 600` "Swa.Neeti" with zero-width joiner dot (`U+200D` styled in `--accent`). Devanagari "सवा नीति" as optional lockup below at `0.5em`, `Crimson Pro 400`.

**Compact mark** (sidebar, favicon, app icon): Abstract balance motif — two converging lines forming a subtle scale pans + central pivot, monochrome, works at 16px. No gavel, no literal scales icon.

**Brand spacing**: Wordmark clearspace = 1x "N" height. Accent color only on the dot and compact mark pivot.

## 10. Landing Page (`/`)

### Navigation
Fixed top bar, 64px height, `max-w-[1400px] mx-auto`. Left: compact wordmark. Right: "How it works", "Capabilities", "Research approach" (text links, no pills). CTA: "Start a case" (primary button). No logo wall, no trust badges.

### Hero
**Layout**: Asymmetric split (55/45) — left: headline + subtext + CTA; right: Lady Justice artwork composition.
**Headline**: "Understand your case. Research what matters." (2 lines max, `clamp(2.5rem, 5vw, 4rem)`)
**Subtext**: ≤20 words: "Swa.Neeti connects your facts, evidence, Indian law, and Supreme Court precedent into structured reasoning you can audit."
**CTA**: Primary "Start a case" + secondary ghost "See how Swa.Neeti reasons"
**Artwork**: Lady Justice + books + architecture + document fragments + faint network — monochrome, `max-w-[520px]`

### How It Works (Editorial Timeline)
Vertical narrative, not 5-card grid. Alternating layout families:
1. "Tell us what happened" — large composer preview
2. "Clarify what's missing" — missing-fact question card example
3. "Attach evidence" — drag/drop zone with file chips
4. "Research law & precedent" — statute + judgment cards side by side
5. "Understand grounded reasoning" — mini reasoning graph visualization
Each step uses distinct layout family (no zigzag repetition >2).

### Grounding Section (Core Differentiator)
Visual separation of 5 categories as layered cards with semantic accents:
```
FACT          → sky accent, user statement + source text
EVIDENCE      → amber accent, document chunk + page/line
STATUTE       → emerald accent, provision text + section path
PRECEDENT     → violet accent, judgment name + paragraph
ANALYSIS      → sky-muted, synthesized assessment + authority links
```
Interactive: hover expands source context. Not color-only.

### Capabilities
Real capabilities as annotated list with inline visuals (statute card, judgment card, contradiction marker, evidence chip). No feature-card soup.

### Trust / Safety
"Source-grounded. Evidence-aware. Conservative under uncertainty. Swa.Neeti supports legal research — it is not a substitute for qualified legal counsel." No fake stats, no testimonials.

### Final CTA
Full-width editorial band: "Begin your case analysis." + "Start a case" button. Natural conclusion, not banner.

## 11. Application Shell

### Desktop (3-zone)
```
┌──────────────┬─────────────────────────────┬──────────────────┐
│ 280px        │ 1fr (min 0)                 │ 360px (optional) │
│ CASES        │ CONVERSATION                │ INSPECTOR        │
│ SIDEBAR      │ (primary, sticky composer)  │ contextual       │
└──────────────┴─────────────────────────────┴──────────────────┘
```
- Conversation column **never squeezed below 600px**
- Inspector: opt-in, collapses to 0 when closed
- Sidebar: fixed, sticky top

### Routes
- `/` — Landing
- `/cases` — New case entry (redirects to `/cases/[caseId]` after creation)
- `/cases/[caseId]` — Persistent case workspace (conversation + inspector)

## 12. Cases Sidebar

**Structure**:
- Top: Compact wordmark (24px) + "New case" button (primary, full-width)
- List: Case rows — `caseId` short (8 chars), intake preview (1 line, clamp), status badge (semantic color), updated time
- Selected: `--surface-elevated` background + 2px left border `--accent`
- Hover: `--surface-elevated` background
- Bottom: Minimal utilities only if real (settings, help)

**Case row**: `px-3 py-2.5`, `text-sm`, `gap-2`, truncated intake preview.

**Mobile** (`< 768px`): Drawer from left (320px), backdrop blur, swipe dismiss. "New case" at drawer top.

## 13. New Case Experience

**Center stage**: Full-width composer in conversation column.

**Prompt**: Large placeholder: "What happened?" — `text-xl`, `--text-muted`.

**Composer**:
- Multiline `textarea`, `min-h-[180px]`, `max-h-[400px]`, auto-resize
- `Geist` sans, `1rem/1.6`
- Helper text below: "Describe what happened, who was involved, important dates, what was agreed, and anything you already have as evidence."

**Attachments zone** (below textarea, above CTA):
- Dropzone: dashed border `--border-subtle`, hover `--accent`
- Click: file picker (PDF, TXT, MD)
- Selected files: horizontal chip row — icon, filename, size, `×` remove
- Max 50MB each (backend limit), show warning if exceeded
- Upload state: spinning icon → checkmark → extraction status badge

**CTA**: "Start analysis" (primary, full-width on mobile, auto-width desktop). Disabled until intake non-empty.

## 14. Documents Before Analysis

**Flow**: User types intake → attaches files → presses "Start analysis" → **frontend orchestrates**:
1. `POST /api/cases` → creates case, gets `caseId`
2. Uploads queued documents to `/api/cases/{caseId}/documents`
3. Opens SSE stream `/api/cases/{caseId}/analyze/stream`
4. Transitions composer → conversation

**No user-visible sequencing**. Attachment chips show "Uploading…" → "Extracting…" → "Ready" inline.

## 15. Composer → Conversation Transition

**Philosophy**: Single continuous workspace. The composer **becomes** the first user message.

**Animation** (300ms, `ease-out`):
1. Composer card lifts slightly (`-translate-y-2`, shadow level 2)
2. Background shifts to `--surface-base` card
3. Textarea content renders as user message bubble (left-aligned, distinct treatment)
4. Composer re-renders at bottom as persistent input
5. First Swa.Neeti message arrives (streaming)

**No page navigation**. URL updates to `/cases/[caseId]` via `replaceState`.

## 16. Conversation Layout

### Column
- `max-w-[70ch]` centered in conversation zone
- `space-y-6` between messages
- Sticky header: case title + status badge
- Virtualized list for long conversations (react-window)

### User Message
- Left-aligned, `--surface-base` card, `border-l-3 --semantic-fact`
- Avatar: "You" initials, `--semantic-fact` circle
- Content: `Geist` body, `--text-primary`
- Attachments: inline chip row below text
- Timestamp: `--text-muted`, right-aligned

### Swa.Neeti Message
- Left-aligned, `--surface-base` card, `border-l-3 --accent`
- Avatar: Swa.Neeti compact mark, `--accent` circle
- **Streaming**: Token-by-token append, no skeleton
- Content blocks (rich):
  - Prose paragraphs
  - **Inline citations**: `[§ BSA 2023 § 24]` — clickable, opens inspector
  - **Inline statute ref**: `BNS 2023 § 318` — `--semantic-statute` underline
  - **Inline precedent**: `Karikho Kri v. Nuney Tayang (2024 INSC 289)` — `--semantic-precedent`
  - **Evidence ref**: `Evidence #3 (p. 2–4)` — `--semantic-evidence`
  - **Quick-reply block** (when missing-fact question active) — see §18
- Structured sections collapsible: "Research activity", "Reasoning summary"
- Timestamp: `--text-muted`, right-aligned

### Message Grouping
Consecutive same-author messages merge with `divide-y --border-subtle`, single avatar.

## 17. Persistent Composer

**Position**: Sticky bottom of conversation column, `safe-area-inset-bottom`.

**States**:
- Default: single-line `textarea`, expands to 5 lines max on input
- Attachment button (left): opens file picker / drag-drop
- Send button (right): primary, disabled when empty
- Character count: `--text-muted` at 500+ chars

**Supports**:
- Answering Swa.Neeti questions (context auto-detected)
- Adding facts/clarifications
- User follow-up questions ("Why is limitation relevant?")
- New document attachments
- Keyboard: `Enter` sends, `Shift+Enter` newline

## 18. Follow-Up Questions (Missing-Fact Questions)

**Trigger**: Swa.Neeti message contains a `MissingFactQuestion` block.

**Visual treatment** (inline in Swa.Neeti message, not separate modal):
```
┌─────────────────────────────────────────────────────┐
│  ❓  Missing information                          │
│  Was a repayment date explicitly agreed?          │
│  ┌─────┐ ┌─────┐ ┌──────────┐ ┌──────────────┐   │
│  │ Yes │ │ No  │ │ Not sure │ │ Add details… │   │
│  └─────┘ └─────┘ └──────────┘ └──────────────┘   │
│  Free-form answer always accepted.                │
└─────────────────────────────────────────────────────┘
```

**Quick replies**:
- `--surface-elevated` chips, `border --semantic-missing`
- Dynamic per question type (Yes/No/Not sure / Date picker / Amount / None/Other)
- Tap inserts text into composer + sends
- **Free-form always works** — composer remains active, placeholder updates to "Answer or add details…"

**Context**: Conversation history links answer to question — no manual "I'm answering Q#4" needed.

**Mobile**: Quick replies horizontal scroll-snap; full-width on very narrow.

## 19. Research Activity (Replaces Thinking Panel)

**Status events only** (safe, high-level):
1. `understanding_facts` — "Understanding facts"
2. `identifying_missing` — "Identifying missing information"
3. `planning_research` — "Planning research"
4. `searching_statutes` — "Searching statutes"
5. `checking_precedent` — "Checking precedent"
6. `reviewing_evidence` — "Reviewing evidence"
7. `evaluating_contradictions` — "Evaluating contradictions"
8. `preparing_analysis` — "Preparing grounded analysis"

**Visual**: Compact vertical timeline in right inspector (or collapsible bottom drawer on mobile).

**Icon + label + timestamp**. Active state: pulsing dot `--accent` (reduced-motion: static dot).

**Completed**: Checkmark `--success`. Error: `--error` with inline retry.

## 20. CRITICAL — Research Activity Height & Scroll Behavior

### Max Heights (Responsive)
| Breakpoint | Max Height | Internal Scroll |
|------------|------------|-----------------|
| Desktop (`≥ 1024px`) | `340px` | `overflow-y-auto` |
| Tablet (`768–1023px`) | `300px` | `overflow-y-auto` |
| Mobile (`< 768px`) | `240px` | `overflow-y-auto` |

**Implementation**:
```css
.research-activity {
  max-height: var(--ra-max-height, 340px);
  display: flex;
  flex-direction: column;
}
.research-activity__header { flex-shrink: 0; } /* status + collapse */
.research-activity__history {
  flex: 1;
  overflow-y: auto;
  overscroll-behavior: contain;
  /* subtle scrollbar */
  scrollbar-width: thin;
  scrollbar-color: var(--border-default) transparent;
}
```

### Live Scroll Behavior
| Condition | Behavior |
|-----------|----------|
| User at bottom (≥ 100px from end) | Auto-follow newest event (smooth scroll) |
| User scrolls up (> 100px from end) | Suspend auto-follow; show subtle "↓ New events" toast |
| User returns to bottom | Resume auto-follow; dismiss toast |
| Analysis completes | **No jump**; preserve scroll position |
| Error event | Ensure visible (scroll into view if needed) |

**Reduced motion**: Instant scroll, no smooth animation.

**Keyboard**: `↑/↓` scrolls history; `Home/End` jumps; `Tab` enters history from header.

**Collapsed state**: Header only (status + event count). Expand/collapse toggle in header.

## 21. Case Inspector (Optional Contextual Panel)

**Desktop**: Right side, 360px, collapsible to 0. Sticky top, `overflow-y-auto` body.

**Tabs** (pill-style, `--semantic-*` accent on active):
1. **Sources** — All citations in conversation (statutes, precedent, evidence)
2. **Evidence** — Uploaded documents, extracted chunks, candidate facts, corroboration
3. **Law** — Statutes + provisions + precedent relevant to active issues
4. **Reasoning** — Graph summary, support matrices, contradictions, research gaps

**Mobile**: Bottom sheet (80vh max), tab bar fixed at top of sheet.

**Empty states**: "No sources yet" / "Attach documents to see evidence" — actionable.

## 22. Source & Citation System

### Statute Citation
```
Bharatiya Sakshya Adhiniyam, 2023
§ 24  — Admissions
[Open § 24] [Open full Act]
```
- `--semantic-statute` left border (3px)
- Short title + section
- Actions: open provision, open full document

### Precedent Citation
```
Karikho Kri v. Nuney Tayang
Supreme Court of India • 2024 INSC 289
¶ 12–18  — Electronic evidence
[Open judgment] [Open paragraphs]
```
- `--semantic-precedent` left border
- Court, year, neutral citation, paragraph range

### Evidence Citation
```
Loan Agreement (PDF)
Page 2, lines 14–22
"₹3,00,000 transferred on 15 Jan 2023…"
[Open document] [Open chunk]
```
- `--semantic-evidence` left border
- Document name, page/line, excerpt

### Inline (Conversation)
Compact: `BSA 2023 § 24` / `Karikho Kri (2024) ¶ 12` / `Ev #3 p.2` — clickable, opens inspector to Sources tab at that item.

## 23. Fact vs Evidence vs Law vs Precedent vs Analysis

**Non-color-only system** — each category has: label, icon, left-border accent, typographic role.

| Category | Label | Icon | Border | Typography | Layout Marker |
|----------|-------|------|--------|------------|---------------|
| User Fact | FACT | `phosphor:note` | `--semantic-fact` | `--text-primary` | `fact:` prefix in metadata |
| Document Evidence | EVIDENCE | `phosphor:file-text` | `--semantic-evidence` | `--text-on-document` on doc surface | `evidence:` prefix |
| Statute | STATUTE | `phosphor:building-government` | `--semantic-statute` | `--text-primary` + `Geist Mono` ref | `statute:` prefix |
| Precedent | PRECEDENT | `phosphor:gavel` | `--semantic-precedent` | `--text-primary` + `Geist Mono` citation | `precedent:` prefix |
| Analysis | ANALYSIS | `phosphor:lightbulb` | `--semantic-analysis` | `--text-secondary` | `analysis:` prefix |
| Missing Info | MISSING | `phosphor:question` | `--semantic-missing` | `--text-secondary` + `?` | `missing:` prefix |
| Uncertainty | UNCERTAIN | `phosphor:warning-circle` | `--semantic-uncertainty` | `--text-secondary` | `uncertain:` prefix |
| Contradiction | CONTRADICTION | `phosphor:warning-octagon` | `--semantic-contradiction` | `--text-primary` | `contradiction:` prefix |

**Always**: icon + label + border. Never color alone.

## 24. Evidence UX

- Conversation message: "This statement is supported by your uploaded document." + inline evidence ref
- Click → Inspector opens Sources tab → Evidence card highlighted
- Evidence card: document name, page range, exact text chunk, relations badges (`supports`/`contradicts`/`mentions`/`unclear`)
- Candidate facts: amber badge, "Unverified — extracted from evidence"
- Traceability: every evidence chunk links to source document + chunk provenance

## 25. Statute UX

- Inspector Law tab: hierarchical (Act → Chapter → Section)
- Provision card: section number, heading, full text (collapsible), citation path
- Search: type-ahead on section numbers + keywords
- Cross-ref: "Cited in ¶ 14 of Karikho Kri (2024)"

## 26. Precedent UX

- Inspector Law tab: list by relevance to active issues
- Judgment card: name, court, year, neutral citation, binding status, paragraph links
- Paragraph view: scrollable, provenance-verified text, citation path
- Treatment badge: `binding` / `persuasive` / `distinguished` / `overruled`

## 27. Contradictions & Uncertainty

### Contradiction
```tsx
<ContradictionCard>
  <Icon octagon /> Contradiction detected
  <Description>Evidence #3 states repayment by March; intake says "three months".</Description>
  <Sources>
    <SourceRef type="evidence" id="ev-3" /> vs <SourceRef type="fact" id="fact-1" />
  </Sources>
  <Status badge="unresolved" />
</ContradictionCard>
```
- `--semantic-contradiction` border-left (3px)
- Not a danger banner — inline in conversation or Reasoning tab

### Uncertainty
```tsx
<UncertaintyCard>
  <Icon warning-circle /> Insufficient authority
  <Description>No Supreme Court precedent directly on point for oral loan repayment terms.</Description>
  <Gap type="corpus_coverage" />
  <Action>Upload written agreement or search High Court judgments.</Action>
</UncertaintyCard>
```
- `--semantic-uncertainty` border-left
- Actionable, not alarming

## 28. Loading, Empty, Error States

| State | Treatment |
|-------|-----------|
| **Loading** | Skeletal cards matching final layout shape (`animate-pulse` on `--surface-base`); no spinners |
| **Empty conversation** | Centered: "Your case conversation will appear here." + "Start a case" ghost link |
| **Empty inspector tab** | "No sources yet. Attach documents or run analysis." + action link |
| **Empty case history** | "No cases yet. Start your first case." + primary CTA |
| **Error (inline)** | `--error` banner, dismissible, inline retry button |
| **Error (SSE stream)** | Research Activity shows error event; conversation shows "Analysis paused — tap to retry" |
| **Network failure** | Toast + persistent banner "Connection lost. Retrying…" with manual retry |

## 29. Responsive System

### Breakpoints
`sm: 640px`, `md: 768px`, `lg: 1024px`, `xl: 1280px`, `2xl: 1536px`

### Layout Adaptation
| Component | Desktop (`≥ lg`) | Tablet (`md`) | Mobile (`< md`) |
|-----------|------------------|---------------|-----------------|
| Sidebar | Fixed 280px | Drawer (320px) | Drawer (100vw) |
| Conversation | 1fr, max 70ch | 1fr, full | 1fr, full |
| Inspector | Fixed 360px (collapsible) | Sheet (80vh) | Sheet (85vh) |
| Composer | Sticky bottom | Sticky bottom | Sticky bottom, `safe-area-inset-bottom` |
| Research Activity | Side panel | Collapsible drawer | Bottom drawer |
| Citations | Inline + inspector | Inline + sheet | Inline + sheet |
| Hero | Asymmetric split | Stacked (artwork below) | Stacked, artwork optional |

### Mobile-Specific
- No horizontal overflow ever
- Touch targets ≥ 44×44px
- Text ≥ 16px (no zoom on focus)
- Virtualized conversation list
- Swipe gestures: sidebar drawer, inspector sheet
- `100dvh` for full-height sections (iOS address bar safe)

## 30. Accessibility (WCAG 2.1 AA)

- **Contrast**: All pairs ≥ 4.5:1 (body), 3:1 (large text, controls, focus)
- **Focus**: Visible `outline-2 outline-offset-2 --accent` on all interactive elements
- **Keyboard**: Full navigation — `Tab` order logical, `Esc` closes drawers/modals, arrow keys in Research Activity history
- **Semantics**: `<nav>`, `<main>`, `<aside>`, `<article>`, `<section>`, proper heading hierarchy (`h1`→`h2`→`h3`)
- **ARIA**: `aria-live="polite"` on Research Activity; `aria-expanded` on drawers; `role="status"` on streaming messages
- **Non-color**: Every semantic state has icon + label + border
- **Reduced motion**: `prefers-reduced-motion` disables all non-essential animation; instant transitions
- **Scroll containers**: `overflow-y-auto` with `overscroll-behavior: contain`; keyboard scrollable
- **Touch targets**: ≥ 44×44px; spacing between adjacent targets ≥ 8px
- **Legal text**: `max-w-[70ch]`, leading ≥ 1.6, `--text-on-document` on warm surfaces

## 31. Motion

**Principles**: Precise, quiet, intentional. Communicates hierarchy, state change, or feedback.

| Interaction | Motion | Duration | Easing |
|-------------|--------|----------|--------|
| Composer → Conversation | Lift + fade + slide | 300ms | `cubic-bezier(0.16, 1, 0.3, 1)` |
| Message arrival | Fade + slide up (8px) | 200ms | `ease-out` |
| Attachment upload | Chip: scale 0→1, progress ring | 150ms | `ease-out` |
| Sidebar drawer | Slide from left | 250ms | `ease-out` |
| Inspector sheet | Slide from right/bottom | 250ms | `ease-out` |
| Research Activity expand | Height animate + fade | 200ms | `ease-out` |
| Source reveal (inspector) | Fade + slide | 150ms | `ease-out` |
| Quick-reply tap | Scale 0.98 → 1 | 100ms | `ease-out` |

**No**: Background parallax, infinite loops, bounce, spring on everything, motion delaying interaction.

**Reduced motion**: All durations → 0ms; instant state changes.

## 32. Performance Constraints

- **No**: Massive animation libs, background videos, giant unoptimized images, excessive blur/filters, canvas for static art
- **Yes**: CSS-first motion, SVG artwork, optimized raster assets (WebP/AVIF via `next/image`), `next/font` self-hosted, code-split inspector tabs
- **Bundle target**: Initial JS < 150kB gzipped; inspector tabs lazy-loaded
- **Streaming**: SSE analysis already streams; conversation virtualized beyond 50 messages

## 33. Tailwind / shadcn Implementation Guidance

- **Tailwind v4** via `@tailwindcss/postcss`; config in `app/globals.css` with `@theme`
- **shadcn/ui primitives** only where they match design system (Button, Input, Textarea, Dialog, Sheet, ScrollArea, Separator, Label, Avatar, Badge, ScrollArea)
- **Custom components** for: ConversationMessage, CitationInline, ResearchActivity, CaseInspector, EvidenceCard, StatuteCard, PrecedentCard, MissingFactQuestion, QuickReplyChips
- **CSS Variables** for all design tokens (defined in `@theme` or `:root`)
- **No** `@apply` for component internals — use utility classes directly
- **Dark mode**: `media` strategy (respects `prefers-color-scheme`); no manual toggle needed
- **Fonts**: `next/font` with `variable: "--font-geist"` and `"--font-crimson"`

## 34. Explicit Anti-Patterns (Taste Skill Enforced)

- ❌ Generic SaaS dashboard layout
- ❌ ChatGPT/Claude visual clone
- ❌ Cliché black + gold law-firm aesthetic
- ❌ Excessive gold/brass/ochre
- ❌ Excessive cards (group with borders/dividers instead)
- ❌ Excessive pills (only for status badges/tags)
- ❌ Excessive glassmorphism/frosted glass
- ❌ Neon/cyberpunk gradients
- ❌ Random gradient blobs/mesh gradients
- ❌ Fake testimonials, statistics, trust badges
- ❌ Random gavel/scale icon repetition (one compact mark only)
- ❌ Fake government seals/identity
- ❌ AI-purple/lila default gradients
- ❌ Centered hero with 3 feature cards
- ❌ Bento grids with empty cells
- ❌ Zigzag image-text repetition >2
- ❌ Eyebrow labels >1 per 3 sections
- ❌ Split-header sections (stack vertically instead)
- ❌ Wrapped CTA buttons (max 2 words primary)
- ❌ Duplicate CTA intent on one page
- ❌ Placeholder-as-label in forms
- ❌ Div-based fake screenshots
- ❌ Hand-rolled decorative SVGs (use Phosphor)
- ❌ Multiple icon families
- ❌ `h-screen` for heroes (use `min-h-[100dvh]`)
- ❌ Flex math for grids (use CSS Grid)
- ❌ Generic circular spinners (skeletal loaders)

## 35. U1 Implementation Priorities (Order)

1. **Design tokens + Tailwind config** — CSS variables, OKLCH palette, fonts
2. **Brand artwork** — Lady Justice SVG, compact mark, wordmark
3. **Landing page** — Hero, How It Works, Grounding, Trust, CTA
4. **App shell + routing** — `/cases/[caseId]` layout, sidebar, conversation column
5. **Cases sidebar** — Case rows, new case, drawer
6. **New case composer** — Intake textarea, attachments, CTA, transition logic
7. **Conversation core** — Message types, streaming, virtualization, citations inline
8. **Persistent composer** — Attachments, send, keyboard shortcuts
9. **Follow-up questions** — MissingFactQuestion block, quick replies, free-form
10. **Research Activity** — Timeline, height cap, scroll behavior, auto-follow
11. **Case Inspector** — Tabs, Sources/Evidence/Law/Reasoning, drawer/sheet
11. **Source/Citation system** — Statute, Precedent, Evidence cards + inline refs
12. **Semantic visual separation** — Fact/Evidence/Law/Precedent/Analysis patterns
13. **Responsive + Mobile** — Drawers, sheets, virtualization, touch targets
14. **Accessibility audit** — Focus, contrast, ARIA, keyboard, reduced motion
15. **Motion polish** — Transitions, streaming, reduced-motion paths
16. **Performance + SEO** — Metadata, sitemap, bundle analysis

---

**DESIGN.md complete.** This document is the authoritative design context for U1 implementation. Another strong coding agent can implement the frontend from this specification without inventing a new visual direction.