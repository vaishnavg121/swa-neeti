"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { BalanceScales, DocumentStack } from "@/components/visuals/justice-vectors";
import { Plus, ArrowRight } from "@phosphor-icons/react";
import { getCase } from "@/lib/api";
import type { CaseState } from "@/lib/types";

export default function CasesDashboard() {
  const [cases, setCases] = useState<CaseState[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadCases() {
      try {
        const stored = localStorage.getItem("swaneeti_cases");
        if (stored) {
          const caseIds: string[] = JSON.parse(stored);
          const loadedCases = await Promise.all(
            caseIds.map((id) => getCase(id).catch(() => null))
          );
          setCases(loadedCases.filter((c): c is CaseState => c !== null));
        }
      } catch (err) {
        console.error("Failed to load cases", err);
      } finally {
        setLoading(false);
      }
    }
    loadCases();
  }, []);

  return (
    <div className="flex min-h-screen bg-shell-bg text-text-primary">
      {/* Left Sidebar */}
      <aside className="hidden lg:flex w-64 flex-col border-r border-border-subtle bg-shell-secondary-alt px-4 py-6">
        <Link href="/" className="flex items-center gap-2 mb-10 pl-2">
          <BalanceScales className="h-5 w-5 text-accent-brass" />
          <span className="font-display font-semibold tracking-tight text-text-primary">Swa.Neeti</span>
        </Link>
        <nav className="flex flex-1 flex-col gap-2">
          <Link href="/cases/new" className="flex items-center gap-3 rounded-base px-3 py-2 text-sm font-medium text-text-primary hover:bg-surface-raised transition-colors group">
            <div className="grid h-6 w-6 place-items-center rounded bg-accent-brass text-shell-bg">
              <Plus weight="bold" />
            </div>
            New Case
          </Link>
          <div className="mt-6 mb-2 px-3 text-xs font-semibold uppercase tracking-wider text-text-muted">
            Workspace
          </div>
          <Link href="/cases" className="flex items-center gap-3 rounded-base bg-surface-raised px-3 py-2 text-sm font-medium text-accent-brass">
            My Cases
          </Link>
        </nav>
      </aside>

      {/* Main Content */}
      <main className="flex-1 overflow-y-auto">
        <header className="sticky top-0 z-10 flex items-center justify-between border-b border-border-subtle bg-shell-bg/80 px-6 py-4 backdrop-blur-md lg:hidden">
          <Link href="/" className="flex items-center gap-2">
            <BalanceScales className="h-5 w-5 text-accent-brass" />
            <span className="font-display font-semibold">Swa.Neeti</span>
          </Link>
          <Link href="/cases/new" className="rounded-base bg-accent-brass px-3 py-1.5 text-xs font-semibold text-shell-bg">
            New Case
          </Link>
        </header>

        <div className="mx-auto max-w-5xl p-6 lg:p-12">
          <div className="mb-10 flex items-center justify-between">
            <div>
              <h1 className="font-display text-3xl tracking-tight">My Cases</h1>
              <p className="mt-2 text-sm text-text-secondary">Manage your preliminary case analysis</p>
            </div>
            <Link href="/cases/new" className="hidden lg:flex items-center gap-2 rounded-full bg-accent-brass px-5 py-2 text-sm font-semibold text-shell-bg hover:bg-accent-brass-light transition-colors">
              <Plus weight="bold" />
              New Case
            </Link>
          </div>

          {loading ? (
            <div className="flex h-32 items-center justify-center">
              <div className="h-5 w-5 animate-spin rounded-full border-2 border-accent-brass border-t-transparent" />
            </div>
          ) : cases.length === 0 ? (
            <div className="rounded-base border border-dashed border-border-default p-12 text-center">
              <DocumentStack className="mx-auto h-12 w-12 text-border-default" />
              <h3 className="mt-4 text-sm font-semibold">No cases yet</h3>
              <p className="mt-1 text-sm text-text-muted">Start a new case to analyze legal grounds.</p>
              <Link href="/cases/new" className="mt-6 inline-flex items-center gap-2 text-sm font-semibold text-accent-brass hover:text-accent-brass-light">
                Start a New Case <ArrowRight />
              </Link>
            </div>
          ) : (
            <div className="grid gap-4">
              {cases.map((c) => (
                <Link key={c.case_id} href={`/cases/${c.case_id}`} className="group relative rounded-base border border-border-subtle bg-surface-raised p-6 hover:border-accent-brass/50 transition-colors">
                  <div className="flex items-start justify-between">
                    <div>
                      <h2 className="font-display text-xl font-medium">{c.case_summary || "Untitled Case"}</h2>
                      <div className="mt-2 flex items-center gap-4 text-xs font-medium">
                        <span className={`rounded-full px-2.5 py-0.5 ${c.status === 'needs_clarification' ? 'bg-semantic-missing/10 text-semantic-missing' : 'bg-semantic-success/10 text-semantic-success'}`}>
                          {c.status === 'needs_clarification' ? 'Needs Information' : 'Researching / Complete'}
                        </span>
                        <span className="text-text-muted">ID: {c.case_id.split('-')[0]}</span>
                      </div>
                    </div>
                    <ArrowRight className="h-5 w-5 text-text-muted group-hover:text-accent-brass transition-colors" />
                  </div>
                </Link>
              ))}
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
