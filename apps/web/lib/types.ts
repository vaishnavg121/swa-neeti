export type StreamEvent = { type: string; stage: string; title: string; summary: string; timestamp: string; metadata: Record<string, unknown> };
export type MissingFact = { id: string; question: string; reason: string; materiality: "low" | "medium" | "high" };
export type LegalIssue = { id: string; category: string; explanation: string; confidence: string; preliminary: boolean; requires_authoritative_research: boolean };
export type CaseState = {
  case_id: string; case_summary: string | null; status: string;
  established_facts: { id: string; statement: string; source_text: string }[];
  disputed_facts: { id: string; statement: string }[];
  evidence: { id: string; description: string; source_text: string }[];
  missing_facts: MissingFact[]; legal_issues: LegalIssue[];
  retrieved_authorities: { id: string; title: string; provenance: string; citation: string | null }[];
  research_gaps: { id: string; description: string; reason: string; blocking: boolean }[];
  issue_analyses: { issue_id: string; preliminary_assessment: string; uncertainty: string; research_gaps: string[] }[];
  legal_arguments: { id: string; issue_id: string; side: "primary" | "opposing" | "neutral"; claim: string; supporting_fact_ids: string[]; adverse_fact_ids: string[]; unresolved_dependencies: string[]; warnings: string[] }[];
  material_fact_analyses: { id: string; description: string; current_status: string; materiality: string; why_material: string; authority_ids: string[] }[];
  contradictions: { id: string; description: string; explanation?: string; materiality: string }[];
  case_turn_scenarios: { id: string; title: string; assumption: string; legal_impact: string; new_questions: string[]; authority_ids: string[]; warnings: string[] }[];
  research_status: string;
};
