import { client, parseApiError } from "./core";
import type { components } from "./generated";

export type CaseState = components["schemas"]["CaseState"];
export type CaseResponse = components["schemas"]["CaseResponse"];
export type LegalAuthority = components["schemas"]["LegalAuthority"];
export type MaterialFact = components["schemas"]["MaterialFact"];
export type FollowUpExchangeView = components["schemas"]["FollowUpExchange"];
export type DocumentUploadPublicResponse = components["schemas"]["DocumentUploadPublicResponse"];
export type CaseDocumentView = components["schemas"]["PublicCaseDocument"];
export type DocumentSourcePublicResponse = components["schemas"]["DocumentSourceResponse"];
export type EvidenceCardView = components["schemas"]["EvidenceCard"];
export type ReasoningGraphSummary = components["schemas"]["ReasoningGraphSummaryResponse"];
export type StreamEvent = { type: string; stage: string; title: string; summary: string; timestamp: string; metadata: Record<string, unknown> & { _dedupedCount?: number } };
export type CaseSummary = {
  case_id: string; revision: number; status: string; intake_snippet: string; title: string | null; summary: string | null;
  run_status: string | null; created_at: string | null; updated_at: string | null; open_questions: number; issue_count: number;
  authority_count: number; follow_up_count: number; stale: boolean;
};
export type FollowUpIntent = "auto" | "add_fact" | "correct_fact" | "hypothetical" | "case_assessment" | "statute_question" | "precedent_question" | "evidence_question" | "missing_information";

export async function createCase(intake: string, jurisdiction?: string, idempotencyKey?: string) {
  const key = idempotencyKey || crypto.randomUUID();
  const { data, error, response } = await client.POST("/api/cases", {
    body: { intake, jurisdiction: jurisdiction || null }, headers: { "Idempotency-Key": key },
  });
  if (error || !data) throw parseApiError(error, (response as Response).status);
  return data;
}

export async function listCases() {
  const { data, error, response } = await client.GET("/api/cases", {
    headers: { "cache-control": "no-store" } as Record<string, string>,
  });
  if (error || !data) throw parseApiError(error, (response as Response).status);
  return data as CaseSummary[];
}

export async function getCase(caseId: string) {
  const { data, error, response } = await client.GET("/api/cases/{case_id}", {
    params: { path: { case_id: caseId } },
    headers: { "cache-control": "no-store" } as Record<string, string>,
  });
  if (error || !data) throw parseApiError(error, (response as Response).status);
  return data.case;
}

import { API_BASE_URL } from "./core";

export async function uploadCaseDocument(caseId: string, file: File) {
  const mediaType = file.type || (file.name.toLowerCase().endsWith(".md") ? "text/markdown" : "text/plain");
  const response = await fetch(`${API_BASE_URL}/api/cases/${caseId}/documents`, {
    method: "POST",
    body: file, headers: { "Content-Type": mediaType, "X-Filename": encodeURIComponent(file.name), "Idempotency-Key": crypto.randomUUID() }
  });
  if (!response.ok) {
     const payload = await response.json().catch(() => null) as { detail?: string } | null;
     throw new Error(payload?.detail ?? "The document could not be uploaded.");
  }
  return response.json() as Promise<DocumentUploadPublicResponse>;
}

export async function listCaseDocuments(caseId: string) {
  const { data, error, response } = await client.GET("/api/cases/{case_id}/documents", {
    params: { path: { case_id: caseId } },
    headers: { "cache-control": "no-store" } as Record<string, string>,
  });
  if (error || !data) throw parseApiError(error, (response as Response).status);
  return data.documents;
}

export async function getDocumentSource(caseId: string, documentId: string) {
  const { data, error, response } = await client.GET("/api/cases/{case_id}/documents/{document_id}/source", {
    params: { path: { case_id: caseId, document_id: documentId } },
    headers: { "cache-control": "no-store" } as Record<string, string>,
  });
  if (error || !data) throw parseApiError(error, (response as Response).status);
  return data;
}

export async function deleteCaseDocument(caseId: string, documentId: string) {
  const { error, response } = await client.DELETE("/api/cases/{case_id}/documents/{document_id}", {
    params: { path: { case_id: caseId, document_id: documentId } }, headers: { "Idempotency-Key": crypto.randomUUID() },
  });
  if (error && response.status !== 204) throw parseApiError(error, (response as Response).status);
}

export async function listEvidenceCards(caseId: string) {
  const { data, error, response } = await client.GET("/api/cases/{case_id}/evidence", {
    params: { path: { case_id: caseId } },
    headers: { "cache-control": "no-store" } as Record<string, string>,
  });
  if (error || !data) throw parseApiError(error, (response as Response).status);
  return data.evidence;
}

export async function getReasoningGraph(caseId: string) {
  const { data, error, response } = await client.GET("/api/cases/{case_id}/reasoning-graph", {
    params: { path: { case_id: caseId } },
    headers: { "cache-control": "no-store" } as Record<string, string>,
  });
  if (error || !data) throw parseApiError(error, (response as Response).status);
  return data;
}

export async function submitClarification(caseId: string, questionId: string, answer: string, idempotencyKey?: string) {
  const key = idempotencyKey || crypto.randomUUID();
  const { data, error, response } = await client.POST("/api/cases/{case_id}/clarify", {
    params: { path: { case_id: caseId } },
    body: { question_id: questionId, answer }, headers: { "Idempotency-Key": key },
  });
  if (error || !data) throw parseApiError(error, (response as Response).status);
  return data;
}

export async function submitClarifications(caseId: string, answers: { questionId: string; answer: string }[]) {
  const response = await fetch(`${API_BASE_URL}/api/cases/${caseId}/clarify/batch`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "Idempotency-Key": crypto.randomUUID() },
    body: JSON.stringify({ answers: answers.map((a) => ({ question_id: a.questionId, answer: a.answer })) }),
  });
  if (!response.ok) {
    const payload = (await response.json().catch(() => null)) as { detail?: string } | null;
    throw new Error(typeof payload?.detail === "string" ? payload.detail : "Your answers could not be saved.");
  }
  return ((await response.json()) as CaseResponse).case;
}

export async function startAnalysis(caseId: string) {
  const response = await fetch(`${API_BASE_URL}/api/cases/${caseId}/analyze`, { method: "POST" });
  if (!response.ok) throw new Error("The analysis could not be started.");
  return ((await response.json()) as CaseResponse).case;
}

export type AnalysisDiagnostics = { run: Record<string, unknown> | null; diagnostics?: Record<string, unknown> | null };
export async function getAnalysisDiagnostics(caseId: string) {
  const response = await fetch(`${API_BASE_URL}/api/cases/${caseId}/analysis/diagnostics`, { cache: "no-store" });
  if (!response.ok) throw new Error("Diagnostics are unavailable.");
  return (await response.json()) as AnalysisDiagnostics;
}

export async function submitFollowUp(caseId: string, text: string, intent: FollowUpIntent = "auto", idempotencyKey?: string) {
  const key = idempotencyKey || crypto.randomUUID();
  const { data, error, response } = await client.POST("/api/cases/{case_id}/followup", {
    params: { path: { case_id: caseId } },
    body: { intent: intent as components["schemas"]["FollowUpRequest"]["intent"], text }, headers: { "Idempotency-Key": key },
  });
  if (error || !data) throw parseApiError(error, (response as Response).status);
  return data;
}

async function readEventStream(response: Response, onEvent: (event: StreamEvent & { sequence?: number }) => void) {
  if (!response.ok || !response.body) throw new Error("The analysis stream could not be opened.");
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    buffer += decoder.decode(value ?? new Uint8Array(), { stream: !done });
    const parts = buffer.split("\n\n");
    buffer = parts.pop() ?? "";
    for (const part of parts) {
      const dataStr = part.split("\n").find((line) => line.startsWith("data: "))?.slice(6);
      if (dataStr) onEvent(JSON.parse(dataStr) as StreamEvent & { sequence?: number });
    }
    if (done) break;
  }
}

/** Start the analysis (or attach to the running one) and stream its events. Closing the stream never stops the run. */
export async function streamAnalysis(caseId: string, onEvent: (event: StreamEvent & { sequence?: number }) => void, options: { after?: number; signal?: AbortSignal } = {}) {
  const after = options.after ?? -1;
  const response = await fetch(`${API_BASE_URL}/api/cases/${caseId}/analyze/stream?after=${after}`, { method: "POST", headers: { Accept: "text/event-stream" }, signal: options.signal });
  await readEventStream(response, onEvent);
}

/** Re-attach to a running analysis (after a refresh). Ends at once when nothing is running. */
export async function followAnalysis(caseId: string, onEvent: (event: StreamEvent & { sequence?: number }) => void, options: { after?: number; signal?: AbortSignal } = {}) {
  const after = options.after ?? -1;
  const response = await fetch(`${API_BASE_URL}/api/cases/${caseId}/analysis/events?after=${after}`, { headers: { Accept: "text/event-stream" }, signal: options.signal, cache: "no-store" });
  await readEventStream(response, onEvent);
}
