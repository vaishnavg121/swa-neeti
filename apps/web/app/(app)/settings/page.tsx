"use client";

import { useState } from "react";
import { useAccountKey } from "@/lib/account";
import { clearStored } from "@/lib/use-stored";

export default function SettingsPage() {
  const account = useAccountKey();
  const [cleared, setCleared] = useState(false);
  return (
    <div className="mx-auto max-w-2xl px-4 py-8 sm:px-6 lg:py-12">
      <h1 className="font-display text-4xl font-medium tracking-tight">Settings</h1>
      <section className="mt-8 border-t border-border-subtle pt-6">
        <h2 className="font-display text-xl font-medium">On this device</h2>
        <p className="mt-1 max-w-prose text-[15px] text-text-secondary">Unsent messages, draft answers and which research sections you left open are kept in this browser only.</p>
        <button type="button" className="btn-quiet mt-4" onClick={() => { clearStored(`${account}.`); setCleared(true); }}>Clear drafts and layout</button>
        {cleared && <p role="status" className="mt-2 text-[14px] text-semantic-success">Cleared. Your saved cases are not affected.</p>}
      </section>
    </div>
  );
}
