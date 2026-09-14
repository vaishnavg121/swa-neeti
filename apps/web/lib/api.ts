import type { CaseDocument, CaseState, DocumentSource, EvidenceCard, ReasoningGraphSummary, StreamEvent } from "./types";

export function getApiBaseUrl() {
  const url = process.env.NEXT_PUBLIC_API_BASE_URL;
  if (url && url.trim() !== "") {
    let cleanUrl = url.trim().replace(/\/+$/, "");
    // On Windows, localhost can resolve to IPv6 ::1, which FastAPI might not be listening on.
    // Replace localhost with 127.0.0.1 to ensure IPv4 resolution hits the backend.
    if (cleanUrl.includes("localhost")) {
      cleanUrl = cleanUrl.replace("localhost", "127.0.0.1");
    }
    return cleanUrl;
  }
  return "http://127.0.0.1:8000";
}

const API = getApiBaseUrl();

export async function createCase(intake: string) {
  const response = await fetch(`${API}/api/cases`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ intake }) });
  if (!response.ok) throw new Error("Your case description could not be saved.");
  return response.json() as Promise<{ case_id: string }>;
}

export async function listCases() {
  const response = await fetch(`${API}/api/cases`, { cache: "no-store" });
  if (!response.ok) throw new Error("Could not load case list.");
  return response.json() as Promise<{ case_id: string, revision: number, intake_snippet: string, status: string }[]>;
}

export async function getCase(caseId: string) {
  const response = await fetch(`${API}/api/cases/${caseId}`, { cache: "no-store" });
  if (!response.ok) throw new Error("The case analysis could not be loaded.");
  return (await response.json() as { case: CaseState }).case;
}

export async function streamAnalysis(caseId: string, onEvent: (event: StreamEvent) => void) {
  const response = await fetch(`${API}/api/cases/${caseId}/analyze/stream`, { method: "POST", headers: { Accept: "text/event-stream" } });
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
      const data = part.split("\n").find((line) => line.startsWith("data: "))?.slice(6);
      if (data) onEvent(JSON.parse(data) as StreamEvent);
    }
    if (done) break;
  }
}

export async function uploadCaseDocument(caseId: string, file: File) {
  const mediaType = file.type || (file.name.toLowerCase().endsWith(".md") ? "text/markdown" : "text/plain");
  const response = await fetch(`${API}/api/cases/${caseId}/documents`, { method: "POST", headers: { "Content-Type": mediaType, "X-Filename": encodeURIComponent(file.name) }, body: file });
  if (!response.ok) { const payload = await response.json().catch(() => null) as { detail?: string } | null; throw new Error(payload?.detail ?? "The document could not be uploaded."); }
  return response.json() as Promise<{ document: CaseDocument }>;
}

export async function listCaseDocuments(caseId: string) {
  const response = await fetch(`${API}/api/cases/${caseId}/documents`, { cache: "no-store" });
  if (!response.ok) throw new Error("Documents could not be loaded.");
  return (await response.json() as { documents: CaseDocument[] }).documents;
}

export async function getDocumentSource(caseId: string, documentId: string) {
  const response = await fetch(`${API}/api/cases/${caseId}/documents/${documentId}/source`, { cache: "no-store" });
  if (!response.ok) throw new Error("The extracted source could not be loaded.");
  return response.json() as Promise<DocumentSource>;
}

export async function deleteCaseDocument(caseId: string, documentId: string) {
  const response = await fetch(`${API}/api/cases/${caseId}/documents/${documentId}`, { method: "DELETE" });
  if (!response.ok) throw new Error("The document could not be deleted.");
}

export async function listEvidenceCards(caseId: string) {
  const response = await fetch(`${API}/api/cases/${caseId}/evidence`, { cache: "no-store" });
  if (!response.ok) throw new Error("Evidence could not be loaded.");
  return (await response.json() as { evidence: EvidenceCard[] }).evidence;
}

export async function getReasoningGraph(caseId: string) {
  const response = await fetch(`${API}/api/cases/${caseId}/reasoning-graph`, { cache: "no-store" });
  if (!response.ok) throw new Error("The reasoning map is not available yet.");
  return response.json() as Promise<ReasoningGraphSummary>;
}

export async function submitClarification(caseId: string, questionId: string, answer: string) {
  const response = await fetch(`${API}/api/cases/${caseId}/clarify`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question_id: questionId, answer }),
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => null) as { detail?: string } | null;
    throw new Error(payload?.detail ?? "Could not submit clarification.");
  }
  return response.json() as Promise<{ case: CaseState }>;
}

export async function submitFollowUp(caseId: string, text: string, intent: string = "case_assessment") {
  const response = await fetch(`${API}/api/cases/${caseId}/followup`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ intent, text }),
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => null) as { detail?: string } | null;
    throw new Error(payload?.detail ?? "Could not submit follow-up question.");
  }
  return response.json() as Promise<{ case: CaseState }>;
}
