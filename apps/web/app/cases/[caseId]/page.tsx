"use client";

import { use, useState } from "react";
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
import { useCaseWorkspace } from "@/lib/use-case-workspace";

type Tab = "overview" | "facts" | "issues" | "arguments" | "evidence" | "sources" | "reasoning";

export default function CaseWorkspacePage({ params }: { params: Promise<{ caseId: string }> }) {
  const { caseId } = use(params);
  const [activeTab, setActiveTab] = useState<Tab>("overview");
  const { caseState, setCaseState, loading, loadError, events, connected, runAnalysis, refresh } = useCaseWorkspace(caseId);
  const [actionError, setActionError] = useState<string | null>(null);

  const rerun = async () => {
    setActionError(null);
    setActiveTab("overview");
    document.querySelector("main")?.scrollTo({ top: 0, behavior: "smooth" });
    try {
      await runAnalysis();
    } catch {
      setActionError("The analysis could not be started. Check that the backend is running.");
    }
  };

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-shell-bg" role="status" aria-label="Loading case">
        <div className="h-6 w-6 animate-spin rounded-full border-2 border-accent-brass border-t-transparent" />
      </div>
    );
  }

  if (!caseState) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-4 bg-shell-bg p-12 text-center text-text-primary">
        <h1 className="font-display text-2xl">Case unavailable</h1>
        <p className="max-w-md text-sm text-text-secondary">{loadError ?? "This case does not exist."}</p>
        <Link href="/cases" className="text-accent-brass hover:underline">Back to your cases</Link>
      </div>
    );
  }

  const activeFacts = (caseState.established_facts ?? []).filter((f) => f.status !== "superseded").length;

  return (
    <SourceInspectorProvider>
      <div className="flex h-screen flex-col overflow-hidden bg-shell-bg font-sans lg:flex-row">
        <nav aria-label="Case sections" className="z-10 flex w-full shrink-0 border-b border-border-subtle bg-surface-base lg:w-60 lg:flex-col lg:border-b-0 lg:border-r">
          <div className="hidden border-b border-border-subtle p-4 lg:flex">
            <Link href="/cases" className="flex items-center gap-2 text-sm font-medium text-text-muted transition-colors hover:text-text-primary focus-visible-ring">
              <ArrowLeft size={16} aria-hidden /> All cases
            </Link>
          </div>
          <Link href="/cases" aria-label="All cases" className="flex shrink-0 items-center px-3 text-text-muted hover:text-text-primary lg:hidden"><ArrowLeft size={18} aria-hidden /></Link>
          <div role="tablist" aria-orientation="vertical" className="no-scrollbar flex gap-1 overflow-x-auto px-2 py-2 lg:flex-col lg:overflow-y-auto lg:overflow-x-hidden lg:p-4">
            <NavItem active={activeTab === "overview"} onClick={() => setActiveTab("overview")} icon={<Info />} label="Overview" />
            <NavItem active={activeTab === "facts"} onClick={() => setActiveTab("facts")} icon={<ListChecks />} label="Facts" count={activeFacts} />
            <NavItem active={activeTab === "issues"} onClick={() => setActiveTab("issues")} icon={<ShieldCheck />} label="Issues" count={caseState.legal_issues?.length} />
            <NavItem active={activeTab === "arguments"} onClick={() => setActiveTab("arguments")} icon={<Scales />} label="Arguments" count={caseState.legal_arguments?.length} />
            <NavItem active={activeTab === "evidence"} onClick={() => setActiveTab("evidence")} icon={<Files />} label="Evidence" />
            <NavItem active={activeTab === "sources"} onClick={() => setActiveTab("sources")} icon={<BookOpen />} label="Sources" count={caseState.retrieved_authorities?.length} />
            <NavItem active={activeTab === "reasoning"} onClick={() => setActiveTab("reasoning")} icon={<TreeStructure />} label="Reasoning" />
          </div>
        </nav>

        <main className="relative flex min-w-0 flex-1 flex-col overflow-y-auto bg-shell-bg">
          <CaseHeader caseState={caseState} onRerun={() => void rerun()} />
          {actionError && <div role="alert" className="m-4 rounded-base border border-semantic-error/40 bg-semantic-error/10 p-4 text-sm text-text-primary md:mx-6">{actionError}</div>}
          <div className="flex-1">
            {activeTab === "overview" && <Overview caseState={caseState} events={events} connected={connected} onUpdated={setCaseState} onRerun={() => void rerun()} />}
            {activeTab === "facts" && <Facts caseState={caseState} />}
            {activeTab === "issues" && <Issues caseState={caseState} />}
            {activeTab === "arguments" && <Arguments caseState={caseState} />}
            {activeTab === "evidence" && <Evidence caseId={caseId} onChanged={() => void refresh()} />}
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
      type="button"
      role="tab"
      aria-selected={active}
      onClick={onClick}
      className={`shrink-0 lg:w-full flex items-center justify-between px-3 py-2 lg:py-2.5 rounded-lg text-sm font-medium transition-colors focus-visible-ring ${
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
