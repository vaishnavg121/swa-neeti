"use client";

import { useState } from "react";
import { Scales } from "@phosphor-icons/react";
import { AnalysisWorkspace } from "@/components/analysis-workspace";
import { CaseComposer } from "@/components/case-composer";
import { InlineResearchPanel } from "@/components/inline-research-panel";
import { DocumentWorkspace } from "@/components/document-workspace";
import { createCase, getCase, streamAnalysis, submitClarification, submitFollowUp } from "@/lib/api";
import type { CaseState, StreamEvent, MissingFact } from "@/lib/types";

interface ActiveQuestion extends MissingFact {
  quickReplies?: { label: string; value: string; icon?: React.ReactNode }[];
}

export default function Home() {
  const [events, setEvents] = useState<StreamEvent[]>([]);
  const [caseState, setCaseState] = useState<CaseState | null>(null);
  const [caseId, setCaseId] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeQuestion, setActiveQuestion] = useState<ActiveQuestion | null>(null);

  async function beginAnalysis(intake: string) {
    setLoading(true);
    setError(null);
    setEvents([]);
    setCaseState(null);
    try {
      const created = await createCase(intake);
      setCaseId(created.case_id);
      await streamAnalysis(created.case_id, (event) => setEvents((old) => [...old, event]));
      const updated = await getCase(created.case_id);
      setCaseState(updated);
      checkForClarification(updated);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Analysis could not be completed.");
    } finally {
      setLoading(false);
    }
  }

  async function handleClarificationAnswer(questionId: string, answer: string) {
    if (!caseId) return;
    setLoading(true);
    setError(null);
    setEvents([]);
    try {
      await submitClarification(caseId, questionId, answer);
      await streamAnalysis(caseId, (event) => setEvents((old) => [...old, event]));
      const updated = await getCase(caseId);
      setCaseState(updated);
      checkForClarification(updated);
      setActiveQuestion(null);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not submit clarification.");
    } finally {
      setLoading(false);
    }
  }

  async function handleFollowUp(question: string) {
    if (!caseId) return;
    setLoading(true);
    setError(null);
    setEvents([]);
    try {
      await submitFollowUp(caseId, question);
      await streamAnalysis(caseId, (event) => setEvents((old) => [...old, event]));
      const updated = await getCase(caseId);
      setCaseState(updated);
      checkForClarification(updated);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not submit follow-up.");
    } finally {
      setLoading(false);
    }
  }

  function checkForClarification(state: CaseState) {
    const isNeedsClarification = state.status === "needs_clarification" || state.research_status === "needs_clarification";
    if (isNeedsClarification && state.missing_facts.length > 0) {
      const nextQuestion = state.missing_facts[0];
      setActiveQuestion({
        ...nextQuestion,
        quickReplies: getQuickRepliesForFact(nextQuestion),
      });
    } else {
      setActiveQuestion(null);
    }
  }

  function handleComposerSubmit(text: string, questionId?: string) {
    if (questionId) {
      handleClarificationAnswer(questionId, text);
    } else if (caseId) {
      handleFollowUp(text);
    } else if (text.trim().length >= 20) {
      beginAnalysis(text);
    }
  }

  function handleDismissQuestion() {
    setActiveQuestion(null);
  }

  function handleSetActiveQuestion(question: ActiveQuestion | null) {
    setActiveQuestion(question);
  }

  return (
    <main className="mx-auto min-h-screen max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
      <header className="mb-8 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="grid h-10 w-10 place-items-center rounded-lg bg-accent-brass">
            <Scales className="h-6 w-6 text-shell-bg" aria-hidden="true" />
          </div>
          <div>
            <p className="text-lg font-display font-semibold tracking-tight text-text-primary">Swa.Neeti</p>
            <p className="text-xs text-text-muted">Legal case workspace</p>
          </div>
        </div>
        <span className="rounded-full border border-border-subtle px-3 py-1 text-[11px] font-medium text-text-muted">Grounded case reasoning</span>
      </header>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.7fr)_minmax(22rem,0.8fr)]">
        <div className="space-y-5">
          <CaseComposer
            caseId={caseId}
            loading={loading}
            activeQuestion={activeQuestion}
            onSubmit={handleComposerSubmit}
            onClearActiveQuestion={handleDismissQuestion}
            placeholder={caseId ? "Add a fact, answer a question, or ask a follow-up…" : "Describe what happened…"}
          />
          <AnalysisWorkspace
            caseState={caseState}
            activeQuestion={activeQuestion}
            onAnswerQuestion={handleClarificationAnswer}
            onDismissQuestion={handleDismissQuestion}
            onSetActiveQuestion={handleSetActiveQuestion}
          />
          <InlineResearchPanel events={events} active={loading} error={error} />
        </div>
        <DocumentWorkspace caseId={caseId} caseState={caseState} />
      </div>
    </main>
  );
}

function getQuickRepliesForFact(fact: MissingFact): { label: string; value: string; icon?: React.ReactNode }[] {
  const q = fact.question.toLowerCase();
  if (q.includes("yes") || q.includes("no") || q.includes("agreed") || q.includes("confirmed")) {
    return [
      { label: "Yes", value: "Yes", icon: <svg className="h-3 w-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><polyline points="20 6 9 17 4 12" /></svg> },
      { label: "No", value: "No", icon: <svg className="h-3 w-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><line x1="18" y1="6" x2="6" y2="18" /><line x1="6" y1="6" x2="18" y2="18" /></svg> },
      { label: "Not sure", value: "Not sure / I don't know", icon: <svg className="h-3 w-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="10" /><line x1="12" y1="16" x2="12" y2="12" /><line x1="12" y1="8" x2="12.01" y2="8" /></svg> },
    ];
  }
  if (q.includes("date") || q.includes("when")) {
    return [
      { label: "Specific date", value: "A specific date was agreed", icon: <svg className="h-3 w-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="3" y="4" width="18" height="18" rx="2" ry="2" /><line x1="16" y1="2" x2="16" y2="6" /><line x1="8" y1="2" x2="8" y2="6" /><line x1="3" y1="10" x2="21" y2="10" /></svg> },
      { label: "Approximate", value: "Approximate timeframe only", icon: <svg className="h-3 w-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="10" /><polyline points="12 6 12 12 16 14" /></svg> },
      { label: "Never discussed", value: "No specific date was discussed", icon: <svg className="h-3 w-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><line x1="18" y1="6" x2="6" y2="18" /><line x1="6" y1="6" x2="18" y2="18" /></svg> },
    ];
  }
  if (q.includes("amount") || q.includes("how much") || q.includes("₹") || q.includes("money")) {
    return [
      { label: "Exact amount", value: "Exact amount was specified", icon: <svg className="h-3 w-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><line x1="12" y1="1" x2="12" y2="23" /><path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6" /></svg> },
      { label: "Approximate", value: "Approximate amount discussed", icon: <svg className="h-3 w-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="10" /><polyline points="12 6 12 12 16 14" /></svg> },
      { label: "Not specified", value: "No specific amount was discussed", icon: <svg className="h-3 w-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><line x1="18" y1="6" x2="6" y2="18" /><line x1="6" y1="6" x2="18" y2="18" /></svg> },
    ];
  }
  return [
    { label: "Yes", value: "Yes" },
    { label: "No", value: "No" },
    { label: "Other", value: "Other (I'll type below)" },
  ];
}