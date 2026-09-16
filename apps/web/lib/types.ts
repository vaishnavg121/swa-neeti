export type StreamEvent = { type: string; stage: string; title: string; summary: string; timestamp: string; metadata: Record<string, unknown> & { _dedupedCount?: number } };
export type MissingFact = { id: string; question: string; reason: string; materiality: "low" | "medium" | "high" };
export type Clarification = { id: string; question_id: string; question: string; answer: string; source_type: string; answered_at: string };
export type FollowUpExchange = { id: string; question: string; answer: string; authority_ids: string[]; warnings: string[]; asked_at: string };
export type LegalIssue = { id: string; category: string; explanation: string; confidence: string; preliminary: boolean; requires_authoritative_research: boolean };

export type { CaseState, CaseDocumentView as CaseDocument, DocumentSourcePublicResponse as DocumentSource, EvidenceCardView as EvidenceCard, ReasoningGraphSummary } from "@/lib/api";

export type ReasoningNode = { node_id: string; canonical_id: string; node_type: string; label: string; text: string | null; source_category: "case" | "evidence" | "statute" | "case_law" | "system"; hypothetical: boolean; metadata: Record<string, unknown> };
export type SupportMatrix = { issue_id: string; issue: string; established_facts: ReasoningNode[]; candidate_facts: ReasoningNode[]; supporting_evidence: ReasoningNode[]; contradicting_evidence: ReasoningNode[]; missing_facts: ReasoningNode[]; statutes: ReasoningNode[]; supporting_precedent: ReasoningNode[]; adverse_precedent: ReasoningNode[]; research_gaps: ReasoningNode[]; evidence_gaps: string[]; arguments: ReasoningNode[]; case_turns: ReasoningNode[]; evidence_sufficiency: string; generated_ms: number };
