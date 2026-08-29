"use client";

import { useState } from "react";
import { CheckCircle, X, Question, Calendar, Hash, FileText } from "@phosphor-icons/react";
import type { MissingFact } from "@/lib/types";

interface MissingFactQuestionProps {
  question: MissingFact;
  onAnswer: (answer: string) => void;
  onQuickReply?: (reply: string) => void;
}

const quickReplyOptions: Record<string, { label: string; value: string; icon: React.ReactNode }[]> = {
  yes_no: [
    { label: "Yes", value: "Yes", icon: <CheckCircle className="h-4 w-4" /> },
    { label: "No", value: "No", icon: <X className="h-4 w-4" /> },
    { label: "Not sure", value: "Not sure", icon: <Question className="h-4 w-4" /> },
  ],
  date: [
    { label: "Specific date", value: "I can provide a specific date", icon: <Calendar className="h-4 w-4" /> },
    { label: "Approximate", value: "I know approximately when", icon: <Calendar className="h-4 w-4" /> },
    { label: "Don't know", value: "I don't know the date", icon: <Question className="h-4 w-4" /> },
  ],
  amount: [
    { label: "Exact amount", value: "I know the exact amount", icon: <Hash className="h-4 w-4" /> },
    { label: "Approximate", value: "I know approximately", icon: <Hash className="h-4 w-4" /> },
    { label: "Don't know", value: "I don't know the amount", icon: <Question className="h-4 w-4" /> },
  ],
  document: [
    { label: "Have it", value: "I have the document", icon: <FileText className="h-4 w-4" /> },
    { label: "Don't have", value: "I don't have it", icon: <X className="h-4 w-4" /> },
    { label: "Not sure", value: "I'm not sure", icon: <Question className="h-4 w-4" /> },
  ],
  default: [
    { label: "Yes", value: "Yes", icon: <CheckCircle className="h-4 w-4" /> },
    { label: "No", value: "No", icon: <X className="h-4 w-4" /> },
    { label: "Not sure", value: "Not sure", icon: <Question className="h-4 w-4" /> },
    { label: "Other", value: "Other", icon: <Question className="h-4 w-4" /> },
  ],
};

function getQuickReplies(question: MissingFact) {
  const q = question.question.toLowerCase();
  if (q.includes("date") || q.includes("when")) return quickReplyOptions.date;
  if (q.includes("amount") || q.includes("how much") || q.includes("value")) return quickReplyOptions.amount;
  if (q.includes("document") || q.includes("agreement") || q.includes("contract") || q.includes("written")) return quickReplyOptions.document;
  if (q.includes("yes") || q.includes("no") || q.includes("did") || q.includes("was") || q.includes("is")) return quickReplyOptions.yes_no;
  return quickReplyOptions.default;
}

export function MissingFactQuestion({ question, onAnswer, onQuickReply }: MissingFactQuestionProps) {
  const [answer, setAnswer] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const quickReplies = getQuickReplies(question);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!answer.trim()) return;
    setSubmitting(true);
    try {
      await onAnswer(answer.trim());
      setAnswer("");
    } catch {
      // Error handled by parent
    } finally {
      setSubmitting(false);
    }
  };

  const handleQuickReply = (value: string) => {
    if (onQuickReply) {
      onQuickReply(value);
    } else {
      setAnswer(value);
      // Create a synthetic submit event
      handleSubmit({ preventDefault: () => {} } as React.FormEvent<HTMLFormElement>);
    }
  };

  const materialityColors = {
    high: "border-error/30 bg-error/5 text-error",
    medium: "border-amber-900/30 bg-amber-950/10 text-amber-300",
    low: "border-border-subtle bg-surface-base text-text-muted",
  };

  return (
    <div className={`rounded-xl border p-4 animate-slide-up ${materialityColors[question.materiality as keyof typeof materialityColors] || materialityColors.medium}`}>
      <div className="flex items-start gap-3">
        <div className="flex-shrink-0 mt-0.5">
          <Question className="h-5 w-5" />
        </div>
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-2">
            <span className="text-xs font-semibold uppercase tracking-[0.18em] text-text-muted">Missing information</span>
            <span className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${question.materiality === "high" ? "border-error/30 bg-error/10 text-error" : question.materiality === "medium" ? "border-amber-700/60 bg-amber-950/15 text-amber-300" : "border-border-subtle text-text-muted"}`}>
              {question.materiality}
            </span>
          </div>
          <p className="text-sm font-medium text-text-primary mb-1">{question.question}</p>
          <p className="text-sm text-text-secondary mb-4">Why it matters: {question.reason}</p>

          {/* Quick replies */}
          <div className="flex flex-wrap gap-2 mb-3">
            {quickReplies.map((option, index) => (
              <button
                key={`${option.value}-${index}`}
                type="button"
                onClick={() => handleQuickReply(option.value)}
                disabled={submitting}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-base border border-border-default bg-surface-base text-sm font-medium text-text-primary hover:border-accent/50 hover:bg-accent/5 transition disabled:opacity-50"
              >
                <span className="flex-shrink-0" aria-hidden="true">{option.icon}</span>
                {option.label}
              </button>
            ))}
          </div>

          {/* Free-form answer */}
          <form onSubmit={(e) => { e.preventDefault(); if (answer.trim()) handleSubmit(e); }} className="flex gap-2">
            <input
              type="text"
              value={answer}
              onChange={(e) => setAnswer(e.target.value)}
              placeholder="Answer or add details…"
              className="flex-1 rounded-base border border-border-default bg-surface-base px-4 py-2 text-sm text-text-primary outline-none transition placeholder:text-text-muted focus:border-accent focus:ring-2 focus:ring-accent/20"
              disabled={submitting}
            />
            <button
              type="submit"
              disabled={submitting || !answer.trim()}
              className="px-4 py-2 rounded-base bg-accent text-shell-bg text-sm font-medium hover:bg-accent-muted transition disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {submitting ? "Sending…" : "Send"}
            </button>
          </form>

          <p className="mt-2 text-xs text-text-muted">
            Free-form answers are always accepted. Quick replies are shortcuts.
          </p>
        </div>
      </div>
    </div>
  );
}