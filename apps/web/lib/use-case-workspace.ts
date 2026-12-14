"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { errorMessage, followAnalysis, getCase, streamAnalysis } from "@/lib/api";
import type { CaseState, StreamEvent } from "@/lib/api";

export type WorkspaceEvent = StreamEvent;

const TERMINAL = new Set(["analysis_completed", "analysis_failed", "error"]);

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
  const lastSequence = useRef(-1);
  const runId = useRef<string | null>(null);
  const abort = useRef<AbortController | null>(null);
  const mounted = useRef(true);
  const generation = useRef(0);

  /** Show a state the server just returned. Reads that started earlier can no longer replace it. */
  const accept = useCallback((data: CaseState) => {
    generation.current += 1;
    if (mounted.current) setCaseState(data);
  }, []);

  const refresh = useCallback(async () => {
    const started = (generation.current += 1);
    const data = await getCase(caseId);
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
    const latest = await refresh().catch(() => null);
    if (!sawTerminal && latest?.status === "analyzing") {
      // The run is still going but the stream ended: poll briefly, then re-attach.
      window.setTimeout(() => { if (mounted.current) void connect("follow"); }, 2500);
    }
  }, [caseId, onEvent, refresh]);

  useEffect(() => {
    mounted.current = true;
    (async () => {
      try {
        const data = await refresh();
        setLoading(false);
        if (data.status === "draft") void connect("start");
        else if (data.status === "analyzing") void connect("follow");
      } catch (err) {
        if (!mounted.current) return;
        setLoadError(errorMessage(err, "This case could not be loaded. Please refresh the page."));
        setLoading(false);
      }
    })();
    return () => {
      mounted.current = false;
      abort.current?.abort();
    };
  }, [refresh, connect]);

  const runAnalysis = useCallback(async () => {
    lastSequence.current = -1;
    runId.current = null;
    setEvents([]);
    setCaseState((old) => (old ? { ...old, status: "analyzing" } : old));
    await connect("start");
  }, [connect]);

  const analyzing = caseState?.status === "analyzing";
  return { caseState, accept, loading, loadError, events, connected, analyzing, refresh, runAnalysis };
}
