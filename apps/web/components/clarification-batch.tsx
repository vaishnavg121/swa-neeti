import React, { useState, useRef } from "react";
import { ArrowRight, CheckCircle, Question } from "@phosphor-icons/react";
import type { MissingFact } from "@/lib/types";

interface ActiveQuestion extends MissingFact {
  quickReplies?: { label: string; value: string; icon?: React.ReactNode }[];
}

interface ClarificationBatchProps {
  questions: ActiveQuestion[];
  onSubmitBatch: (answers: { questionId: string; answer: string; idempotencyKey: string }[]) => void;
  loading: boolean;
}

export function ClarificationBatch({ questions, onSubmitBatch, loading }: ClarificationBatchProps) {
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const idempotencyKeysRef = useRef<Record<string, string>>({});
  
  if (questions.length === 0) return null;

  const answeredCount = Object.keys(answers).length;
  const totalCount = questions.length;
  const progress = Math.round((answeredCount / totalCount) * 100);

  function handleAnswer(questionId: string, answer: string) {
    setAnswers((prev) => ({ ...prev, [questionId]: answer }));
    delete idempotencyKeysRef.current[questionId];
  }

  const handleSubmit = () => {
    const payload = Object.entries(answers).map(([questionId, answer]) => {
      if (!idempotencyKeysRef.current[questionId]) {
        idempotencyKeysRef.current[questionId] = crypto.randomUUID();
      }
      return {
        questionId,
        answer,
        idempotencyKey: idempotencyKeysRef.current[questionId]
      };
    });
    if (payload.length > 0) {
      onSubmitBatch(payload);
    }
  };

  return (
    <div className="bg-surface-raised border border-semantic-missing/30 rounded-base overflow-hidden mb-8">
      <div className="bg-semantic-missing/10 border-b border-semantic-missing/20 px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="bg-semantic-missing text-shell-bg p-1.5 rounded-full">
            <Question weight="bold" />
          </div>
          <div>
            <h3 className="font-display font-semibold text-semantic-missing text-lg">Information Needed</h3>
            <p className="text-sm text-text-muted">Answer what you know. You can leave anything uncertain.</p>
          </div>
        </div>
        <div className="text-sm font-medium text-text-secondary bg-shell-bg px-3 py-1 rounded-full border border-border-subtle">
          {answeredCount} of {totalCount} answered
        </div>
      </div>

      <div className="divide-y divide-border-subtle">
        {questions.map((q) => {
          const isAnswered = !!answers[q.id];
          return (
            <div key={q.id} className="p-6 transition-colors">
              <div className="flex gap-4">
                <div className="mt-1">
                  {isAnswered ? (
                    <CheckCircle weight="fill" className="text-semantic-success h-5 w-5" />
                  ) : (
                    <div className="h-5 w-5 rounded-full border-2 border-border-default" />
                  )}
                </div>
                <div className="flex-1 space-y-4">
                  <div>
                    <h4 className="font-medium text-text-primary text-lg">{q.question}</h4>
                    <p className="text-sm text-text-muted mt-1">Why this matters: {q.reason}</p>
                  </div>

                  {q.quickReplies && (
                    <div className="flex flex-wrap gap-2">
                      {q.quickReplies.map((reply) => (
                        <button
                          key={reply.value}
                          onClick={() => handleAnswer(q.id, reply.value)}
                          className={`flex items-center gap-2 px-3 py-1.5 rounded-full text-sm font-medium border transition-colors ${
                            answers[q.id] === reply.value
                              ? "bg-accent-brass border-accent-brass text-shell-bg"
                              : "bg-shell-bg border-border-default text-text-secondary hover:border-accent-brass hover:text-text-primary"
                          }`}
                        >
                          {reply.icon} {reply.label}
                        </button>
                      ))}
                      <button
                        onClick={() => handleAnswer(q.id, "I don't know")}
                        className={`px-3 py-1.5 rounded-full text-sm font-medium border transition-colors ${
                          answers[q.id] === "I don't know"
                            ? "bg-surface-base border-border-subtle text-text-muted"
                            : "bg-shell-bg border-border-default text-text-secondary hover:border-border-subtle"
                        }`}
                      >
                        Not sure
                      </button>
                    </div>
                  )}

                  <input
                    type="text"
                    value={answers[q.id] && !q.quickReplies?.find(r => r.value === answers[q.id]) && answers[q.id] !== "I don't know" ? answers[q.id] : ""}
                    onChange={(e) => handleAnswer(q.id, e.target.value)}
                    placeholder="Additional detail or type your answer..."
                    className="w-full bg-shell-bg border border-border-subtle rounded-sm px-4 py-2 text-sm focus:border-accent-brass/50 outline-none transition-colors placeholder:text-text-muted/50"
                  />
                </div>
              </div>
            </div>
          );
        })}
      </div>

      <div className="bg-shell-bg p-4 border-t border-border-subtle flex justify-end">
        <button
          onClick={handleSubmit}
          disabled={loading || answeredCount === 0}
          className="flex items-center gap-2 bg-accent-brass text-shell-bg px-6 py-2.5 rounded-full text-sm font-semibold hover:bg-accent-brass-light disabled:opacity-50 transition-colors"
        >
          {loading ? "Analyzing..." : "Re-analyse with these answers"}
          {!loading && <ArrowRight weight="bold" />}
        </button>
      </div>
    </div>
  );
}
