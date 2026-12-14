"use client";

import { useEffect, useId, useRef } from "react";

/** A modal built on the native dialog element, which traps focus and closes on Escape. */
export function Dialog({ open, title, onClose, children }: { open: boolean; title: string; onClose: () => void; children: React.ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);
  return (
    <dialog ref={ref} aria-labelledby={titleId} onClose={onClose} onClick={(e) => { if (e.target === ref.current) onClose(); }}
      className="m-auto w-[calc(100vw-2rem)] max-w-md rounded-lg border border-border-default bg-shell-secondary p-0 text-text-primary shadow-level-3">
      {open && (
        <div className="p-6">
          <h2 id={titleId} className="font-display text-xl font-medium">{title}</h2>
          {children}
        </div>
      )}
    </dialog>
  );
}
