"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, errorMessage, followAnalysis, getCase, streamAnalysis } from "@/lib/api";
import { cachedCase, forgetCase, loadCase, rememberCase } from "@/lib/case-cache";
import type { CaseState, StreamEvent } from "@/lib/api";

export type WorkspaceEvent = StreamEvent;

const TERMINAL = new Set(["analysis_completed", "analysis_failed", "error"]);

/** When the person pressed send for a new case, kept for the page that shows its progress. */
const startKey = (caseId: string) => `swa-neeti.started.${caseId}`;
export function markAnalysisStarted(caseId: string, at: number) {
  try { window.sessionStorage.setItem(startKey(caseId), String(at)); } catch { /* storage unavailable */ }
}
export function analysisStartedAt(caseId: string): number | null {
  try {
    const value = Number(window.sessionStorage.getItem(startKey(caseId)));
    // Only a recent press counts; an old value must not inflate the timer of a later run.
    return value && Date.now() - value < 10 * 60_000 ? value : null;
  } catch { return null; }
}
function clearAnalysisStarted(caseId: string) {
  try { window.sessionStorage.removeItem(startKey(caseId)); } catch { /* storage unavailable */ }
}

/**
 * Owns the case state and the live connection to its analysis run.
 *
 * The analysis runs on the server independently of this page. The hook starts it for a
 * new case, re-attaches after a refresh, falls back to polling if the stream drops, and
 * always takes the final status from the server rather than from the stream.
 */
export function useCaseWorkspace(caseId: string) {
  const [caseState, setCaseState] = useState<CaseState | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [events, setEvents] = useState<WorkspaceEvent[]>([]);
  const [connected, setConnected] = useState(false);
  const [since, setSince] = useState<number | null>(null);
  const lastSequence = useRef(-1);
  const runId = useRef<string | null>(null);
  const abort = useRef<AbortController | null>(null);
  const mounted = useRef(true);
  const generation = useRef(0);

  /** Show a state the server just returned. Reads that started earlier can no longer replace it. */
  const accept = useCallback((data: CaseState) => {
    generation.current += 1;
    rememberCase(caseId, data);
    if (mounted.current) setCaseState(data);
  }, [caseId]);

  /** Read the case from the server. `shared` lets the first read reuse a prefetch already under way. */
  const refresh = useCallback(async (shared = false) => {
    const started = (generation.current += 1);
    const data = shared === true ? await loadCase(caseId) : await getCase(caseId);
    rememberCase(caseId, data);
    if (mounted.current && started === generation.current) setCaseState(data);
    return data;
  }, [caseId]);

  const onEvent = useCallback((event: WorkspaceEvent) => {
    const eventRun = (event.metadata?.run_id as string | undefined) ?? null;
    if (eventRun && runId.current && eventRun !== runId.current) {
      // A new run started: its sequence numbers start again from zero.
      lastSequence.current = -1;
      setEvents([]);
    }
    if (eventRun) runId.current = eventRun;
    if (typeof event.sequence === "number") {
      if (event.sequence <= lastSequence.current) return;
      lastSequence.current = event.sequence;
    }
    setEvents((old) => [...old, event]);
  }, []);

  const connect = useCallback(async (mode: "start" | "follow") => {
    abort.current?.abort();
    const controller = new AbortController();
    abort.current = controller;
    setConnected(true);
    let sawTerminal = false;
    const handler = (event: WorkspaceEvent) => {
      if (TERMINAL.has(event.type)) sawTerminal = true;
      else setCaseState((old) => (old && old.status !== "analyzing" ? { ...old, status: "analyzing" } : old));
      // Each finished stage saves what it validated, so the page can show it while research continues.
      if (event.type === "run_started" || (event.type === "stage_status" && event.metadata?.stage_status !== "running")) void refresh().catch(() => null);
      onEvent(event);
    };
    try {
      if (mode === "start") await streamAnalysis(caseId, handler, { after: lastSequence.current, signal: controller.signal });
      else await followAnalysis(caseId, handler, { after: lastSequence.current, signal: controller.signal });
    } catch {
      // Network drop or abort: fall through to the status check below.
    } finally {
      if (abort.current === controller) setConnected(false);
    }
    if (controller.signal.aborted || !mounted.current) return;
    // The stream ends when the run ends, but also when the server restarts. Keep asking for the
    // case until the server answers, so the page never stays on "reconnecting" for good.
    let latest: CaseState | null = null;
    for (let attempt = 0, wait = 2000; attempt < 40; attempt += 1, wait = Math.min(wait * 2, 15_000)) {
      latest = await refresh().catch(() => null);
      if (latest || controller.signal.aborted || !mounted.current || abort.current !== controller) break;
      await new Promise((resolve) => window.setTimeout(resolve, wait));
    }
    if (!latest || controller.signal.aborted || !mounted.current || abort.current !== controller) return;
    if (!sawTerminal && latest?.status === "analyzing") {
      // The run is still going but the stream ended: poll briefly, then re-attach.
      window.setTimeout(() => { if (mounted.current) void connect("follow"); }, 2500);
    }
  }, [caseId, onEvent, refresh]);

  useEffect(() => {
    mounted.current = true;
    // A finished case seen earlier in this tab shows at once; the server's copy replaces it.
    const cached = cachedCase(caseId);
    const seen = !!cached && cached.status !== "draft" && cached.status !== "analyzing";
    if (cached && seen) {
      setCaseState(cached);
      setLoading(false);
    }
    (async () => {
      try {
        const data = await refresh(true);
        if (data.status === "draft") {
          // Show the research steps at once instead of waiting for the server's first event.
          setSince(analysisStartedAt(caseId) ?? Date.now());
          setCaseState((old) => (old ? { ...old, status: "analyzing" } : old));
          setLoading(false);
          void connect("start");
        } else {
          setLoading(false);
          if (data.status === "analyzing") { setSince(analysisStartedAt(caseId)); void connect("follow"); }
          else clearAnalysisStarted(caseId);
        }
      } catch (err) {
        if (!mounted.current) return;
        const gone = err instanceof ApiError && err.status === 404;
        if (gone) forgetCase(caseId);
        // A network hiccup leaves the copy already on screen; a deleted case does not stay.
        if (seen && !gone) return;
        setCaseState(null);
        setLoadError(errorMessage(err, "This case could not be loaded. Please refresh the page."));
        setLoading(false);
      }
    })();
    return () => {
      mounted.current = false;
      abort.current?.abort();
    };
  }, [caseId, refresh, connect]);

  const runAnalysis = useCallback(async () => {
    setSince(Date.now());
    lastSequence.current = -1;
    runId.current = null;
    setEvents([]);
    setCaseState((old) => (old ? { ...old, status: "analyzing" } : old));
    await connect("start");
  }, [connect]);

  const analyzing = caseState?.status === "analyzing";
  const status = caseState?.status;
  useEffect(() => { if (status && status !== "draft" && status !== "analyzing") clearAnalysisStarted(caseId); }, [caseId, status]);
  return { caseState, accept, loading, loadError, events, connected, analyzing, since, refresh, runAnalysis };
}
