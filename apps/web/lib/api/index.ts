import { apiFetch, apiJson } from "./core";
import type { components } from "./generated";

export { ApiError, errorMessage, setSessionEnded, setTokenSource } from "./core";

type Schemas = components["schemas"];
export type Account = Schemas["AccountResponse"];
export type ModelUse = Schemas["ModelUse"];
export type ProviderKey = Schemas["ProviderKeyResponse"];
export type SignInOptions = Schemas["SignInOptions"];
export type CaseState = Schemas["CaseState"];
export type LegalAuthority = Schemas["LegalAuthority"];
export type MaterialFact = Schemas["MaterialFact"];
export type MissingFact = Schemas["MissingFact"];
export type IssueAnalysis = Schemas["IssueAnalysis"];
export type FollowUpExchange = Schemas["FollowUpExchange"];
export type CaseDocument = Schemas["PublicCaseDocument"];
export type EvidenceCard = Schemas["EvidenceCard"];
export type CaseSummary = Schemas["CaseListItem"];
export type RetrievalRecord = Schemas["RetrievalRecordResponse"];
export type RetrievalTrace = Schemas["RetrievalTrace"];
export type TraceCandidate = Schemas["TraceCandidate"];
export type IssueGraph = Schemas["ProvenanceTrace"];
export type ReasoningNode = Schemas["ReasoningNode"];
export type ReasoningEdge = Schemas["ReasoningEdge"];
export type FollowUpIntent = Schemas["UserIntent"];
export type StreamEvent = { type: string; stage: string; title: string; summary: string; timestamp: string; sequence?: number; metadata: Record<string, unknown> };
export type ActivityRecord = { run_id: string | null; status: string | null; events: StreamEvent[] };

type CaseResponse = Schemas["CaseResponse"];
const caseOf = (response: CaseResponse) => response.case;
const base = (caseId: string) => `/api/cases/${caseId}`;

export const getSignInOptions = () => apiJson<SignInOptions>("/api/sign-in-options");
export const getAccount = () => apiJson<Account>("/api/account");
export const renameAccount = (display_name: string) => apiJson<Account>("/api/account", { method: "PATCH", json: { display_name } });
export const deleteAccount = () => apiJson<void>("/api/account", { method: "DELETE" });

/** The person's own NVIDIA key. The server only ever answers with its last four characters. */
export const getProviderKey = () => apiJson<ProviderKey | null>("/api/me/provider-key");
export const saveProviderKey = (api_key: string, consent: boolean) => apiJson<ProviderKey>("/api/me/provider-key", { method: "PUT", json: { api_key, consent } });
export const deleteProviderKey = () => apiJson<void>("/api/me/provider-key", { method: "DELETE" });

export const listCases = () => apiJson<CaseSummary[]>("/api/cases");
export const getCase = (caseId: string, signal?: AbortSignal) => apiJson<CaseResponse>(base(caseId), { signal }).then(caseOf);
export const createCase = (intake: string, idempotencyKey: string) =>
  apiJson<Schemas["CaseCreatedResponse"]>("/api/cases", { method: "POST", json: { intake }, headers: { "Idempotency-Key": idempotencyKey } });
export const updateCase = (caseId: string, changes: { title?: string; pinned?: boolean; archived?: boolean }) =>
  apiJson<CaseResponse>(base(caseId), { method: "PATCH", json: changes }).then(caseOf);
export const deleteCase = (caseId: string) => apiJson<void>(base(caseId), { method: "DELETE" });

export const submitClarifications = (caseId: string, answers: { question_id: string; answer: string }[], idempotencyKey: string) =>
  apiJson<CaseResponse>(`${base(caseId)}/clarify/batch`, { method: "POST", json: { answers }, headers: { "Idempotency-Key": idempotencyKey } }).then(caseOf);
export const submitFollowUp = (caseId: string, text: string, intent: FollowUpIntent, idempotencyKey: string, use_own_key: boolean) =>
  apiJson<CaseResponse>(`${base(caseId)}/followup`, { method: "POST", json: { intent, text, use_own_key }, headers: { "Idempotency-Key": idempotencyKey } }).then(caseOf);

export const uploadDocument = (caseId: string, file: File) =>
  apiJson<Schemas["DocumentUploadPublicResponse"]>(`${base(caseId)}/documents`, {
    method: "POST",
    body: file,
    headers: { "Content-Type": file.type || (/\.md$/i.test(file.name) ? "text/markdown" : "text/plain"), "X-Filename": encodeURIComponent(file.name), "Idempotency-Key": crypto.randomUUID() },
  });
export const listDocuments = (caseId: string) => apiJson<Schemas["DocumentListResponse"]>(`${base(caseId)}/documents`).then((r) => r.documents);
export const deleteDocument = (caseId: string, documentId: string) => apiJson<void>(`${base(caseId)}/documents/${documentId}`, { method: "DELETE" });
/** The original file. It needs the access token, so it is fetched here rather than linked to. */
export const downloadDocument = (caseId: string, documentId: string) => apiFetch(`${base(caseId)}/documents/${documentId}/file`).then((r) => r.blob());
export const listEvidence = (caseId: string) => apiJson<Schemas["EvidenceCardsResponse"]>(`${base(caseId)}/evidence`).then((r) => r.evidence);

export const getRetrieval = (caseId: string) => apiJson<RetrievalRecord>(`${base(caseId)}/retrieval`);
export const getActivity = (caseId: string) => apiJson<ActivityRecord>(`${base(caseId)}/analysis/activity`);
export const getIssueGraph = (caseId: string, issueId: string) => apiJson<IssueGraph>(`${base(caseId)}/issues/${encodeURIComponent(issueId)}/graph`);

async function readEvents(response: Response, onEvent: (event: StreamEvent) => void, onActivity?: () => void) {
  if (!response.body) throw new Error("The analysis stream could not be opened.");
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (value?.length) onActivity?.(); // Includes the server's SSE keep-alive comments.
      buffer += decoder.decode(value ?? new Uint8Array(), { stream: !done });
      const parts = buffer.split(/\r?\n\r?\n/);
      buffer = parts.pop() ?? "";
      for (const part of parts) {
        const data = part.split(/\r?\n/).filter((line) => line.startsWith("data:")).map((line) => line.slice(5).replace(/^ /, "")).join("\n");
        if (data) onEvent(JSON.parse(data) as StreamEvent);
      }
      if (done) return;
    }
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}

type StreamOptions = { after: number; signal: AbortSignal; onActivity?: () => void };
/** Start the analysis, or attach to the one already running. Closing the stream never stops it. */
export async function streamAnalysis(caseId: string, onEvent: (event: StreamEvent) => void, { after, signal, onActivity, idempotencyKey, useOwnKey }: StreamOptions & { idempotencyKey: string; useOwnKey: boolean }) {
  const headers = { Accept: "text/event-stream", "Idempotency-Key": idempotencyKey };
  await readEvents(await apiFetch(`${base(caseId)}/analyze/stream?after=${after}&use_own_key=${useOwnKey}`, { method: "POST", headers, signal }), onEvent, onActivity);
}
/** Attach to a running analysis. Ends at once when nothing is running. */
export async function followAnalysis(caseId: string, onEvent: (event: StreamEvent) => void, { after, signal, onActivity }: StreamOptions) {
  await readEvents(await apiFetch(`${base(caseId)}/analysis/events?after=${after}`, { headers: { Accept: "text/event-stream" }, signal }), onEvent, onActivity);
}
