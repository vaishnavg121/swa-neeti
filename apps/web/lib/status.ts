import type { ModelUse } from "@/lib/api";

export type StatusTone = "neutral" | "progress" | "attention" | "ready" | "error";

export type StatusView = { label: string; tone: StatusTone; description: string };

/** One mapping for the library, the header and the overview, so they never disagree. */
export function describeStatus(status: string | null | undefined): StatusView {
  switch (status) {
    case "analyzing":
      return { label: "Researching", tone: "progress", description: "The analysis is running. You can leave this page and come back." };
    case "needs_clarification":
      return { label: "Needs your input", tone: "attention", description: "The analysis finished, and a few answers from you would make it more precise." };
    case "analyzed":
      return { label: "Analysis ready", tone: "ready", description: "The analysis finished with every stage completed." };
    case "partial":
      return { label: "Completed with gaps", tone: "attention", description: "Some stages could not finish. Validated results are shown and the gaps are listed." };
    case "failed":
      return { label: "Analysis failed", tone: "error", description: "The analysis could not produce results. Your case is saved and you can retry." };
    case "interrupted":
      return { label: "Interrupted", tone: "error", description: "The analysis stopped before finishing (for example the server restarted). You can run it again." };
    default:
      return { label: "Not analysed yet", tone: "neutral", description: "No analysis has run for this case yet." };
  }
}

export const toneClasses: Record<StatusTone, string> = {
  neutral: "bg-border-subtle/40 text-text-secondary border-border-default",
  progress: "bg-accent-brass/10 text-accent-brass border-accent-brass/30",
  attention: "bg-semantic-warning/10 text-semantic-warning border-semantic-warning/30",
  ready: "bg-semantic-success/10 text-semantic-success border-semantic-success/30",
  error: "bg-semantic-error/15 text-semantic-danger border-semantic-error/40",
};

export const STAGES: { key: string; label: string }[] = [
  { key: "case_intake", label: "Reading your account" },
  { key: "missing_fact_analysis", label: "Finding open questions" },
  { key: "issue_spotting", label: "Identifying legal issues" },
  { key: "legal_research", label: "Researching statutes and judgments" },
  { key: "adversarial_reasoning", label: "Weighing both sides" },
  { key: "reasoning_graph", label: "Checking every link to its source" },
  { key: "preliminary_synthesis", label: "Writing the preliminary assessment" },
];

export const DEGRADED_LABELS: Record<string, string> = {
  missing_fact_analysis: "Open questions could not be generated",
  issue_spotting: "Legal issues could not be identified",
  legal_research: "Legal research was incomplete",
  adversarial_reasoning: "Arguments could not be weighed",
  reasoning_graph: "Some links failed validation",
  preliminary_synthesis: "The written assessment could not be generated",
  deadline: "The analysis reached its time limit",
  unexpected_error: "An unexpected error stopped a later stage",
};

export const INTENT_LABELS: Record<string, string> = {
  auto: "Auto",
  add_fact: "New fact",
  correct_fact: "Correction",
  hypothetical: "What if",
  case_assessment: "Question",
  statute_question: "Statute question",
  precedent_question: "Precedent question",
  evidence_question: "Evidence question",
  missing_information: "Open questions",
  unknown_answer: "Not known",
  clarification_answer: "Answer",
};

/** Which model family did the work, for a small label. */
export function modelLabel(use: ModelUse | null | undefined): string | null {
  if (!use) return null; // made before this was recorded
  if (use.source === "own_nvidia_key") return use.fell_back ? "your NVIDIA key, with the free model for some steps" : "your NVIDIA key";
  return use.fell_back ? "free model, because your NVIDIA key did not work" : "free model";
}

/** Server timestamps are UTC; SQLite ones carry no zone marker ("2026-12-12 15:00:08"). */
export function parseServerTime(value: string | null | undefined): Date | null {
  if (!value) return null;
  const iso = value.includes("T") ? value : value.replace(" ", "T");
  const zoned = /(Z|[+-]\d{2}:?\d{2})$/.test(iso) ? iso : `${iso}Z`;
  const date = new Date(zoned);
  return Number.isNaN(date.getTime()) ? null : date;
}

export function relativeTime(value: string | null | undefined): string {
  const date = parseServerTime(value);
  if (!date) return "";
  const minutes = Math.round((Date.now() - date.getTime()) / 60000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} h ago`;
  return date.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}

export const plural = (count: number, one: string, many = `${one}s`) => `${count} ${count === 1 ? one : many}`;

export const caseTitle = (item: { title?: string | null; intake_snippet?: string }) => item.title || item.intake_snippet || "New case";
