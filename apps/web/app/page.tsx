"use client";

import { useState } from "react";
import { AnalysisWorkspace } from "@/components/analysis-workspace";
import { CaseInput } from "@/components/case-input";
import { ThinkingPanel } from "@/components/thinking-panel";
import { DocumentWorkspace } from "@/components/document-workspace";
import { createCase, getCase, streamAnalysis } from "@/lib/api";
import type { CaseState, StreamEvent } from "@/lib/types";

export default function Home() {
  const [events, setEvents] = useState<StreamEvent[]>([]);
  const [caseState, setCaseState] = useState<CaseState | null>(null);
  const [caseId, setCaseId] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function beginAnalysis(intake: string) {
    setLoading(true); setError(null); setEvents([]); setCaseState(null);
    try {
      const created = await createCase(intake);
      setCaseId(created.case_id);
      await streamAnalysis(created.case_id, (event) => setEvents((old) => [...old, event]));
      setCaseState(await getCase(created.case_id));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Analysis could not be completed.");
    } finally { setLoading(false); }
  }
  return <main className="mx-auto min-h-screen max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
    <header className="mb-7 flex items-center justify-between"><div className="flex items-center gap-3"><span className="grid h-9 w-9 place-items-center rounded-xl bg-sky-400 text-lg font-black text-slate-950">S</span><div><p className="text-base font-semibold text-white">Swa Neeti</p><p className="text-xs text-slate-500">Legal case workspace</p></div></div><span className="rounded-full border border-slate-800 px-3 py-1 text-xs text-slate-400">Grounded case reasoning</span></header>
    <div className="grid gap-5 lg:grid-cols-[minmax(0,1.7fr)_minmax(19rem,0.8fr)]"><div className="space-y-5"><CaseInput onSubmit={beginAnalysis} loading={loading} /><DocumentWorkspace caseId={caseId} caseState={caseState} /><AnalysisWorkspace caseState={caseState} /></div><ThinkingPanel events={events} active={loading} error={error} /></div>
  </main>;
}
