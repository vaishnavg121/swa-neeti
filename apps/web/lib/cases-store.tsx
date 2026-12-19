"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { deleteCase, listCases, updateCase } from "@/lib/api";
import type { CaseState } from "@/lib/api";
import { readCases, saveCases } from "@/lib/saved-view";
import type { ListedCase } from "@/lib/saved-view";
import { useServer } from "@/lib/use-server";
import type { ServerPhase } from "@/lib/use-server";
import { clearStored } from "@/lib/use-stored";
import { useAccountKey } from "@/lib/account";

type CasesStore = {
  /** From the last visit until the server has answered; null when there is nothing to show yet. */
  cases: ListedCase[] | null;
  phase: ServerPhase;
  error: string | null;
  reload: () => Promise<void>;
  change: (caseId: string, changes: { title?: string; pinned?: boolean; archived?: boolean }) => Promise<CaseState>;
  remove: (caseId: string) => Promise<void>;
};

const Context = createContext<CasesStore | null>(null);

/** The signed-in person's case list, shared by the sidebar, the library and the workspace. */
export function CasesProvider({ children }: { children: React.ReactNode }) {
  const account = useAccountKey();
  const [cases, setCases] = useState<ListedCase[] | null>(null);
  const { phase, error, reload } = useServer(listCases, (listed) => { setCases(listed); saveCases(account, listed); }, "Your cases could not be loaded.");
  // After mount, so server and client markup agree. An answer that is already here wins.
  useEffect(() => setCases((current) => current ?? readCases(account)), [account]);

  const change = useCallback(async (caseId: string, changes: { title?: string; pinned?: boolean; archived?: boolean }) => {
    const updated = await updateCase(caseId, changes);
    await reload();
    return updated;
  }, [reload]);

  const remove = useCallback(async (caseId: string) => {
    await deleteCase(caseId);
    clearStored(`${account}.${caseId}.`);
    const left = (cases ?? []).filter((item) => item.case_id !== caseId);
    setCases(left);
    saveCases(account, left);
  }, [account, cases]);

  const value = useMemo(() => ({ cases, phase, error, reload, change, remove }), [cases, phase, error, reload, change, remove]);
  return <Context.Provider value={value}>{children}</Context.Provider>;
}

export function useCases() {
  const store = useContext(Context);
  if (!store) throw new Error("useCases must be used inside CasesProvider");
  return store;
}
