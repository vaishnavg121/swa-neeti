"use client";

import { useId, useState } from "react";
import { errorMessage, saveProviderKey } from "@/lib/api";
import { useModelChoice } from "@/lib/model-choice";

// If this wording changes, change CONSENT_VERSION in apps/api/app/services/provider_keys.py too.
const CONSENT = "I understand Swa.Neeti is a student project in preview, for prototyping only and not legal advice. With my own key, my case text is sent to NVIDIA under my NVIDIA account and NVIDIA’s API trial terms (which are for testing and evaluation and allow NVIDIA to use submitted content to improve its services). I share information at my own discretion.";
const NVIDIA_TERMS = "https://assets.ngc.nvidia.com/products/api-catalog/legal/NVIDIA%20API%20Trial%20Terms%20of%20Service.pdf";

/** The one place where a key is typed, in Settings and in the message boxes. It is sent once and then forgotten. */
export function OwnKeyForm({ onSaved }: { onSaved?: () => void }) {
  const { setSaved } = useModelChoice();
  const id = useId();
  const [key, setKey] = useState("");
  const [agreed, setAgreed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const save = async () => {
    setBusy(true);
    setError(null);
    try {
      const saved = await saveProviderKey(key.trim(), agreed);
      setKey("");
      setAgreed(false);
      setSaved(saved);
      onSaved?.();
    } catch (err) {
      setError(errorMessage(err, "The key could not be saved."));
    }
    setBusy(false);
  };

  return (
    <form className="max-w-prose" onSubmit={(e) => { e.preventDefault(); if (key.trim() && agreed && !busy) void save(); }}>
      <label htmlFor={id} className="text-[14px] text-text-secondary">NVIDIA key</label>
      <input id={id} type="password" className="field mt-1" autoComplete="off" spellCheck={false} placeholder="nvapi-…" value={key} disabled={busy} onChange={(e) => { setKey(e.target.value); setError(null); }} />
      <p className="mt-2 text-[14px] text-text-muted">Create a free key at <a href="https://build.nvidia.com" target="_blank" rel="noreferrer" className="text-accent-brass underline underline-offset-4">build.nvidia.com</a>. It is stored encrypted and never shown again.</p>
      <p className="mt-3 text-[14px] text-text-secondary">NVIDIA’s <a href={NVIDIA_TERMS} target="_blank" rel="noreferrer" className="text-accent-brass underline underline-offset-4">trial terms</a> do not allow confidential, personal, financial or health information, and are only for adults. Use invented or anonymised cases with your own key. If the key stops working, the shared model on Cloudflare is used instead.</p>
      <label className="mt-4 flex items-start gap-2.5 text-[14px] leading-relaxed text-text-secondary">
        <input type="checkbox" className="mt-1 shrink-0 accent-accent-brass" checked={agreed} disabled={busy} onChange={(e) => setAgreed(e.target.checked)} />
        <span>{CONSENT}</span>
      </label>
      {error && <p role="alert" className="mt-3 text-[14px] text-semantic-danger">{error}</p>}
      <button type="submit" className="btn-primary mt-4" disabled={busy || !key.trim() || !agreed}>{busy ? "Checking with NVIDIA…" : "Save key"}</button>
    </form>
  );
}
