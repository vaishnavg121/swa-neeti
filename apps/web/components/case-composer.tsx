"use client";

import { useRef, useState, useCallback, FormEvent, ChangeEvent } from "react";
import { Paperclip, X, Question, Plus, PencilSimple, Lightbulb } from "@phosphor-icons/react";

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

type Intent = "ask_question" | "add_fact" | "correct_fact" | "hypothetical";

const INTENTS: { id: Intent; label: string; icon: React.ElementType; prefix: string; placeholder: string }[] = [
  { id: "add_fact", label: "Add Fact", icon: Plus, prefix: "[ADD FACT] ", placeholder: "Add a new fact to the case..." },
  { id: "ask_question", label: "Ask Question", icon: Question, prefix: "[QUESTION] ", placeholder: "Ask a question about the analysis..." },
  { id: "correct_fact", label: "Correct Fact", icon: PencilSimple, prefix: "[CORRECTION] ", placeholder: "Correct an existing fact..." },
  { id: "hypothetical", label: "Hypothetical", icon: Lightbulb, prefix: "[HYPOTHETICAL] What changes if ", placeholder: "What changes if..." },
];

type Props = {
  caseId: string | null;
  loading: boolean;
  activeQuestion: ActiveQuestion | null;
  onSubmit: (text: string, questionId?: string, intent?: string, files?: File[], idempotencyKey?: string) => void;
  onClearActiveQuestion: () => void;
  placeholder?: string;
};

export function CaseComposer({
  caseId,
  loading,
  activeQuestion,
  onSubmit,
  onClearActiveQuestion,
  placeholder,
}: Props) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const idempotencyKeyRef = useRef<string | null>(null);

  const [text, setText] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [dragging, setDragging] = useState(false);
  const [intent, setIntent] = useState<Intent>("add_fact");

  const handleSubmit = useCallback(
    (e: FormEvent<HTMLFormElement>) => {
      e.preventDefault();
      const trimmed = text.trim();
      if (!trimmed && files.length === 0) return;
      
      if (!idempotencyKeyRef.current) {
        idempotencyKeyRef.current = crypto.randomUUID();
      }

      const filesToSubmit = files.length > 0 ? files : undefined;
      onSubmit(trimmed, activeQuestion?.id, activeQuestion ? undefined : intent, filesToSubmit, idempotencyKeyRef.current);
      
      setText("");
      setFiles([]);
      idempotencyKeyRef.current = null;
      if (activeQuestion) onClearActiveQuestion();
    },
    [text, files, activeQuestion, onSubmit, onClearActiveQuestion, intent]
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
      <section className="rounded-xl border border-border-default bg-surface-base p-6 shadow-[0_20px_50px_rgba(0,0,0,0.5)]" aria-labelledby="composer-heading">
        <div className="mb-5">
          <p id="composer-heading" className="text-xs font-semibold uppercase tracking-[0.18em] text-accent-brass">
            New case
          </p>
          <h1 className="mt-2 text-2xl font-display font-semibold tracking-tight text-text-primary">Describe what happened</h1>
          <p className="mt-2 max-w-xl text-sm leading-6 text-text-secondary">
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
              className="h-52 w-full resize-y rounded-lg border border-border-default bg-surface-raised p-4 text-base leading-6 text-text-primary outline-none transition placeholder:text-text-muted focus:border-accent-brass focus:ring-2 focus:ring-accent-brass/20 disabled:opacity-50"
              placeholder="Describe what happened, who was involved, when it occurred, what evidence you have, and what you want to understand."
              disabled={loading}
            />
            <div
              onDragEnter={handleDragEnter}
              onDragOver={handleDragOver}
              onDragLeave={handleDragLeave}
              onDrop={handleDrop}
              className={`absolute inset-0 rounded-lg border-2 border-dashed transition pointer-events-none ${dragging ? "border-accent-brass/50 bg-accent-brass/5" : "border-transparent"}`}
              aria-hidden="true"
            />
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-base border border-border-subtle bg-surface-raised text-sm font-medium text-text-secondary hover:border-accent-brass/50 hover:bg-accent-brass/5 hover:text-accent-brass transition disabled:opacity-50"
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
                  <span key={index} className="inline-flex items-center gap-1 px-2 py-0.5 rounded-base bg-surface-raised border border-border-subtle text-xs text-text-secondary">
                    {file.name}
                    <button
                      type="button"
                      onClick={() => removeFile(index)}
                      className="ml-1 p-0.5 hover:text-semantic-error transition"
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
            <p className="text-xs text-text-muted">Legal information support — not a substitute for a qualified lawyer.</p>
            <button
              type="submit"
              disabled={loading || (!text.trim() && files.length === 0)}
              className="rounded-base bg-accent-brass px-5 py-2.5 text-sm font-semibold text-shell-bg transition hover:bg-accent-brass-light disabled:cursor-not-allowed disabled:opacity-50"
            >
              {loading ? "Starting analysis…" : "Start initial analysis"}
            </button>
          </div>
        </form>
      </section>
    );
  }

  const selectedIntentObj = INTENTS.find(i => i.id === intent);

  return (
    <section className="rounded-xl border border-border-default bg-surface-base p-5" aria-labelledby="composer-heading">
      {activeQuestion && (
        <div className="mb-4 p-3 rounded-lg border border-semantic-missing/30 bg-semantic-missing/5">
          <div className="flex items-start justify-between gap-3">
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2 mb-1">
                <span className="text-xs font-semibold uppercase tracking-[0.18em] text-semantic-missing">Clarification needed</span>
                <span className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${
                  activeQuestion.materiality === "high"
                    ? "border-semantic-error/50 bg-semantic-error/10 text-semantic-error"
                    : activeQuestion.materiality === "medium"
                    ? "border-semantic-missing/50 bg-semantic-missing/10 text-semantic-missing"
                    : "border-border-subtle bg-surface-raised text-text-muted"
                }`}>
                  {activeQuestion.materiality}
                </span>
              </div>
              <p className="text-sm font-medium text-text-primary">{activeQuestion.question}</p>
              <p className="mt-1 text-xs text-text-muted">Why it matters: {activeQuestion.reason}</p>
            </div>
            <button
              onClick={onClearActiveQuestion}
              className="flex-shrink-0 p-1.5 rounded-base hover:bg-surface-raised transition text-text-muted"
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
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-base border border-border-subtle bg-surface-raised text-sm font-medium text-text-secondary hover:border-accent-brass/50 hover:bg-accent-brass/5 hover:text-accent-brass transition disabled:opacity-50"
                >
                  {option.icon && <span className="flex-shrink-0 text-accent-brass" aria-hidden="true">{option.icon}</span>}
                  {option.label}
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      <form onSubmit={handleSubmit}>
        {!activeQuestion && (
          <div className="mb-3 flex gap-2 overflow-x-auto scrollbar-hide pb-1">
            {INTENTS.map((i) => (
              <button
                key={i.id}
                type="button"
                onClick={() => setIntent(i.id)}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium whitespace-nowrap transition-colors border ${
                  intent === i.id
                    ? "bg-accent-brass/10 border-accent-brass/30 text-accent-brass"
                    : "bg-surface-raised border-transparent text-text-muted hover:text-text-primary"
                }`}
              >
                <i.icon weight={intent === i.id ? "fill" : "regular"} />
                {i.label}
              </button>
            ))}
          </div>
        )}
        
        <div className="relative">
            <textarea
              ref={textareaRef}
              value={text}
              onChange={(e) => {
                setText(e.target.value);
                idempotencyKeyRef.current = null;
              }}
            aria-label={selectedIntentObj?.placeholder || placeholder}
            className="h-28 w-full resize-y rounded-lg border border-border-default bg-surface-raised p-4 text-sm leading-6 text-text-primary outline-none transition placeholder:text-text-muted focus:border-accent-brass focus:ring-2 focus:ring-accent-brass/20 disabled:opacity-50"
            placeholder={selectedIntentObj?.placeholder || placeholder}
            disabled={loading}
            rows={3}
          />
          <div
            onDragEnter={handleDragEnter}
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onDrop={handleDrop}
            className={`absolute inset-0 rounded-lg border-2 border-dashed transition pointer-events-none ${dragging ? "border-accent-brass/50 bg-accent-brass/5" : "border-transparent"}`}
            aria-hidden="true"
          />
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-base border border-border-subtle bg-surface-raised text-sm font-medium text-text-secondary hover:border-accent-brass/50 hover:bg-accent-brass/5 hover:text-accent-brass transition disabled:opacity-50"
            disabled={loading}
            aria-label="Attach files"
          >
            <Paperclip className="h-4 w-4" />
            <span>Attach</span>
          </button>
          <input
            data-testid="composer-file-input"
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
                <span key={index} className="inline-flex items-center gap-1 px-2 py-0.5 rounded-base bg-surface-raised border border-border-subtle text-xs text-text-secondary">
                  {file.name}
                  <button
                    type="button"
                    onClick={() => removeFile(index)}
                    className="ml-1 p-0.5 hover:text-semantic-error transition"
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
          <p className="text-xs text-text-muted">Legal information support — not a substitute for a qualified lawyer.</p>
          <button
            type="submit"
            disabled={loading || (!text.trim() && files.length === 0)}
            className="rounded-base bg-accent-brass px-4 py-2.5 text-sm font-semibold text-shell-bg transition hover:bg-accent-brass-light disabled:cursor-not-allowed disabled:opacity-50"
          >
            {loading ? "Sending…" : "Send"}
          </button>
        </div>
      </form>
    </section>
  );
}