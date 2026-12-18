"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { deleteCase, errorMessage, listCases, updateCase } from "@/lib/api";
import type { CaseState, CaseSummary } from "@/lib/api";
import { clearStored, readStored, writeStored } from "@/lib/use-stored";
import { forgetCase } from "@/lib/case-cache";
import { useAccountKey } from "@/lib/account";

type CasesStore = {
  cases: CaseSummary[];
  loading: boolean;
  /** The first load is taking long: the server is most likely starting up. */
  slow: boolean;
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
  const [slow, setSlow] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const listKey = `${account}.cases`;
  // The list as this browser last saw it, shown at once while the server is asked again.
  const shown = useRef(false);

  const reload = useCallback(async () => {
    try {
      const fresh = await listCases();
      setCases(fresh);
      writeStored(listKey, fresh);
      setError(null);
    } catch (err) {
      // A list already on screen stays; the error only shows when there is nothing to show.
      if (!shown.current) setError(errorMessage(err, "Your cases could not be loaded."));
    } finally {
      shown.current = true;
      setLoading(false);
      setSlow(false);
    }
  }, [listKey]);

  useEffect(() => {
    const saved = readStored<CaseSummary[] | null>(listKey, null);
    shown.current = Array.isArray(saved);
    if (Array.isArray(saved)) {
      setCases(saved);
      setLoading(false);
    }
    const timer = window.setTimeout(() => setSlow(true), 4000);
    void reload().finally(() => window.clearTimeout(timer));
    return () => window.clearTimeout(timer);
  }, [reload, listKey]);

  const change = useCallback(async (caseId: string, changes: { title?: string; pinned?: boolean; archived?: boolean }) => {
    const updated = await updateCase(caseId, changes);
    await reload();
    return updated;
  }, [reload]);

  const remove = useCallback(async (caseId: string) => {
    await deleteCase(caseId);
    clearStored(`${account}.${caseId}.`);
    forgetCase(caseId);
    setCases((old) => {
      const next = old.filter((item) => item.case_id !== caseId);
      writeStored(listKey, next);
      return next;
    });
  }, [account, listKey]);

  const value = useMemo(() => ({ cases, loading, slow, error, reload, change, remove }), [cases, loading, slow, error, reload, change, remove]);
  return <Context.Provider value={value}>{children}</Context.Provider>;
}

export function useCases() {
  const store = useContext(Context);
  if (!store) throw new Error("useCases must be used inside CasesProvider");
  return store;
}
