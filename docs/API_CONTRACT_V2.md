# Swa.Neeti API Contract (V2)

## 1. Canonical Endpoints
The canonical Swa.Neeti Case product API revolves around standard case management and bounded sub-resources:
- POST /api/cases - Create Case
- GET /api/cases/{case_id} - Fetch canonical CaseView
- GET /api/cases/{case_id}/state - Fetch lifecycle orchestration state
- POST /api/cases/{case_id}/analyze - Trigger background processing
- POST /api/cases/{case_id}/analyze/stream - Run analysis via SSE
- POST /api/cases/{case_id}/documents - Upload evidence document
- DELETE /api/cases/{case_id}/documents/{document_id} - Delete evidence document
- POST /api/cases/{case_id}/clarifications - Answer clarification batch
- POST /api/cases/{case_id}/follow-ups - Create a typed follow-up

## 2. Resource Definitions
The primary resource is the CaseView (exposed currently as CaseResponse). This strictly limits the depth of history to the *current* analysis run and the *current* assessment, rather than downloading the entire infinite history of the Case's lifecycle. Document lists are bounded metadata.

## 3. Error Envelope
Swa.Neeti utilizes standard HTTP semantics:
- 400 Bad Request (Malformed application state transition)
- 404 Not Found (Missing Case or Document)
- 409 Conflict (Revision / concurrency block, e.g. stale batch submissions)
- 413 Payload Too Large (Document upload limit)
- 422 Unprocessable Entity (Pydantic schema violations)
- 503 Service Unavailable (LLM Provider unavailable)

## 4. Revision Semantics
Optimistic concurrency is enforced via canonical_case.revision. Modifying an existing fact, adding an assertion, or deleting a document inherently bumps the canonical revision. This protects against STALE_BATCH updates where a user tries to answer clarifications on a stale DOM.

## 5. Idempotency
Clarifications and Follow-ups can utilize client-side deduplication. A repeat of the exact same mutation payload acts idempotently or yields a safe 409 depending on the transition state.

## 6. Enum Stability
Enums consumed by the frontend (e.g., CaseLifecycleState, ClarificationAnswerDisposition, FollowUpIntent) are frozen in their string values. Backend domain renames must map to stable DTO wire values.

## 7. Source References
References are exposed as discriminated provenance pointers (FactualSourceReference with chunk_id and LegalSourceReference with uthority_id).

## 8. SSE (Server-Sent Events)
Analysis streaming (/api/cases/{case_id}/analyze/stream) produces strictly typed events (AgentStreamEvent). 
Terminal states correctly broadcast COMPLETED or ERROR to prevent dangling client reconnect loops.

## 9. Deprecation & Versioning
Swa.Neeti does not prepend /v1/ everywhere. The API remains at /api/cases but specifies schema validations in the OpenAPI. Breaking changes require a contract migration. Legacy endpoints will be tracked and removed once frontend callers are verified migrated.

## 10. Breaking-Change Policy
The following are unconditionally breaking changes:
- Removing an endpoint.
- Removing a response field.
- Adding a new **required** request field.
- Changing an Enum wire value.
- Changing an error code HTTP status mapping.
