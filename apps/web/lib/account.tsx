"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { isAuthRetryableFetchError } from "@supabase/supabase-js";
import { ApiError, getAccount, setSessionEnded, setTokenSource } from "@/lib/api";
import type { Account } from "@/lib/api";
import { clearStored } from "@/lib/use-stored";
import { createClient } from "@/lib/supabase/client";
import { signInEnabled } from "@/lib/supabase/config";

type AccountStore = {
  /** Scopes anything kept in this browser to one account. */
  key: string;
  account: Account | null;
  setAccount: (account: Account) => void;
  /** Ends the session on this device and removes what this browser kept for it. */
  signOut: (then?: string) => Promise<void>;
};
const LOCAL: AccountStore = { key: "local", account: null, setAccount: () => {}, signOut: async () => {} };
const Context = createContext<AccountStore>(LOCAL);

const leave = (path: string) => window.location.assign(path); // a full load, so nothing of the old session stays in memory
const signInAgain = () => leave(`/sign-in?reason=session&next=${encodeURIComponent(window.location.pathname)}`);

/** Gives the app pages their signed-in person, and every API request its access token. */
export function AccountProvider({ children }: { children: React.ReactNode }) {
  return signInEnabled ? <SignedIn>{children}</SignedIn> : <Context.Provider value={LOCAL}>{children}</Context.Provider>;
}

function SignedIn({ children }: { children: React.ReactNode }) {
  const [userId, setUserId] = useState<string | null>(null);
  const [account, setAccount] = useState<Account | null>(null);
  const [refused, setRefused] = useState<string | null>(null);
  const signingOut = useRef(false);

  useEffect(() => {
    const { auth } = createClient();
    const ended = () => { if (!signingOut.current) signInAgain(); };
    let refreshing: Promise<string | null> | null = null;
    setTokenSource(async (rejectedToken) => {
      const { data, error } = await auth.getSession();
      if (isAuthRetryableFetchError(error)) throw new ApiError("The sign-in service could not be reached. Try again in a moment.", 0);
      const token = data.session?.access_token ?? null;
      if (!token || token !== rejectedToken) return token;
      refreshing ??= auth.refreshSession().then(({ data, error }) => {
        if (isAuthRetryableFetchError(error)) throw new ApiError("The sign-in service could not be reached. Try again in a moment.", 0);
        return data.session?.access_token ?? null;
      }).finally(() => { refreshing = null; });
      return refreshing;
    });
    setSessionEnded(() => void auth.signOut({ scope: "local" }).finally(ended));
    void auth.getSession().then(({ data }) => (data.session ? setUserId(data.session.user.id) : ended()));
    const { data } = auth.onAuthStateChange((event, session) => {
      if (event === "SIGNED_OUT") ended();
      // Another tab signed in as someone else: start again as that person.
      else if (session) setUserId((old) => { if (old && old !== session.user.id) leave("/cases"); return session.user.id; });
    });
    // The Back button can bring back a finished page from memory, even after signing out.
    const restored = (event: PageTransitionEvent) => { if (event.persisted) window.location.reload(); };
    window.addEventListener("pageshow", restored);
    return () => {
      data.subscription.unsubscribe();
      window.removeEventListener("pageshow", restored);
      setTokenSource(null);
      setSessionEnded(null);
    };
  }, []);

  useEffect(() => {
    if (userId) getAccount().then(setAccount, (error) => { if (error instanceof ApiError && error.status === 403) setRefused(error.message); });
  }, [userId]);

  const signOut = useCallback(async (then = "/") => {
    signingOut.current = true;
    if (userId) clearStored(`${userId}.`);
    await createClient().auth.signOut({ scope: "local" }).catch(() => {});
    leave(then);
  }, [userId]);

  const value = useMemo(() => ({ key: userId ?? "", account, setAccount, signOut }), [userId, account, signOut]);
  if (refused) {
    return (
      <main className="mx-auto max-w-md px-6 py-24">
        <h1 className="font-display text-3xl font-medium">This account cannot open cases</h1>
        <p role="alert" className="mt-3 text-text-secondary">{refused}</p>
        <button type="button" className="btn-primary mt-6" onClick={() => void signOut("/sign-in")}>Use another account</button>
      </main>
    );
  }
  if (!userId) return <p role="status" className="px-6 py-24 text-center text-text-muted">Opening Swa.Neeti…</p>;
  return <Context.Provider value={value}>{children}</Context.Provider>;
}

export const useAccount = () => useContext(Context);
export const useAccountKey = () => useContext(Context).key;
