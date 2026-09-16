# Model Routing V2

## Roles
The routing layer introduces ModelRole (e.g. ISSUE_SPOTTING, PRELIMINARY_SYNTHESIS). Providers and models are mapped against specific roles. 

## Provider Abstraction
ReasoningProvider abstracts provider calls safely. It standardizes outputs into ProviderResponse regardless of whether the backend is OpenRouter, NVIDIA, or a Mock.

## Profiles & Policies
- ModelProfile defines specific timeout, rate-limit, structure bounds, and model IDs per provider.
- RoleModelPolicy controls which profiles handle which ModelRole (Primary vs Fallback priority list).

## Fallbacks & Retries
Fallback is explicit. Random free model routes (like openrouter/free) are forbidden due to reproducibility constraints.
ModelRouter intercepts FailureType exceptions.
- TIMEOUT, RATE_LIMIT -> Retry (honoring Retry-After)
- AUTHENTICATION, SCHEMA_VALIDATION_FAILURE -> Immediate Fallback

## Structured Output & Schema Repair
Output structure is rigorously bounded. Failures to meet Pydantic schema result in explicit fallback tracking via StructuredOutputRepairPolicy.

## Observability & Privacy
ModelCallRecord securely tracks metrics (latency, token usage, fallback counts, structured validation status). No system prompts or raw private text fragments are logged or exposed to metrics.

## Benchmarks
RoleBenchmarkHarness provides the abstraction to run dataset-split tests across multiple model candidate registries without polluting production code.
