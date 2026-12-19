"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ApiError, deleteProviderKey, errorMessage, getProviderKey, saveProviderKey } from "@/lib/api";
import type { ProviderKey } from "@/lib/api";

// If this wording changes, change CONSENT_VERSION in apps/api/app/services/provider_keys.py too.
const CONSENT = "I understand Swa.Neeti is a student project in preview, for prototyping only and not legal advice. With my own key, my case text is sent to NVIDIA under my NVIDIA account and NVIDIA’s API trial terms (which are for testing and evaluation and allow NVIDIA to use submitted content to improve its services). I share information at my own discretion.";
const NVIDIA_TERMS = "https://assets.ngc.nvidia.com/products/api-catalog/legal/NVIDIA%20API%20Trial%20Terms%20of%20Service.pdf";

/** Shown only when the server can keep keys. The key is never kept in this browser. */
export function ModelSettings() {
  const [saved, setSaved] = useState<ProviderKey | null | undefined>(undefined);
  const [hidden, setHidden] = useState(false);
  const [own, setOwn] = useState(false);
  const [key, setKey] = useState("");
  const [agreed, setAgreed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    let current = true;
    getProviderKey().then(
      (found) => { if (current) { setSaved(found); setOwn(!!found); } },
      (err) => { if (current) { if (err instanceof ApiError && err.code === "NOT_ENABLED") setHidden(true); else setError(errorMessage(err, "Your model setting could not be loaded.")); } },
    );
    return () => { current = false; };
  }, []);

  const run = async (work: () => Promise<void>, fallback: string) => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try { await work(); } catch (err) { setError(errorMessage(err, fallback)); }
    setBusy(false);
  };
  const save = () => run(async () => {
    setSaved(await saveProviderKey(key.trim(), agreed));
    setKey("");
    setAgreed(false);
    setNotice("NVIDIA accepted the key. Your next analysis will use it.");
  }, "The key could not be saved.");
  const remove = () => run(async () => {
    await deleteProviderKey();
    setSaved(null);
    setOwn(false);
    setNotice("Your key was deleted. The free shared model will be used.");
  }, "The key could not be removed.");

  if (hidden) return null;
  return (
    <section aria-labelledby="model-heading" className="mt-8 border-t border-border-subtle pt-6">
      <h2 id="model-heading" className="font-display text-xl font-medium">Model</h2>
      <p className="mt-1 max-w-prose text-[15px] text-text-secondary">Choose the AI model that reads your cases.</p>
      {saved === null && (
        <fieldset disabled={busy} className="mt-4 space-y-2 text-[15px]">
          <legend className="sr-only">Model</legend>
          <label className="flex items-start gap-2.5"><input type="radio" name="model" className="mt-1.5 accent-accent-brass" checked={!own} onChange={() => { setOwn(false); setKey(""); setError(null); }} />Free shared model (Cloudflare), slower.</label>
          <label className="flex items-start gap-2.5"><input type="radio" name="model" className="mt-1.5 accent-accent-brass" checked={own} onChange={() => { setOwn(true); setNotice(null); }} />Use my own NVIDIA key (faster)</label>
        </fieldset>
      )}
      {saved === null && own && (
        <form className="mt-4 max-w-prose" onSubmit={(e) => { e.preventDefault(); if (key.trim() && agreed) void save(); }}>
          <label htmlFor="nvidia-key" className="text-[14px] text-text-secondary">NVIDIA key</label>
          <input id="nvidia-key" type="password" className="field mt-1" autoComplete="off" spellCheck={false} placeholder="nvapi-…" value={key} disabled={busy} onChange={(e) => { setKey(e.target.value); setError(null); }} />
          <p className="mt-2 text-[14px] text-text-muted">Create a free key at <a href="https://build.nvidia.com" target="_blank" rel="noreferrer" className="text-accent-brass underline underline-offset-4">build.nvidia.com</a>. It is stored encrypted and never shown again.</p>
          <p className="mt-3 text-[14px] text-text-secondary">NVIDIA’s <a href={NVIDIA_TERMS} target="_blank" rel="noreferrer" className="text-accent-brass underline underline-offset-4">trial terms</a> do not allow confidential, personal, financial or health information, and are only for adults. Use invented or anonymised cases with your own key. If the key stops working, the shared model on Cloudflare is used instead.</p>
          <label className="mt-4 flex items-start gap-2.5 text-[14px] leading-relaxed text-text-secondary">
            <input type="checkbox" className="mt-1 shrink-0 accent-accent-brass" checked={agreed} disabled={busy} onChange={(e) => setAgreed(e.target.checked)} />
            <span>{CONSENT}</span>
          </label>
          <button type="submit" className="btn-primary mt-4" disabled={busy || !key.trim() || !agreed}>{busy ? "Checking with NVIDIA…" : "Save key"}</button>
        </form>
      )}
      {saved && (
        <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2">
          <p className="text-[15px]">NVIDIA key ending ••••{saved.last4}</p>
          <button type="button" className="btn-quiet" disabled={busy} onClick={() => void remove()}>{busy ? "Removing…" : "Remove"}</button>
        </div>
      )}
      {saved && <p className="mt-2 max-w-prose text-[14px] text-text-muted">Your case text is sent to NVIDIA. Leave out confidential and personal details. <Link href="/privacy" className="text-accent-brass underline underline-offset-4">Privacy</Link></p>}
      {notice && <p role="status" className="mt-3 text-[14px] text-semantic-success">{notice}</p>}
      {error && <p role="alert" className="mt-3 text-[14px] text-semantic-danger">{error}</p>}
    </section>
  );
}
