"use client";

import { useId } from "react";
import { CaretRight } from "@phosphor-icons/react";

/** A compact row that opens into a section. Its content is only mounted while open. */
export function Disclosure({ title, summary, open, onToggle, testId, children }: {
  title: string; summary?: string; open: boolean; onToggle: () => void; testId?: string; children: React.ReactNode;
}) {
  const id = useId();
  return (
    <section className="border-b border-border-subtle">
      <h3>
        <button type="button" id={`${id}-button`} aria-expanded={open} aria-controls={`${id}-panel`} onClick={onToggle} data-testid={testId}
          className="flex w-full items-baseline gap-3 py-3 text-left focus-visible-ring">
          <CaretRight size={13} weight="bold" aria-hidden className={`shrink-0 translate-y-px text-accent-brass transition-transform ${open ? "rotate-90" : ""}`} />
          <span className="text-[15px] font-medium text-text-primary">{title}</span>
          {summary && <span className="ml-auto min-w-0 text-right text-[13px] text-text-muted">{summary}</span>}
        </button>
      </h3>
      <div id={`${id}-panel`} role="region" aria-labelledby={`${id}-button`} hidden={!open}>
        {open && <div className="animate-rise pb-7 pl-0 pt-2 sm:pl-6">{children}</div>}
      </div>
    </section>
  );
}
