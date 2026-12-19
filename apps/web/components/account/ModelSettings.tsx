"use client";

import Link from "next/link";
import { useState } from "react";
import { deleteProviderKey, errorMessage } from "@/lib/api";
import { useModelChoice } from "@/lib/model-choice";
import { Waking } from "@/components/ui/Waking";
import { OwnKeyForm } from "./OwnKeyForm";

/** Left out only when the server has said that it cannot keep keys. */
export function ModelSettings() {
  const { phase, error: loadError, retry, saved, setSaved, choice } = useModelChoice();
  const [own, setOwn] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const remove = async () => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await deleteProviderKey();
      setSaved(null);
      setOwn(false);
      setNotice("Your key was deleted. The free shared model will be used.");
    } catch (err) {
      setError(errorMessage(err, "The key could not be removed."));
    }
    setBusy(false);
  };

  if (phase === "off") return null;
  return (
    <section aria-labelledby="model-heading" className="mt-8 border-t border-border-subtle pt-6">
      <h2 id="model-heading" className="font-display text-xl font-medium">Model</h2>
      <p className="mt-1 max-w-prose text-[15px] text-text-secondary">Choose the AI model that reads your cases.</p>
      {phase === "loading" && <p role="status" className="mt-4 text-[14px] text-text-muted">Loading…</p>}
      {phase === "waking" && <Waking onRetry={retry} className="mt-4" />}
      {phase === "failed" && <p role="alert" className="mt-4 text-[14px] text-semantic-danger">{loadError} <button type="button" className="btn-text" onClick={retry}>Retry</button></p>}
      {phase === "ready" && !saved && (
        <fieldset className="mt-4 space-y-2 text-[15px]">
          <legend className="sr-only">Model</legend>
          <label className="flex items-start gap-2.5"><input type="radio" name="settings-model" className="mt-1.5 accent-accent-brass" checked={!own} onChange={() => setOwn(false)} />Free shared model (Cloudflare), slower.</label>
          <label className="flex items-start gap-2.5"><input type="radio" name="settings-model" className="mt-1.5 accent-accent-brass" checked={own} onChange={() => { setOwn(true); setNotice(null); }} />Use my own NVIDIA key (faster)</label>
        </fieldset>
      )}
      {phase === "ready" && !saved && own && <div className="mt-4"><OwnKeyForm onSaved={() => setNotice("NVIDIA accepted the key. Your next analysis will use it.")} /></div>}
      {saved && (
        <>
          <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2">
            <p className="text-[15px]">NVIDIA key ending ••••{saved.last4}</p>
            <button type="button" className="btn-quiet" disabled={busy} onClick={() => void remove()}>{busy ? "Removing…" : "Remove"}</button>
          </div>
          <p className="mt-2 max-w-prose text-[14px] text-text-muted">{choice === "own" ? "Your case text is sent to NVIDIA. Leave out confidential and personal details." : "You have chosen the free model, so this key is not used at the moment."} You can switch next to the Send button of any case. <Link href="/privacy" className="text-accent-brass underline underline-offset-4">Privacy</Link></p>
        </>
      )}
      {notice && <p role="status" className="mt-3 text-[14px] text-semantic-success">{notice}</p>}
      {error && <p role="alert" className="mt-3 text-[14px] text-semantic-danger">{error}</p>}
    </section>
  );
}
