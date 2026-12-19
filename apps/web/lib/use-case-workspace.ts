"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, errorMessage, followAnalysis, getCase, streamAnalysis } from "@/lib/api";
import type { CaseState, StreamEvent } from "@/lib/api";

export type WorkspaceEvent = StreamEvent;
export type WorkspaceConnection = "idle" | "starting" | "connecting" | "live" | "recovering" | "offline" | "paused";

const TERMINAL = new Set(["analysis_completed", "analysis_failed", "error"]);
const CHECKPOINTS = new Set(["case_intake", "reasoning_graph"]);
const REQUEST_TIMEOUT = 20_000;
const STREAM_TIMEOUT = 35_000; // The server sends a keep-alive every 15 seconds.
const RECOVERY_WINDOW = 120_000;
const HISTORY_LIMIT = 400;

const startKey = (caseId: string) => `swa-neeti.started.${caseId}`;
const draftAttemptKey = (caseId: string) => `swa-neeti.draft-start-attempt.${caseId}`;

/** Keep the click time when the new case opens after uploads and navigation. */
export function markAnalysisStarted(caseId: string, at: number) {
  try { window.sessionStorage.setItem(startKey(caseId), String(at)); } catch { /* storage unavailable */ }
}

export function analysisStartedAt(caseId: string): number | null {
  try {
    const value = Number(window.sessionStorage.getItem(startKey(caseId)));
    return value && Date.now() - value < 10 * 60_000 ? value : null;
  } catch { return null; }
}

function clearAnalysisStarted(caseId: string) {
  try { window.sessionStorage.removeItem(startKey(caseId)); } catch { /* storage unavailable */ }
}

function isPermanent(error: unknown) {
  return error instanceof ApiError && error.status >= 400 && error.status < 500 &&
    ![408, 409, 425, 429].includes(error.status);
}

type WorkspaceActions = {
  accept: (data: CaseState) => void;
  refresh: () => Promise<CaseState>;
  check: () => void;
  start: () => void;
};

/** Owns one stream and one recovery loop for the open case. */
export function useCaseWorkspace(caseId: string, wantsOwnKey: () => boolean) {
  const [caseState, setCaseState] = useState<CaseState | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [startError, setStartError] = useState<string | null>(null);
  const [events, setEvents] = useState<WorkspaceEvent[]>([]);
  const [connection, setConnection] = useState<WorkspaceConnection>("idle");
  const [since, setSince] = useState<number | null>(null);
  const actions = useRef<WorkspaceActions | null>(null);

  useEffect(() => {
    const lifetime = new AbortController();
    let latest: CaseState | null = null;
    let runId: string | null = null;
    let lastSequence = -1;
    let readVersion = 0;
    let appliedVersion = 0;
    let stream: AbortController | null = null;
    let timer: number | undefined;
    let busy = false;
    let watching = true;
    let denied = false;
    let retries = 0;
    let recoveryDeadline = 0;
    let retryAfter = 0;
    let lastActivity = Date.now();
    let mayStartDraft = true;
    try { mayStartDraft = !window.sessionStorage.getItem(draftAttemptKey(caseId)); } catch { /* storage unavailable */ }

    function selectRun(id: string | null) {
      if (id === runId) return;
      runId = id;
      lastSequence = -1;
      setEvents([]);
    }

    function apply(data: CaseState, version: number) {
      if (lifetime.signal.aborted || denied || version < appliedVersion) return;
      if (latest && data.case_revision < latest.case_revision) return;
      const previous = latest?.run;
      const next = data.run;
      if (previous && next && previous.run_id !== next.run_id && previous.started_at && next.started_at &&
        Date.parse(next.started_at) < Date.parse(previous.started_at)) return;
      if (previous && next && previous.run_id === next.run_id && previous.status !== "RUNNING" && next.status === "RUNNING") return;
      appliedVersion = version;
      latest = data;
      setCaseState(data);
      setLoading(false);
      setLoadError(null);
    }

    async function read(signal: AbortSignal = lifetime.signal) {
      const version = ++readVersion;
      const deadline = AbortSignal.any([signal, AbortSignal.timeout(REQUEST_TIMEOUT)]);
      const data = await getCase(caseId, deadline);
      deadline.throwIfAborted();
      apply(data, version);
      return latest ?? data;
    }

    function observeError(error: unknown) {
      if (error instanceof ApiError && error.retryAfterMs !== undefined) {
        retryAfter = Math.max(retryAfter, Date.now() + error.retryAfterMs);
      }
    }

    function deny(error: unknown) {
      watching = false;
      denied = true;
      setCaseState(null);
      setEvents([]);
      setLoading(false);
      setLoadError(errorMessage(error, "This case could not be opened."));
      setConnection("idle");
    }

    function schedule(delay: number) {
      window.clearTimeout(timer);
      if (lifetime.signal.aborted || !watching) return;
      if (!navigator.onLine) {
        setLoading(false);
        setConnection("offline");
        return;
      }
      const now = Date.now();
      const wait = Math.max(delay, retryAfter - now);
      recoveryDeadline ||= now + RECOVERY_WINDOW;
      if (now + wait > recoveryDeadline) {
        setConnection("paused");
        return;
      }
      setConnection("recovering");
      timer = window.setTimeout(() => void cycle(), wait);
    }

    function backoff() {
      const ceiling = Math.min(15_000, 1_000 * 2 ** Math.min(retries++, 4));
      return ceiling * (0.5 + Math.random() * 0.5);
    }

    async function subscribe(mode: "start" | "follow") {
      const controller = new AbortController();
      stream = controller;
      lastActivity = Date.now();
      const previousRun = latest?.run?.run_id;
      let expected = mode === "follow" ? runId : null;
      let streamTimer: number | undefined;
      let checkpointTimer: number | undefined;
      let checkpointPending = false;
      let checkpointQueued = false;
      let terminal = false;

      function resetStreamTimer() {
        window.clearTimeout(streamTimer);
        streamTimer = window.setTimeout(() => controller.abort(), STREAM_TIMEOUT);
      }

      function checkpoint() {
        checkpointQueued = true;
        if (checkpointTimer !== undefined || checkpointPending) return;
        checkpointTimer = window.setTimeout(async () => {
          checkpointTimer = undefined;
          if (controller.signal.aborted || lifetime.signal.aborted) return;
          checkpointQueued = false;
          checkpointPending = true;
          try {
            const data = await read(controller.signal);
            const reported = data.run?.run_id;
            if (expected && reported && (reported === expected ? data.status !== "analyzing" : reported !== previousRun)) controller.abort();
          } catch (error) {
            observeError(error);
            if (isPermanent(error)) {
              deny(error);
              controller.abort();
            }
          } finally {
            checkpointPending = false;
            if (checkpointQueued && !controller.signal.aborted) checkpoint();
          }
        }, 250);
      }

      setConnection(mode === "start" ? "starting" : "connecting");
      resetStreamTimer();
      try {
        const onEvent = (event: WorkspaceEvent) => {
          if (controller.signal.aborted || lifetime.signal.aborted) return;
          const id = event.metadata?.run_id;
          if (typeof id === "string") {
            const reported = latest?.run?.run_id;
            if ((expected && id !== expected) || (reported && reported !== previousRun && id !== reported)) {
              controller.abort(); // Status must identify the run before we accept a different history.
              return;
            }
            expected = id;
            selectRun(id);
          }
          if (typeof event.sequence === "number") {
            if (event.sequence <= lastSequence) return;
            lastSequence = event.sequence;
          }
          retries = 0;
          recoveryDeadline = 0;
          setEvents((old) => [...old.slice(1 - HISTORY_LIMIT), event]);
          if (TERMINAL.has(event.type)) {
            terminal = true;
            controller.abort();
          } else if (event.type === "run_started" || event.type === "issue_spotting_completed" ||
            (event.type === "stage_status" && event.metadata?.stage_status !== "running" && CHECKPOINTS.has(event.stage))) {
            checkpoint();
          }
        };
        const options = {
          after: mode === "start" ? -1 : lastSequence,
          signal: controller.signal,
          onActivity: () => {
            if (controller.signal.aborted || lifetime.signal.aborted) return;
            if (Date.now() - lastActivity >= 5_000) {
              retries = 0;
              recoveryDeadline = 0;
            }
            lastActivity = Date.now();
            setConnection("live");
            resetStreamTimer();
          },
        };
        if (mode === "start") {
          const idempotencyKey = `analysis-start:${caseId}:${latest?.run?.run_id ?? "first"}:${latest?.case_revision ?? 1}`;
          await streamAnalysis(caseId, onEvent, { ...options, idempotencyKey, useOwnKey: wantsOwnKey() });
        } else {
          await followAnalysis(caseId, onEvent, options);
        }
      } catch (error) {
        if (!controller.signal.aborted) throw error;
      } finally {
        controller.abort();
        window.clearTimeout(streamTimer);
        window.clearTimeout(checkpointTimer);
        stream = null;
      }
      if (mode === "start" && !expected && !terminal && !lifetime.signal.aborted) {
        setStartError("The start request could not be confirmed. Check the case status before trying again.");
      }
      return terminal;
    }

    async function cycle(explicitStart = false) {
      if (busy || denied || lifetime.signal.aborted) return;
      if (!navigator.onLine || Date.now() < retryAfter) {
        schedule(0);
        return;
      }
      busy = true;
      window.clearTimeout(timer);
      let starting = explicitStart;
      try {
        if (!starting) {
          const data = await read();
          if (data.status === "draft" && mayStartDraft) starting = true;
          else if (data.status === "analyzing") {
            selectRun(data.run?.run_id ?? null);
            setSince(analysisStartedAt(caseId));
            setStartError(null);
          } else {
            watching = false;
            selectRun(data.run?.run_id ?? null);
            clearAnalysisStarted(caseId);
            setConnection("idle");
            return;
          }
        }

        if (starting) {
          if (latest?.status === "draft") {
            mayStartDraft = false;
            // A lost POST can still have started a run. Reloads have to check its state first.
            try { window.sessionStorage.setItem(draftAttemptKey(caseId), "1"); } catch { /* storage unavailable */ }
          }
          const started = explicitStart ? Date.now() : (analysisStartedAt(caseId) ?? Date.now());
          markAnalysisStarted(caseId, started);
          setSince(started);
          setStartError(null);
        }
        const terminal = await subscribe(starting ? "start" : "follow");
        // Even a clean terminal SSE needs a successful authoritative status read.
        schedule(terminal ? 0 : backoff());
      } catch (error) {
        if (lifetime.signal.aborted) return;
        if (!starting && !latest && !analysisStartedAt(caseId)) mayStartDraft = false;
        observeError(error);
        if (isPermanent(error)) {
          deny(error);
          return;
        }
        if (starting) setStartError(errorMessage(error, "The start request could not be confirmed. Check the case status before trying again."));
        setLoading(false);
        setLoadError("The case status could not be checked. Check your connection and try again.");
        schedule(backoff());
      } finally {
        busy = false;
      }
    }

    function check() {
      if (denied || lifetime.signal.aborted) return;
      if (busy) {
        if (stream && Date.now() - lastActivity >= STREAM_TIMEOUT) stream.abort();
        return;
      }
      watching = true;
      retries = 0;
      recoveryDeadline = 0;
      void cycle();
    }

    function online() { if (watching) check(); }
    function offline() {
      if (!watching) return;
      stream?.abort();
      window.clearTimeout(timer);
      setConnection("offline");
    }
    function visible() { if (document.visibilityState === "visible" && watching) check(); }

    actions.current = {
      accept: (data) => apply(data, ++readVersion),
      refresh: read,
      check,
      start: () => {
        if (busy || denied || latest?.status === "analyzing" || lifetime.signal.aborted) return;
        if (Date.now() < retryAfter || !navigator.onLine) {
          setStartError("Research cannot start yet. Check the connection and try again when the service is available.");
          return;
        }
        watching = true;
        retries = 0;
        recoveryDeadline = 0;
        void cycle(true);
      },
    };
    window.addEventListener("online", online);
    window.addEventListener("offline", offline);
    window.addEventListener("pageshow", online);
    document.addEventListener("visibilitychange", visible);
    void cycle();
    return () => {
      lifetime.abort();
      stream?.abort();
      window.clearTimeout(timer);
      window.removeEventListener("online", online);
      window.removeEventListener("offline", offline);
      window.removeEventListener("pageshow", online);
      document.removeEventListener("visibilitychange", visible);
      actions.current = null;
    };
  }, [caseId, wantsOwnKey]);

  const accept = useCallback((data: CaseState) => actions.current?.accept(data), []);
  const refresh = useCallback(() => actions.current?.refresh() ?? Promise.reject(new Error("The case workspace was closed.")), []);
  const checkConnection = useCallback(() => actions.current?.check(), []);
  const runAnalysis = useCallback(() => actions.current?.start(), []);
  return { caseState, loading, loadError, startError, events, connection, since, accept, refresh, checkConnection, runAnalysis };
}
