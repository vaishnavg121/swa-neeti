"use client";

import { useEffect, useRef, useState } from "react";
import { PaperPlaneRight } from "@phosphor-icons/react";
import { submitFollowUp } from "@/lib/api";
import type { CaseState, FollowUpExchangeView, FollowUpIntent, LegalAuthority } from "@/lib/api";
import { INTENT_LABELS } from "@/lib/status";
import { useSourceInspector, authorityToSource } from "./SourceInspector";

const INTENTS: { value: FollowUpIntent; label: string; hint: string }[] = [
  { value: "auto", label: "Auto", hint: "Questions are answered; statements are saved as new facts; “what if” never changes your case." },
  { value: "case_assessment", label: "Ask", hint: "Ask about your case. Nothing in the case changes." },
  { value: "add_fact", label: "Add a fact", hint: "Saved to your case as your statement. Re-run the analysis afterwards." },
  { value: "correct_fact", label: "Correct a fact", hint: "Replaces an earlier statement; the old one is kept in history." },
  { value: "hypothetical", label: "What if", hint: "Explore a scenario. Your case record is not changed." },
];

type Exchange = FollowUpExchangeView;

export function Conversation({ caseState, onUpdated, onRerun, disabledReason }: {
  caseState: CaseState;
  onUpdated: (state: CaseState) => void;
  onRerun: () => void;
  disabledReason: string | null;
}) {
  const { inspectSource } = useSourceInspector();
  const [text, setText] = useState("");
  const [intent, setIntent] = useState<FollowUpIntent>("auto");
  const [pending, setPending] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const exchanges = caseState.follow_ups ?? [];
  const authorities = new Map((caseState.retrieved_authorities ?? []).map((a) => [a.id, a]));

  useEffect(() => { endRef.current?.scrollIntoView({ block: "nearest" }); }, [exchanges.length, pending]);

  const send = async () => {
    const message = text.trim();
    if (message.length < 4 || pending) return;
    setPending(message);
    setError(null);
    setText("");
    try {
      const response = await submitFollowUp(caseState.case_id!, message, intent);
      onUpdated(response.case);
      setIntent("auto");
    } catch (err) {
      setText(message);
      setError(err instanceof Error ? err.message : "Your message could not be sent. Please try again.");
    } finally {
      setPending(null);
    }
  };

  const hint = INTENTS.find((i) => i.value === intent)?.hint;

  return (
    <section aria-labelledby="conversation-heading" className="rounded-lg border border-border-default bg-surface-raised">
      <div className="border-b border-border-subtle px-5 py-4">
        <h2 id="conversation-heading" className="font-display text-xl font-medium text-text-primary">Ask about this case</h2>
        <p className="mt-1 text-[13px] text-text-muted">Answers use only your case record and the sources found for it.</p>
      </div>

      {(exchanges.length > 0 || pending) && (
        <ol className="flex max-h-[32rem] flex-col gap-5 overflow-y-auto px-5 py-5" data-testid="conversation-thread">
          {exchanges.map((exchange) => (
            <ExchangeItem key={exchange.id} exchange={exchange} authorities={authorities} onOpen={(id) => {
              const authority = authorities.get(id);
              if (authority) inspectSource(authorityToSource(authority));
            }} onRerun={onRerun} />
          ))}
          {pending && (
            <li className="flex flex-col gap-2">
              <p className="self-end max-w-[85%] rounded-lg bg-shell-secondary-alt px-4 py-2.5 text-[14px] text-text-primary">{pending}</p>
              <p className="flex items-center gap-2 text-[13px] text-text-muted"><span className="h-2 w-2 animate-pulse rounded-full bg-accent-brass" /> Working on an answer…</p>
            </li>
          )}
          <div ref={endRef} />
        </ol>
      )}

      <div className="border-t border-border-subtle px-5 py-4">
        {disabledReason ? (
          <p className="text-[13px] text-text-muted">{disabledReason}</p>
        ) : (
          <>
            <div role="radiogroup" aria-label="What kind of message is this?" className="mb-3 flex flex-wrap gap-1.5">
              {INTENTS.map((option) => (
                <button key={option.value} type="button" role="radio" aria-checked={intent === option.value} onClick={() => setIntent(option.value)}
                  className={`rounded-full border px-3 py-1 text-[12px] font-medium transition-colors focus-visible-ring ${intent === option.value ? "border-accent-brass/60 bg-accent-brass/10 text-accent-brass" : "border-border-subtle text-text-secondary hover:border-border-default hover:text-text-primary"}`}>
                  {option.label}
                </button>
              ))}
            </div>
            <label htmlFor="followup-input" className="sr-only">Your message</label>
            <textarea id="followup-input" data-testid="followup-input" value={text} onChange={(e) => setText(e.target.value)} rows={3} maxLength={2000}
              onKeyDown={(e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) { e.preventDefault(); void send(); } }}
              placeholder="For example: Which section lets me claim compensation? · Correction: the deposit was ₹65,000 · What if the landlord says I damaged the walls?"
              className="w-full resize-y rounded-base border border-border-subtle bg-shell-bg px-3 py-2.5 text-[14px] text-text-primary placeholder:text-text-muted focus:border-accent-brass/60 focus:outline-none" />
            <div className="mt-2 flex flex-wrap items-center justify-between gap-3">
              <p className="text-[12px] text-text-muted">{hint}</p>
              <button type="button" onClick={() => void send()} disabled={!!pending || text.trim().length < 4} data-testid="followup-send"
                className="inline-flex items-center gap-2 rounded-base bg-accent-brass px-4 py-2 text-sm font-medium text-shell-bg transition-colors hover:bg-accent-brass-light disabled:cursor-not-allowed disabled:opacity-50 focus-visible-ring">
                <PaperPlaneRight size={16} weight="bold" aria-hidden /> Send
              </button>
            </div>
            {error && <p role="alert" className="mt-2 text-[13px] text-[#E08A7A]">{error}</p>}
          </>
        )}
      </div>
    </section>
  );
}

function ExchangeItem({ exchange, authorities, onOpen, onRerun }: {
  exchange: Exchange;
  authorities: Map<string, LegalAuthority>;
  onOpen: (id: string) => void;
  onRerun: () => void;
}) {
  const label = INTENT_LABELS[exchange.intent ?? "case_assessment"] ?? "Question";
  const unavailable = exchange.status === "unavailable";
  return (
    <li className="flex flex-col gap-2" data-testid="followup-exchange" data-intent={exchange.intent}>
      <div className="flex flex-col items-end gap-1">
        <span className="font-mono text-[10px] uppercase tracking-widest text-text-muted">{label}</span>
        <p className="max-w-[85%] whitespace-pre-wrap rounded-lg bg-shell-secondary-alt px-4 py-2.5 text-[14px] text-text-primary">{exchange.question}</p>
      </div>
      <div className={`rounded-lg border px-4 py-3 ${unavailable ? "border-semantic-warning/30 bg-semantic-warning/5" : "border-border-subtle bg-shell-bg"}`}>
        <p className="whitespace-pre-wrap text-[14px] leading-relaxed text-text-secondary" data-testid="followup-answer">{exchange.answer}</p>
        {(exchange.authority_ids ?? []).length > 0 && (
          <div className="mt-3 flex flex-wrap gap-1.5">
            {(exchange.authority_ids ?? []).map((id) => {
              const authority = authorities.get(id);
              if (!authority) return null;
              return (
                <button key={id} type="button" onClick={() => onOpen(id)} className="rounded-sm border border-accent-brass/30 px-2 py-0.5 text-left text-[12px] text-accent-brass hover:bg-accent-brass/10 focus-visible-ring">
                  {authority.citation || authority.title}
                </button>
              );
            })}
          </div>
        )}
        {(exchange.warnings ?? []).length > 0 && (
          <ul className="mt-3 flex flex-col gap-1">
            {(exchange.warnings ?? []).map((warning, i) => <li key={i} className="text-[12px] text-text-muted">{warning}</li>)}
          </ul>
        )}
        {exchange.case_updated && exchange.reanalysis_recommended && (
          <button type="button" onClick={onRerun} className="mt-3 text-[13px] font-medium text-accent-brass hover:underline focus-visible-ring">Re-run the analysis with this update →</button>
        )}
      </div>
    </li>
  );
}
