"use client";

import { useEffect, useState, useCallback } from "react";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { Spinner, CaretLeft, CaretRight } from "@phosphor-icons/react";
import { CaseInspector } from "@/components/inspector/CaseInspector";
import { ConversationView } from "@/components/case-workspace/ConversationView";
import { CasesSidebar } from "@/components/case-workspace/CasesSidebar";
import { createCase, getCase as getCaseApi, streamAnalysis, listCaseDocuments, uploadCaseDocument } from "@/lib/api";
import type { CaseState, StreamEvent, CaseDocument } from "@/lib/types";

export default function CaseWorkspacePage() {
  const params = useParams();
  const router = useRouter();
  const searchParams = useSearchParams();
  const caseId = params.caseId as string;

  const [caseState, setCaseState] = useState<CaseState | null>(null);
  const [events, setEvents] = useState<StreamEvent[]>([]);
  const [documents, setDocuments] = useState<CaseDocument[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [inspectorOpen, setInspectorOpen] = useState(false);
  const [activeInspectorTab, setActiveInspectorTab] = useState<"sources" | "evidence" | "law" | "reasoning">("sources");

  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  const startAnalysis = useCallback(async (intake: string) => {
    setLoading(true);
    setError(null);
    try {
      await streamAnalysis(caseId, (event) => {
        setEvents(prev => [...prev, event]);
      });
      const state = await getCaseApi(caseId);
      setCaseState(state);
      const docs = await listCaseDocuments(caseId);
      setDocuments(docs);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Analysis could not be completed.");
    } finally {
      setLoading(false);
    }
  }, [caseId]);

  useEffect(() => {
    async function load() {
      setLoading(true);
      try {
        const state = await getCaseApi(caseId);
        setCaseState(state);
        const docs = await listCaseDocuments(caseId);
        setDocuments(docs);
        if (state.status === "pending" || searchParams.get("start") === "true") {
          startAnalysis("");
        }
      } catch (caught) {
        setError(caught instanceof Error ? caught.message : "Could not load case.");
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [caseId, startAnalysis, searchParams]);

  const handleUpload = async (file: File) => {
    try {
      await uploadCaseDocument(caseId, file);
      const docs = await listCaseDocuments(caseId);
      setDocuments(docs);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Upload failed.");
    }
  };

  const handleNewCase = useCallback(async (intake: string) => {
    try {
      const created = await createCase(intake);
      router.push(`/cases/${created.case_id}`);
      router.refresh();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not create case.");
    }
  }, [router]);

  if (loading && !caseState) {
    return (
      <main className="min-h-screen flex items-center justify-center bg-shell-bg">
        <Spinner className="h-10 w-10 text-accent animate-spin" />
      </main>
    );
  }

  return (
    <div className="min-h-screen bg-shell-bg flex">
      <aside className={`fixed inset-y-0 left-0 z-30 w-72 bg-surface-base border-r border-border-subtle transition-transform duration-200 ease-out lg:relative lg:translate-x-0 ${sidebarOpen ? "translate-x-0" : "-translate-x-full"}`}>
        <CasesSidebar
          caseId={caseId}
          caseState={caseState}
          documents={documents}
          onNewCase={handleNewCase}
          onClose={() => setSidebarOpen(false)}
        />
        {sidebarOpen && (
          <div
            className="fixed inset-0 bg-black/50 z-20 lg:hidden"
            onClick={() => setSidebarOpen(false)}
            aria-hidden="true"
          />
        )}
      </aside>

      <main className="flex-1 lg:ml-72 min-h-screen flex flex-col">
        <header className="sticky top-0 z-20 bg-shell-bg/80 backdrop-blur-sm border-b border-border-subtle px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <button
              className="lg:hidden p-2 rounded-base hover:bg-surface-elevated transition"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open case sidebar"
            >
<CaretLeft className="h-5 w-5 text-text-primary" />
            </button>
            <div className="flex items-center gap-2">
              <span className="grid h-8 w-8 place-items-center rounded-lg bg-accent text-base font-black text-shell-bg">S</span>
              <div className="hidden sm:block">
                <p className="text-sm font-semibold text-text-primary">Swa.Neeti</p>
                <p className="text-[10px] text-text-muted">Case workspace</p>
              </div>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              className="p-2 rounded-base hover:bg-surface-elevated transition"
              onClick={() => setInspectorOpen(!inspectorOpen)}
              aria-label={inspectorOpen ? "Close inspector" : "Open inspector"}
              aria-expanded={inspectorOpen}
            >
              {inspectorOpen ? <CaretRight className="h-5 w-5 text-text-primary" /> : <CaretLeft className="h-5 w-5 text-text-primary" />}
            </button>
            <span className="hidden sm:block rounded-full border border-border-default px-3 py-1 text-xs text-text-muted">
              {caseState?.status ?? "active"}
            </span>
          </div>
        </header>

        <div className="flex-1 flex overflow-hidden">
          <section className="flex-1 min-w-0 flex flex-col" style={{ minWidth: 0 }}>
            <ConversationView
              caseId={caseId}
              caseState={caseState}
              events={events}
              onNewAnalysis={startAnalysis}
              onUpload={handleUpload}
              documents={documents}
              error={error}
            />
          </section>

          {inspectorOpen && (
            <>
              <div
                className="fixed inset-0 bg-black/50 z-20 lg:hidden"
                onClick={() => setInspectorOpen(false)}
                aria-hidden="true"
              />
              <aside className="fixed inset-x-0 bottom-0 z-30 h-[80vh] rounded-t-2xl bg-surface-base border-t border-border-subtle lg:static lg:inset-auto lg:h-auto lg:rounded-none lg:w-96 lg:border-t-0 lg:border-l lg:border-border-subtle transition-transform duration-200 animate-slide-up lg:animate-none">
                <CaseInspector
                  caseId={caseId}
                  caseState={caseState}
                  documents={documents}
                  activeTab={activeInspectorTab}
                  onTabChange={setActiveInspectorTab}
                  onClose={() => setInspectorOpen(false)}
                />
              </aside>
            </>
          )}

          {sidebarOpen && (
            <button
              className="lg:hidden fixed bottom-4 right-4 z-40 p-3 rounded-full bg-accent text-shell-bg shadow-level-2"
              onClick={() => setSidebarOpen(false)}
              aria-label="Close sidebar"
            >
              <CaretRight className="h-6 w-6" />
            </button>
          )}
        </div>
      </main>
    </div>
  );
}