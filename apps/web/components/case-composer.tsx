"use client";

import { useRef, useState, useCallback, FormEvent, ChangeEvent } from "react";
import { Paperclip, X } from "@phosphor-icons/react";

const accepted = ".pdf,.txt,.md,text/plain,text/markdown,application/pdf";

type QuickReplyOption = {
  label: string;
  value: string;
  icon?: React.ReactNode;
};

type ActiveQuestion = {
  id: string;
  question: string;
  reason: string;
  materiality: "low" | "medium" | "high";
  quickReplies?: QuickReplyOption[];
};

type Props = {
  caseId: string | null;
  loading: boolean;
  activeQuestion: ActiveQuestion | null;
  onSubmit: (text: string, questionId?: string, files?: File[]) => void;
  onClearActiveQuestion: () => void;
  placeholder?: string;
};

export function CaseComposer({
  caseId,
  loading,
  activeQuestion,
  onSubmit,
  onClearActiveQuestion,
  placeholder = "Add a fact, answer a question, or ask a follow-up…",
}: Props) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [text, setText] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [dragging, setDragging] = useState(false);

  const handleSubmit = useCallback(
    (e: FormEvent<HTMLFormElement>) => {
      e.preventDefault();
      const trimmed = text.trim();
      if (!trimmed && files.length === 0) return;
      onSubmit(trimmed, activeQuestion?.id, files.length > 0 ? files : undefined);
      setText("");
      setFiles([]);
      if (activeQuestion) onClearActiveQuestion();
    },
    [text, files, activeQuestion, onSubmit, onClearActiveQuestion]
  );

  const handleFileSelect = useCallback(
    (e: ChangeEvent<HTMLInputElement>) => {
      const selected = Array.from(e.target.files ?? []);
      if (selected.length > 0) {
        setFiles((prev) => [...prev, ...selected]);
      }
      if (e.target) e.target.value = "";
    },
    []
  );

  const handleDragEnter = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setDragging(true);
  }, []);

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
  }, []);

  const handleDragLeave = useCallback(() => {
    setDragging(false);
  }, []);

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setDragging(false);
      const dropped = Array.from(e.dataTransfer.files);
      if (dropped.length > 0) {
        setFiles((prev) => [...prev, ...dropped]);
      }
    },
    []
  );

  const removeFile = useCallback((index: number) => {
    setFiles((prev) => prev.filter((_, i) => i !== index));
  }, []);

  const handleQuickReply = useCallback(
    (value: string) => {
      onSubmit(value, activeQuestion?.id);
      if (activeQuestion) onClearActiveQuestion();
    },
    [activeQuestion, onSubmit, onClearActiveQuestion]
  );

  if (!caseId) {
    return (
      <section className="rounded-2xl border border-slate-800 bg-slate-950/50 p-5 shadow-2xl shadow-black/10" aria-labelledby="composer-heading">
        <div className="mb-5">
          <p id="composer-heading" className="text-xs font-semibold uppercase tracking-[0.18em] text-sky-300">
            New case
          </p>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight text-white">Describe what happened</h1>
          <p className="mt-2 max-w-xl text-sm leading-6 text-slate-400">
            Include who was involved, when it occurred, evidence you have, and what you want to understand.
          </p>
        </div>
        <form onSubmit={handleSubmit}>
          <div className="relative">
            <textarea
              ref={textareaRef}
              name="intake"
              value={text}
              onChange={(e) => setText(e.target.value)}
              required
              minLength={20}
              aria-label="Case description"
              className="h-52 w-full resize-y rounded-xl border border-slate-700 bg-slate-900/80 p-4 text-[15px] leading-6 text-slate-100 outline-none transition placeholder:text-slate-500 focus:border-sky-500 focus:ring-2 focus:ring-sky-500/20"
              placeholder="Describe what happened, who was involved, when it occurred, what evidence you have, and what you want to understand."
              disabled={loading}
            />
            <div
              onDragEnter={handleDragEnter}
              onDragOver={handleDragOver}
              onDragLeave={handleDragLeave}
              onDrop={handleDrop}
              className={`absolute inset-0 rounded-xl border-2 border-dashed transition pointer-events-none ${dragging ? "border-emerald-400 bg-emerald-950/20" : "border-transparent"}`}
              aria-hidden="true"
            />
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-base border border-slate-700 bg-slate-900/50 text-sm font-medium text-slate-300 hover:border-emerald-400 hover:bg-emerald-950/20 hover:text-emerald-300 transition disabled:opacity-50"
              disabled={loading}
              aria-label="Attach files"
            >
<Paperclip className="h-4 w-4" />
              <span>Attach</span>
            </button>
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept={accepted}
              className="hidden"
              onChange={handleFileSelect}
              disabled={loading}
            />
            {files.length > 0 && (
              <div className="flex items-center gap-1.5 flex-wrap">
                {files.map((file, index) => (
                  <span key={index} className="inline-flex items-center gap-1 px-2 py-0.5 rounded-base bg-slate-800 border border-slate-700 text-xs text-slate-300">
                    {file.name}
                    <button
                      type="button"
                      onClick={() => removeFile(index)}
                      className="ml-1 p-0.5 hover:text-rose-300 transition"
                      aria-label={`Remove ${file.name}`}
                    >
                      <X className="h-3 w-3" />
                    </button>
                  </span>
                ))}
              </div>
            )}
          </div>
          <div className="mt-4 flex items-center justify-between gap-4">
            <p className="text-xs text-slate-500">Legal information support — not a substitute for a qualified lawyer.</p>
            <button
              type="submit"
              disabled={loading || (!text.trim() && files.length === 0)}
              className="rounded-lg bg-sky-400 px-4 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-sky-300 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {loading ? "Starting analysis…" : "Start initial analysis"}
            </button>
          </div>
        </form>
      </section>
    );
  }

  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-950/50 p-5" aria-labelledby="composer-heading">
      {activeQuestion && (
        <div className="mb-4 p-3 rounded-xl border border-amber-900/50 bg-amber-950/15">
          <div className="flex items-start justify-between gap-3">
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2 mb-1">
                <span className="text-xs font-semibold uppercase tracking-[0.18em] text-amber-300">Clarification needed</span>
                <span className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${
                  activeQuestion.materiality === "high"
                    ? "border-rose-900/60 bg-rose-950/20 text-rose-300"
                    : activeQuestion.materiality === "medium"
                    ? "border-amber-700/60 bg-amber-950/20 text-amber-300"
                    : "border-slate-700 bg-slate-800 text-slate-400"
                }`}>
                  {activeQuestion.materiality}
                </span>
              </div>
              <p className="text-sm font-medium text-amber-100">{activeQuestion.question}</p>
              <p className="mt-1 text-xs text-slate-400">Why it matters: {activeQuestion.reason}</p>
            </div>
            <button
              onClick={onClearActiveQuestion}
              className="flex-shrink-0 p-1.5 rounded-base hover:bg-slate-800 transition text-slate-500"
              aria-label="Dismiss question"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
          {activeQuestion.quickReplies && activeQuestion.quickReplies.length > 0 && (
            <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label="Quick replies">
              {activeQuestion.quickReplies.map((option, index) => (
                <button
                  key={`${option.value}-${index}`}
                  type="button"
                  onClick={() => handleQuickReply(option.value)}
                  disabled={loading}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-base border border-slate-700 bg-slate-900/50 text-sm font-medium text-slate-300 hover:border-sky-400 hover:bg-sky-950/20 hover:text-sky-300 transition disabled:opacity-50"
                >
                  {option.icon && <span className="flex-shrink-0" aria-hidden="true">{option.icon}</span>}
                  {option.label}
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      <form onSubmit={handleSubmit}>
        <div className="relative">
          <textarea
            ref={textareaRef}
            value={text}
            onChange={(e) => setText(e.target.value)}
            aria-label={placeholder}
            className="h-28 w-full resize-y rounded-xl border border-slate-700 bg-slate-900/80 p-4 text-sm leading-6 text-slate-100 outline-none transition placeholder:text-slate-500 focus:border-sky-500 focus:ring-2 focus:ring-sky-500/20 disabled:opacity-50"
            placeholder={placeholder}
            disabled={loading}
            rows={3}
          />
          <div
            onDragEnter={handleDragEnter}
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onDrop={handleDrop}
            className={`absolute inset-0 rounded-xl border-2 border-dashed transition pointer-events-none ${dragging ? "border-emerald-400 bg-emerald-950/20" : "border-transparent"}`}
            aria-hidden="true"
          />
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-base border border-slate-700 bg-slate-900/50 text-sm font-medium text-slate-300 hover:border-emerald-400 hover:bg-emerald-950/20 hover:text-emerald-300 transition disabled:opacity-50"
            disabled={loading}
            aria-label="Attach files"
          >
            <Paperclip className="h-4 w-4" />
            <span>Attach</span>
          </button>
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept={accepted}
            className="hidden"
            onChange={handleFileSelect}
            disabled={loading}
          />
          {files.length > 0 && (
            <div className="flex items-center gap-1.5 flex-wrap">
              {files.map((file, index) => (
                <span key={index} className="inline-flex items-center gap-1 px-2 py-0.5 rounded-base bg-slate-800 border border-slate-700 text-xs text-slate-300">
                  {file.name}
                  <button
                    type="button"
                    onClick={() => removeFile(index)}
                    className="ml-1 p-0.5 hover:text-rose-300 transition"
                    aria-label={`Remove ${file.name}`}
                  >
                    <X className="h-3 w-3" />
                  </button>
                </span>
              ))}
            </div>
          )}
        </div>
        <div className="mt-4 flex items-center justify-between gap-4">
          <p className="text-xs text-slate-500">Legal information support — not a substitute for a qualified lawyer.</p>
          <button
            type="submit"
            disabled={loading || (!text.trim() && files.length === 0)}
            className="rounded-lg bg-sky-400 px-4 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-sky-300 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {loading ? "Sending…" : "Send"}
          </button>
        </div>
      </form>
    </section>
  );
}