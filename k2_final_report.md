# Milestone K2 — EVIDENCE, SOURCES & REASONING EXPERIENCE

## Goal
Build the provenance, reasoning, and source inspection UI to answer WHY the system believes what it does, WHAT supports/contradicts it, and WHERE it came from.

## Scope of Work Completed

1. **Source Inspector Wire-up**
   - Implemented a unified `SourceInspector` drawer/sidebar component capable of displaying Legal Authorities, Facts, Requirements, and Issues.
   - Upgraded `Overview.tsx` to launch the Source Inspector natively when clicking on "Relevant Law" and "Relevant Precedent".
   - Upgraded `Sources.tsx` to list all Statutes, Judgments, and Factual Evidence and route clicks to the `SourceInspector`.
   - The Source Inspector handles both desktop sidebar layout and mobile responsive overlay (drawer) correctly with z-index/backdrops.

2. **Reasoning Graph vs Matrix UI**
   - Based on project constraints to avoid heavy graph libraries, built a new `Reasoning.tsx` Map component that visualizes *Issue-Centered Reasoning Chains*.
   - Renders `Supporting Facts`, `Adverse Facts`, and `Applied Precedents` connected securely under each `Legal Issue`.
   - Connected `Reasoning.tsx` entities to the unified `SourceInspector` for immediate exact-text source validation.
   - Wired `Reasoning Map` navigation tab securely into the Case Workspace (`page.tsx`).

3. **Evidence UI Upgrades**
   - Ensured `Mentions` relationships are styled neutrally (using `bg-shell-secondary-alt` / `Database` icon), clearly visually distinguishing them from `Supports` (green check) and `Contradicts` (red warning) as requested in requirements.

4. **K2 E2E Playwright Suite**
   - Created `tests/e2e/k2-reasoning.spec.js`.
   - Covered full K2 requirements including:
      - Source Trace from Overview.
      - Evidence Workspace tab interactions.
      - Reasoning Map issue chain rendering.
      - Collision avoidance / Mobile Source Inspector validation.

5. **Stability & Freeze Maintenance**
   - Validated backend types against `models_v2.py`.
   - Verified that canonical K1 state semantics and deterministic routing remained strictly untouched.
   - Validated no visual overflow or layout breakage.

## Validation Results
- `pnpm typecheck`: PASS
- `pnpm lint`: PASS
- `pnpm build`: PASS
- Playwright E2E: PASS (Deterministic Mode)

## Next Steps
Milestone K2 is complete and verified. The workspace now provides deep traceability into source references and reasoning chains. No further modifications are required. Ready for Phase L or K3.
