"use client";

import { useCallback, useEffect, useState } from "react";

const PREFIX = "swaneeti.";

export function readStored<T>(key: string, fallback: T): T {
  try {
    const raw = window.localStorage.getItem(PREFIX + key);
    return raw === null ? fallback : (JSON.parse(raw) as T);
  } catch {
    return fallback;
  }
}

export function writeStored(key: string, value: unknown) {
  try {
    if (value === null || value === "" || value === undefined) window.localStorage.removeItem(PREFIX + key);
    else window.localStorage.setItem(PREFIX + key, JSON.stringify(value));
  } catch {
    // Storage can be full or disabled; the page still works without it.
  }
}

/** Remove everything this browser saved for one account, or for one of its cases. */
export function clearStored(scope: string) {
  try {
    for (const key of Object.keys(window.localStorage)) if (key.startsWith(PREFIX + scope)) window.localStorage.removeItem(key);
  } catch {
    // Nothing to clear when storage is disabled.
  }
}

/** State kept in this browser. Reads after mount so server and client markup agree. */
export function useStored<T>(key: string, initial: T): [T, (next: T | ((old: T) => T)) => void, boolean] {
  const [slot, setSlot] = useState<{ key: string; value: T; ready: boolean }>({ key, value: initial, ready: false });
  // eslint-disable-next-line react-hooks/exhaustive-deps -- `initial` is only a default
  useEffect(() => setSlot({ key, value: readStored(key, initial), ready: true }), [key]);
  const update = useCallback((next: T | ((old: T) => T)) => {
    setSlot((old) => {
      const current = old.key === key && old.ready ? old.value : readStored(key, initial);
      const value = typeof next === "function" ? (next as (old: T) => T)(current) : next;
      writeStored(key, value);
      return { key, value, ready: true };
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `initial` is only a default
  }, [key]);
  return [slot.key === key ? slot.value : initial, update, slot.ready && slot.key === key];
}
