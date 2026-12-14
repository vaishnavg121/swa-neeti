from __future__ import annotations

import hashlib
import re
import time
from collections import deque
from datetime import date, datetime, timezone
from enum import Enum
from typing import Any, Iterable
from uuid import UUID, uuid5, NAMESPACE_URL

from pydantic import BaseModel, Field, model_validator

from app.legal.factual_models import DerivedFactualState
from app.domain.models import CaseState
from app.legal.fact_links import link_facts
from app.legal.evidence import CandidateFactualProposition, EvidenceRelation


class ReasoningNodeType(str, Enum):
    CASE_FACT = "case_fact"
    MISSING_FACT = "missing_fact"
    CANDIDATE_DOCUMENT_FACT = "candidate_document_fact"
    EVIDENCE_CHUNK = "evidence_chunk"
    DOCUMENT = "document"
    ISSUE = "issue"
    RESEARCH_QUESTION = "research_question"
    STATUTE_PROVISION = "statute_provision"
    JUDGMENT = "judgment"
    JUDGMENT_PARAGRAPH = "judgment_paragraph"
    LEGAL_PROPOSITION = "legal_proposition"
    ARGUMENT = "argument"
    CONTRADICTION = "contradiction"
    RESEARCH_GAP = "research_gap"
    MATERIAL_FACT = "material_fact"
    CASE_TURN_SCENARIO = "case_turn_scenario"


class ReasoningEdgeType(str, Enum):
    CONTAINS = "contains"
    SUPPORTED_BY = "supported_by"
    CONTRADICTED_BY = "contradicted_by"
    MENTIONED_BY = "mentioned_by"
    DERIVED_FROM = "derived_from"
    RAISES_ISSUE = "raises_issue"
    RELEVANT_TO = "relevant_to"
    GOVERNED_BY = "governed_by"
    SUPPORTED_BY_STATUTE = "supported_by_statute"
    SUPPORTED_BY_PRECEDENT = "supported_by_precedent"
    OPPOSED_BY_PRECEDENT = "opposed_by_precedent"
    CITES = "cites"
    ARGUES_FOR = "argues_for"
    ARGUES_AGAINST = "argues_against"
    DEPENDS_ON = "depends_on"
    BLOCKED_BY = "blocked_by"
    MATERIAL_TO = "material_to"
    CHANGES_IF = "changes_if"
    LEAVES_UNRESOLVED = "leaves_unresolved"


class GraphConfidence(str, Enum):
    CONFIRMED = "confirmed"
    SUPPORTED = "supported"
    TENTATIVE = "tentative"
    AMBIGUOUS = "ambiguous"
    UNRESOLVED = "unresolved"


class GraphValidationStatus(str, Enum):
    VALIDATED = "validated"
    REJECTED = "rejected"


class ReconciliationStatus(str, Enum):
    CORROBORATES_EXISTING_FACT = "corroborates_existing_fact"
    CONTRADICTS_EXISTING_FACT = "contradicts_existing_fact"
    POTENTIALLY_RESOLVES_MISSING_FACT = "potentially_resolves_missing_fact"
    NEW_UNVERIFIED_FACT = "new_unverified_fact"
    DUPLICATE = "duplicate"
    AMBIGUOUS = "ambiguous"


class EvidenceSufficiency(str, Enum):
    SUFFICIENT_FOR_PRELIMINARY_ANALYSIS = "sufficient_for_preliminary_analysis"
    PARTIAL = "partial"
    CONFLICTING = "conflicting"
    INSUFFICIENT = "insufficient"


class SourceCategory(str, Enum):
    CASE = "case"
    EVIDENCE = "evidence"
    STATUTE = "statute"
    CASE_LAW = "case_law"
    SYSTEM = "system"


class GraphProvenance(BaseModel):
    source_component: str
    source_object_ids: list[str] = Field(min_length=1)
    evidence_chunk_ids: list[str] = Field(default_factory=list)
    authority_ids: list[str] = Field(default_factory=list)
    rule_id: str
    confidence: GraphConfidence
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    validation_status: GraphValidationStatus = GraphValidationStatus.VALIDATED


class ReasoningNode(BaseModel):
    node_id: str
    canonical_id: str
    node_type: ReasoningNodeType
    case_id: UUID
    label: str
    text: str | None = None
    source_category: SourceCategory
    hypothetical: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class ReasoningEdge(BaseModel):
    edge_id: str
    source_node_id: str
    target_node_id: str
    edge_type: ReasoningEdgeType
    case_id: UUID
    provenance: GraphProvenance
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def different_endpoints(self) -> "ReasoningEdge":
        if self.source_node_id == self.target_node_id:
            raise ValueError("Self-referential reasoning edges are not allowed.")
        return self


class CaseReasoningGraph(BaseModel):
    case_id: UUID
    graph_version: str
    source_revision: str
    stale: bool = False
    nodes: dict[str, ReasoningNode] = Field(default_factory=dict)
    edges: dict[str, ReasoningEdge] = Field(default_factory=dict)
    built_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    build_ms: float = 0.0
    validation_ms: float = 0.0

    def add_node(self, node: ReasoningNode) -> None:
        if node.case_id != self.case_id:
            raise ValueError("Cross-case graph node rejected.")
        existing = self.nodes.get(node.node_id)
        if existing and (existing.canonical_id != node.canonical_id or existing.node_type != node.node_type):
            raise ValueError("Canonical graph node identity collision.")
        self.nodes[node.node_id] = node

    def add_edge(self, edge: ReasoningEdge) -> None:
        if edge.source_node_id not in self.nodes or edge.target_node_id not in self.nodes:
            raise ValueError("Graph edge references an unknown node.")
        if self.nodes[edge.source_node_id].case_id != self.case_id or self.nodes[edge.target_node_id].case_id != self.case_id:
            raise ValueError("Cross-case graph edge rejected.")
        self.edges[edge.edge_id] = edge


class GraphValidationIssue(BaseModel):
    code: str
    message: str
    object_id: str


class GraphValidationResult(BaseModel):
    valid: bool
    issues: list[GraphValidationIssue] = Field(default_factory=list)
    invalid_edges: int = 0
    orphan_references: int = 0
    fabricated_graph_nodes: int = 0
    fabricated_graph_edges: int = 0


class SynthesisClaimValidationResult(BaseModel):
    valid: bool
    unsupported_legal_claims: list[str] = Field(default_factory=list)
    unsupported_evidence_quotes: list[str] = Field(default_factory=list)


class CandidateFactReconciliation(BaseModel):
    candidate_proposition_id: UUID
    status: ReconciliationStatus
    related_fact_ids: list[str] = Field(default_factory=list)
    evidence_chunk_ids: list[UUID] = Field(default_factory=list)
    independent_document_count: int = 0
    normalized_dates: list[date] = Field(default_factory=list)
    explanation: str


class ProvenanceTrace(BaseModel):
    origin_node_id: str
    nodes: list[ReasoningNode]
    edges: list[ReasoningEdge]
    truncated: bool


class IssueSupportMatrix(BaseModel):
    issue_id: str
    issue: str
    established_facts: list[ReasoningNode] = Field(default_factory=list)
    candidate_facts: list[ReasoningNode] = Field(default_factory=list)
    supporting_evidence: list[ReasoningNode] = Field(default_factory=list)
    contradicting_evidence: list[ReasoningNode] = Field(default_factory=list)
    missing_facts: list[ReasoningNode] = Field(default_factory=list)
    statutes: list[ReasoningNode] = Field(default_factory=list)
    supporting_precedent: list[ReasoningNode] = Field(default_factory=list)
    adverse_precedent: list[ReasoningNode] = Field(default_factory=list)
    research_gaps: list[ReasoningNode] = Field(default_factory=list)
    evidence_gaps: list[str] = Field(default_factory=list)
    arguments: list[ReasoningNode] = Field(default_factory=list)
    case_turns: list[ReasoningNode] = Field(default_factory=list)
    evidence_sufficiency: EvidenceSufficiency = EvidenceSufficiency.INSUFFICIENT
    generated_ms: float = 0.0


def graph_node_id(node_type: ReasoningNodeType, canonical_id: str) -> str:
    return f"{node_type.value}:{canonical_id}"


def _edge_id(source: str, relation: ReasoningEdgeType, target: str, rule_id: str) -> str:
    return str(uuid5(NAMESPACE_URL, f"{source}|{relation.value}|{target}|{rule_id}"))


def _tokens(value: str) -> set[str]:
    stop = {"a", "an", "and", "as", "at", "be", "by", "for", "from", "in", "is", "it", "of", "on", "or", "that", "the", "this", "to", "was", "were", "with"}
    return {token for token in re.findall(r"[a-z0-9₹]+", value.casefold()) if len(token) > 1 and token not in stop}


def _overlap(left: str, right: str) -> float:
    a, b = _tokens(left), _tokens(right)
    return len(a & b) / max(min(len(a), len(b)), 1)


def _parse_explicit_dates(text: str) -> list[date]:
    values: list[date] = []
    for match in re.finditer(r"\b(20\d{2})-(0[1-9]|1[0-2])-([0-2]\d|3[01])\b", text):
        try: values.append(date.fromisoformat(match.group(0)))
        except ValueError: pass
    return values


class DocumentFactReconciler:
    opposites = (("loan", "gift"), ("paid", "unpaid"), ("repaid", "not repaid"), ("accepted", "denied"))

    def reconcile(self, state: CaseState, evidence_repository: Any) -> list[CandidateFactReconciliation]:
        facts = evidence_repository.list_candidate_facts(state.case_id)
        documents = {doc.document_id: doc for doc in evidence_repository.list_documents(state.case_id)}
        result: list[CandidateFactReconciliation] = []
        seen_hashes: set[str] = set()
        seen_document_hashes: set[str] = set()
        for candidate in facts:
            chunks = [evidence_repository.get_chunk(chunk_id) for chunk_id in candidate.source_chunk_ids]
            chunks = [chunk for chunk in chunks if chunk and chunk.case_id == state.case_id]
            content_hash = hashlib.sha256("|".join(sorted(chunk.content_hash for chunk in chunks)).encode()).hexdigest()
            independent_docs = {chunk.document_id for chunk in chunks if chunk.document_id in documents}
            document_hashes = {documents[doc].sha256 for doc in independent_docs}
            duplicate = content_hash in seen_hashes or bool(document_hashes & seen_document_hashes) or len(document_hashes) < len(independent_docs)
            seen_hashes.add(content_hash)
            seen_document_hashes.update(document_hashes)
            related: list[str] = []
            status = ReconciliationStatus.NEW_UNVERIFIED_FACT
            explanation = "The document-derived statement remains a candidate fact pending verification."
            if duplicate:
                status = ReconciliationStatus.DUPLICATE; explanation = "Equivalent source content was already considered and is not independent corroboration."
            else:
                for fact in state.current_facts + state.disputed_facts:
                    if any(a in candidate.normalized_proposition.casefold() and b in fact.statement.casefold() or b in candidate.normalized_proposition.casefold() and a in fact.statement.casefold() for a, b in self.opposites):
                        status = ReconciliationStatus.CONTRADICTS_EXISTING_FACT; related.append(fact.id); explanation = "The candidate statement uses a directly conflicting characterization."
                    elif _overlap(candidate.normalized_proposition, fact.statement) >= 0.35:
                        status = ReconciliationStatus.CORROBORATES_EXISTING_FACT; related.append(fact.id); explanation = "The candidate statement materially overlaps an existing case fact."
                if status == ReconciliationStatus.NEW_UNVERIFIED_FACT:
                    for missing in state.missing_facts:
                        if _overlap(candidate.normalized_proposition, f"{missing.question} {missing.reason}") >= 0.25:
                            status = ReconciliationStatus.POTENTIALLY_RESOLVES_MISSING_FACT; related.append(missing.id); explanation = "The candidate may address a missing fact but is not auto-promoted."
                            break
                if not candidate.normalized_proposition.strip():
                    status = ReconciliationStatus.AMBIGUOUS; explanation = "The extracted candidate statement is empty or ambiguous."
            result.append(CandidateFactReconciliation(candidate_proposition_id=candidate.proposition_id, status=status, related_fact_ids=related, evidence_chunk_ids=[chunk.chunk_id for chunk in chunks], independent_document_count=len(document_hashes), normalized_dates=_parse_explicit_dates(candidate.normalized_proposition), explanation=explanation))
        return result


class CaseReasoningGraphBuilder:
    def __init__(self, evidence_repository: Any, legal_repository: Any | None = None, case_law_repository: Any | None = None):
        self.evidence_repository = evidence_repository
        self.legal_repository = legal_repository
        self.case_law_repository = case_law_repository

    def build(self, state: CaseState, reconciliations: list[CandidateFactReconciliation] | None = None) -> CaseReasoningGraph:
        started = time.perf_counter()
        documents = self.evidence_repository.list_documents(state.case_id)
        revision_parts = [state.model_dump_json(), *(doc.sha256 for doc in documents)]
        source_revision = hashlib.sha256("|".join(revision_parts).encode()).hexdigest()
        graph = CaseReasoningGraph(case_id=state.case_id, graph_version="m8-v1", source_revision=source_revision)
        reconciliation_by_id = {item.candidate_proposition_id: item for item in reconciliations or []}

        def node(node_type: ReasoningNodeType, canonical: object, label: str, category: SourceCategory, *, text: str | None = None, hypothetical: bool = False, metadata: dict[str, Any] | None = None) -> str:
            canonical_id = str(canonical); identifier = graph_node_id(node_type, canonical_id)
            graph.add_node(ReasoningNode(node_id=identifier, canonical_id=canonical_id, node_type=node_type, case_id=state.case_id, label=label, text=text, source_category=category, hypothetical=hypothetical, metadata=metadata or {}))
            return identifier

        def edge(source: str, relation: ReasoningEdgeType, target: str, component: str, object_ids: Iterable[object], rule: str, confidence: GraphConfidence = GraphConfidence.CONFIRMED, *, evidence_ids: Iterable[object] = (), authority_ids: Iterable[object] = (), metadata: dict[str, Any] | None = None) -> None:
            provenance = GraphProvenance(source_component=component, source_object_ids=[str(v) for v in object_ids], evidence_chunk_ids=[str(v) for v in evidence_ids], authority_ids=[str(v) for v in authority_ids], rule_id=rule, confidence=confidence)
            graph.add_edge(ReasoningEdge(edge_id=_edge_id(source, relation, target, rule), source_node_id=source, target_node_id=target, edge_type=relation, case_id=state.case_id, provenance=provenance, metadata=metadata or {}))

        fact_nodes: dict[str, str] = {}
        recorded_facts = state.current_facts + state.disputed_facts
        for fact in recorded_facts:
            fact_nodes[fact.id] = node(ReasoningNodeType.CASE_FACT, fact.id, "Case fact", SourceCategory.CASE, text=fact.statement, metadata={"status": fact.status.value, "origin": "user_intake"})
        missing_nodes = {item.id: node(ReasoningNodeType.MISSING_FACT, item.id, "Missing fact", SourceCategory.CASE, text=item.question, metadata={"materiality": item.materiality.value}) for item in state.missing_facts}
        issue_nodes = {item.id: node(ReasoningNodeType.ISSUE, item.id, item.category, SourceCategory.SYSTEM, text=item.explanation) for item in state.legal_issues}
        questions = state.research_questions or (state.research_plan.questions if state.research_plan else [])
        question_nodes = {item.id: node(ReasoningNodeType.RESEARCH_QUESTION, item.id, "Research question", SourceCategory.SYSTEM, text=item.question) for item in questions}

        document_nodes: dict[UUID, str] = {}
        for document in documents:
            document_nodes[document.document_id] = node(ReasoningNodeType.DOCUMENT, document.document_id, document.display_name, SourceCategory.EVIDENCE, metadata={"media_type": document.media_type, "size_bytes": document.size_bytes, "status": document.extraction_status.value, "uploaded_at": document.uploaded_at.isoformat(), "page_count": document.page_count, "warnings": document.warnings, "content_hash": document.sha256})
        chunk_nodes: dict[UUID, str] = {}
        for chunk in self.evidence_repository.list_chunks(state.case_id):
            chunk_nodes[chunk.chunk_id] = node(ReasoningNodeType.EVIDENCE_CHUNK, chunk.chunk_id, f"Evidence excerpt {chunk.sequence}", SourceCategory.EVIDENCE, text=chunk.exact_text, metadata={"document_id": str(chunk.document_id), "page_start": chunk.page_start, "page_end": chunk.page_end, "line_start": chunk.line_start, "line_end": chunk.line_end, "evidence_type": chunk.evidence_type.value, "content_hash": chunk.content_hash})
            if chunk.document_id in document_nodes:
                edge(document_nodes[chunk.document_id], ReasoningEdgeType.CONTAINS, chunk_nodes[chunk.chunk_id], "evidence_repository", [chunk.document_id, chunk.chunk_id], "document_contains_chunk", evidence_ids=[chunk.chunk_id])
        candidate_nodes: dict[UUID, str] = {}
        for candidate in self.evidence_repository.list_candidate_facts(state.case_id):
            reconciliation = reconciliation_by_id.get(candidate.proposition_id)
            candidate_nodes[candidate.proposition_id] = node(ReasoningNodeType.CANDIDATE_DOCUMENT_FACT, candidate.proposition_id, "Candidate document fact", SourceCategory.EVIDENCE, text=candidate.normalized_proposition, metadata={"status": candidate.validation_state, "reconciliation": reconciliation.status.value if reconciliation else None, "auto_promoted": False})
            for chunk_id in candidate.source_chunk_ids:
                if chunk_id in chunk_nodes:
                    edge(candidate_nodes[candidate.proposition_id], ReasoningEdgeType.DERIVED_FROM, chunk_nodes[chunk_id], "candidate_document_fact", [candidate.proposition_id], "candidate_derived_from_chunk", GraphConfidence.TENTATIVE, evidence_ids=[chunk_id])
            if reconciliation:
                relation = ReasoningEdgeType.SUPPORTED_BY if reconciliation.status == ReconciliationStatus.CORROBORATES_EXISTING_FACT else ReasoningEdgeType.CONTRADICTED_BY if reconciliation.status == ReconciliationStatus.CONTRADICTS_EXISTING_FACT else ReasoningEdgeType.RELEVANT_TO
                for related in reconciliation.related_fact_ids:
                    target = fact_nodes.get(related) or missing_nodes.get(related)
                    if target:
                        edge(candidate_nodes[candidate.proposition_id], relation, target, "document_fact_reconciler", [candidate.proposition_id, related], f"reconcile_{reconciliation.status.value}", GraphConfidence.TENTATIVE, evidence_ids=reconciliation.evidence_chunk_ids)
                if reconciliation.status == ReconciliationStatus.CONTRADICTS_EXISTING_FACT:
                    contradiction_id = f"document-conflict-{candidate.proposition_id}"
                    contradiction_node = node(ReasoningNodeType.CONTRADICTION, contradiction_id, "Unresolved document conflict", SourceCategory.SYSTEM, text=reconciliation.explanation, metadata={"type": "document_vs_case_fact", "status": "unresolved"})
                    edge(contradiction_node, ReasoningEdgeType.CONTRADICTED_BY, candidate_nodes[candidate.proposition_id], "document_fact_reconciler", [candidate.proposition_id], "document_conflict_candidate", GraphConfidence.UNRESOLVED, evidence_ids=reconciliation.evidence_chunk_ids)
                    for related in reconciliation.related_fact_ids:
                        if related in fact_nodes:
                            edge(contradiction_node, ReasoningEdgeType.CONTRADICTED_BY, fact_nodes[related], "document_fact_reconciler", [candidate.proposition_id, related], "document_conflict_case_fact", GraphConfidence.UNRESOLVED, evidence_ids=reconciliation.evidence_chunk_ids)

        for link in self.evidence_repository.list_fact_evidence_links(state.case_id):
            source = fact_nodes.get(str(link.target_proposition_id)) or candidate_nodes.get(link.target_proposition_id)
            if not source: continue
            relation = {EvidenceRelation.SUPPORTS: ReasoningEdgeType.SUPPORTED_BY, EvidenceRelation.CONTRADICTS: ReasoningEdgeType.CONTRADICTED_BY, EvidenceRelation.MENTIONS: ReasoningEdgeType.MENTIONED_BY, EvidenceRelation.UNCLEAR: ReasoningEdgeType.MENTIONED_BY}[link.relation]
            for chunk_id in link.evidence_source_chunk_ids:
                if chunk_id in chunk_nodes:
                    edge(source, relation, chunk_nodes[chunk_id], "fact_evidence_link", [link.link_id], "validated_fact_evidence_link", GraphConfidence.SUPPORTED if link.relation == EvidenceRelation.SUPPORTS else GraphConfidence.UNRESOLVED, evidence_ids=[chunk_id])

        for missing in state.missing_facts:
            for issue_id in missing.related_issue_ids:
                if issue_id in issue_nodes: edge(missing_nodes[missing.id], ReasoningEdgeType.MATERIAL_TO, issue_nodes[issue_id], "case_state", [missing.id, issue_id], "missing_fact_material_to_issue")

        authority_nodes: dict[str, str] = {}
        paragraph_nodes: dict[str, str] = {}
        for authority in state.retrieved_authorities:
            if authority.source_type == "case_law" and authority.judgment_id:
                authority_nodes[authority.id] = node(ReasoningNodeType.JUDGMENT, authority.judgment_id, authority.citation or authority.title, SourceCategory.CASE_LAW, text=authority.exact_text, metadata={"citation": authority.citation, "court": authority.court, "date": authority.decision_date, "binding_status": authority.binding_status, "source_url": authority.provenance})
                for paragraph_id in authority.paragraph_ids:
                    paragraph = None
                    if self.case_law_repository:
                        try: paragraph = getattr(self.case_law_repository, "paragraphs", {}).get(UUID(paragraph_id))
                        except ValueError: pass
                    paragraph_nodes[paragraph_id] = node(ReasoningNodeType.JUDGMENT_PARAGRAPH, paragraph_id, f"Judgment paragraph {getattr(paragraph, 'paragraph_number', None) or paragraph_id}", SourceCategory.CASE_LAW, text=getattr(paragraph, "text", None), metadata={"judgment_id": authority.judgment_id, "source_url": authority.provenance, "page": getattr(paragraph, "page", None), "stable_path": getattr(paragraph, "stable_path", None), "content_hash": getattr(paragraph, "content_hash", None)})
                    edge(authority_nodes[authority.id], ReasoningEdgeType.CONTAINS, paragraph_nodes[paragraph_id], "retrieved_authority", [authority.id, paragraph_id], "judgment_contains_paragraph", authority_ids=[authority.id])
            else:
                canonical = authority.id
                metadata: dict[str, Any] = {"citation": authority.citation, "source_url": authority.provenance}
                if self.legal_repository:
                    try:
                        provenance = self.legal_repository.get_chunk_provenance(UUID(authority.id))
                        if provenance:
                            canonical = str(provenance.node.node_id); metadata["legal_path"] = provenance.node.legal_path
                    except (ValueError, TypeError): pass
                authority_nodes[authority.id] = node(ReasoningNodeType.STATUTE_PROVISION, canonical, authority.citation or authority.title, SourceCategory.STATUTE, text=authority.exact_text, metadata=metadata)

        for analysis in state.issue_analyses:
            issue_node = issue_nodes.get(analysis.issue_id)
            if not issue_node: continue
            for fact_id in link_facts(analysis.supporting_facts + analysis.adverse_facts, recorded_facts):
                if fact_id in fact_nodes:
                    edge(fact_nodes[fact_id], ReasoningEdgeType.RAISES_ISSUE, issue_node, "issue_analysis", [analysis.issue_id, fact_id], "validated_fact_raises_issue", GraphConfidence.SUPPORTED)
            for support in analysis.authority_support:
                resolved_authority_ids = [authority_id for authority_id in support.chunk_ids if authority_id in authority_nodes]
                if not resolved_authority_ids:
                    continue
                proposition_id = hashlib.sha256(f"{analysis.issue_id}|{support.proposition}".encode()).hexdigest()[:20]
                proposition_node = node(ReasoningNodeType.LEGAL_PROPOSITION, proposition_id, "Legal proposition", SourceCategory.SYSTEM, text=support.proposition)
                edge(issue_node, ReasoningEdgeType.RELEVANT_TO, proposition_node, "issue_analysis", [analysis.issue_id], "issue_has_legal_proposition", GraphConfidence.SUPPORTED)
                for authority_id in resolved_authority_ids:
                    target = authority_nodes.get(authority_id)
                    if target:
                        relation = ReasoningEdgeType.SUPPORTED_BY_PRECEDENT if graph.nodes[target].node_type == ReasoningNodeType.JUDGMENT else ReasoningEdgeType.SUPPORTED_BY_STATUTE
                        edge(proposition_node, relation, target, "authority_support", [analysis.issue_id], "validated_authority_support", GraphConfidence.SUPPORTED, authority_ids=[authority_id])
                        issue_relation = ReasoningEdgeType.SUPPORTED_BY_PRECEDENT if graph.nodes[target].node_type == ReasoningNodeType.JUDGMENT else ReasoningEdgeType.GOVERNED_BY
                        edge(issue_node, issue_relation, target, "authority_support", [analysis.issue_id], "issue_governed_by_authority", GraphConfidence.SUPPORTED, authority_ids=[authority_id])

        argument_nodes: dict[str, str] = {}
        for argument in state.legal_arguments:
            argument_nodes[argument.id] = node(ReasoningNodeType.ARGUMENT, argument.id, f"{argument.side.value.title()} argument", SourceCategory.SYSTEM, text=argument.claim, metadata={"side": argument.side.value})
            if argument.issue_id in issue_nodes:
                relation = ReasoningEdgeType.ARGUES_AGAINST if argument.side.value == "opposing" else ReasoningEdgeType.ARGUES_FOR
                edge(argument_nodes[argument.id], relation, issue_nodes[argument.issue_id], "adversarial_reasoning", [argument.id, argument.issue_id], "argument_position")
            for fact_id in argument.adverse_fact_ids:
                if fact_id in fact_nodes: edge(argument_nodes[argument.id], ReasoningEdgeType.CONTRADICTED_BY, fact_nodes[fact_id], "adversarial_reasoning", [argument.id, fact_id], "argument_factual_weakness", GraphConfidence.TENTATIVE)
            for fact_id in argument.supporting_fact_ids:
                if fact_id in fact_nodes: edge(argument_nodes[argument.id], ReasoningEdgeType.SUPPORTED_BY, fact_nodes[fact_id], "adversarial_reasoning", [argument.id, fact_id], "argument_factual_support", GraphConfidence.TENTATIVE)
            for support in argument.authority_support:
                for authority_id in support.chunk_ids:
                    if authority_id in authority_nodes:
                        target = authority_nodes[authority_id]
                        relation = ReasoningEdgeType.OPPOSED_BY_PRECEDENT if graph.nodes[target].node_type == ReasoningNodeType.JUDGMENT and argument.side.value == "opposing" else ReasoningEdgeType.SUPPORTED_BY_PRECEDENT if graph.nodes[target].node_type == ReasoningNodeType.JUDGMENT else ReasoningEdgeType.SUPPORTED_BY_STATUTE
                        edge(argument_nodes[argument.id], relation, target, "adversarial_reasoning", [argument.id], "argument_legal_support", GraphConfidence.SUPPORTED, authority_ids=[authority_id])

        for contradiction in state.contradictions:
            contradiction_node = node(ReasoningNodeType.CONTRADICTION, contradiction.id, "Unresolved contradiction", SourceCategory.SYSTEM, text=contradiction.description, metadata={"type": contradiction.contradiction_type.value if contradiction.contradiction_type else None, "status": contradiction.status.value})
            for ref in [contradiction.left_ref, contradiction.right_ref, *contradiction.related_fact_ids]:
                if ref and ref in fact_nodes: edge(contradiction_node, ReasoningEdgeType.CONTRADICTED_BY, fact_nodes[ref], "contradiction_analysis", [contradiction.id, ref], "contradiction_reference", GraphConfidence.UNRESOLVED)
            for issue_id in contradiction.issue_ids:
                if issue_id in issue_nodes: edge(contradiction_node, ReasoningEdgeType.RELEVANT_TO, issue_nodes[issue_id], "contradiction_analysis", [contradiction.id, issue_id], "contradiction_relevant_to_issue", GraphConfidence.UNRESOLVED)

        for gap in state.research_gaps:
            gap_node = node(ReasoningNodeType.RESEARCH_GAP, gap.id, gap.gap_type.value.replace("_", " ").title(), SourceCategory.SYSTEM, text=gap.description, metadata={"retryable": gap.retryable, "occurrence_count": gap.occurrence_count, "required_document_or_domain": gap.required_document_or_domain})
            if gap.research_question_id in question_nodes: edge(question_nodes[gap.research_question_id], ReasoningEdgeType.BLOCKED_BY, gap_node, "research_gap", [gap.id], "question_blocked_by_gap", GraphConfidence.UNRESOLVED)
            if gap.issue_id in issue_nodes: edge(gap_node, ReasoningEdgeType.RELEVANT_TO, issue_nodes[gap.issue_id], "research_gap", [gap.id, gap.issue_id], "gap_relevant_to_issue", GraphConfidence.UNRESOLVED)
            for missing in state.missing_facts:
                if missing.id in gap.description or missing.id in gap.reason:
                    edge(gap_node, ReasoningEdgeType.DEPENDS_ON, missing_nodes[missing.id], "research_gap", [gap.id, missing.id], "gap_depends_on_missing_fact", GraphConfidence.UNRESOLVED)

        material_nodes: dict[str, str] = {}
        for material in state.material_fact_analyses:
            material_nodes[material.id] = node(ReasoningNodeType.MATERIAL_FACT, material.id, "Material uncertainty", SourceCategory.SYSTEM, text=material.description, metadata={"current_status": material.current_status.value, "fact_ref": material.fact_ref})
            for issue_id in material.issue_ids:
                if issue_id in issue_nodes: edge(material_nodes[material.id], ReasoningEdgeType.MATERIAL_TO, issue_nodes[issue_id], "material_fact_analysis", [material.id, issue_id], "material_fact_to_issue", GraphConfidence.UNRESOLVED)
        for scenario in state.case_turn_scenarios:
            scenario_node = node(ReasoningNodeType.CASE_TURN_SCENARIO, scenario.id, scenario.title, SourceCategory.SYSTEM, text=scenario.assumption, hypothetical=True, metadata={"legal_impact": scenario.legal_impact, "uncertainty": scenario.uncertainty})
            trigger = material_nodes.get(scenario.triggering_fact)
            if trigger: edge(trigger, ReasoningEdgeType.CHANGES_IF, scenario_node, "case_turn_engine", [scenario.id, scenario.triggering_fact], "material_fact_changes_if", GraphConfidence.TENTATIVE)
            for issue_id in scenario.issue_ids:
                if issue_id in issue_nodes: edge(scenario_node, ReasoningEdgeType.RELEVANT_TO, issue_nodes[issue_id], "case_turn_engine", [scenario.id, issue_id], "scenario_relevant_to_issue", GraphConfidence.TENTATIVE)
            for dependency in scenario.affected_arguments:
                if dependency in argument_nodes:
                    edge(scenario_node, ReasoningEdgeType.DEPENDS_ON, argument_nodes[dependency], "case_turn_engine", [scenario.id, dependency], "scenario_depends_on_argument", GraphConfidence.TENTATIVE)

        if self.case_law_repository:
            for reference in getattr(self.case_law_repository, "judgment_references", {}).values():
                if not reference.target_judgment_id: continue
                source = next((value for value in authority_nodes.values() if graph.nodes[value].canonical_id == reference.from_judgment_id), None)
                target = next((value for value in authority_nodes.values() if graph.nodes[value].canonical_id == reference.target_judgment_id), None)
                if source and target: edge(source, ReasoningEdgeType.CITES, target, "resolved_judgment_reference", [reference.reference_id], "resolved_case_citation", GraphConfidence.CONFIRMED, authority_ids=[reference.from_judgment_id, reference.target_judgment_id])

        graph.build_ms = round((time.perf_counter() - started) * 1000, 3)
        return graph


class CaseReasoningGraphValidator:
    factual_nodes = {ReasoningNodeType.CASE_FACT, ReasoningNodeType.CANDIDATE_DOCUMENT_FACT, ReasoningNodeType.MATERIAL_FACT}
    legal_nodes = {ReasoningNodeType.STATUTE_PROVISION, ReasoningNodeType.JUDGMENT, ReasoningNodeType.JUDGMENT_PARAGRAPH}

    def validate(self, graph: CaseReasoningGraph, evidence_repository: Any | None = None, legal_repository: Any | None = None, case_law_repository: Any | None = None) -> GraphValidationResult:
        started = time.perf_counter(); issues: list[GraphValidationIssue] = []
        for edge in graph.edges.values():
            source, target = graph.nodes.get(edge.source_node_id), graph.nodes.get(edge.target_node_id)
            if not source or not target:
                issues.append(GraphValidationIssue(code="unknown_node", message="Edge references an unknown node.", object_id=edge.edge_id)); continue
            if source.case_id != graph.case_id or target.case_id != graph.case_id or edge.case_id != graph.case_id:
                issues.append(GraphValidationIssue(code="cross_case_edge", message="Edge crosses case scope.", object_id=edge.edge_id))
            if edge.edge_type in {ReasoningEdgeType.SUPPORTED_BY_STATUTE, ReasoningEdgeType.GOVERNED_BY} and target.node_type != ReasoningNodeType.STATUTE_PROVISION:
                issues.append(GraphValidationIssue(code="invalid_statute_support", message="Statutory support must target a statute provision.", object_id=edge.edge_id))
            if edge.edge_type in {ReasoningEdgeType.SUPPORTED_BY_PRECEDENT, ReasoningEdgeType.OPPOSED_BY_PRECEDENT} and target.node_type not in {ReasoningNodeType.JUDGMENT, ReasoningNodeType.JUDGMENT_PARAGRAPH}:
                issues.append(GraphValidationIssue(code="invalid_precedent_support", message="Precedent support must target a judgment or paragraph.", object_id=edge.edge_id))
            if source.node_type in self.factual_nodes and edge.edge_type in {ReasoningEdgeType.SUPPORTED_BY_STATUTE, ReasoningEdgeType.SUPPORTED_BY_PRECEDENT}:
                issues.append(GraphValidationIssue(code="legal_authority_as_fact_proof", message="Legal authority cannot prove a factual event.", object_id=edge.edge_id))
            if source.node_type == ReasoningNodeType.LEGAL_PROPOSITION and edge.edge_type == ReasoningEdgeType.SUPPORTED_BY and target.node_type == ReasoningNodeType.EVIDENCE_CHUNK:
                issues.append(GraphValidationIssue(code="evidence_as_legal_authority", message="Evidence cannot establish a legal proposition.", object_id=edge.edge_id))
            if not edge.provenance.source_object_ids or not edge.provenance.rule_id:
                issues.append(GraphValidationIssue(code="missing_provenance", message="Every edge needs source objects and a rule.", object_id=edge.edge_id))
        for node in graph.nodes.values():
            if node.case_id != graph.case_id:
                issues.append(GraphValidationIssue(code="cross_case_node", message="Node crosses case scope.", object_id=node.node_id))
            if node.node_type == ReasoningNodeType.CANDIDATE_DOCUMENT_FACT and node.metadata.get("auto_promoted"):
                issues.append(GraphValidationIssue(code="candidate_promoted", message="Candidate document fact was silently promoted.", object_id=node.node_id))
            if node.node_type == ReasoningNodeType.CASE_TURN_SCENARIO and not node.hypothetical:
                issues.append(GraphValidationIssue(code="scenario_as_fact", message="Hypothetical scenario lost its status.", object_id=node.node_id))
            if node.node_type == ReasoningNodeType.EVIDENCE_CHUNK and evidence_repository:
                try:
                    chunk = evidence_repository.get_chunk(UUID(node.canonical_id))
                    if not chunk or chunk.case_id != graph.case_id: issues.append(GraphValidationIssue(code="unknown_evidence", message="Evidence node is absent or belongs to another case.", object_id=node.node_id))
                    elif hashlib.sha256(chunk.normalized_text.encode()).hexdigest() != chunk.content_hash or node.text != chunk.exact_text:
                        issues.append(GraphValidationIssue(code="untraceable_evidence_quote", message="Evidence text does not match its stored exact quote and content hash.", object_id=node.node_id))
                except ValueError: issues.append(GraphValidationIssue(code="unknown_evidence", message="Evidence node has invalid identity.", object_id=node.node_id))
            if node.node_type == ReasoningNodeType.STATUTE_PROVISION and legal_repository:
                try:
                    if UUID(node.canonical_id) not in getattr(legal_repository, "nodes", {}): issues.append(GraphValidationIssue(code="unknown_statute", message="Statute provision node is unknown.", object_id=node.node_id))
                except ValueError: issues.append(GraphValidationIssue(code="unknown_statute", message="Statute provision identity is invalid.", object_id=node.node_id))
            if node.node_type == ReasoningNodeType.JUDGMENT and case_law_repository and node.canonical_id not in getattr(case_law_repository, "judgments", {}):
                issues.append(GraphValidationIssue(code="unknown_judgment", message="Judgment node is unknown.", object_id=node.node_id))
            if node.node_type == ReasoningNodeType.JUDGMENT_PARAGRAPH and case_law_repository:
                try:
                    paragraph = getattr(case_law_repository, "paragraphs", {}).get(UUID(node.canonical_id))
                    if not paragraph: issues.append(GraphValidationIssue(code="unknown_paragraph", message="Judgment paragraph node is unknown.", object_id=node.node_id))
                    elif paragraph.text != node.text or paragraph.judgment_id != node.metadata.get("judgment_id"):
                        issues.append(GraphValidationIssue(code="invalid_paragraph_provenance", message="Judgment paragraph text or parent identity does not match the corpus.", object_id=node.node_id))
                except ValueError: issues.append(GraphValidationIssue(code="unknown_paragraph", message="Judgment paragraph identity is invalid.", object_id=node.node_id))
            if node.node_type == ReasoningNodeType.LEGAL_PROPOSITION:
                support = [edge for edge in graph.edges.values() if edge.source_node_id == node.node_id and edge.edge_type in {ReasoningEdgeType.SUPPORTED_BY_STATUTE, ReasoningEdgeType.SUPPORTED_BY_PRECEDENT}]
                if not support: issues.append(GraphValidationIssue(code="unsupported_legal_proposition", message="Legal proposition has no validated legal authority.", object_id=node.node_id))
        graph.validation_ms = round((time.perf_counter() - started) * 1000, 3)
        node_issue_codes = {"candidate_promoted", "scenario_as_fact", "cross_case_node", "unknown_evidence", "untraceable_evidence_quote", "unknown_statute", "unknown_judgment", "unknown_paragraph", "invalid_paragraph_provenance", "unsupported_legal_proposition"}
        invalid_edges = sum(issue.code not in node_issue_codes for issue in issues)
        orphan = sum(issue.code in {"unknown_node", "unknown_evidence", "unknown_statute", "unknown_judgment", "unknown_paragraph"} for issue in issues)
        fabricated_nodes = sum(issue.code in {"cross_case_node", "unknown_evidence", "unknown_statute", "unknown_judgment", "unknown_paragraph"} for issue in issues)
        fabricated_edges = sum(issue.code in {"unknown_node", "cross_case_edge", "missing_provenance"} for issue in issues)
        return GraphValidationResult(valid=not issues, issues=issues, invalid_edges=invalid_edges, orphan_references=orphan, fabricated_graph_nodes=fabricated_nodes, fabricated_graph_edges=fabricated_edges)


class CaseGraphQueryService:
    def __init__(self, graph: CaseReasoningGraph, max_depth: int = 3, max_nodes: int = 100):
        self.graph = graph; self.max_depth = max_depth; self.max_nodes = max_nodes
        self.outgoing: dict[str, list[ReasoningEdge]] = {}; self.incoming: dict[str, list[ReasoningEdge]] = {}
        for edge in graph.edges.values():
            self.outgoing.setdefault(edge.source_node_id, []).append(edge); self.incoming.setdefault(edge.target_node_id, []).append(edge)
        for values in [*self.outgoing.values(), *self.incoming.values()]: values.sort(key=lambda item: item.edge_id)

    def neighbors(self, node_id: str, edge_types: set[ReasoningEdgeType] | None = None) -> list[tuple[ReasoningEdge, ReasoningNode]]:
        values: list[tuple[ReasoningEdge, ReasoningNode]] = []
        for edge in self.outgoing.get(node_id, []):
            if not edge_types or edge.edge_type in edge_types: values.append((edge, self.graph.nodes[edge.target_node_id]))
        for edge in self.incoming.get(node_id, []):
            if not edge_types or edge.edge_type in edge_types: values.append((edge, self.graph.nodes[edge.source_node_id]))
        return values

    def trace_provenance(self, node_id: str, allowed_edge_types: set[ReasoningEdgeType] | None = None) -> ProvenanceTrace:
        if node_id not in self.graph.nodes: raise KeyError(node_id)
        visited = {node_id}; nodes = [self.graph.nodes[node_id]]; edges: list[ReasoningEdge] = []
        queue = deque([(node_id, 0)]); truncated = False
        while queue:
            current, depth = queue.popleft()
            if depth >= self.max_depth: continue
            for edge, other in self.neighbors(current, allowed_edge_types):
                if edge.edge_id not in {item.edge_id for item in edges}: edges.append(edge)
                if other.node_id in visited: continue
                if len(visited) >= self.max_nodes: truncated = True; queue.clear(); break
                visited.add(other.node_id); nodes.append(other); queue.append((other.node_id, depth + 1))
        return ProvenanceTrace(origin_node_id=node_id, nodes=nodes, edges=edges, truncated=truncated)

    def _related(self, node_id: str, types: set[ReasoningNodeType], edges: set[ReasoningEdgeType]) -> list[ReasoningNode]:
        return [node for _, node in self.neighbors(node_id, edges) if node.node_type in types]

    def get_support_for_fact(self, fact_id: str) -> list[ReasoningNode]: return self._related(graph_node_id(ReasoningNodeType.CASE_FACT, fact_id), {ReasoningNodeType.EVIDENCE_CHUNK, ReasoningNodeType.CANDIDATE_DOCUMENT_FACT}, {ReasoningEdgeType.SUPPORTED_BY, ReasoningEdgeType.MENTIONED_BY})
    def get_contradictions_for_fact(self, fact_id: str) -> list[ReasoningNode]: return self._related(graph_node_id(ReasoningNodeType.CASE_FACT, fact_id), {ReasoningNodeType.EVIDENCE_CHUNK, ReasoningNodeType.CANDIDATE_DOCUMENT_FACT, ReasoningNodeType.CONTRADICTION}, {ReasoningEdgeType.CONTRADICTED_BY})
    def get_authorities_for_issue(self, issue_id: str) -> list[ReasoningNode]: return self._related(graph_node_id(ReasoningNodeType.ISSUE, issue_id), {ReasoningNodeType.STATUTE_PROVISION, ReasoningNodeType.JUDGMENT, ReasoningNodeType.JUDGMENT_PARAGRAPH}, {ReasoningEdgeType.GOVERNED_BY, ReasoningEdgeType.SUPPORTED_BY_STATUTE, ReasoningEdgeType.SUPPORTED_BY_PRECEDENT, ReasoningEdgeType.OPPOSED_BY_PRECEDENT})
    def get_evidence_for_issue(self, issue_id: str) -> list[ReasoningNode]: return [node for node in self.trace_provenance(graph_node_id(ReasoningNodeType.ISSUE, issue_id), {ReasoningEdgeType.RAISES_ISSUE, ReasoningEdgeType.ARGUES_FOR, ReasoningEdgeType.ARGUES_AGAINST, ReasoningEdgeType.SUPPORTED_BY, ReasoningEdgeType.CONTRADICTED_BY, ReasoningEdgeType.DERIVED_FROM}).nodes if node.node_type == ReasoningNodeType.EVIDENCE_CHUNK]
    def get_arguments_for_issue(self, issue_id: str) -> list[ReasoningNode]: return self._related(graph_node_id(ReasoningNodeType.ISSUE, issue_id), {ReasoningNodeType.ARGUMENT}, {ReasoningEdgeType.ARGUES_FOR, ReasoningEdgeType.ARGUES_AGAINST})
    def get_unresolved_dependencies(self, issue_id: str) -> list[ReasoningNode]: return [node for node in self.trace_provenance(graph_node_id(ReasoningNodeType.ISSUE, issue_id), {ReasoningEdgeType.BLOCKED_BY, ReasoningEdgeType.DEPENDS_ON, ReasoningEdgeType.MATERIAL_TO, ReasoningEdgeType.RELEVANT_TO}).nodes if node.node_type in {ReasoningNodeType.MISSING_FACT, ReasoningNodeType.RESEARCH_GAP, ReasoningNodeType.MATERIAL_FACT, ReasoningNodeType.CONTRADICTION}]
    def get_case_turns(self, issue_id: str) -> list[ReasoningNode]: return self._related(graph_node_id(ReasoningNodeType.ISSUE, issue_id), {ReasoningNodeType.CASE_TURN_SCENARIO}, {ReasoningEdgeType.RELEVANT_TO})


class SupportMatrixService:
    def generate(self, graph: CaseReasoningGraph, issue_id: str) -> IssueSupportMatrix:
        started = time.perf_counter(); issue_node_id = graph_node_id(ReasoningNodeType.ISSUE, issue_id)
        if issue_node_id not in graph.nodes: raise KeyError(issue_id)
        query = CaseGraphQueryService(graph, max_depth=3, max_nodes=200)
        trace = query.trace_provenance(issue_node_id)
        connected = {node.node_id: node for node in trace.nodes}
        def nodes_of(*types: ReasoningNodeType) -> list[ReasoningNode]: return sorted((n for n in connected.values() if n.node_type in types), key=lambda n: n.node_id)
        supporting_evidence: dict[str, ReasoningNode] = {}; contradicting_evidence: dict[str, ReasoningNode] = {}
        adverse_precedent: dict[str, ReasoningNode] = {}
        for edge in trace.edges:
            target = graph.nodes[edge.target_node_id]
            if target.node_type == ReasoningNodeType.EVIDENCE_CHUNK:
                if edge.edge_type == ReasoningEdgeType.CONTRADICTED_BY: contradicting_evidence[target.node_id] = target
                elif edge.edge_type in {ReasoningEdgeType.SUPPORTED_BY, ReasoningEdgeType.MENTIONED_BY}: supporting_evidence[target.node_id] = target
            if target.node_type in {ReasoningNodeType.JUDGMENT, ReasoningNodeType.JUDGMENT_PARAGRAPH} and edge.edge_type == ReasoningEdgeType.OPPOSED_BY_PRECEDENT:
                adverse_precedent[target.node_id] = target
        sufficiency = EvidenceSufficiency.CONFLICTING if contradicting_evidence else EvidenceSufficiency.SUFFICIENT_FOR_PRELIMINARY_ANALYSIS if len({n.metadata.get("document_id") for n in supporting_evidence.values()}) >= 2 else EvidenceSufficiency.PARTIAL if supporting_evidence else EvidenceSufficiency.INSUFFICIENT
        evidence_gaps = ["Inspected evidence conflicts and remains unresolved."] if sufficiency == EvidenceSufficiency.CONFLICTING else ["Only one independent supporting document is linked."] if sufficiency == EvidenceSufficiency.PARTIAL else ["No inspected supporting evidence is linked to this issue."] if sufficiency == EvidenceSufficiency.INSUFFICIENT else []
        result = IssueSupportMatrix(issue_id=issue_id, issue=graph.nodes[issue_node_id].label, established_facts=nodes_of(ReasoningNodeType.CASE_FACT), candidate_facts=nodes_of(ReasoningNodeType.CANDIDATE_DOCUMENT_FACT), supporting_evidence=list(supporting_evidence.values()), contradicting_evidence=list(contradicting_evidence.values()), missing_facts=nodes_of(ReasoningNodeType.MISSING_FACT), statutes=nodes_of(ReasoningNodeType.STATUTE_PROVISION), supporting_precedent=[item for item in nodes_of(ReasoningNodeType.JUDGMENT, ReasoningNodeType.JUDGMENT_PARAGRAPH) if item.node_id not in adverse_precedent], adverse_precedent=list(adverse_precedent.values()), research_gaps=nodes_of(ReasoningNodeType.RESEARCH_GAP), evidence_gaps=evidence_gaps, arguments=nodes_of(ReasoningNodeType.ARGUMENT), case_turns=nodes_of(ReasoningNodeType.CASE_TURN_SCENARIO), evidence_sufficiency=sufficiency)
        result.generated_ms = round((time.perf_counter() - started) * 1000, 3); return result


class GroundedSynthesisValidator:
    """Reject explicit citations or quotations that cannot be traced to validated graph sources."""

    def validate(self, text: str, state: CaseState, graph: CaseReasoningGraph) -> SynthesisClaimValidationResult:
        authority_text = " ".join(
            filter(None, (" ".join([item.title, item.citation or "", item.exact_text or ""]) for item in state.retrieved_authorities))
        ).casefold()
        unsupported_legal: list[str] = []
        for match in re.finditer(r"\b(?:section|article)\s+\d+[a-z]?(?:\([0-9a-z]+\))*\b", text, re.IGNORECASE):
            if match.group(0).casefold() not in authority_text:
                unsupported_legal.append(match.group(0))
        source_texts = [state.raw_intake, *(node.text or "" for node in graph.nodes.values() if node.node_type == ReasoningNodeType.EVIDENCE_CHUNK)]
        unsupported_quotes = [quoted for quoted in re.findall(r'[“\"]([^”\"]{20,})[”\"]', text) if not any(quoted in source for source in source_texts)]
        return SynthesisClaimValidationResult(valid=not unsupported_legal and not unsupported_quotes, unsupported_legal_claims=unsupported_legal, unsupported_evidence_quotes=unsupported_quotes)
