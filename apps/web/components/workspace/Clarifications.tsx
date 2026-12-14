"use client";

import { useRef, useState } from "react";
import { ApiError, errorMessage, submitClarifications } from "@/lib/api";
import type { CaseState, MissingFact } from "@/lib/api";
import { useAccountKey } from "@/lib/account";
import { plural } from "@/lib/status";
import { useStored } from "@/lib/use-stored";

const UNKNOWN = "I don't know";
const DECLINE = "Prefer not to say";
type Drafts = Record<string, string>;

/**
 * Open questions, answered one at a time or together. Drafts stay in this browser, keyed by
 * account, case and question, until the server confirms that the answer was recorded.
 */
export function Clarifications({ caseState, analyzing, onUpdated, onRefresh, onRerun }: {
  caseState: CaseState;
  analyzing: boolean;
  onUpdated: (state: CaseState) => void;
  onRefresh: () => Promise<unknown>;
  onRerun: () => void;
}) {
  const account = useAccountKey();
  const [drafts, setDrafts, ready] = useStored<Drafts>(`${account}.${caseState.case_id}.answers`, {});
  const [busy, setBusy] = useState<string | null>(null);
  const [notice, setNotice] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const [history, setHistory] = useState(false);
  const attempt = useRef<{ payload: string; key: string } | null>(null);

  const questions = caseState.missing_facts ?? [];
  const open = questions.filter((q) => q.status === "missing");
  const unknown = questions.filter((q) => q.status === "unknown");
  const unknownIds = new Set(unknown.map((q) => q.id));
  const answered = (caseState.clarifications ?? []).filter((record) => !unknownIds.has(record.question_id));
  const resolved = answered.length + unknown.length;
  if (!open.length && !resolved) return null;

  const filled = [...open, ...unknown].filter((q) => (drafts[q.id] ?? "").trim());
  const set = (id: string, value: string) => { setNotice(null); setDrafts((old) => ({ ...old, [id]: value })); };

  const send = async (chosen: MissingFact[], rerun: boolean, marker: string) => {
    const answers = chosen.map((q) => ({ question_id: q.id, answer: drafts[q.id].trim() }));
    const payload = JSON.stringify(answers);
    // Pressing the button again after a lost reply repeats the same request instead of a new one.
    if (attempt.current?.payload !== payload) attempt.current = { payload, key: crypto.randomUUID() };
    setBusy(marker);
    setNotice(null);
    try {
      const updated = await submitClarifications(caseState.case_id!, answers, attempt.current.key);
      attempt.current = null;
      const sent = new Set(answers.map((a) => a.question_id));
      setDrafts((old) => Object.fromEntries(Object.entries(old).filter(([id]) => !sent.has(id))));
      onUpdated(updated);
      if (rerun) onRerun();
      else setNotice({ kind: "ok", text: `${plural(answers.length, "answer")} saved to your case. Update the analysis when you are ready.` });
    } catch (err) {
      if (err instanceof ApiError && err.code === "QUESTIONS_CLOSED") {
        attempt.current = null;
        await onRefresh().catch(() => null);
        const closed = new Set((err.details?.question_ids as string[] | undefined) ?? []);
        setDrafts((old) => Object.fromEntries(Object.entries(old).filter(([id]) => !closed.has(id))));
        setNotice({ kind: "error", text: "Some of these questions were already answered or no longer apply, so nothing was sent. The list is up to date now and your other answers are still here." });
      } else {
        setNotice({ kind: "error", text: errorMessage(err, "Your answers could not be saved. They are still here; please try again.") });
      }
    } finally {
      setBusy(null);
    }
  };

  const row = (question: MissingFact) => {
    const value = drafts[question.id] ?? "";
    return (
      <li key={question.id} className="py-4" data-testid="clarification">
        <label htmlFor={`q-${question.id}`} className="block text-[15px] font-medium leading-snug">{question.question}</label>
        {question.reason && <p className="mt-0.5 text-[13px] text-text-muted">{question.reason}</p>}
        <div className="mt-2 flex gap-2">
          <input id={`q-${question.id}`} value={value} maxLength={2000} disabled={!ready} onChange={(e) => set(question.id, e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter" && !e.nativeEvent.isComposing && value.trim() && !busy && !analyzing) { e.preventDefault(); void send([question], false, question.id); } }}
            placeholder="Your answer" autoComplete="off" className="field min-w-0 flex-1" />
          <button type="button" className="btn-quiet shrink-0" data-testid="clarify-send" aria-label={`Send answer: ${question.question}`} disabled={!value.trim() || !!busy || analyzing} onClick={() => void send([question], false, question.id)}>{busy === question.id ? "Sending…" : "Send"}</button>
        </div>
        <div className="mt-1.5 flex gap-4">
          {[UNKNOWN, DECLINE].map((choice) => (
            <button key={choice} type="button" aria-pressed={value === choice} onClick={() => set(question.id, value === choice ? "" : choice)}
              className={`rounded-sm text-[13px] focus-visible-ring ${value === choice ? "text-accent-brass" : "text-text-muted hover:text-text-primary"}`}>{choice}</button>
          ))}
        </div>
      </li>
    );
  };

  return (
    <section id="questions" aria-labelledby="clarify-heading" data-testid="clarifications" className="scroll-mt-20">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4">
        <h2 id="clarify-heading" className="font-display text-2xl font-medium">Questions that would sharpen this</h2>
        <span className="text-[13px] text-text-muted" data-testid="clarify-count">{open.length ? `${open.length} open` : "All answered"}</span>
      </div>
      {open.length > 0 && (
        <>
          <p className="mt-1 text-[14px] text-text-muted">Answer any you can. “I don’t know” is recorded as unknown, never as a fact against you.</p>
          <ul className="mt-2 divide-y divide-border-subtle border-y border-border-subtle">{open.map(row)}</ul>
        </>
      )}
      {filled.length > 0 && (
        <div className="mt-4 flex flex-wrap items-center gap-x-3 gap-y-2">
          <button type="button" className="btn-primary" data-testid="clarify-submit-all" disabled={!!busy || analyzing} onClick={() => void send(filled, true, "all")}>
            {busy === "all" ? "Submitting…" : `Submit ${filled.length === open.length && open.length > 1 ? "all answers" : plural(filled.length, "answer")} and update analysis`}
          </button>
          <button type="button" className="btn-quiet" data-testid="clarify-submit" disabled={!!busy || analyzing} onClick={() => void send(filled, false, "save")}>{busy === "save" ? "Saving…" : "Save to case only"}</button>
          <span className="text-[13px] text-text-muted" data-testid="draft-state">{analyzing ? "You can send these when the analysis finishes. Your drafts are kept on this device." : "Drafts are kept on this device until you send them."}</span>
        </div>
      )}
      {notice && <p role={notice.kind === "error" ? "alert" : "status"} className={`mt-3 text-[14px] ${notice.kind === "error" ? "text-semantic-danger" : "text-semantic-success"}`}>{notice.text}</p>}

      {resolved > 0 && (
        <div className="mt-4">
          <button type="button" className="btn-text" aria-expanded={history} onClick={() => setHistory((v) => !v)} data-testid="clarify-history">{history ? "Hide" : "Show"} {plural(resolved, "earlier answer")}</button>
          {history && (
            <div className="mt-3 flex flex-col gap-5 border-l border-border-default pl-4">
              {answered.length > 0 && (
                <dl className="flex flex-col gap-3">
                  {answered.map((record) => <div key={record.id}><dt className="text-[14px] text-text-muted">{record.question}</dt><dd className="text-[15px]">{record.answer}</dd></div>)}
                </dl>
              )}
              {unknown.length > 0 && (
                <div>
                  <h3 className="text-[14px] font-medium">Recorded as unknown</h3>
                  <p className="text-[13px] text-text-muted">If you find out, answer it here.</p>
                  <ul className="divide-y divide-border-subtle">{unknown.map(row)}</ul>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
