"use client";

import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { ArrowUp, Paperclip } from "@phosphor-icons/react";
import type { FollowUpIntent } from "@/lib/api";
import { ACCEPTED_FILE_TYPES } from "@/lib/upload";
import { ModelPicker } from "./ModelPicker";
import { useInspector } from "./SourceInspector";

const INTENTS: { value: FollowUpIntent; label: string; hint: string }[] = [
  { value: "auto", label: "Auto", hint: "Questions are answered. New details are saved to your case. “What if” never changes it." },
  { value: "case_assessment", label: "Ask", hint: "Ask about your case. Nothing in it changes." },
  { value: "add_fact", label: "Add a fact", hint: "Saved to your case as your statement." },
  { value: "correct_fact", label: "Correct a fact", hint: "Replaces an earlier statement. The old one stays in the history." },
  { value: "hypothetical", label: "What if", hint: "Explore a scenario without changing your case." },
];
const MIN_LENGTH = 4;

export type Notice = { kind: "ok" | "error"; text: string } | null;

/** The case's message box. It stays in reach: scrolled out of view, it docks to the bottom of the window. */
export function Composer({ text, onText, intent, onIntent, sending, uploading, notice, onSend, onFiles }: {
  text: string;
  onText: (text: string) => void;
  intent: FollowUpIntent;
  onIntent: (intent: FollowUpIntent) => void;
  sending: boolean;
  uploading: string | null;
  notice: Notice;
  onSend: () => void;
  onFiles: (files: File[]) => void;
}) {
  const { selected } = useInspector();
  const slot = useRef<HTMLDivElement>(null);
  const box = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const [choosing, setChoosing] = useState(false);
  const [docked, setDocked] = useState(false);
  const [height, setHeight] = useState<number>();
  const [frame, setFrame] = useState<{ left: number; width: number }>();
  const ready = !sending && text.trim().length >= MIN_LENGTH;

  // Follow the slot: docked when the box would not be visible in its own place.
  useEffect(() => {
    const element = slot.current;
    if (!element) return;
    const observer = new IntersectionObserver(([entry]) => setDocked(!entry.isIntersecting), { rootMargin: "-40px 0px -40px 0px" });
    observer.observe(element);
    const measure = () => {
      const rect = element.getBoundingClientRect();
      setFrame({ left: rect.left, width: rect.width });
    };
    const resize = new ResizeObserver(measure);
    resize.observe(element);
    resize.observe(document.documentElement);
    return () => { observer.disconnect(); resize.disconnect(); };
  }, []);
  useLayoutEffect(() => {
    if (!docked && box.current) setHeight(box.current.offsetHeight);
  }, [docked, text, notice, intent, choosing]);

  useLayoutEffect(() => {
    const element = input.current;
    if (!element) return;
    element.style.height = "auto";
    element.style.height = `${Math.min(element.scrollHeight, docked ? 120 : 260)}px`;
  }, [text, docked]);

  return (
    <div ref={slot} style={docked ? { height } : undefined} id="composer">
      <div ref={box} data-docked={docked || undefined} style={docked && frame ? { left: frame.left, width: frame.width } : undefined}
        className={docked ? `fixed bottom-0 z-20 bg-gradient-to-t from-shell-bg via-shell-bg to-transparent pb-3 pt-6 ${selected ? "max-xl:hidden" : ""}` : ""}>
        <div className={`rounded-2xl border border-border-default bg-shell-secondary transition-colors focus-within:border-accent-brass ${docked ? "shadow-level-2" : ""}`}>
          <label htmlFor="followup-input" className="sr-only">Message about this case</label>
          <textarea ref={input} id="followup-input" data-testid="followup-input" value={text} rows={docked ? 1 : 2} maxLength={2000} enterKeyHint="send"
            aria-describedby="composer-hint"
            onChange={(e) => onText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key !== "Enter" || e.shiftKey || e.nativeEvent.isComposing) return;
              e.preventDefault();
              if (ready) onSend();
            }}
            placeholder="Ask a follow-up question or provide more information…"
            className="block w-full resize-none bg-transparent px-4 pb-1 pt-3.5 text-[16px] leading-relaxed placeholder:text-text-muted focus:outline-none" />
          <div className="flex flex-wrap items-center gap-2 px-2 pb-2">
            <label title="Attach a document" className={`icon-btn cursor-pointer has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-accent-brass ${uploading ? "pointer-events-none opacity-50" : ""}`}>
              <Paperclip size={19} aria-hidden />
              <input type="file" multiple aria-label="Attach a document" data-testid="composer-upload" accept={ACCEPTED_FILE_TYPES} disabled={!!uploading} className="sr-only"
                onChange={(e) => { const files = Array.from(e.target.files ?? []); e.target.value = ""; if (files.length) onFiles(files); }} />
            </label>
            {!docked && (
              <div role="radiogroup" aria-label="What kind of message is this?" className="flex min-w-0 flex-1 flex-wrap gap-x-1 gap-y-0.5">
                {INTENTS.map((option, i) => (
                  <button key={option.value} type="button" role="radio" aria-checked={intent === option.value} tabIndex={intent === option.value ? 0 : -1} title={option.hint}
                    onClick={() => onIntent(option.value)}
                    onKeyDown={(e) => {
                      const step = e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : e.key === "ArrowLeft" || e.key === "ArrowUp" ? -1 : 0;
                      if (!step) return;
                      e.preventDefault();
                      const next = (i + step + INTENTS.length) % INTENTS.length;
                      onIntent(INTENTS[next].value);
                      (e.currentTarget.parentElement?.children[next] as HTMLElement | undefined)?.focus();
                    }}
                    className={`rounded-full px-2.5 py-1 text-[13px] transition-colors focus-visible-ring ${intent === option.value ? "bg-accent-brass/15 text-accent-brass-light" : "text-text-muted hover:text-text-primary"}`}>{option.label}</button>
                ))}
              </div>
            )}
            {docked && <span className="min-w-0 flex-1 truncate text-[13px] text-text-muted">{intent === "auto" ? "" : INTENTS.find((i) => i.value === intent)?.label}</span>}
            <ModelPicker className={docked ? "" : "max-sm:order-1 max-sm:w-full"} onToggle={setChoosing} />
            <button type="button" onClick={onSend} disabled={!ready} data-testid="followup-send" aria-label={sending ? "Sending" : "Send message"}
              className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-accent-brass text-shell-bg transition-colors hover:bg-accent-brass-light disabled:bg-border-default disabled:text-text-muted focus-visible-ring">
              {sending ? <span className="h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent" aria-hidden /> : <ArrowUp size={18} weight="bold" aria-hidden />}
            </button>
          </div>
        </div>
        <p id="composer-hint" className={docked ? "sr-only" : "mt-2 px-1 text-[13px] text-text-muted"}>{INTENTS.find((i) => i.value === intent)?.hint}</p>
        {uploading && <p role="status" className="mt-1 px-1 text-[13px] text-text-secondary">{uploading}</p>}
        {!uploading && notice && <p role={notice.kind === "error" ? "alert" : "status"} className={`mt-1 px-1 text-[13px] ${notice.kind === "error" ? "text-semantic-danger" : "text-semantic-success"}`}>{notice.text}</p>}
      </div>
    </div>
  );
}
