export type StreamEvent = { type: string; stage: string; title: string; summary: string; timestamp: string; metadata: Record<string, unknown> & { _dedupedCount?: number } };
export type MissingFact = { id: string; question: string; reason: string; materiality: "low" | "medium" | "high" };
export type LegalIssue = { id: string; category: string; explanation: string; confidence: string; preliminary: boolean; requires_authoritative_research: boolean };
export type CaseState = {
  case_id: string; case_summary: string | null; status: string;
  established_facts: { id: string; statement: string; source_text: string }[];
  disputed_facts: { id: string; statement: string }[];
  evidence: { id: string; description: string; source_text: string }[];
  missing_facts: MissingFact[]; legal_issues: LegalIssue[];
  retrieved_authorities: { id: string; title: string; provenance: string; citation: string | null; source_type: "statute" | "case_law"; judgment_id?: string | null; paragraph_ids?: string[]; court?: string | null; decision_date?: string | null; binding_status?: string | null; exact_text?: string | null }[];
  research_gaps: { id: string; description: string; reason: string; blocking: boolean }[];
  issue_analyses: { issue_id: string; preliminary_assessment: string; uncertainty: string; research_gaps: string[] }[];
  legal_arguments: { id: string; issue_id: string; side: "primary" | "opposing" | "neutral"; claim: string; supporting_fact_ids: string[]; adverse_fact_ids: string[]; unresolved_dependencies: string[]; warnings: string[] }[];
  material_fact_analyses: { id: string; description: string; current_status: string; materiality: string; why_material: string; authority_ids: string[] }[];
  contradictions: { id: string; description: string; explanation?: string; materiality: string }[];
  case_turn_scenarios: { id: string; title: string; assumption: string; legal_impact: string; new_questions: string[]; authority_ids: string[]; warnings: string[] }[];
  research_status: string;
  reasoning_graph_summary: Record<string, unknown>;
  support_matrices: SupportMatrix[];
  analysis_stale: boolean;
};

export type CaseDocument = { document_id: string; version_id: string; case_id: string; display_name: string; original_filename: string; media_type: string; size_bytes: number; uploaded_at: string; extraction_status: "pending" | "extracting" | "extracted" | "failed" | "ocr_required"; inspection_status: string; page_count: number | null; warnings: string[] };
export type DocumentSource = { document: CaseDocument; source_sections: { chunk_id: string; sequence: number; page_start: number | null; page_end: number | null; line_start: number | null; line_end: number | null; exact_text: string; evidence_type: string }[] };
export type EvidenceCard = { chunk_id: string; document_id: string; document_name: string; page_start: number | null; page_end: number | null; line_start: number | null; line_end: number | null; exact_text: string; evidence_type: string; relations: ("supports" | "contradicts" | "mentions" | "unclear")[] };
export type ReasoningNode = { node_id: string; canonical_id: string; node_type: string; label: string; text: string | null; source_category: "case" | "evidence" | "statute" | "case_law" | "system"; hypothetical: boolean; metadata: Record<string, unknown> };
export type SupportMatrix = { issue_id: string; issue: string; established_facts: ReasoningNode[]; candidate_facts: ReasoningNode[]; supporting_evidence: ReasoningNode[]; contradicting_evidence: ReasoningNode[]; missing_facts: ReasoningNode[]; statutes: ReasoningNode[]; supporting_precedent: ReasoningNode[]; adverse_precedent: ReasoningNode[]; research_gaps: ReasoningNode[]; evidence_gaps: string[]; arguments: ReasoningNode[]; case_turns: ReasoningNode[]; evidence_sufficiency: string; generated_ms: number };
export type ReasoningGraphSummary = { graph_version: string; source_revision: string; stale: boolean; node_count: number; edge_count: number; node_counts: Record<string, number>; edge_counts: Record<string, number>; source_counts: Record<"case" | "evidence" | "statute" | "case_law" | "system", number>; validation: { valid: boolean; invalid_edges: number; orphan_references: number }; reconciliations: { candidate_fact_id: string; status: string; explanation: string }[]; support_matrices: SupportMatrix[]; performance: { build_ms: number; validation_ms: number; support_matrix_ms: number } };
