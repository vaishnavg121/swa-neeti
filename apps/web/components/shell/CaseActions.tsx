"use client";

import { useState } from "react";
import { useRouter, usePathname } from "next/navigation";
import { Archive, ArrowCounterClockwise, PencilSimple, PushPin, PushPinSlash, Trash } from "@phosphor-icons/react";
import { errorMessage } from "@/lib/api";
import type { CaseState } from "@/lib/api";
import { useCases } from "@/lib/cases-store";
import { Dialog } from "@/components/ui/Dialog";
import { Menu } from "@/components/ui/Menu";

type Target = { case_id: string; title: string; pinned: boolean; archived: boolean };

/** Rename, pin, archive and delete, with the same behaviour wherever a case is listed. */
export function CaseActions({ target, onChanged, className }: { target: Target; onChanged?: (state: CaseState) => void; className?: string }) {
  const { change, remove } = useCases();
  const router = useRouter();
  const pathname = usePathname();
  const [dialog, setDialog] = useState<"rename" | "delete" | "problem" | null>(null);
  const [title, setTitle] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = async (action: () => Promise<CaseState | void>) => {
    setBusy(true);
    setError(null);
    try {
      const updated = await action();
      if (updated) onChanged?.(updated);
      setDialog(null);
    } catch (err) {
      setError(errorMessage(err));
      setDialog((open) => open ?? "problem");
    } finally {
      setBusy(false);
    }
  };
  const open = (kind: "rename" | "delete") => { setError(null); setTitle(target.title); setDialog(kind); };
  const close = () => setDialog(null);

  return (
    <>
      <Menu label={`Actions for ${target.title}`} className={className} items={[
        { label: "Rename", icon: <PencilSimple size={16} aria-hidden />, onSelect: () => open("rename") },
        { label: target.pinned ? "Unpin" : "Pin", icon: target.pinned ? <PushPinSlash size={16} aria-hidden /> : <PushPin size={16} aria-hidden />, onSelect: () => void run(() => change(target.case_id, { pinned: !target.pinned })) },
        { label: target.archived ? "Restore" : "Archive", icon: target.archived ? <ArrowCounterClockwise size={16} aria-hidden /> : <Archive size={16} aria-hidden />, onSelect: () => void run(() => change(target.case_id, { archived: !target.archived })) },
        { label: "Delete", icon: <Trash size={16} aria-hidden />, danger: true, onSelect: () => open("delete") },
      ]} />
      <Dialog open={dialog === "rename"} title="Rename case" onClose={close}>
        <form className="mt-4" onSubmit={(e) => { e.preventDefault(); if (title.trim()) void run(() => change(target.case_id, { title: title.trim() })); }}>
          <label className="sr-only" htmlFor={`rename-${target.case_id}`}>Case title</label>
          <input id={`rename-${target.case_id}`} className="field" value={title} maxLength={120} onChange={(e) => setTitle(e.target.value)} autoFocus />
          {error && <p role="alert" className="mt-2 text-[13px] text-semantic-danger">{error}</p>}
          <div className="mt-5 flex justify-end gap-2">
            <button type="button" className="btn-quiet" onClick={close}>Cancel</button>
            <button type="submit" className="btn-primary" disabled={busy || !title.trim()}>Save title</button>
          </div>
        </form>
      </Dialog>
      <Dialog open={dialog === "delete"} title="Delete this case?" onClose={close}>
        <p className="mt-3 text-sm text-text-secondary">“{target.title}” will be permanently deleted with its conversation, documents and research. This cannot be undone.</p>
        {error && <p role="alert" className="mt-2 text-[13px] text-semantic-danger">{error}</p>}
        <div className="mt-5 flex justify-end gap-2">
          <button type="button" className="btn-quiet" onClick={close} autoFocus>Keep case</button>
          <button type="button" className="btn-danger" disabled={busy} onClick={() => void run(async () => {
            await remove(target.case_id);
            if (pathname === `/cases/${target.case_id}`) router.push("/cases");
          })}>{busy ? "Deleting…" : "Delete case"}</button>
        </div>
      </Dialog>
      <Dialog open={dialog === "problem"} title="That did not work" onClose={close}>
        <p role="alert" className="mt-3 text-sm text-text-secondary">{error}</p>
        <div className="mt-5 flex justify-end"><button type="button" className="btn-quiet" onClick={close}>Close</button></div>
      </Dialog>
    </>
  );
}
