// Asking a free server that may be asleep. No React here, so it can be tested with a fake clock.

/** loading: first answer pending. waking: the free server is probably starting. failed: a refusal, or it never woke. */
export type ServerPhase = "loading" | "waking" | "ready" | "failed";

const SLOW_AFTER = 3_000;
const FIRST_PAUSE = 5_000;
const LONGEST_PAUSE = 15_000;
export const KEEP_TRYING_FOR = 4 * 60_000;

/** How long to wait before the next automatic try: 5 s at first, never more than 15 s. */
export const pauseBefore = (tries: number) => Math.min(FIRST_PAUSE * 1.5 ** tries, LONGEST_PAUSE);

type Options<T> = {
  load: () => Promise<T>;
  onLoaded: (value: T) => void;
  onPhase: (phase: ServerPhase, error?: unknown) => void;
  /** asleep: try again soon. offline: wait for the network. refused: an answer that trying again will not change. */
  reason: (error: unknown) => "asleep" | "offline" | "refused";
};

export function serverWait<T>({ load, onLoaded, onPhase, reason }: Options<T>) {
  let asked = 0, answered = 0, tries = 0, since = 0, sentAt = 0;
  let inFlight = false, stopped = false, unanswered = false, hadTrouble = false;
  let timer: ReturnType<typeof setTimeout> | undefined;

  const request = async () => {
    const mine = ++asked;
    clearTimeout(timer);
    inFlight = unanswered = true;
    sentAt = Date.now();
    const slow = setTimeout(() => { if (!stopped && mine === asked) onPhase("waking"); }, SLOW_AFTER);
    try {
      const value = await load();
      if (stopped || mine < answered) return;
      answered = mine;
      if (mine === asked) inFlight = unanswered = hadTrouble = false;
      onLoaded(value);
      onPhase("ready");
    } catch (error) {
      if (stopped || mine !== asked) return; // a newer request will report
      inFlight = false;
      const why = reason(error);
      unanswered = hadTrouble = why !== "refused";
      const pause = pauseBefore(tries);
      if (why !== "asleep" || Date.now() - since + pause > KEEP_TRYING_FOR) return onPhase("failed", error);
      tries += 1;
      onPhase("waking", error);
      timer = setTimeout(() => void request(), pause);
    } finally {
      clearTimeout(slow);
    }
  };

  /** Ask now, and allow the full time again. */
  const start = () => {
    stopped = false;
    tries = 0;
    since = Date.now();
    if (hadTrouble) onPhase("waking");
    return request();
  };
  return {
    start,
    /** The page is visible again or the network is back. A phone may have dropped the request or paused the timer. */
    nudge: () => {
      if (stopped || !unanswered || (inFlight && Date.now() - sentAt < FIRST_PAUSE)) return;
      void start();
    },
    stop: () => { stopped = true; clearTimeout(timer); },
  };
}
