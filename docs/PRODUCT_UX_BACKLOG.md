# Product UX Backlog

This document tracks known UX debt, UI bugs, and visual improvements that were intentionally deferred during Phase I (Safety & Release).

## Critical 
- **Graphical Reasoning Visualization**: The current \ReasoningMap\ is tabular. When an interactive graphical view is built, we must implement a narrow collision-aware positioning strategy to ensure information cards NEVER overlap highlighted nodes.
- **Evidence Provenance Highlighting**: Ensure exact spans from uploaded PDFs/documents are visually highlighted in the browser when an EvidenceCard is clicked.

## Non-Critical / Polish
- **Animations**: Smooth out state transitions between \ANALYZING\ and \READY\.
- **Empty States**: Enhance empty states for "Case turns" with better copy or illustrative vectors.
- **Accessibility**: Ensure screen readers announce SSE stream completion correctly.
