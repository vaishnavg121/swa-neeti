"use client";

/** Why the wait is long, and a way to ask again. */
export function Waking({ onRetry, className = "" }: { onRetry: () => void; className?: string }) {
  return (
    <p role="status" data-testid="server-waking" className={`text-[13px] leading-relaxed text-text-muted ${className}`}>
      Waking the server… this can take up to a minute on the free plan. <button type="button" className="btn-text" onClick={onRetry}>Retry</button>
    </p>
  );
}

/** Saved content is on screen and the server has not answered yet. */
export function Updating({ className = "" }: { className?: string }) {
  return <span role="status" data-testid="updating" className={`text-[12px] font-normal text-text-muted ${className}`}>Updating…</span>;
}
