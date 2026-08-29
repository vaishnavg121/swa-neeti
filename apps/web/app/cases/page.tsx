"use client";

import { useState, useEffect, useRef, FormEvent, ChangeEvent, DragEvent } from "react";
import { useRouter } from "next/navigation";
import { FileText, Upload, X, Spinner } from "@phosphor-icons/react";
import { Button } from "@/components/ui/Button";
import { createCase, uploadCaseDocument } from "@/lib/api";
import { streamAnalysis } from "@/lib/api";
import type { CaseState, StreamEvent } from "@/lib/types";

const acceptedTypes = ".pdf,.txt,.md,text/plain,text/markdown,application/pdf";

export default function NewCasePage() {
  const router = useRouter();
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [intake, setIntake] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [stage, setStage] = useState<"composer" | "transition" | "conversation">("composer");
  const [caseId, setCaseId] = useState<string | null>(null);
  const [_events, setEvents] = useState<StreamEvent[]>([]);
  const [_caseState, setCaseState] = useState<CaseState | null>(null);

  const exampleText = "I transferred ₹3 lakh to a friend who promised to return it in three months. It has been eight months and he refuses. I have the bank transfer record and WhatsApp messages.";

  const handleDragEnter = (e: DragEvent) => { e.preventDefault(); setDragging(true); };
  const handleDragOver = (e: DragEvent) => { e.preventDefault(); };
  const handleDragLeave = () => setDragging(false);

  const handleDrop = (e: DragEvent) => {
    e.preventDefault(); setDragging(false);
    for (const file of Array.from(e.dataTransfer.files)) {
      if (validateFile(file)) setFiles(prev => [...prev, file]);
    }
  };

  const handleFileSelect = (e: ChangeEvent<HTMLInputElement>) => {
    for (const file of Array.from(e.target.files ?? [])) {
      if (validateFile(file)) setFiles(prev => [...prev, file]);
    }
    if (e.target) e.target.value = "";
  };

  const validateFile = (file: File): boolean => {
    const validTypes = ["application/pdf", "text/plain", "text/markdown"];
    if (!validTypes.includes(file.type)) {
      setError("Only PDF, TXT, and Markdown files are supported.");
      return false;
    }
    if (file.size > 50 * 1024 * 1024) {
      setError("File size exceeds 50 MB limit.");
      return false;
    }
    return true;
  };

  const removeFile = (index: number) => setFiles(prev => prev.filter((_, i) => i !== index));

  const formatBytes = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  };

  const getFileIcon = (type: string) => {
    if (type === "application/pdf") return <FileText className="h-4 w-4 text-red-400" />;
    if (type.includes("markdown")) return <FileText className="h-4 w-4 text-blue-400" />;
    return <FileText className="h-4 w-4 text-slate-400" />;
  };

  async function beginAnalysis() {
    if (!intake.trim() || intake.trim().length < 20) {
      setError("Please describe your case in at least 20 characters.");
      return;
    }
    setLoading(true); setError(null); setStage("transition");
    try {
      const created = await createCase(intake);
      setCaseId(created.case_id);
      for (const file of files) {
        await uploadCaseDocument(created.case_id, file);
      }
      await streamAnalysis(created.case_id, (event) => {
        setEvents(prev => [...prev, event]);
      });
      const finalState = await getCase(created.case_id);
      setCaseState(finalState);
      setStage("conversation");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Analysis could not be started.");
      setStage("composer");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (stage === "conversation" && caseId) {
      router.push(`/cases/${caseId}`);
    }
  }, [stage, caseId, router]);

  if (stage === "composer") {
    return (
      <main className="mx-auto min-h-screen max-w-3xl px-4 py-12 sm:px-6 lg:px-8">
        <header className="mb-10 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span className="grid h-9 w-9 place-items-center rounded-xl bg-accent text-lg font-black text-shell-bg">S</span>
            <div>
              <p className="text-base font-semibold text-text-primary">Swa.Neeti</p>
              <p className="text-xs text-text-muted">Grounded case reasoning</p>
            </div>
          </div>
        </header>
        <article className="rounded-2xl border border-border-default bg-surface-base/50 p-6 sm:p-8 animate-lift">
          <div className="mb-8">
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-accent mb-3">New case</p>
            <h1 className="text-h1 font-display font-semibold text-text-primary mb-3">What happened?</h1>
            <p className="text-body text-text-secondary max-w-xl">
              Describe what happened, who was involved, important dates, what was agreed, and anything you already have as evidence.
            </p>
          </div>
          <form onSubmit={(e: FormEvent) => { e.preventDefault(); if (intake.trim().length >= 20) beginAnalysis(); }}>
            <textarea
              ref={textareaRef}
              name="intake"
              value={intake}
              onChange={(e) => setIntake(e.target.value)}
              required
              minLength={20}
              defaultValue={exampleText}
              aria-label="Case description"
              placeholder="Describe what happened, who was involved, when it occurred, what evidence you have, and what you want to understand."
              className="h-56 w-full resize-y rounded-base border border-border-default bg-surface-base p-4 text-body leading-6 text-text-primary outline-none transition placeholder:text-text-muted focus:border-accent focus:ring-2 focus:ring-accent/20 mb-6"
            />
            <div className="mb-6">
              <label className="block text-sm font-medium text-text-secondary mb-3">Attach documents (optional)</label>
              <div
                onDragEnter={handleDragEnter}
                onDragOver={handleDragOver}
                onDragLeave={handleDragLeave}
                onDrop={handleDrop}
                className={`rounded-xl border-2 border-dashed p-6 text-center transition ${dragging ? "border-accent bg-accent/5" : "border-border-subtle hover:border-accent/50"}`}
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  multiple
                  accept={acceptedTypes}
                  className="hidden"
                  onChange={handleFileSelect}
                />
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  className="inline-flex items-center gap-2 text-sm font-medium text-accent hover:text-accent-muted"
                >
                  <Upload className="h-4 w-4" />
                  Choose files
                </button>
                <p className="mt-2 text-xs text-text-muted">Drop PDF, TXT, or Markdown files here · Up to 50 MB each</p>
              </div>
              {files.length > 0 && (
                <div className="mt-4 space-y-2" role="list" aria-label="Attached files">
                  {files.map((file, index) => (
                    <div key={`${file.name}-${index}`} className="flex items-center gap-3 rounded-base border border-border-default bg-surface-base p-3" role="listitem">
                      {getFileIcon(file.type)}
                      <div className="flex-1 min-w-0">
                        <p className="truncate text-sm font-medium text-text-primary">{file.name}</p>
                        <p className="text-xs text-text-muted">{formatBytes(file.size)}</p>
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
            {error && <p role="alert" className="mb-4 rounded-lg border border-error/30 bg-error/10 p-3 text-sm text-error">{error}</p>}
            <div className="flex items-center justify-between gap-4">
              <p className="text-xs text-text-muted">Legal information support — not a substitute for a qualified lawyer.</p>
              <Button type="submit" size="lg" loading={loading} disabled={loading || intake.trim().length < 20}>
                {loading ? "Starting analysis…" : "Start analysis"}
              </Button>
            </div>
          </form>
        </article>
      </main>
    );
  }

  if (stage === "transition") {
    return (
      <main className="mx-auto min-h-screen max-w-3xl px-4 py-12 sm:px-6 lg:px-8 flex items-center justify-center">
        <div className="text-center animate-lift">
          <Spinner className="h-10 w-10 mx-auto text-accent animate-spin mb-4" />
          <p className="text-body text-text-secondary">Preparing your case workspace…</p>
        </div>
      </main>
    );
  }

  return (
    <main className="mx-auto min-h-screen max-w-3xl px-4 py-12 sm:px-6 lg:px-8 flex items-center justify-center">
      <div className="text-center animate-lift">
        <Spinner className="h-10 w-10 mx-auto text-accent animate-spin mb-4" />
        <p className="text-body text-text-secondary">Loading case workspace…</p>
      </div>
      </main>
    );
  }

async function getCase(caseId: string) {
  const API = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
  const response = await fetch(`${API}/api/cases/${caseId}`, { cache: "no-store" });
  if (!response.ok) throw new Error("The case analysis could not be loaded.");
  return (await response.json() as { case: CaseState }).case;
}