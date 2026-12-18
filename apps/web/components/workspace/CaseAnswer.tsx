"use client";

import type { CaseState } from "@/lib/api";
import { plural } from "@/lib/status";
import { AuthorityChip, useInspector } from "./SourceInspector";

type Answer = {
  bottomLine: string;
  classification: string;
  coreProblem: string;
  outlook: string;
  yourSide: string[];
  otherSide: string[];
  options: string[];
  turningPoints: string[];
  sources: string[];
  derived: boolean;
};

const unique = (items: (string | null | undefined)[]) => Array.from(new Set(items.map((item) => (item ?? "").trim()).filter(Boolean)));

/** The written answer when the analysis produced one; otherwise the same shape built from the findings. */
function readAnswer(caseState: CaseState): Answer | null {
  const open = (caseState.missing_facts ?? []).filter((q) => q.status === "missing" || q.status === "unknown");
  const written = caseState.case_answer;
  if (written?.bottom_line) {
    return {
      bottomLine: written.bottom_line,
      classification: written.likely_classification ?? "",
      coreProblem: written.core_problem ?? "",
      outlook: written.outlook ?? "",
      yourSide: written.your_side ?? [],
      otherSide: written.other_side ?? [],
      options: written.options ?? [],
      turningPoints: written.turning_points?.length ? written.turning_points : open.slice(0, 3).map((q) => q.question),
      sources: written.authority_ids ?? [],
      derived: false,
    };
  }
  const analyses = caseState.issue_analyses ?? [];
  const issues = unique((caseState.legal_issues ?? []).map((issue) => issue.category));
  if (!analyses.length && !issues.length) return null;
  const firstAssessment = analyses.find((a) => a.preliminary_assessment)?.preliminary_assessment;
  return {
    bottomLine: firstAssessment || caseState.case_summary || "",
    classification: issues.slice(0, 3).join("; "),
    coreProblem: "",
    outlook: "",
    yourSide: unique(analyses.flatMap((a) => a.supporting_facts ?? [])).slice(0, 4),
    otherSide: unique([...analyses.flatMap((a) => a.adverse_facts ?? []), ...(caseState.disputed_facts ?? []).map((fact) => fact.statement)]).slice(0, 4),
    options: [
      "Keep originals of agreements, payment records and messages, with their dates.",
      "Take this analysis and your documents to a lawyer or a legal aid clinic before you act, especially if a time limit may apply.",
    ],
    turningPoints: unique(open.length ? open.map((q) => q.question) : analyses.flatMap((a) => a.unresolved_facts ?? [])).slice(0, 3),
    sources: unique(analyses.flatMap((a) => (a.authority_support ?? []).flatMap((s) => s.chunk_ids))).slice(0, 6),
    derived: true,
  };
}

function outlookTone(outlook: string) {
  const text = outlook.toLowerCase();
  if (text.startsWith("looks strong") || text.startsWith("looks reasonably strong")) return "border-semantic-success/40 bg-semantic-success/10 text-semantic-success";
  if (text.startsWith("looks difficult")) return "border-semantic-error/40 bg-semantic-error/10 text-semantic-danger";
  if (text.startsWith("could go either way")) return "border-semantic-warning/40 bg-semantic-warning/10 text-semantic-warning";
  return "border-border-default bg-border-subtle/40 text-text-secondary";
}

/** "Looks reasonably strong: the messages record the promise." -> ["Looks reasonably strong", "the messages record the promise."] */
function splitOutlook(outlook: string): [string, string] {
  const match = /^(looks strong|looks reasonably strong|could go either way|looks difficult|too early to say)\b[\s:.,;—–-]*/i.exec(outlook.trim());
  if (!match) return ["", outlook.trim()];
  const label = match[1].charAt(0).toUpperCase() + match[1].slice(1).toLowerCase();
  const rest = outlook.trim().slice(match[0].length);
  return [label, rest ? rest.charAt(0).toUpperCase() + rest.slice(1) : ""];
}

function Side({ title, items, tone, testId }: { title: string; items: string[]; tone: string; testId: string }) {
  if (!items.length) return null;
  return (
    <div data-testid={testId}>
      <h4 className="text-[14px] font-medium">{title}</h4>
      <ul className="mt-2 flex flex-col gap-2">{items.map((item) => <li key={item} className={`border-l-2 pl-3 text-[15px] leading-relaxed text-text-secondary ${tone}`}>{item}</li>)}</ul>
    </div>
  );
}

/** The direct answer, shown as the reply to the case before any detail. */
export function CaseAnswer({ caseState }: { caseState: CaseState }) {
  const { authorities } = useInspector();
  const answer = readAnswer(caseState);
  if (!answer || !answer.bottomLine) return null;
  const [outlookLabel, outlookReason] = splitOutlook(answer.outlook);
  const sources = answer.sources.filter((id) => authorities.has(id));
  const open = (caseState.missing_facts ?? []).filter((q) => q.status === "missing").length;

  return (
    <section aria-labelledby="answer-heading" data-testid="case-answer" className="rounded-lg border border-accent-brass/40 bg-shell-secondary px-5 py-5 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <h2 id="answer-heading" className="text-[15px] font-medium text-accent-brass">The answer, on what you have told us</h2>
        {outlookLabel && <span data-testid="answer-outlook" className={`rounded-full border px-2.5 py-0.5 text-[12px] font-medium ${outlookTone(outlookLabel)}`}>{outlookLabel}</span>}
      </div>

      <p data-testid="answer-bottom-line" className="mt-3 max-w-prose font-display text-[20px] leading-relaxed">{answer.bottomLine}</p>
      {outlookReason && <p className="mt-2 max-w-prose text-[15px] leading-relaxed text-text-secondary">{outlookReason}</p>}

      {(answer.classification || answer.coreProblem) && (
        <dl className="mt-5 grid gap-x-8 gap-y-4 border-t border-border-subtle pt-5 md:grid-cols-2">
          {answer.classification && (
            <div>
              <dt className="text-[13px] text-text-muted">Likely to be treated as</dt>
              <dd data-testid="answer-classification" className="mt-0.5 text-[15px] font-medium leading-snug">{answer.classification}</dd>
            </div>
          )}
          {answer.coreProblem && (
            <div>
              <dt className="text-[13px] text-text-muted">What it turns on</dt>
              <dd className="mt-0.5 text-[15px] leading-snug">{answer.coreProblem}</dd>
            </div>
          )}
        </dl>
      )}

      {(answer.yourSide.length > 0 || answer.otherSide.length > 0) && (
        <div className="mt-5 grid gap-x-8 gap-y-5 border-t border-border-subtle pt-5 md:grid-cols-2">
          <Side title="What you can argue" items={answer.yourSide} tone="border-semantic-success" testId="answer-your-side" />
          <Side title="What the other side may argue" items={answer.otherSide} tone="border-semantic-danger" testId="answer-other-side" />
        </div>
      )}

      {answer.options.length > 0 && (
        <div className="mt-5 border-t border-border-subtle pt-5" data-testid="answer-options">
          <h4 className="text-[14px] font-medium">What you can do</h4>
          <ol className="mt-2 flex list-decimal flex-col gap-1.5 pl-5 text-[15px] leading-relaxed text-text-secondary marker:text-text-muted">{answer.options.map((step) => <li key={step}>{step}</li>)}</ol>
        </div>
      )}

      {answer.turningPoints.length > 0 && (
        <div className="mt-5 border-t border-border-subtle pt-5">
          <h4 className="text-[14px] font-medium">What could change this answer</h4>
          <ul className="mt-2 flex list-disc flex-col gap-1.5 pl-5 text-[15px] leading-relaxed text-text-secondary marker:text-semantic-warning">{answer.turningPoints.map((item) => <li key={item}>{item}</li>)}</ul>
          {open > 0 && <a href="#questions" className="btn-quiet mt-3 inline-flex" data-testid="answer-questions-link">Answer {plural(open, "question")} to make this more certain</a>}
        </div>
      )}

      {sources.length > 0 && <div className="mt-5 flex flex-wrap items-center gap-1.5"><span className="mr-1 text-[13px] text-text-muted">Based on</span>{sources.map((id) => <AuthorityChip key={id} id={id} />)}</div>}

      <p className="mt-5 flex flex-wrap items-baseline gap-x-3 gap-y-1 border-t border-border-subtle pt-4 text-[13px] text-text-muted">
        <span>{answer.derived ? "Put together from the findings below. " : ""}A probable reading, not a prediction or legal advice.</span>
        <a href="#analysis" className="text-accent-brass underline-offset-4 hover:underline">Read the full analysis</a>
      </p>
    </section>
  );
}
