"use client";

import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { X, BookOpen, FileText, Gavel, ArrowSquareOut } from "@phosphor-icons/react";
import type { LegalAuthority } from "@/lib/api";

export type SourceType = "legal" | "case_law" | "factual" | "issue" | "fact" | "requirement" | "argument" | "gap";

export interface SourceData {
  type: SourceType;
  id: string;
  title: string;
  citation?: string | null;
  snippet?: string | null;
  url?: string | null;
  metadata?: Record<string, string | null | undefined>;
}

type Authority = LegalAuthority;

/** The inspector always shows the stored exact text, never a URL or a model paraphrase. */
export function authorityToSource(authority: Authority): SourceData {
  const isCase = authority.source_type === "case_law";
  return {
    type: isCase ? "case_law" : "legal",
    id: authority.id,
    title: isCase ? authority.title : authority.citation || authority.title,
    citation: isCase ? authority.citation : null,
    snippet: authority.exact_text ?? null,
    url: /^https?:\/\//.test(authority.provenance || "") ? authority.provenance : null,
    metadata: isCase ? { Court: authority.court, Decided: authority.decision_date, "Binding status": authority.binding_status?.replace(/_/g, " ") } : { Source: "Bare act text from the curated corpus" },
  };
}

interface SourceInspectorContextType {
  selectedSource: SourceData | null;
  inspectSource: (source: SourceData) => void;
  closeInspector: () => void;
}

export const SourceInspectorContext = createContext<SourceInspectorContextType>({
  selectedSource: null,
  inspectSource: () => {},
  closeInspector: () => {},
});

export function SourceInspectorProvider({ children }: { children: React.ReactNode }) {
  const [selectedSource, setSelectedSource] = useState<SourceData | null>(null);
  const inspectSource = useCallback((source: SourceData) => setSelectedSource(source), []);
  const closeInspector = useCallback(() => setSelectedSource(null), []);
  return (
    <SourceInspectorContext.Provider value={{ selectedSource, inspectSource, closeInspector }}>
      {children}
    </SourceInspectorContext.Provider>
  );
}

export function useSourceInspector() {
  return useContext(SourceInspectorContext);
}

export function SourceInspector() {
  const { selectedSource, closeInspector } = useSourceInspector();
  const closeRef = useRef<HTMLButtonElement>(null);
  const open = !!selectedSource;

  useEffect(() => {
    if (!open) return;
    closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") closeInspector(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, closeInspector]);

  if (!selectedSource) return null;
  const Icon = selectedSource.type === "case_law" ? Gavel : selectedSource.type === "legal" ? BookOpen : FileText;
  const metadata = Object.entries(selectedSource.metadata ?? {}).filter(([, v]) => v);

  return (
    <>
      <div className="fixed inset-0 z-40 bg-black/60 backdrop-blur-sm xl:hidden" onClick={closeInspector} aria-hidden />
      <aside role="dialog" aria-modal="true" aria-labelledby="inspector-title" data-testid="source-inspector"
        className="fixed bottom-0 left-0 z-50 flex h-[82vh] w-full flex-col rounded-t-2xl border-t border-border-default bg-surface-raised shadow-level-3
          xl:static xl:h-full xl:w-[26rem] xl:shrink-0 xl:rounded-none xl:border-l xl:border-t-0 xl:shadow-none">
        <div className="flex shrink-0 items-center justify-between border-b border-border-subtle px-5 py-4">
          <h2 className="font-mono text-[11px] uppercase tracking-widest text-text-muted">Source</h2>
          <button ref={closeRef} onClick={closeInspector} aria-label="Close source" className="rounded-md p-1.5 text-text-muted transition-colors hover:bg-shell-secondary-alt hover:text-text-primary focus-visible-ring">
            <X size={16} />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto px-5 py-5">
          <div className="flex items-start gap-3">
            <Icon size={22} className="mt-0.5 shrink-0 text-accent-brass" aria-hidden />
            <div className="min-w-0">
              <h3 id="inspector-title" className="font-display text-lg leading-snug text-text-primary">{selectedSource.title}</h3>
              {selectedSource.citation && <p className="mt-1 font-mono text-xs text-text-muted">{selectedSource.citation}</p>}
            </div>
          </div>
          {metadata.length > 0 && (
            <dl className="mt-4 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-[13px]">
              {metadata.map(([k, v]) => (
                <div key={k} className="contents">
                  <dt className="text-text-muted">{k}</dt>
                  <dd className="text-text-secondary">{v}</dd>
                </div>
              ))}
            </dl>
          )}
          {selectedSource.snippet ? (
            <figure className="mt-5">
              <figcaption className="mb-2 font-mono text-[10px] uppercase tracking-widest text-text-muted">Exact text</figcaption>
              <blockquote className="whitespace-pre-wrap rounded-base bg-surface-document px-4 py-3.5 font-display text-[15px] leading-relaxed text-text-on-document" data-testid="source-exact-text">
                {selectedSource.snippet}
              </blockquote>
            </figure>
          ) : (
            <p className="mt-5 rounded-base border border-semantic-warning/30 bg-semantic-warning/5 px-4 py-3 text-[13px] text-text-secondary">
              The exact text for this source is not stored, so it cannot be shown.
            </p>
          )}
          {selectedSource.url && (
            <a href={selectedSource.url} target="_blank" rel="noreferrer noopener" className="mt-4 inline-flex items-center gap-1.5 text-[13px] text-accent-brass hover:underline">
              Official source <ArrowSquareOut size={14} aria-hidden />
            </a>
          )}
          <p className="mt-6 text-[12px] leading-relaxed text-text-muted">Check the official text before relying on it. This is preliminary research support, not legal advice.</p>
        </div>
      </aside>
    </>
  );
}
