"use client";

import { useState } from "react";
import Link from "next/link";
import { DeleteAccount, Profile } from "@/components/account/AccountSettings";
import { ModelSettings } from "@/components/account/ModelSettings";
import { useAccountKey } from "@/lib/account";
import { signInEnabled } from "@/lib/supabase/config";
import { clearStored } from "@/lib/use-stored";

export default function SettingsPage() {
  const account = useAccountKey();
  const [cleared, setCleared] = useState(false);
  return (
    <div className="mx-auto max-w-2xl px-4 py-8 sm:px-6 lg:py-12">
      <h1 className="font-display text-4xl font-medium tracking-tight">Settings</h1>
      {signInEnabled && <Profile />}
      <ModelSettings />
      <Section title="Your cases" text="Rename, pin, archive or delete a case from the list of cases. Deleting a case also deletes its documents.">
        <Link href="/cases" className="btn-quiet mt-4">Manage cases</Link>
      </Section>
      <Section title="On this device" text={`Unsent messages, draft answers, your model choice and which research sections you left open are kept in this browser only. So are ${signInEnabled ? "your name, email, photo link and " : ""}the titles and dates of your cases, so the page can show them at once.${signInEnabled ? " Signing out or deleting your account removes them." : ""}`}>
        <button type="button" className="btn-quiet mt-4" onClick={() => { clearStored(`${account}.`); setCleared(true); }}>Clear what is kept here</button>
        {cleared && <p role="status" className="mt-2 text-[14px] text-semantic-success">Cleared. Your cases are not affected.</p>}
      </Section>
      {signInEnabled && (
        <Section title="Privacy and deletion" text="You can delete your account, with every case and document in it, whenever you want.">
          <Link href="/privacy" className="btn-text mt-2 inline-block">What is stored and who processes it</Link>
          <div><DeleteAccount /></div>
        </Section>
      )}
    </div>
  );
}

function Section({ title, text, children }: { title: string; text: string; children: React.ReactNode }) {
  return (
    <section className="mt-8 border-t border-border-subtle pt-6">
      <h2 className="font-display text-xl font-medium">{title}</h2>
      <p className="mt-1 max-w-prose text-[15px] text-text-secondary">{text}</p>
      {children}
    </section>
  );
}
