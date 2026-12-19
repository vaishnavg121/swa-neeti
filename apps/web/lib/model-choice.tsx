"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { ApiError, getProviderKey } from "@/lib/api";
import type { ProviderKey } from "@/lib/api";
import { useAccountKey } from "@/lib/account";
import { useServer } from "@/lib/use-server";
import type { ServerPhase } from "@/lib/use-server";
import { useStored } from "@/lib/use-stored";

export type ModelChoice = "free" | "own";

type Store = {
  /** Whether this server lets people use their own key. Unknown until it has answered. */
  phase: ServerPhase | "off";
  error: string | null;
  retry: () => void;
  saved: ProviderKey | null;
  setSaved: (saved: ProviderKey | null) => void;
  /** The model the next request will use. */
  choice: ModelChoice;
  choose: (choice: ModelChoice) => void;
  /** For requests. Read when they are sent, so it is never out of date. */
  wantsOwnKey: () => boolean;
};
const Context = createContext<Store | null>(null);

/** Which model to use, shared by the message boxes and Settings. The browser keeps only "free" or "own". */
export function ModelProvider({ children }: { children: React.ReactNode }) {
  const account = useAccountKey();
  const [stored, setStored] = useStored<ModelChoice | null>(`${account}.model`, null);
  const [enabled, setEnabled] = useState(true);
  const [saved, setSavedKey] = useState<ProviderKey | null>(null);
  const wants = useRef(true);
  useEffect(() => { wants.current = stored !== "free"; }, [stored]);

  const { phase, error, reload } = useServer(
    () => getProviderKey().then((found) => ({ enabled: true, found }), (err) => {
      if (err instanceof ApiError && err.code === "NOT_ENABLED") return { enabled: false, found: null };
      throw err;
    }),
    (answer) => { setEnabled(answer.enabled); setSavedKey(answer.found); },
    "Your model setting could not be loaded.",
  );
  const setSaved = useCallback((next: ProviderKey | null) => {
    setSavedKey(next);
    setStored(next ? "own" : null);
  }, [setStored]);
  const wantsOwnKey = useCallback(() => wants.current, []);

  const choice: ModelChoice = saved && stored !== "free" ? "own" : "free";
  const value = useMemo<Store>(() => ({
    phase: phase === "ready" && !enabled ? "off" : phase, error, retry: () => void reload(), saved, setSaved, choice, choose: setStored, wantsOwnKey,
  }), [phase, enabled, error, reload, saved, setSaved, choice, setStored, wantsOwnKey]);
  return <Context.Provider value={value}>{children}</Context.Provider>;
}

export function useModelChoice() {
  const store = useContext(Context);
  if (!store) throw new Error("useModelChoice must be used inside ModelProvider");
  return store;
}
