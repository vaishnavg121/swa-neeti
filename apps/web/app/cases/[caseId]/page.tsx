"use client";

import { use, useEffect, useState } from "react";
import { 
  FileText, ListChecks, Scales, BookOpen, 
  Files, ShieldCheck, ArrowLeft,
  Info, TreeStructure
} from "@phosphor-icons/react";
import Link from "next/link";
import { CaseHeader } from "@/components/workspace/CaseHeader";
import { Overview } from "@/components/workspace/Overview";
import { Facts } from "@/components/workspace/Facts";
import { Issues } from "@/components/workspace/Issues";
import { Arguments } from "@/components/workspace/Arguments";
import { Evidence } from "@/components/workspace/Evidence";
import { Sources } from "@/components/workspace/Sources";
import { Reasoning } from "@/components/workspace/Reasoning";
import { SourceInspector, SourceInspectorProvider } from "@/components/workspace/SourceInspector";
import { getCase, streamAnalysis } from "@/lib/api";
import type { CaseState, StreamEvent } from "@/lib/api";

type Tab = "overview" | "facts" | "issues" | "arguments" | "evidence" | "sources" | "reasoning";

export default function CaseWorkspacePage({ params }: { params: Promise<{ caseId: string }> }) {
  const { caseId } = use(params);
  const [activeTab, setActiveTab] = useState<Tab>("overview");
  
  const [caseState, setCaseState] = useState<CaseState | null>(null);
  const [loading, setLoading] = useState(true);
  const [analyzing, setAnalyzing] = useState(false);
  const [events, setEvents] = useState<StreamEvent[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function init() {
      try {
        const data = await getCase(caseId);
        setCaseState(data);
        setLoading(false);
        
        // Auto-start analysis if draft
        if (data.status === "draft") {
          setAnalyzing(true);
          try {
            await streamAnalysis(caseId, (event) => setEvents((old) => [...old, event]));
            const updated = await getCase(caseId);
            setCaseState(updated);
          } catch (err) {
            setError(err instanceof Error ? err.message : "Analysis failed");
          } finally {
            setAnalyzing(false);
          }
        }
      } catch (err) {
        setError("Case could not be loaded.");
        setLoading(false);
      }
    }
    init();
  }, [caseId]);

  const handleReload = async () => {
    const updated = await getCase(caseId);
    setCaseState(updated);
  };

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
    <SourceInspectorProvider>
      <div className="flex h-screen overflow-hidden bg-shell-base font-sans">
        
        {/* Left Navigation */}
        <nav className="w-64 border-r border-border-subtle bg-surface-base flex flex-col shrink-0">
          <div className="p-4 border-b border-border-subtle">
            <Link href="/cases" className="text-text-muted hover:text-text-primary flex items-center gap-2 text-sm font-medium">
              <ArrowLeft size={16} /> Back to Cases
            </Link>
          </div>
          
          <div className="p-4 flex flex-col gap-1 flex-1 overflow-y-auto">
            <h3 className="text-xs font-bold text-text-muted uppercase tracking-widest mb-2 mt-2">Workspace</h3>
            <NavItem active={activeTab === "overview"} onClick={() => setActiveTab("overview")} icon={<Info />} label="Overview" />
            <NavItem active={activeTab === "facts"} onClick={() => setActiveTab("facts")} icon={<ListChecks />} label="Facts" count={caseState.established_facts?.length} />
            <NavItem active={activeTab === "issues"} onClick={() => setActiveTab("issues")} icon={<ShieldCheck />} label="Issues" count={caseState.legal_issues?.length} />
            <NavItem active={activeTab === "arguments"} onClick={() => setActiveTab("arguments")} icon={<Scales />} label="Arguments" />
            <NavItem active={activeTab === "evidence"} onClick={() => setActiveTab("evidence")} icon={<Files />} label="Evidence" count={caseState.evidence?.length} />
            <NavItem active={activeTab === "sources"} onClick={() => setActiveTab("sources")} icon={<BookOpen />} label="Sources" />
            <NavItem active={activeTab === "reasoning"} onClick={() => setActiveTab("reasoning")} icon={<TreeStructure />} label="Reasoning Map" />
          </div>
        </nav>

        {/* Main Content Area */}
        <main className="flex-1 flex flex-col min-w-0 overflow-y-auto bg-shell-bg">
          <CaseHeader caseState={caseState} analyzing={analyzing} />
          
          {error && (
            <div className="m-6 p-4 bg-semantic-error/10 border border-semantic-error/20 text-semantic-error rounded-base text-sm">
              {error}
            </div>
          )}
          
          <div className="flex-1">
            {activeTab === "overview" && <Overview caseId={caseId} caseState={caseState} analyzing={analyzing} events={events} onReload={handleReload} />}
            {activeTab === "facts" && <Facts caseState={caseState} />}
            {activeTab === "issues" && <Issues caseState={caseState} />}
            {activeTab === "arguments" && <Arguments caseState={caseState} />}
            {activeTab === "evidence" && <Evidence caseId={caseId} />}
            {activeTab === "sources" && <Sources caseState={caseState} />}
            {activeTab === "reasoning" && <Reasoning caseState={caseState} />}
          </div>
        </main>

        <SourceInspector />
      </div>
    </SourceInspectorProvider>
  );
}

function NavItem({ active, onClick, icon, label, count }: { active: boolean, onClick: () => void, icon: React.ReactNode, label: string, count?: number }) {
  return (
    <button
      onClick={onClick}
      className={`w-full flex items-center justify-between px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
        active 
          ? "bg-surface-raised text-accent-brass border border-accent-brass/20 shadow-sm" 
          : "text-text-secondary hover:bg-shell-secondary hover:text-text-primary border border-transparent"
      }`}
    >
      <div className="flex items-center gap-3">
        <span className={active ? "text-accent-brass" : "text-text-muted"}>{icon}</span>
        {label}
      </div>
      {count !== undefined && count > 0 && (
        <span className={`text-[10px] font-mono px-1.5 py-0.5 rounded-full ${active ? "bg-accent-brass/10 text-accent-brass" : "bg-shell-secondary text-text-muted"}`}>
          {count}
        </span>
      )}
    </button>
  );
}
