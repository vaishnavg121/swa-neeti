import type { CaseState, StreamEvent } from "./types";

const API = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export async function createCase(intake: string) {
  const response = await fetch(`${API}/api/cases`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ intake }) });
  if (!response.ok) throw new Error("Your case description could not be saved.");
  return response.json() as Promise<{ case_id: string }>;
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

