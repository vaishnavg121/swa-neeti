"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { ArrowSquareOut, BookOpen, FileText, Gavel, X } from "@phosphor-icons/react";
import type { CaseState, EvidenceCard, LegalAuthority } from "@/lib/api";

type Selection = { kind: "authority"; authority: LegalAuthority } | { kind: "evidence"; card: EvidenceCard } | { kind: "missing"; label: string };

type Inspector = {
  selected: Selection | null;
  authorities: Map<string, LegalAuthority>;
  openAuthority: (id: string, label?: string) => void;
  openEvidence: (card: EvidenceCard) => void;
  close: () => void;
};

const Context = createContext<Inspector | null>(null);

export function useInspector() {
  const value = useContext(Context);
  if (!value) throw new Error("useInspector must be used inside InspectorProvider");
  return value;
}

export const authorityLabel = (a: LegalAuthority) => (a.source_type === "case_law" ? a.title : a.citation || a.title);

export function InspectorProvider({ caseState, children }: { caseState: CaseState; children: React.ReactNode }) {
  const [selected, setSelected] = useState<Selection | null>(null);
  const opener = useRef<HTMLElement | null>(null);
  const authorities = useMemo(() => new Map((caseState.retrieved_authorities ?? []).map((a) => [a.id, a])), [caseState.retrieved_authorities]);

  const open = useCallback((selection: Selection) => {
    if (document.activeElement instanceof HTMLElement && !document.activeElement.closest("[data-inspector]")) opener.current = document.activeElement;
    setSelected(selection);
  }, []);
  const openAuthority = useCallback((id: string, label = "This source") => {
    const authority = authorities.get(id);
    open(authority ? { kind: "authority", authority } : { kind: "missing", label });
  }, [authorities, open]);
  const openEvidence = useCallback((card: EvidenceCard) => open({ kind: "evidence", card }), [open]);
  const close = useCallback(() => {
    setSelected(null);
    opener.current?.focus({ preventScroll: true });
  }, []);
  const value = useMemo(() => ({ selected, authorities, openAuthority, openEvidence, close }), [selected, authorities, openAuthority, openEvidence, close]);

  return (
    <Context.Provider value={value}>
      <div className={selected ? "xl:pr-[27rem]" : ""}>{children}</div>
      {selected && <Panel selected={selected} caseState={caseState} onClose={close} />}
    </Context.Provider>
  );
}

/** Where the analysis or the conversation relied on this source. */
function usesOf(id: string, caseState: CaseState) {
  const uses: { key: string; context: string; text: string }[] = [];
  for (const issue of caseState.issue_analyses ?? []) {
    for (const [i, support] of (issue.authority_support ?? []).entries()) {
      if (support.chunk_ids.includes(id)) uses.push({ key: `${issue.issue_id}-${i}`, context: issue.issue, text: support.proposition });
    }
  }
  for (const exchange of caseState.follow_ups ?? []) {
    if (exchange.authority_ids?.includes(id)) uses.push({ key: exchange.id, context: "Your question", text: exchange.question });
  }
  return uses;
}

function Panel({ selected, caseState, onClose }: { selected: Selection; caseState: CaseState; onClose: () => void }) {
  const closeRef = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLElement>(null);

  useEffect(() => { closeRef.current?.focus({ preventScroll: true }); panel.current?.querySelector("[data-scroll]")?.scrollTo(0, 0); }, [selected]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") { onClose(); return; }
      // On small screens the sheet covers the page, so focus stays inside it.
      if (e.key !== "Tab" || window.matchMedia("(min-width: 1280px)").matches) return;
      const items = Array.from(panel.current?.querySelectorAll<HTMLElement>("button, a[href]") ?? []);
      const edge = e.shiftKey ? items[0] : items[items.length - 1];
      if (document.activeElement === edge) { e.preventDefault(); (e.shiftKey ? items[items.length - 1] : items[0]).focus(); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  let title = "", subtitle: string | null = null, text: string | null = null, url: string | null = null, limits: string | null = null;
  let Icon = FileText;
  let details: [string, string | null | undefined][] = [];
  let uses: ReturnType<typeof usesOf> = [];
  if (selected.kind === "authority") {
    const a = selected.authority;
    const isCase = a.source_type === "case_law";
    Icon = isCase ? Gavel : BookOpen;
    title = authorityLabel(a);
    subtitle = isCase ? a.citation ?? null : a.title !== title ? a.title : null;
    text = a.exact_text ?? null;
    url = /^https?:\/\//.test(a.provenance || "") ? a.provenance : null;
    details = isCase
      ? [["Court", a.court], ["Decided", a.decision_date], ["Binding status", a.binding_status?.replace(/_/g, " ")]]
      : [["Type", "Statutory provision"], ["Stored from", "Bare act text in the Swa.Neeti corpus"]];
    uses = usesOf(a.id, caseState);
    limits = isCase
      ? "This is one passage from the judgment, not the whole decision. Read it in context and check whether it has been followed, distinguished or overruled."
      : "Check the official text for amendments before relying on it.";
  } else if (selected.kind === "evidence") {
    const c = selected.card;
    title = c.document_name;
    text = c.exact_text;
    details = [
      ["Page", c.page_start ? (c.page_end && c.page_end !== c.page_start ? `${c.page_start}–${c.page_end}` : String(c.page_start)) : null],
      ["Lines", c.line_start ? `${c.line_start}–${c.line_end ?? c.line_start}` : null],
      ["Kind", c.evidence_type.replace(/_/g, " ")],
      ["Relation to your facts", c.relations.join(", ") || "Not linked to a fact"],
    ];
    limits = "This text was extracted from the document you uploaded. Swa.Neeti does not verify that the document is genuine.";
  } else {
    title = selected.label;
  }
  const shown = details.filter(([, v]) => v);

  return (
    <div data-inspector>
      <div className="fixed inset-0 z-40 bg-black/60 xl:hidden" onClick={onClose} aria-hidden />
      <aside ref={panel} role="dialog" aria-labelledby="inspector-title" data-testid="source-inspector"
        className="fixed inset-x-0 bottom-0 z-50 flex h-[85dvh] flex-col rounded-t-2xl border-t border-border-default bg-shell-secondary shadow-level-3 xl:inset-y-0 xl:left-auto xl:right-0 xl:h-auto xl:w-[27rem] xl:rounded-none xl:border-l xl:border-t-0 xl:shadow-none">
        <div className="flex shrink-0 items-center justify-between border-b border-border-subtle py-2 pl-5 pr-3">
          <p className="text-[13px] font-medium text-text-muted">Source</p>
          <button ref={closeRef} type="button" onClick={onClose} aria-label="Close source" className="icon-btn"><X size={18} aria-hidden /></button>
        </div>
        <div data-scroll className="flex-1 overflow-y-auto overscroll-contain px-5 pb-10 pt-5">
          <div className="flex items-start gap-3">
            <Icon size={22} className="mt-0.5 shrink-0 text-accent-brass" aria-hidden />
            <div className="min-w-0">
              <h2 id="inspector-title" className="break-words font-display text-lg leading-snug">{title}</h2>
              {subtitle && <p className="mt-1 break-words text-[13px] text-text-muted">{subtitle}</p>}
            </div>
          </div>
          {shown.length > 0 && (
            <dl className="mt-4 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-[13px]">
              {shown.map(([k, v]) => <div key={k} className="contents"><dt className="text-text-muted">{k}</dt><dd className="text-text-secondary">{v}</dd></div>)}
            </dl>
          )}
          {text ? (
            <figure className="mt-5">
              <figcaption className="mb-2 text-[13px] text-text-muted">Exact stored text</figcaption>
              <blockquote data-testid="source-exact-text" className="whitespace-pre-wrap break-words rounded-base bg-surface-document px-5 py-4 font-display text-[16px] leading-relaxed text-text-on-document">{text}</blockquote>
            </figure>
          ) : (
            <p className="mt-5 text-[14px] text-text-secondary">The exact text of this source is not stored with the case, so it cannot be shown.</p>
          )}
          {uses.length > 0 && (
            <div className="mt-6">
              <h3 className="text-[14px] font-medium">How this case uses it</h3>
              <ul className="mt-2 flex flex-col gap-3">
                {uses.map((use) => <li key={use.key} className="text-[14px] leading-relaxed text-text-secondary"><span className="block text-[13px] text-accent-brass">{use.context}</span>{use.text}</li>)}
              </ul>
            </div>
          )}
          {selected.kind === "authority" && uses.length === 0 && <p className="mt-6 text-[14px] text-text-secondary">This passage was found by the search, but the analysis did not rely on it.</p>}
          {url && <a href={url} target="_blank" rel="noreferrer noopener" className="btn-text mt-5 inline-flex items-center gap-1.5">Open the official source <ArrowSquareOut size={14} aria-hidden /></a>}
          {limits && <p className="mt-6 border-t border-border-subtle pt-4 text-[13px] leading-relaxed text-text-muted">{limits}</p>}
        </div>
      </aside>
    </div>
  );
}

export function AuthorityChip({ id, label }: { id: string; label?: string }) {
  const { authorities, openAuthority } = useInspector();
  const authority = authorities.get(id);
  const text = authority ? authorityLabel(authority) : label;
  if (!text) return null;
  return <button type="button" className="chip" onClick={() => openAuthority(id, text)}><span className="line-clamp-2 break-words">{text}</span></button>;
}
