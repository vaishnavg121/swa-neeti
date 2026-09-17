"use client";

import { useEffect, useState, use } from "react";
import Link from "next/link";
import { ArrowLeft, SidebarSimple } from "@phosphor-icons/react";
import { AnalysisWorkspace } from "@/components/analysis-workspace";
import { CaseComposer } from "@/components/case-composer";
import { InlineResearchPanel } from "@/components/inline-research-panel";
import { DocumentWorkspace } from "@/components/document-workspace";
import { ClarificationBatch } from "@/components/clarification-batch";
import { getCase, streamAnalysis, submitClarification, submitFollowUp } from "@/lib/api";
import type { CaseState, StreamEvent, MissingFact } from "@/lib/types";

interface ActiveQuestion extends MissingFact {
  quickReplies?: { label: string; value: string; icon?: React.ReactNode }[];
}

export default function CaseWorkspace({ params }: { params: Promise<{ caseId: string }> }) {
  const { caseId } = use(params);
  
  const [events, setEvents] = useState<StreamEvent[]>([]);
  const [caseState, setCaseState] = useState<CaseState | null>(null);
  const [loading, setLoading] = useState(true);
  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeQuestions, setActiveQuestions] = useState<ActiveQuestion[]>([]);
  const [isSidebarOpen, setIsSidebarOpen] = useState(true);

  useEffect(() => {
    async function loadCase() {
      try {
        const data = await getCase(caseId);
        setCaseState(data);
        checkForClarification(data);
      } catch {
        setError("Case could not be loaded.");
      } finally {
        setLoading(false);
      }
    }
    loadCase();
  }, [caseId]);

  function checkForClarification(state: CaseState) {
    const isNeedsClarification = state.status === "needs_clarification" || state.research_status === "incomplete";
    if (isNeedsClarification && (state.missing_facts?.length ?? 0) > 0) {
      setActiveQuestions((state.missing_facts ?? []).map(fact => ({
        ...fact,
        quickReplies: getQuickRepliesForFact(fact)
      })));
    } else {
      setActiveQuestions([]);
    }
  }

  async function handleBatchClarification(answers: { questionId: string; answer: string, idempotencyKey: string }[]) {
    setAnalyzing(true);
    setError(null);
    setEvents([]);
    try {
      // Submit all answers
      for (const ans of answers) {
        if (ans.answer.trim()) {
          await submitClarification(caseId, ans.questionId, ans.answer, ans.idempotencyKey);
        }
      }
      // Trigger a single re-analysis stream
      await streamAnalysis(caseId, (event) => setEvents((old) => [...old, event]));
      
      const updated = await getCase(caseId);
      setCaseState(updated);
      checkForClarification(updated);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not submit clarification.");
    } finally {
      setAnalyzing(false);
    }
  }

  async function handleFollowUp(text: string, intent?: string, idempotencyKey?: string) {
    setAnalyzing(true);
    setError(null);
    setEvents([]);
    try {
      await submitFollowUp(caseId, text, intent, idempotencyKey);
      await streamAnalysis(caseId, (event) => setEvents((old) => [...old, event]));
      const updated = await getCase(caseId);
      setCaseState(updated);
      checkForClarification(updated);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not submit follow-up.");
    } finally {
      setAnalyzing(false);
    }
  }

  function handleComposerSubmit(text: string, questionId?: string, intent?: string, files?: File[], idempotencyKey?: string) {
    handleFollowUp(text, intent, idempotencyKey);
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-shell-bg">
        <div className="h-6 w-6 animate-spin rounded-full border-2 border-accent-brass border-t-transparent" />
      </div>
    );
  }

  if (!caseState) {
    return (
      <div className="p-12 text-center text-text-primary">
        <h2>Case not found</h2>
        <Link href="/cases" className="mt-4 text-accent-brass hover:underline">Return to Dashboard</Link>
      </div>
    );
  }

  return (
    <main className="mx-auto min-h-screen max-w-[1600px] px-4 py-6 sm:px-6 lg:px-8 flex flex-col">
      <header className="mb-6 flex items-center justify-between border-b border-border-subtle pb-6">
        <div className="flex items-center gap-6">
          <Link href="/cases" className="flex items-center gap-2 text-sm font-medium text-text-secondary hover:text-text-primary transition-colors">
            <ArrowLeft /> Back to Cases
          </Link>
          <div className="h-6 w-px bg-border-subtle" />
          <h1 className="text-xl font-display font-semibold tracking-tight text-text-primary truncate max-w-xl">
            {caseState.case_summary || "New Case Analysis"}
          </h1>
          <span className={`text-xs px-2.5 py-1 rounded-full font-medium ${
            caseState.status === 'needs_clarification' ? 'bg-semantic-missing/10 text-semantic-missing' : 'bg-semantic-success/10 text-semantic-success'
          }`}>
            {caseState.status === 'needs_clarification' ? 'Needs Information' : 'Analysis Ready'}
          </span>
        </div>
        
        {caseState.raw_intake && (
          <div className="mt-4 text-sm text-text-secondary">
            <strong>Intake:</strong> {caseState.raw_intake}
          </div>
        )}
        <div className="flex items-center gap-3">
          <span className="text-xs text-text-muted hidden md:inline-block">Last updated: {new Date().toLocaleTimeString()}</span>
          <button 
            onClick={() => setIsSidebarOpen(!isSidebarOpen)}
            className={`p-2 rounded-lg border transition-colors ${isSidebarOpen ? 'bg-surface-raised border-border-subtle text-text-primary' : 'bg-surface-base border-border-subtle text-text-muted hover:text-text-primary'}`}
            title="Toggle Sidebar"
          >
            <SidebarSimple className="w-5 h-5" />
          </button>
        </div>
      </header>

      <div className={`flex-1 grid gap-6 ${isSidebarOpen ? 'lg:grid-cols-[minmax(0,1fr)_320px] xl:grid-cols-[minmax(0,1fr)_400px]' : 'grid-cols-1'}`}>
        <div className="flex flex-col gap-6 relative">
          
          {activeQuestions.length > 0 && (
            <ClarificationBatch
              questions={activeQuestions}
              onSubmitBatch={handleBatchClarification}
              loading={analyzing}
            />
          )}

          <AnalysisWorkspace
            caseState={caseState}
            activeQuestion={null} // Handled by Batch now
            onAnswerQuestion={() => {}} 
            onDismissQuestion={() => {}}
            onSetActiveQuestion={() => {}}
          />

          <div className="sticky bottom-0 left-0 right-0 z-10 pt-4 pb-4 bg-shell-bg/90 backdrop-blur-md">
            <CaseComposer
              caseId={caseId}
              loading={analyzing}
              activeQuestion={null}
              onSubmit={handleComposerSubmit}
              onClearActiveQuestion={() => {}}
              placeholder="Ask a follow-up, add a fact, or explore a hypothetical scenario..."
            />
          </div>
        </div>

        {isSidebarOpen && (
          <div className="flex flex-col gap-6 h-[calc(100vh-140px)] sticky top-24">
            <InlineResearchPanel events={events} active={analyzing} error={error} />
            <DocumentWorkspace caseId={caseId} caseState={caseState} />
          </div>
        )}
      </div>
    </main>
  );
}

function getQuickRepliesForFact(fact: MissingFact): { label: string; value: string; icon?: React.ReactNode }[] {
  const q = fact.question.toLowerCase();
  if (q.includes("yes") || q.includes("no") || q.includes("agreed") || q.includes("confirmed")) {
    return [
      { label: "Yes", value: "Yes" },
      { label: "No", value: "No" }
    ];
  }
  if (q.includes("date") || q.includes("when")) {
    return [
      { label: "Specific date", value: "A specific date was agreed" },
      { label: "Approximate", value: "Approximate timeframe only" },
      { label: "Never discussed", value: "No specific date was discussed" },
    ];
  }
  if (q.includes("amount") || q.includes("how much") || q.includes("₹") || q.includes("money")) {
    return [
      { label: "Exact amount", value: "Exact amount was specified" },
      { label: "Approximate", value: "Approximate amount discussed" },
      { label: "Not specified", value: "No specific amount was discussed" },
    ];
  }
  return [];
}
