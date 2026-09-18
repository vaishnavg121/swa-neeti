# Swa.Neeti Preliminary Release 1 (R1)

## What it does
Swa.Neeti is a provenance-first Indian legal research system that explicitly separates what the user claims, what the documents show, and what the law states. It replaces the traditional "AI lawyer" approach (which often hallucinates or conflates facts with law) by enforcing a strict deterministic orchestration layer. The LLMs propose testable legal claims, and the system orchestrates them into a robust, canonical case state.

## Major Features
- **Structured Intake & Case Generation**: Interactively identifies missing facts and prompts the user for necessary documents.
- **Source Separation**: Strict boundary between user facts, uploaded evidence, and retrieved legal authorities.
- **Grounded Legal Research**: Integration with a bundled subset of Indian Supreme Court judgments and statutes.
- **Adversarial Synthesis**: Generates primary and counter arguments dynamically.
- **Free-only Production Routing**: Fully configured to utilize free-tier NVIDIA API endpoints, without dependencies on paid Gemini or OpenRouter access.

## Testing Status
- ✅ **Backend Suite**: Fully passes without failures (319/319).
- ✅ **Frontend Suite**: Fully passes static type checking, linting, and production builds.
- ✅ **Browser Acceptance**: Playwright deterministic harness passes completely.
- ✅ **Runtime Isolation**: Idempotency and cross-case state isolation successfully validated.

## Setup Instructions
Please view the [Quick Start Guide in the README](../README.md#5-quick-start).

## Known Limitations
- **Not Legal Advice**: This is a preliminary research system.
- **Corpus Coverage**: The integrated legal corpus represents a minimal subset of case law designed for demonstration and architectural validation, not complete jurisdictional coverage.
- **Provider Volatility**: Hosted free-tier LLM endpoints may be subject to unannounced rate-limiting or deprecation by the provider (NVIDIA).
- **Privacy Warning**: Because this system defaults to hosted endpoints, **do not submit real, confidential, or legally privileged client information.** Only use synthetic or obfuscated case facts.
