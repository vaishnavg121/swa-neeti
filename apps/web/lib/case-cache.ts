"use client";

import { getCase } from "@/lib/api";
import type { CaseState } from "@/lib/api";

/**
 * The last state seen of each case opened in this tab, so going back to a case shows it at
 * once while the server is asked for the current one. It lives in memory only: a reload or
 * signing out starts empty.
 */
const states = new Map<string, CaseState>();
const pending = new Map<string, Promise<CaseState>>();

export const cachedCase = (caseId: string) => states.get(caseId) ?? null;

export function rememberCase(caseId: string, state: CaseState) {
  states.set(caseId, state);
}

export function forgetCase(caseId: string) {
  states.delete(caseId);
  pending.delete(caseId);
}

/** Fetch a case. Two calls for the same case at the same time share one request. */
export function loadCase(caseId: string): Promise<CaseState> {
  const running = pending.get(caseId);
  if (running) return running;
  const request = getCase(caseId)
    .then((state) => { if (pending.get(caseId) === request) rememberCase(caseId, state); return state; })
    .finally(() => { if (pending.get(caseId) === request) pending.delete(caseId); });
  pending.set(caseId, request);
  return request;
}

/** Start loading a case the person is about to open (pointer over its link, or focus). */
export function prefetchCase(caseId: string) {
  if (states.has(caseId) || pending.has(caseId)) return;
  void loadCase(caseId).catch(() => null);
}
