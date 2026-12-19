"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, errorMessage } from "@/lib/api";
import { serverWait } from "@/lib/server-wait";
import type { ServerPhase } from "@/lib/server-wait";

export type { ServerPhase };

/** A sleeping server does not answer at all, or its host answers for it. */
function reason(error: unknown) {
  if (!(error instanceof ApiError) || ![0, 502, 503, 504].includes(error.status)) return "refused";
  return navigator.onLine ? "asleep" : "offline";
}

/** Loads one thing from the API, and says when the reason for the wait is a server that is waking up. */
export function useServer<T>(load: () => Promise<T>, onLoaded: (value: T) => void, fallback: string, enabled = true) {
  const [phase, setPhase] = useState<ServerPhase>("loading");
  const [error, setError] = useState<string | null>(null);
  const work = useRef({ load, onLoaded, fallback });
  useEffect(() => { work.current = { load, onLoaded, fallback }; });
  const [wait] = useState(() => serverWait<T>({
    load: () => work.current.load(),
    onLoaded: (value) => work.current.onLoaded(value),
    onPhase: (next, err) => { setPhase(next); setError(err ? errorMessage(err, work.current.fallback) : null); },
    reason,
  }));
  const reload = useCallback(() => wait.start(), [wait]);

  useEffect(() => {
    if (!enabled) return;
    void wait.start();
    const visible = () => { if (document.visibilityState === "visible") wait.nudge(); };
    document.addEventListener("visibilitychange", visible);
    window.addEventListener("online", wait.nudge);
    return () => {
      wait.stop();
      document.removeEventListener("visibilitychange", visible);
      window.removeEventListener("online", wait.nudge);
    };
  }, [enabled, wait]);

  return { phase, error, reload };
}
