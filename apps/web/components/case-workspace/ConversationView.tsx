"use client";

import { useRef, useEffect, useState, useCallback } from "react";
import { Spinner, Paperclip, FileText, ChatCircle, Sparkle, PaperPlane, X, MagnifyingGlass, Shield, Building, Scales } from "@phosphor-icons/react";
import { Button } from "@/components/ui/Button";
import { ResearchActivity } from "@/components/research/ResearchActivity";
import type { CaseState, StreamEvent, CaseDocument } from "@/lib/types";

interface ConversationViewProps {
  caseId: string;
  caseState: CaseState | null;
  events: StreamEvent[];
  onNewAnalysis: (intake: string) => Promise<void>;
  onUpload: (file: File) => Promise<void>;
  documents: CaseDocument[];
  error: string | null;
}

export function ConversationView({
  caseId,
  caseState,
  events,
  onNewAnalysis,
  onUpload,
  documents,
  error,
}: ConversationViewProps) {
  const [intake, setIntake] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [sending, setSending] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [showResearch, setShowResearch] = useState(true);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const conversationRef = useRef<HTMLDivElement>(null);
  const composerRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const acceptedTypesArray = ["application/pdf", "text/plain", "text/markdown"];

  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [events, caseState, scrollToBottom]);

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault(); setDragging(false);
    for (const file of Array.from(e.dataTransfer.files)) {
      if (validateFile(file)) setFiles(prev => [...prev, file]);
    }
  };

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    for (const file of Array.from(e.target.files ?? [])) {
      if (validateFile(file)) setFiles(prev => [...prev, file]);
    }
    if (e.target) e.target.value = "";
  };

  const validateFile = (file: File): boolean => {
    if (!acceptedTypesArray.includes(file.type)) {
      setLocalError("Only PDF, TXT, and Markdown files are supported.");
      return false;
    }
    if (file.size > 50 * 1024 * 1024) {
      setLocalError("File size exceeds 50 MB limit.");
      return false;
    }
    return true;
  };

  const removeFile = (index: number) => setFiles(prev => prev.filter((_, i) => i !== index));

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (files.length === 0 && (!intake.trim() || intake.trim().length < 20)) {
      setLocalError("Please describe your case in at least 20 characters.");
      return;
    }
    setSending(true);
    setLocalError(null);
    try {
      for (const file of files) {
        await onUpload(file);
      }
      setFiles([]);
      if (intake.trim()) {
        await onNewAnalysis(intake);
        setIntake("");
      }
    } catch (caught) {
      setLocalError(caught instanceof Error ? caught.message : "Could not start analysis.");
    } finally {
      setSending(false);
    }
  };

  // Render events as messages
  const renderEvents = () => {
    const filteredEvents = events.filter(e => e.type !== "missing_fact_identified" && e.type !== "legal_issue_identified");
    return filteredEvents.map((event, index) => (
      <AssistantMessage key={`${event.type}-${index}`} event={event} />
    ));
  };

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <header className="border-b border-border-subtle px-4 sm:px-6 py-4 flex-shrink-0">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span className="grid h-8 w-8 place-items-center rounded-lg bg-accent text-base font-black text-shell-bg">S</span>
            <div>
              <h1 className="text-lg font-semibold text-text-primary">
                {caseState?.case_summary ? caseState.case_summary.slice(0, 60) + (caseState.case_summary.length > 60 ? "…" : "") : "New case"}
              </h1>
              <p className="text-xs text-text-muted">Case {caseId?.slice(0, 8)}</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <Button variant="ghost" size="sm" onClick={() => setShowResearch(!showResearch)} aria-expanded={showResearch}>
              <ChatCircle className="h-4 w-4" />
              <span className="hidden sm:inline">Research</span>
            </Button>
          </div>
        </div>
      </header>

      {/* Conversation */}
      <div className="flex-1 overflow-y-auto px-4 sm:px-6 py-6 space-y-6" ref={conversationRef}>
        {/* Initial user message if exists */}
        {caseState?.case_summary && (
          <UserMessage
            content={caseState.case_summary}
            attachments={documents.map(d => ({ name: d.display_name, type: d.media_type, size: d.size_bytes }))}
          />
        )}

        {/* Events as messages */}
        {renderEvents()}

        {/* Current loading state */}
        {events.length > 0 && events[events.length - 1].type !== "analysis_completed" && (
          <AssistantMessage event={events[events.length - 1]} isActive />
        )}

        {/* Error */}
        {error && (
          <div className="rounded-lg border border-error/30 bg-error/10 p-3 text-sm text-error" role="alert">
            {error}
          </div>
        )}

        {/* Local error */}
        {localError && (
          <div className="rounded-lg border border-error/30 bg-error/10 p-3 text-sm text-error" role="alert">
            {localError}
            <button onClick={() => setLocalError(null)} className="ml-2 text-xs underline">Dismiss</button>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Research Activity Panel */}
      {showResearch && (
        <ResearchActivity
          events={events}
          caseState={caseState}
          className="border-t border-border-subtle"
        />
      )}

      {/* Composer */}
      <form onSubmit={handleSubmit} className="border-t border-border-subtle p-4 sm:p-6 flex-shrink-0">
        {/* Attachments */}
        <div
          onDragEnter={(e) => { e.preventDefault(); setDragging(true); }}
          onDragOver={(e) => e.preventDefault()}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}
          className={`mb-4 rounded-xl border-2 border-dashed p-4 transition ${dragging ? "border-accent bg-accent/5" : "border-border-subtle hover:border-accent/50"}`}
        >
          <input
            type="file"
            multiple
            accept={acceptedTypesArray.join(",")}
            className="hidden"
            onChange={handleFileSelect}
            ref={(el) => { fileInputRef.current = el; }}
          />
          <div className="flex items-center justify-center gap-3 py-2">
            <label htmlFor="file-upload" className="cursor-pointer">
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="inline-flex items-center gap-2 text-sm font-medium text-accent hover:text-accent-muted"
              >
                <Paperclip className="h-4 w-4" />
                Attach files
              </button>
            </label>
            <span className="text-xs text-text-muted">PDF, TXT, MD · Up to 50 MB each</span>
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              className="p-1.5 rounded-base hover:bg-surface-elevated transition"
              aria-label="Attach file"
            >
              <Paperclip className="h-5 w-5 text-text-muted" />
            </button>
          </div>
          {files.length > 0 && (
            <div className="mt-3 space-y-2" role="list" aria-label="Attached files">
              {files.map((file, index) => (
                <div key={`${file.name}-${index}`} className="flex items-center gap-3 rounded-base border border-border-default bg-surface-base p-2" role="listitem">
                  <FileText className={`h-4 w-4 ${file.type === "application/pdf" ? "text-red-400" : file.type.includes("markdown") ? "text-blue-400" : "text-slate-400"}`} />
                  <div className="flex-1 min-w-0">
                    <p className="truncate text-sm font-medium text-text-primary">{file.name}</p>
                    <p className="text-xs text-text-muted">{(file.size / 1024 / 1024).toFixed(2)} MB</p>
                  </div>
                  <button
                    type="button"
                    onClick={() => removeFile(index)}
                    className="text-text-muted hover:text-error transition"
                    aria-label={`Remove ${file.name}`}
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Error message */}
        {localError && (
          <div className="mb-4 rounded-lg border border-error/30 bg-error/10 p-3 text-sm text-error flex items-center justify-between">
            <span>{localError}</span>
            <button onClick={() => setLocalError(null)} className="text-xs underline">Dismiss</button>
          </div>
        )}

        {/* Composer */}
        <div className="flex items-end gap-3">
          <div className="flex-1 relative">
            <textarea
              ref={composerRef}
              value={intake}
              onChange={(e) => setIntake(e.target.value)}
              placeholder={caseState?.case_summary ? "Ask a follow-up question, add facts, or attach documents…" : "Describe what happened…"}
              rows={1}
              className="w-full resize-none rounded-base border border-border-default bg-surface-base px-4 py-3 text-body leading-6 text-text-primary outline-none transition placeholder:text-text-muted focus:border-accent focus:ring-2 focus:ring-accent/20 pr-12"
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  if (intake.trim()) handleSubmit(e as unknown as React.FormEvent);
                }
              }}
              style={{ minHeight: "52px", maxHeight: "200px" }}
            />
            <div className="absolute bottom-2 right-2 flex items-center gap-1">
              <input
                id="file-upload"
                type="file"
                multiple
accept={acceptedTypesArray.join(",")}
                className="hidden"
                onChange={(e) => {
                  for (const file of Array.from(e.target.files ?? [])) {
                    if (validateFile(file)) setFiles(prev => [...prev, file]);
                  }
                  if (e.target) e.target.value = "";
                }}
              />
              <label htmlFor="file-upload" className="cursor-pointer">
                <button type="button" className="p-2 rounded-base hover:bg-surface-elevated transition text-text-muted hover:text-text-primary" aria-label="Attach file">
                  <Paperclip className="h-5 w-5" />
                </button>
              </label>
            </div>
          </div>
          <Button
            type="submit"
            size="md"
            loading={sending}
            disabled={sending || !intake.trim()}
            className="h-12 min-w-[100px]"
          >
            <PaperPlane className="h-4 w-4 mr-2" />
            Send
          </Button>
        </div>

        {/* Disclaimer */}
        <p className="mt-3 text-xs text-text-muted text-center">
          Legal information support — not a substitute for qualified legal counsel.
        </p>
      </form>
    </div>
  );
}

function UserMessage({ content, attachments = [] }: { content: string; attachments: { name: string; type: string; size: number }[] }) {
  return (
    <article className="flex gap-3 animate-slide-up">
      <div className="flex-shrink-0 w-8 h-8 rounded-full bg-semantic-fact flex items-center justify-center text-xs font-bold text-shell-bg">
        You
      </div>
      <div className="flex-1 min-w-0">
        <div className="rounded-xl border-l-3 border-semantic-fact bg-surface-base p-4">
          <p className="text-body text-text-primary whitespace-pre-wrap">{content}</p>
          {attachments.length > 0 && (
            <div className="mt-3 space-y-1">
              {attachments.map((att, i) => (
                <div key={i} className="flex items-center gap-2 text-xs text-text-muted">
                  <FileText className="h-3 w-3" />
                  <span className="truncate">{att.name}</span>
                  <span>·</span>
                  <span>{(att.size / 1024 / 1024).toFixed(2)} MB</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </article>
  );
}

function AssistantMessage({ event, isActive }: { event: StreamEvent; isActive?: boolean }) {
  const getStageIcon = (stage: string) => {
    switch (stage) {
      case "case_intake": return <ChatCircle className="h-4 w-4" />;
      case "missing_fact_analysis": return <MagnifyingGlass className="h-4 w-4" />;
      case "issue_spotting": return <Sparkle className="h-4 w-4" />;
      case "legal_research": return <Building className="h-4 w-4" />;
      case "reasoning_graph": return <Scales className="h-4 w-4" />;
      case "adversarial_reasoning": return <Shield className="h-4 w-4" />;
      default: return <ChatCircle className="h-4 w-4" />;
    }
  };

  const getStageColor = (stage: string) => {
    switch (stage) {
      case "case_intake": return "semantic-fact";
      case "missing_fact_analysis": return "semantic-missing";
      case "issue_spotting": return "semantic-precedent";
      case "legal_research": return "semantic-statute";
      case "reasoning_graph": return "semantic-analysis";
      case "adversarial_reasoning": return "semantic-contradiction";
      default: return "accent";
    }
  };

  const colorClass = getStageColor(event.stage);

  return (
    <article className="flex gap-3 animate-slide-up">
      <div className="flex-shrink-0 w-8 h-8 rounded-full bg-semantic-analysis flex items-center justify-center text-xs text-shell-bg">
        {getStageIcon(event.stage)}
      </div>
      <div className="flex-1 min-w-0">
        <div className={`rounded-xl border-l-3 border-${colorClass} bg-surface-base p-4`}>
          <div className="flex items-center gap-2 mb-2">
            <span className={`text-xs font-semibold uppercase tracking-[0.18em] text-${colorClass}`}>{event.stage.replace("_", " ")}</span>
            <span className="text-xs text-text-muted">{event.title}</span>
            {isActive && <Spinner className="h-3 w-3 ml-auto text-accent animate-spin" />}
          </div>
          <p className="text-body text-text-secondary">{event.summary}</p>
          {event.metadata && Object.keys(event.metadata).length > 0 && (
            <details className="mt-3">
              <summary className="text-xs font-medium text-text-muted cursor-pointer">Event metadata</summary>
              <pre className="mt-2 text-[10px] font-mono text-text-muted bg-surface-base p-2 rounded-sm overflow-auto max-h-32">
                {JSON.stringify(event.metadata, null, 2)}
              </pre>
            </details>
          )}
        </div>
      </div>
    </article>
  );
}