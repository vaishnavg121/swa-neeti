"use client";

import { useState } from "react";
import { CaretLeft, Plus, Clock, CheckCircle, WarningCircle, Spinner } from "@phosphor-icons/react";
import { Button } from "@/components/ui/Button";
import type { CaseState, CaseDocument } from "@/lib/types";

interface CasesSidebarProps {
  caseId: string | null;
  caseState: CaseState | null;
  documents: CaseDocument[];
  onNewCase: (intake: string) => void;
  onClose: () => void;
}

export function CasesSidebar({ caseId, caseState, documents, onNewCase, onClose }: CasesSidebarProps) {
  const [newCaseOpen, setNewCaseOpen] = useState(false);
  const [newCaseIntake, setNewCaseIntake] = useState("");
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const getIntakePreview = (state: CaseState | null) => {
    if (!state?.case_summary) return "New case";
    const preview = state.case_summary.slice(0, 80);
    return preview.length < state.case_summary.length ? preview + "…" : preview;
  };

  const getStatusBadge = (state: CaseState | null) => {
    if (!state) return null;
    switch (state.status) {
      case "analyzed": return <CheckCircle className="h-3 w-3 text-success" />;
      case "analyzing": return <Spinner className="h-3 w-3 text-accent animate-spin" />;
      case "failed": return <WarningCircle className="h-3 w-3 text-error" />;
      default: return <Clock className="h-3 w-3 text-text-muted" />;
    }
  };

  const handleCreateCase = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newCaseIntake.trim() || newCaseIntake.trim().length < 20) {
      setError("Please describe your case in at least 20 characters.");
      return;
    }
    setCreating(true);
    setError(null);
    try {
      await onNewCase(newCaseIntake);
      setNewCaseIntake("");
      setNewCaseOpen(false);
    } catch {
      setError("Could not create case.");
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="flex flex-col h-full bg-surface-base border-r border-border-subtle">
      {/* Header */}
      <div className="p-4 border-b border-border-subtle">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="grid h-7 w-7 place-items-center rounded-lg bg-accent text-sm font-black text-shell-bg">S</span>
            <div>
              <p className="text-sm font-semibold text-text-primary">Swa.Neeti</p>
              <p className="text-[10px] text-text-muted">Cases</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="lg:hidden p-1.5 rounded-base hover:bg-surface-elevated transition"
            aria-label="Close sidebar"
          >
            <CaretLeft className="h-4 w-4 text-text-muted" />
          </button>
        </div>
      </div>

      {/* New Case Button / Form */}
      <div className="p-4 border-b border-border-subtle">
        {newCaseOpen ? (
          <form onSubmit={handleCreateCase} className="space-y-3">
            <label htmlFor="new-case-intake" className="block text-xs font-semibold uppercase tracking-[0.18em] text-text-muted mb-1">
              Describe what happened
            </label>
            <textarea
              id="new-case-intake"
              value={newCaseIntake}
              onChange={(e) => setNewCaseIntake(e.target.value)}
              required
              minLength={20}
              rows={4}
              placeholder="Describe what happened, who was involved, when it occurred, what evidence you have..."
              className="w-full resize-y rounded-base border border-border-default bg-surface-base p-3 text-sm leading-5 text-text-primary outline-none transition placeholder:text-text-muted focus:border-accent focus:ring-2 focus:ring-accent/20"
            />
            {error && <p className="text-xs text-error">{error}</p>}
            <div className="flex gap-2">
              <Button type="submit" size="sm" loading={creating} className="flex-1">
                {creating ? "Creating…" : "Create case"}
              </Button>
              <Button type="button" variant="ghost" size="sm" onClick={() => { setNewCaseOpen(false); setNewCaseIntake(""); setError(null); }}>
                Cancel
              </Button>
            </div>
          </form>
        ) : (
          <Button variant="primary" className="w-full justify-start gap-2" onClick={() => setNewCaseOpen(true)}>
            <Plus className="h-4 w-4" />
            New case
          </Button>
        )}
      </div>

      {/* Case History */}
      <div className="flex-1 overflow-y-auto p-4 space-y-2">
        <p className="text-xs font-semibold uppercase tracking-[0.18em] text-text-muted px-1">History</p>
        {!caseId ? (
          <p className="text-sm text-text-muted text-center py-8">No case selected. Create a new case to begin.</p>
        ) : (
          <>
            <article className={`rounded-xl border p-3 transition ${caseId ? "border-accent bg-surface-elevated" : "border-border-default"}`}>
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-[10px] font-mono text-text-muted">{caseId?.slice(0, 8)}</span>
                    {getStatusBadge(caseState)}
                  </div>
                  <p className="text-sm font-medium text-text-primary truncate">{getIntakePreview(caseState)}</p>
                  <p className="text-[10px] text-text-muted mt-1">Just now</p>
                </div>
              </div>
              {documents.length > 0 && (
                <div className="mt-2 pt-2 border-t border-border-subtle">
                  <p className="text-[10px] font-semibold uppercase tracking-wide text-text-muted mb-1">{documents.length} document{documents.length !== 1 ? "s" : ""}</p>
                  <div className="flex flex-wrap gap-1">
                    {documents.slice(0, 3).map((doc) => (
                      <span key={doc.document_id} className="text-[10px] text-text-muted bg-surface-base px-1.5 py-0.5 rounded-sm truncate max-w-[80px]">{doc.display_name}</span>
                    ))}
                    {documents.length > 3 && <span className="text-[10px] text-text-muted">+{documents.length - 3} more</span>}
                  </div>
                </div>
              )}
            </article>
          </>
        )}
      </div>

      {/* Footer */}
      <div className="p-4 border-t border-border-subtle">
        <p className="text-[10px] text-text-muted text-center">
          Legal information support — not a substitute for qualified legal counsel.
        </p>
      </div>
    </div>
  );
}