"use client";

import { useState } from "react";
import { Avatar } from "@/components/account/Avatar";
import { Dialog } from "@/components/ui/Dialog";
import { deleteAccount, errorMessage, renameAccount } from "@/lib/api";
import type { Account } from "@/lib/api";
import { Updating, Waking } from "@/components/ui/Waking";
import { useAccount } from "@/lib/account";

const PROVIDERS: Record<string, string> = { google: "Google", phone: "Text message" };
const USAGE: Record<string, string> = { analysis: "Analyses", message: "Messages", upload: "Documents added" };

export function Profile() {
  const { account, person, phase, error, retry, setAccount, signOut } = useAccount();
  if (!account) {
    return (
      <section aria-label="Profile" className="mt-8">
        {person && (
          <div className="flex items-center gap-4">
            <Avatar account={person} size={56} />
            <div className="min-w-0"><p className="break-words">{person.display_name || person.email} {phase === "loading" && <Updating className="ml-1" />}</p>{person.display_name && person.email && <p className="break-words text-[15px] text-text-muted">{person.email}</p>}</div>
          </div>
        )}
        {phase === "waking" && <Waking onRetry={retry} className={person ? "mt-4" : ""} />}
        {phase === "failed" && <p role="alert" className="mt-4 text-[14px] text-semantic-danger">{error} <button type="button" className="btn-text" onClick={retry}>Retry</button></p>}
        {phase === "loading" && !person && <p role="status" className="text-text-muted">Loading your account…</p>}
        <button type="button" className="btn-quiet mt-6" onClick={() => void signOut()}>Sign out</button>
      </section>
    );
  }
  const details = [
    ["Email", account.email && `${account.email} (verified)`],
    ["Phone", account.phone && `${account.phone.startsWith("+") ? "" : "+"}${account.phone} (verified)`],
    ["Signs in with", account.providers.map((item) => PROVIDERS[item] ?? item).join(", ")],
    ["Member since", new Date(account.created_at).toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric" })],
    ...account.usage.map((line) => [`${USAGE[line.kind] ?? line.kind} today`, `${line.used} of ${line.limit}`]),
  ].filter(([, value]) => value);
  return (
    <section aria-label="Profile" className="mt-8">
      <div className="flex items-center gap-4">
        <Avatar account={account} size={56} />
        <div className="min-w-0 flex-1"><NameForm key={account.display_name} account={account} onSaved={setAccount} /></div>
      </div>
      <dl className="mt-6 grid gap-x-8 gap-y-2 text-[15px] sm:grid-cols-[auto_1fr]">
        {details.map(([term, value]) => <div key={term} className="contents"><dt className="text-text-muted">{term}</dt><dd className="mb-2 break-words sm:mb-0">{value}</dd></div>)}
      </dl>
      <button type="button" className="btn-quiet mt-6" onClick={() => void signOut()}>Sign out</button>
    </section>
  );
}

function NameForm({ account, onSaved }: { account: Account; onSaved: (account: Account) => void }) {
  const saved = account.display_name ?? "";
  const [name, setName] = useState(saved);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const changed = name.trim() && name.trim() !== saved;
  return (
    <form onSubmit={async (e) => {
      e.preventDefault();
      if (!changed) return;
      setBusy(true);
      setError(null);
      try { onSaved(await renameAccount(name)); } catch (err) { setError(errorMessage(err, "Your name could not be saved.")); }
      setBusy(false);
    }}>
      <label htmlFor="display-name" className="text-[14px] text-text-secondary">Name</label>
      <div className="mt-1 flex gap-2">
        <input id="display-name" className="field" maxLength={80} autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} />
        <button type="submit" className="btn-quiet shrink-0" disabled={busy || !changed}>Save</button>
      </div>
      {error && <p role="alert" className="mt-2 text-[14px] text-semantic-danger">{error}</p>}
    </form>
  );
}

export function DeleteAccount() {
  const { account, signOut } = useAccount();
  const [open, setOpen] = useState(false);
  const [typed, setTyped] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const cases = account?.case_count ?? 0;

  const remove = async () => {
    setBusy(true);
    setError(null);
    try {
      await deleteAccount();
      await signOut("/sign-in?reason=deleted");
    } catch (err) {
      setError(errorMessage(err, "The account could not be deleted completely. Try again to finish."));
      setBusy(false);
    }
  };

  return (
    <>
      <button type="button" className="btn-quiet mt-4 !border-semantic-danger/50 !text-semantic-danger" onClick={() => { setTyped(""); setError(null); setOpen(true); }}>Delete my account</button>
      <Dialog open={open} title="Delete your account?" onClose={() => { if (!busy) setOpen(false); }}>
        <p className="mt-3 text-[15px] leading-relaxed text-text-secondary">This permanently deletes your profile{cases ? `, ${cases === 1 ? "your case" : `all ${cases} cases`}` : ""} and every document you added. It cannot be undone.</p>
        <label htmlFor="confirm-delete" className="mt-4 block text-[14px] text-text-secondary">Type <strong className="text-text-primary">delete</strong> to confirm</label>
        <input id="confirm-delete" className="field mt-1.5" autoComplete="off" value={typed} onChange={(e) => setTyped(e.target.value)} />
        {error && <p role="alert" className="mt-2 text-[14px] text-semantic-danger">{error}</p>}
        <div className="mt-5 flex justify-end gap-3">
          <button type="button" className="btn-quiet" disabled={busy} onClick={() => setOpen(false)}>Keep my account</button>
          <button type="button" className="btn-danger" disabled={busy || typed.trim().toLowerCase() !== "delete"} onClick={() => void remove()}>{busy ? "Deleting…" : "Delete everything"}</button>
        </div>
      </Dialog>
    </>
  );
}
