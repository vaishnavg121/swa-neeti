"use client";

import { useEffect, useId, useState } from "react";
import { CaretDown } from "@phosphor-icons/react";
import { useModelChoice } from "@/lib/model-choice";
import { OwnKeyForm } from "@/components/account/OwnKeyForm";
import { Waking } from "@/components/ui/Waking";

/** Model choice for a message box. Its parent is a wrapping flex row; the panel takes a full line below the buttons. */
export function ModelPicker({ disabled = false, className = "", onToggle }: { disabled?: boolean; className?: string; onToggle?: (open: boolean) => void }) {
  const { phase, error, retry, saved, choice, choose } = useModelChoice();
  const [open, setOpen] = useState(false);
  const [adding, setAdding] = useState(false); // chose NVIDIA, and still has to add a key
  const id = useId();
  useEffect(() => { onToggle?.(open); }, [open, onToggle]);

  // Before the server has answered, nobody knows whether there is a choice. It answers in well
  // under a second when it is awake, so nothing is drawn until the wait needs a reason.
  if (phase === "off" || phase === "loading") return null;
  if (phase === "waking") return <Waking onRetry={retry} className="order-last w-full px-2 pb-1" />;
  if (phase === "failed") return <p role="alert" className="order-last w-full px-2 pb-1 text-[13px] text-semantic-danger">{error} <button type="button" className="btn-text" onClick={retry}>Retry</button></p>;

  const close = () => { setOpen(false); setAdding(false); };
  const option = "flex items-start gap-2.5 text-[14px]";
  return (
    <>
      <button type="button" data-testid="model-picker" aria-expanded={open} aria-controls={id} disabled={disabled} onClick={() => (open ? close() : setOpen(true))}
        className={`inline-flex shrink-0 items-center gap-1.5 rounded-full px-2.5 py-1 text-[13px] text-text-muted transition-colors hover:text-text-primary disabled:opacity-50 focus-visible-ring ${className}`}>
        <span>Model: {choice === "own" && saved ? `NVIDIA ••••${saved.last4}` : "Free (Cloudflare)"}</span> <CaretDown size={12} aria-hidden className={open ? "rotate-180" : ""} />
      </button>
      {open && (
        <div id={id} data-testid="model-panel" onKeyDown={(e) => { if (e.key === "Escape") close(); }}
          className="order-last max-h-[55vh] w-full overflow-y-auto border-t border-border-subtle px-3 pb-3 pt-3">
          <fieldset disabled={disabled} className="space-y-2">
            <legend className="sr-only">Model</legend>
            <label className={option}><input type="radio" name={`${id}-model`} className="mt-1 accent-accent-brass" checked={choice === "free" && !adding} onChange={() => { choose("free"); close(); }} />Free (Cloudflare)</label>
            <label className={option}><input type="radio" name={`${id}-model`} className="mt-1 accent-accent-brass" checked={choice === "own" || adding} onChange={() => { if (saved) { choose("own"); close(); } else setAdding(true); }} />
              <span>My NVIDIA key (faster){saved && <span className="text-text-muted"> ••••{saved.last4}</span>}</span></label>
          </fieldset>
          {adding && !saved && <div className="mt-4"><OwnKeyForm onSaved={close} /></div>}
        </div>
      )}
    </>
  );
}
