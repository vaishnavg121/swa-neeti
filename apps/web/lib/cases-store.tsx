"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { deleteCase, errorMessage, listCases, updateCase } from "@/lib/api";
import type { CaseState, CaseSummary } from "@/lib/api";
import { clearStored } from "@/lib/use-stored";
import { useAccountKey } from "@/lib/account";

type CasesStore = {
  cases: CaseSummary[];
  loading: boolean;
  error: string | null;
  reload: () => Promise<void>;
  change: (caseId: string, changes: { title?: string; pinned?: boolean; archived?: boolean }) => Promise<CaseState>;
  remove: (caseId: string) => Promise<void>;
};

const Context = createContext<CasesStore | null>(null);

/** The signed-in person's case list, shared by the sidebar, the library and the workspace. */
export function CasesProvider({ children }: { children: React.ReactNode }) {
  const account = useAccountKey();
  const [cases, setCases] = useState<CaseSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    try {
      setCases(await listCases());
      setError(null);
    } catch (err) {
      setError(errorMessage(err, "Your cases could not be loaded."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void reload(); }, [reload, account]);

  const change = useCallback(async (caseId: string, changes: { title?: string; pinned?: boolean; archived?: boolean }) => {
    const updated = await updateCase(caseId, changes);
    await reload();
    return updated;
  }, [reload]);

  const remove = useCallback(async (caseId: string) => {
    await deleteCase(caseId);
    clearStored(`${account}.${caseId}.`);
    setCases((old) => old.filter((item) => item.case_id !== caseId));
  }, [account]);

  const value = useMemo(() => ({ cases, loading, error, reload, change, remove }), [cases, loading, error, reload, change, remove]);
  return <Context.Provider value={value}>{children}</Context.Provider>;
}

export function useCases() {
  const store = useContext(Context);
  if (!store) throw new Error("useCases must be used inside CasesProvider");
  return store;
}
