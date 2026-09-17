import { client, parseApiError } from "./core";
import type { components } from "./generated";

export type CaseState = components["schemas"]["CaseState"];
export type CaseResponse = components["schemas"]["CaseResponse"];
export type DocumentUploadPublicResponse = components["schemas"]["DocumentUploadPublicResponse"];
export type CaseDocumentView = components["schemas"]["PublicCaseDocument"];
export type DocumentSourcePublicResponse = components["schemas"]["DocumentSourceResponse"];
export type EvidenceCardView = components["schemas"]["EvidenceCard"];
export type ReasoningGraphSummary = components["schemas"]["ReasoningGraphSummaryResponse"];
export type StreamEvent = { type: string; stage: string; title: string; summary: string; timestamp: string; metadata: Record<string, unknown> & { _dedupedCount?: number } };
export type CaseSummary = { case_id: string; revision: number; status: string; intake_snippet: string; };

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

export async function submitFollowUp(caseId: string, text: string, intent: string = "case_assessment", idempotencyKey?: string) {
  const key = idempotencyKey || crypto.randomUUID();
  const { data, error, response } = await client.POST("/api/cases/{case_id}/followup", {
    params: { path: { case_id: caseId } },
    body: { intent: intent as components["schemas"]["FollowUpRequest"]["intent"], text }, headers: { "Idempotency-Key": key },
  });
  if (error || !data) throw parseApiError(error, (response as Response).status);
  return data;
}

export async function streamAnalysis(caseId: string, onEvent: (event: StreamEvent) => void) {
  const response = await fetch(`${API_BASE_URL}/api/cases/${caseId}/analyze/stream`, { method: "POST", headers: { Accept: "text/event-stream", "Idempotency-Key": crypto.randomUUID() } });
  if (!response.ok || !response.body) throw new Error("The analysis stream could not be started.");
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
      if (dataStr) onEvent(JSON.parse(dataStr) as StreamEvent);
    }
    if (done) break;
  }
}


