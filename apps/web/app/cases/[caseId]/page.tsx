"use client";

import { use, useEffect, useState } from "react";
import { 
  ListChecks, Scales, BookOpen, 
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

  const handleRetry = async () => {
    setAnalyzing(true);
    setEvents([]);
    setError(null);
    try {
      await streamAnalysis(caseId, (event) => setEvents((old) => [...old, event]));
      const updated = await getCase(caseId);
      setCaseState(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Analysis failed");
    } finally {
      setAnalyzing(false);
    }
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
      <div className="flex flex-col lg:flex-row h-screen overflow-hidden bg-shell-bg font-sans">
        
        {/* Left/Top Navigation */}
        <nav className="w-full lg:w-64 border-b lg:border-b-0 lg:border-r border-border-subtle bg-surface-base flex lg:flex-col shrink-0 z-10">
          <div className="hidden lg:flex p-4 border-b border-border-subtle">
            <Link href="/cases" className="text-text-muted hover:text-text-primary flex items-center gap-2 text-sm font-medium transition-colors">
              <ArrowLeft size={16} /> Back to Cases
            </Link>
          </div>
          
          <div className="flex lg:flex-col gap-1 lg:p-4 overflow-x-auto lg:overflow-y-auto lg:overflow-x-hidden no-scrollbar px-2 py-2">
            <h3 className="hidden lg:block text-xs font-bold text-text-muted uppercase tracking-widest mb-2 mt-2 px-2">Workspace</h3>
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
        <main className="flex-1 flex flex-col min-w-0 overflow-y-auto bg-shell-bg relative">
          <CaseHeader caseState={caseState} analyzing={analyzing} />
          
          {error && (
            <div className="m-6 p-4 bg-semantic-error/10 border border-semantic-error/20 text-semantic-error rounded-base text-sm">
              {error}
            </div>
          )}
          
          <div className="flex-1">
            {activeTab === "overview" && <Overview caseId={caseId} caseState={caseState} analyzing={analyzing} events={events} onReload={handleReload} onRetry={handleRetry} />}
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
      className={`shrink-0 lg:w-full flex items-center justify-between px-3 py-2 lg:py-2.5 rounded-lg text-sm font-medium transition-colors ${
        active 
          ? "bg-surface-raised text-accent-brass border border-accent-brass/20 shadow-sm" 
          : "text-text-secondary hover:bg-shell-secondary hover:text-text-primary border border-transparent"
      }`}
    >
      <div className="flex items-center gap-2 lg:gap-3">
        <span className={active ? "text-accent-brass" : "text-text-muted"}>{icon}</span>
        {label}
      </div>
      {count !== undefined && count > 0 && (
        <span className={`hidden lg:inline-flex ml-2 lg:ml-0 text-[11px] font-mono px-1.5 py-0.5 rounded-full ${active ? "bg-accent-brass/10 text-accent-brass" : "bg-shell-secondary-alt text-text-muted"}`}>
          {count}
        </span>
      )}
    </button>
  );
}
