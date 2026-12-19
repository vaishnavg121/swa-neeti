"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, errorMessage } from "@/lib/api";

/** loading: first answer pending. waking: the free server is probably starting. failed: a real refusal. */
export type ServerPhase = "loading" | "waking" | "ready" | "failed";

const SLOW_AFTER = 3_000;
const TRY_AGAIN_AFTER = 10_000;
const AUTOMATIC_TRIES = 6;

/** A sleeping server does not answer at all, or its host answers for it. */
const maybeAsleep = (error: unknown) => error instanceof ApiError && [0, 502, 503, 504].includes(error.status) && navigator.onLine;

/** Loads one thing from the API, and says when the reason for the wait is a server that is waking up. */
export function useServer<T>(load: () => Promise<T>, onLoaded: (value: T) => void, fallback: string, enabled = true) {
  const [phase, setPhase] = useState<ServerPhase>("loading");
  const [error, setError] = useState<string | null>(null);
  const work = useRef({ load, onLoaded, fallback });
  useEffect(() => { work.current = { load, onLoaded, fallback }; });
  const control = useRef({ asked: 0, answered: 0, tries: 0, timer: 0, closed: false });

  const request = useCallback(async () => {
    const state = control.current;
    const mine = ++state.asked;
    window.clearTimeout(state.timer);
    const slow = window.setTimeout(() => { if (!state.closed && mine > state.answered) setPhase("waking"); }, SLOW_AFTER);
    try {
      const value = await work.current.load();
      if (state.closed || mine < state.answered) return;
      state.answered = mine;
      state.tries = 0;
      work.current.onLoaded(value);
      setError(null);
      setPhase("ready");
    } catch (err) {
      if (state.closed || mine !== state.asked) return; // a newer request will report
      const asleep = maybeAsleep(err);
      setError(errorMessage(err, work.current.fallback));
      setPhase(asleep ? "waking" : "failed");
      if (asleep && state.tries++ < AUTOMATIC_TRIES) state.timer = window.setTimeout(() => void request(), TRY_AGAIN_AFTER);
    } finally {
      window.clearTimeout(slow);
    }
  }, []);

  const reload = useCallback(() => {
    control.current.tries = 0;
    return request();
  }, [request]);

  useEffect(() => {
    const state = control.current;
    state.closed = false;
    if (enabled) void request();
    return () => { state.closed = true; window.clearTimeout(state.timer); };
  }, [enabled, request]);

  return { phase, error, reload };
}
