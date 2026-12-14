from __future__ import annotations

import hashlib
import math
import re
from datetime import date, datetime, timezone
from enum import Enum
from urllib.parse import urlparse
from uuid import UUID, NAMESPACE_URL, uuid4, uuid5

from pydantic import BaseModel, Field, field_validator, model_validator

from app.legal.trace import RetrievalTrace
from app.legal.models import StoredEmbedding


class CourtLevel(str, Enum):
    SUPREME_COURT = "supreme_court"
    HIGH_COURT = "high_court"
    TRIBUNAL = "tribunal"
    DISTRICT_COURT = "district_court"
    OTHER = "other"


class JudicialAuthorityClass(str, Enum):
    SUPREME_COURT = "supreme_court"
    HIGH_COURT = "high_court"
    TRIBUNAL = "tribunal"
    LOWER_COURT = "lower_court"


class PrecedentStatus(str, Enum):
    GOOD_LAW = "good_law"
    OVERRULED = "overruled"
    PARTIALLY_OVERRULED = "partially_overruled"
    DISTINGUISHED = "distinguished"
    DOUBTED = "doubted"
    FOLLOWED = "followed"
    REFERRED = "referred"
    UNKNOWN = "unknown"


class BindingStatus(str, Enum):
    BINDING = "binding"
    PERSUASIVE = "persuasive"
    NOT_APPLICABLE = "not_applicable"
    UNKNOWN = "unknown"


class JudgmentStatus(str, Enum):
    FINAL = "final"
    INTERIM = "interim"
    UNKNOWN = "unknown"


class JudgmentTextKind(str, Enum):
    JUDGMENT_TEXT = "judgment_text"
    OFFICIAL_SUMMARY = "official_summary"
    SYSTEM_SUMMARY = "system_summary"


class JudgmentRelationType(str, Enum):
    CITES = "cites"
    FOLLOWS = "follows"
    DISTINGUISHES = "distinguishes"
    OVERRULES = "overrules"
    REFERS_TO = "refers_to"


class NoResultReason(str, Enum):
    """Reason for no results in case-law retrieval."""
    NO_RELEVANT_PRECEDENT = "no_relevant_precedent"
    CORPUS_COVERAGE_GAP = "corpus_coverage_gap"
    RETRIEVAL_GAP = "retrieval_gap"


class StatuteReferenceSource(str, Enum):
    DETERMINISTIC = "deterministic"
    CURATED = "curated"
    VALIDATED_MODEL = "validated_model"


class ResolutionStatus(str, Enum):
    RESOLVED = "resolved"
    AMBIGUOUS = "ambiguous"
    UNRESOLVED = "unresolved"


class ResearchAuthorityNeed(str, Enum):
    STATUTE = "statute"
    CASE_LAW = "case_law"
    CONSTITUTION = "constitution"
    PROCEDURE = "procedure"


class Court(BaseModel):
    court_id: str
    name: str
    short_name: str
    court_level: CourtLevel
    jurisdiction: str
    parent_jurisdiction: str | None = None
    authority_rank: int = Field(ge=0, le=100)
    is_constitutional_court: bool = False


class CaseParty(BaseModel):
    name: str
    role: str | None = None


class BenchMember(BaseModel):
    name: str
    designation: str | None = None
    is_author: bool | None = None


class Judgment(BaseModel):
    judgment_id: str
    case_name: str
    court_id: str
    decision_date: date
    canonical_url: str
    source_id: str
    neutral_citation: str | None = None
    reporter_citations: list[str] = Field(default_factory=list)
    case_number: str | None = None
    case_type: str | None = None
    jurisdiction: str = "India"
    bench_size: int | None = Field(default=None, ge=1)
    constitution_bench: bool | None = None
    judges: list[BenchMember] = Field(default_factory=list)
    parties: list[CaseParty] = Field(default_factory=list)
    language: str = "en"
    status: JudgmentStatus = JudgmentStatus.UNKNOWN
    precedent_status: PrecedentStatus = PrecedentStatus.UNKNOWN

    @field_validator("case_name")
    @classmethod
    def meaningful_case_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 5:
            raise ValueError("case_name is too short")
        return value

    @model_validator(mode="after")
    def validate_identity(self) -> "Judgment":
        if not (self.neutral_citation or self.reporter_citations or self.case_number):
            raise ValueError("A judgment needs a neutral citation, reporter citation, or case number.")
        if self.bench_size is not None and self.judges and self.bench_size != len(self.judges):
            raise ValueError("bench_size must match sourced judges when both are supplied.")
        return self

    @property
    def citation_label(self) -> str:
        if self.neutral_citation:
            return f"{self.case_name}, {self.neutral_citation}"
        if self.reporter_citations:
            return f"{self.case_name}, {self.reporter_citations[0]}"
        return f"{self.case_name}, {self.case_number}, {self.decision_date.isoformat()}"

    @property
    def authority_class(self) -> JudicialAuthorityClass:
        return JudicialAuthorityClass.SUPREME_COURT if self.court_id == "sci" else JudicialAuthorityClass.HIGH_COURT


class JudgmentVersion(BaseModel):
    version_id: UUID = Field(default_factory=uuid4)
    judgment_id: str
    source_url: str
    source_hash: str
    content_hash: str
    artifact_media_type: str = "application/pdf"
    ingested_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    text_kind: JudgmentTextKind = JudgmentTextKind.JUDGMENT_TEXT


class JudgmentParagraph(BaseModel):
    paragraph_id: UUID
    judgment_id: str
    version_id: UUID
    paragraph_number: str | None = None
    text: str
    sequence: int = Field(ge=1)
    page: int | None = Field(default=None, ge=1)
    heading: str | None = None
    stable_path: str
    content_hash: str


class StatuteReference(BaseModel):
    reference_id: UUID = Field(default_factory=uuid4)
    judgment_id: str
    document_id: str | None = None
    act_name: str
    provision_type: str
    provision: str
    referenced_paragraph_ids: list[UUID] = Field(default_factory=list)
    confidence: float = Field(default=1.0, ge=0, le=1)
    source: StatuteReferenceSource = StatuteReferenceSource.DETERMINISTIC


class JudgmentReference(BaseModel):
    reference_id: UUID = Field(default_factory=uuid4)
    from_judgment_id: str
    target_judgment_id: str | None = None
    cited_label: str
    relation: JudgmentRelationType = JudgmentRelationType.CITES
    referenced_paragraph_ids: list[UUID] = Field(default_factory=list)
    source: StatuteReferenceSource = StatuteReferenceSource.DETERMINISTIC


class JudgmentTreatment(BaseModel):
    treatment_id: UUID = Field(default_factory=uuid4)
    from_judgment_id: str
    to_judgment_id: str
    relation: JudgmentRelationType
    status_effect: PrecedentStatus = PrecedentStatus.UNKNOWN
    source_paragraph_ids: list[UUID] = Field(default_factory=list)
    source_url: str


class ResolvedStatuteReference(BaseModel):
    """A statute reference from a judgment resolved to a corpus document/node."""
    reference_id: UUID = Field(default_factory=uuid4)
    judgment_id: str
    raw_reference: str
    normalized_reference: str
    document_id: str | None = None
    legal_node_id: UUID | None = None
    provision_label: str
    confidence: float = Field(default=1.0, ge=0, le=1)
    resolution_status: ResolutionStatus = ResolutionStatus.UNRESOLVED
    source_paragraph_ids: list[UUID] = Field(default_factory=list)


class ResolvedJudgmentReference(BaseModel):
    """A case citation from a judgment resolved to a corpus judgment."""
    reference_id: UUID = Field(default_factory=uuid4)
    source_judgment_id: str
    target_judgment_id: str | None = None
    raw_citation: str
    citation_label: str
    relation: JudgmentRelationType = JudgmentRelationType.CITES
    resolution_status: ResolutionStatus = ResolutionStatus.UNRESOLVED
    source_paragraph_ids: list[UUID] = Field(default_factory=list)


class JudgmentChunk(BaseModel):
    chunk_id: UUID
    judgment_id: str
    version_id: UUID
    paragraph_ids: list[UUID] = Field(min_length=1)
    exact_text: str
    retrieval_context: str
    court_id: str
    court_level: CourtLevel
    decision_date: date
    case_name: str
    citation_label: str
    statute_references: list[str] = Field(default_factory=list)
    precedent_status: PrecedentStatus = PrecedentStatus.UNKNOWN
    source_url: str
    authority_class: JudicialAuthorityClass
    content_hash: str
    embeddings: dict[str, StoredEmbedding] = Field(default_factory=dict)


class JudgmentParseResult(BaseModel):
    paragraphs: list[JudgmentParagraph]
    statute_references: list[StatuteReference]
    judgment_references: list[JudgmentReference]


class StatuteReferenceResolver:
    """Resolves statute references from judgments to the statutory corpus."""
    
    def __init__(self, legal_repository: "LegalCorpusRepository"):
        self.legal_repository = legal_repository
        self._build_lookup_maps()
    
    def _build_lookup_maps(self) -> None:
        self._doc_by_id = {doc.document_id: doc for doc in self.legal_repository.list_documents()}
        self._doc_by_short_title = {doc.short_title.lower(): doc for doc in self.legal_repository.list_documents()}
        self._doc_by_title = {doc.title.lower(): doc for doc in self.legal_repository.list_documents()}
        
    def resolve(self, ref: StatuteReference) -> ResolvedStatuteReference:
        """Resolve a statute reference to a corpus document/node."""
        normalized = self._normalize_act_name(ref.act_name)
        
        # Try exact document ID match first
        doc = None
        if ref.document_id and ref.document_id in self._doc_by_id:
            doc = self._doc_by_id[ref.document_id]
        # Try short title match
        elif normalized in self._doc_by_short_title:
            doc = self._doc_by_short_title[normalized]
        # Try title match
        elif normalized in self._doc_by_title:
            doc = self._doc_by_title[normalized]
        # Try fuzzy match on act name
        else:
            doc = self._fuzzy_match_document(normalized)
        
        if doc is None:
            return ResolvedStatuteReference(
                judgment_id=ref.judgment_id,
                raw_reference=f"{ref.act_name} {ref.provision_type} {ref.provision}",
                normalized_reference=f"{normalized} {ref.provision_type} {ref.provision}",
                provision_label=f"{ref.provision_type} {ref.provision}",
                confidence=0.0,
                resolution_status=ResolutionStatus.UNRESOLVED,
                source_paragraph_ids=ref.referenced_paragraph_ids,
            )
        
        # Try to find the specific node
        node = self._find_node(doc, ref.provision_type, ref.provision)
        
        if node is None:
            # Document found but provision not found - ambiguous
            return ResolvedStatuteReference(
                judgment_id=ref.judgment_id,
                raw_reference=f"{ref.act_name} {ref.provision_type} {ref.provision}",
                normalized_reference=f"{normalized} {ref.provision_type} {ref.provision}",
                document_id=doc.document_id,
                provision_label=f"{ref.provision_type} {ref.provision}",
                confidence=0.5,
                resolution_status=ResolutionStatus.AMBIGUOUS,
                source_paragraph_ids=ref.referenced_paragraph_ids,
            )
        
        # Fully resolved
        return ResolvedStatuteReference(
            judgment_id=ref.judgment_id,
            raw_reference=f"{ref.act_name} {ref.provision_type} {ref.provision}",
            normalized_reference=f"{normalized} {ref.provision_type} {ref.provision}",
            document_id=doc.document_id,
            legal_node_id=node.node_id,
            provision_label=f"{ref.provision_type} {ref.provision}",
            confidence=0.95,
            resolution_status=ResolutionStatus.RESOLVED,
            source_paragraph_ids=ref.referenced_paragraph_ids,
        )
    
    def _normalize_act_name(self, act_name: str) -> str:
        """Normalize act name for matching."""
        normalized = " ".join(act_name.lower().split())
        # Remove common prefixes
        normalized = re.sub(r"^the\s+", "", normalized)
        normalized = re.sub(r"\s+act\s*$", "", normalized)
        normalized = re.sub(r"\s+\d{4}\s*$", "", normalized)
        return normalized.strip()
    
    def _fuzzy_match_document(self, normalized_act: str) -> "LegalDocument | None":
        """Fuzzy match against known documents."""
        for doc in self.legal_repository.list_documents():
            short_lower = doc.short_title.lower()
            title_lower = doc.title.lower()
            if normalized_act in short_lower or short_lower in normalized_act:
                return doc
            if normalized_act in title_lower or title_lower in normalized_act:
                return doc
        return None
    
    def _find_node(self, doc: "LegalDocument", provision_type: str, provision: str) -> "LegalNode | None":
        """Find the specific legal node for a provision."""
        versions = getattr(self.legal_repository, "versions", {})
        nodes = getattr(self.legal_repository, "nodes", {})
        
        # Get the latest version of this document
        doc_versions = [v for v in versions.values() if v.document_id == doc.document_id]
        if not doc_versions:
            return None
        latest_version = max(doc_versions, key=lambda v: v.ingested_at)
        
        # Find nodes in this version
        version_nodes = [n for n in nodes.values() if n.document_version_id == latest_version.version_id]
        
        node_type = NodeType.SECTION if provision_type.lower() == "section" else NodeType.ARTICLE
        
        for node in version_nodes:
            if node.node_type == node_type and node.ordinal == provision:
                return node
            # Also check legal_path
            expected_path_part = f"{provision_type.lower()}-{provision.lower()}"
            if expected_path_part in node.legal_path.lower():
                return node
        return None


class JudgmentReferenceResolver:
    """Resolves case-to-case citations from judgments to the case-law corpus."""
    
    def __init__(self, case_repository: "CaseLawRepository"):
        self.case_repository = case_repository
        self._build_lookup_maps()
    
    def _build_lookup_maps(self) -> None:
        self._judgments = getattr(self.case_repository, "judgments", {})
        self._by_neutral = {}
        self._by_reporter = {}
        self._by_name = {}
        for j in self._judgments.values():
            if j.neutral_citation:
                self._by_neutral[j.neutral_citation.upper()] = j
            for rc in j.reporter_citations:
                self._by_reporter[rc.upper()] = j
            self._by_name[j.case_name.casefold()] = j
    
    def resolve(self, ref: JudgmentReference) -> ResolvedJudgmentReference:
        """Resolve a case citation to a corpus judgment."""
        citation = ref.cited_label.strip().upper()
        
        # Try neutral citation
        if citation in self._by_neutral:
            target = self._by_neutral[citation]
            return ResolvedJudgmentReference(
                source_judgment_id=ref.from_judgment_id,
                target_judgment_id=target.judgment_id,
                raw_citation=ref.cited_label,
                citation_label=target.citation_label,
                relation=ref.relation,
                resolution_status=ResolutionStatus.RESOLVED,
                source_paragraph_ids=ref.referenced_paragraph_ids,
            )
        
        # Try reporter citation
        if citation in self._by_reporter:
            target = self._by_reporter[citation]
            return ResolvedJudgmentReference(
                source_judgment_id=ref.from_judgment_id,
                target_judgment_id=target.judgment_id,
                raw_citation=ref.cited_label,
                citation_label=target.citation_label,
                relation=ref.relation,
                resolution_status=ResolutionStatus.RESOLVED,
                source_paragraph_ids=ref.referenced_paragraph_ids,
            )
        
        # Try case name fuzzy match
        name_matches = [j for name, j in self._by_name.items() if self._name_similarity(citation, name)]
        if len(name_matches) == 1:
            target = name_matches[0]
            return ResolvedJudgmentReference(
                source_judgment_id=ref.from_judgment_id,
                target_judgment_id=target.judgment_id,
                raw_citation=ref.cited_label,
                citation_label=target.citation_label,
                relation=ref.relation,
                resolution_status=ResolutionStatus.RESOLVED,
                source_paragraph_ids=ref.referenced_paragraph_ids,
            )
        elif len(name_matches) > 1:
            return ResolvedJudgmentReference(
                source_judgment_id=ref.from_judgment_id,
                raw_citation=ref.cited_label,
                citation_label=ref.cited_label,
                relation=ref.relation,
                resolution_status=ResolutionStatus.AMBIGUOUS,
                source_paragraph_ids=ref.referenced_paragraph_ids,
            )
        
        return ResolvedJudgmentReference(
            source_judgment_id=ref.from_judgment_id,
            raw_citation=ref.cited_label,
            citation_label=ref.cited_label,
            relation=ref.relation,
            resolution_status=ResolutionStatus.UNRESOLVED,
            source_paragraph_ids=ref.referenced_paragraph_ids,
        )
    
    def _name_similarity(self, citation: str, case_name: str) -> bool:
        """Check if a citation matches a case name."""
        citation_clean = citation.casefold()
        name_clean = case_name.casefold()
        # Check if key terms from citation appear in case name
        citation_tokens = set(re.findall(r"[a-z0-9]+", citation_clean))
        name_tokens = set(re.findall(r"[a-z0-9]+", name_clean))
        # Require significant overlap
        if len(citation_tokens) == 0:
            return False
        overlap = len(citation_tokens & name_tokens)
        return overlap / len(citation_tokens) >= 0.6


from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.legal.repositories import LegalCorpusRepository
    from app.legal.case_repositories import CaseLawRepository
    from app.legal.models import LegalDocument, LegalNode, NodeType
else:
    from app.legal.models import NodeType


_LEGAL_DOMAIN_TOKENS = {
    "section", "article", "act", "statute", "case", "court", "judgment", "judgement",
    "precedent", "appeal", "petition", "writ", "suit", "plaintiff", "defendant",
    "appellant", "respondent", "evidence", "witness", "contract", "agreement",
    "cheating", "fraud", "criminal", "civil", "property", "land", "loan", "debt",
    "consumer", "limitation", "arbitration", "award", "decree", "order", "injunction",
    "specific", "performance", "damages", "compensation", "liability", "negligence",
    "tort", "breach", "trust", "fiduciary", "director", "shareholder", "company",
    "corporate", "insolvency", "bankruptcy", "winding", "liquidation", "creditor",
    "secured", "unsecured", "mortgage", "charge", "pledge", "hypothecation",
    "intellectual", "property", "patent", "trademark", "copyright", "design",
    "family", "marriage", "divorce", "maintenance", "custody", "adoption",
    "succession", "will", "probate", "inheritance", "partition", "gift",
    "tax", "income", "gst", "customs", "excise", "service", "value", "added",
    "environment", "pollution", "forest", "wildlife", "coastal", "zone",
    "labour", "industrial", "dispute", "strike", "lockout", "retrenchment",
    "constitution", "fundamental", "rights", "directive", "principles", "policy",
    "parliament", "legislature", "executive", "judiciary", "supreme", "high",
    "district", "tribunal", "commission", "authority", "board", "council",
    "law", "legal", "right", "proof", "burden", "doubt", "circumstantial", "admissible", "admissibility", "certificate",
    "offence", "fir", "police", "accused", "bail", "complaint", "complainant", "quash", "quashing", "freedom", "liberty", "jurisdiction", "acknowledgment",
}


def is_legal_domain_query(query: str) -> bool:
    """Conservative check if a query appears to be in the legal domain."""
    q_lower = query.casefold()
    
    # Quick positive signals: citation patterns, case name patterns
    if _NEUTRAL_CITATION.search(query):
        return True
    if _REPORTER_CITATION.search(query):
        return True
    # Case name pattern: "X v. Y" or "X versus Y"
    if re.search(r"\bv\.?\s+[a-z]", q_lower) or re.search(r"\bversus\s+[a-z]", q_lower):
        return True
    # Case number pattern
    if re.search(r"\b(civil|criminal|writ|slp|appeal|review)\s+(appeal|petition|revision|application)\s+(no\.?|number)\s*\d+", q_lower):
        return True
    # Section/Article references
    if re.search(r"\b(section|article)\s+\d+", q_lower):
        return True
    # Act/Statute name references
    if re.search(r"\bact\b", q_lower) or re.search(r"\bstatute\b", q_lower):
        return True
    
    tokens = set(re.findall(r"[a-z0-9]+", q_lower))
    if not tokens:
        return False
    # Filter out stop words
    stop = {"a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have", "in", "is", "it", "of", "on", "or", "that", "the", "this", "to", "was", "were", "with", "v", "vs", "versus", "how", "what", "when", "where", "why", "who", "which", "best", "recipe", "weather", "forecast", "gaming", "benchmark", "cook", "picnic", "summer", "rtx", "graphics", "card"}
    legal_tokens = tokens - stop
    if not legal_tokens:
        return False
    # Check overlap with legal domain vocabulary
    overlap = len(legal_tokens & _LEGAL_DOMAIN_TOKENS)
    # Require at least 20% of meaningful tokens to be legal
    return overlap / max(len(legal_tokens), 1) >= 0.2


def classify_no_result_reason(query: str, chunks_considered: int, has_legal_tokens: bool) -> NoResultReason:
    """Classify why no results were found."""
    if not has_legal_tokens:
        return NoResultReason.NO_RELEVANT_PRECEDENT
    if chunks_considered == 0:
        return NoResultReason.CORPUS_COVERAGE_GAP
    return NoResultReason.RETRIEVAL_GAP


class CaseLawIngestionResult(BaseModel):
    judgment_id: str
    outcome: str
    version_id: UUID
    paragraphs: int
    chunks: int
    statute_references: int
    judgment_references: int


class CaseLawSearchQuery(BaseModel):
    query_text: str = Field(min_length=1, max_length=2000)
    limit: int = Field(default=5, ge=1, le=25)
    authority_types: list[JudicialAuthorityClass] = Field(default_factory=list)
    court_levels: list[CourtLevel] = Field(default_factory=list)
    court_ids: list[str] = Field(default_factory=list)
    decision_date_from: date | None = None
    decision_date_to: date | None = None
    case_name: str | None = None
    citation: str | None = None
    statute_refs: list[str] = Field(default_factory=list)
    precedent_status: list[PrecedentStatus] = Field(default_factory=list)
    jurisdiction: str | None = None
    current_case_jurisdiction: str | None = None


class CaseLawRetrievalResult(BaseModel):
    rank: int
    judgment_id: str
    chunk_id: UUID
    case_name: str
    citation_label: str
    court: Court
    decision_date: date
    bench_size: int | None = None
    binding_status: BindingStatus
    precedent_status: PrecedentStatus
    paragraph_ids: list[UUID]
    exact_text: str
    statute_references: list[str]
    source_url: str
    provenance: dict[str, str]
    relevance_signals: dict[str, float]
    warnings: list[str] = Field(default_factory=list)


class CaseLawRetrievalPacket(BaseModel):
    query: CaseLawSearchQuery
    results: list[CaseLawRetrievalResult]
    candidates_considered: int
    warnings: list[str] = Field(default_factory=list)
    no_result_reason: NoResultReason | None = None
    trace: RetrievalTrace | None = None


SUPREME_COURT_OF_INDIA = Court(
    court_id="sci",
    name="Supreme Court of India",
    short_name="SCI",
    court_level=CourtLevel.SUPREME_COURT,
    jurisdiction="India",
    authority_rank=100,
    is_constitutional_court=True,
)


def stable_judgment_id(case_name: str, decision_date: date, court_id: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", case_name.lower()).strip("-")[:72]
    digest = hashlib.sha256(f"{court_id}|{decision_date.isoformat()}|{case_name.lower()}".encode()).hexdigest()[:10]
    return f"{court_id}-{decision_date.year}-{slug}-{digest}"


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


_PROVISION = re.compile(
    r"(?P<act>(?:the\s+)?(?:Constitution(?:\s+of\s+India)?|[A-Z][A-Za-z .()'-]{2,80}?\s+Act)(?:,?\s*\d{4})?)"
    r"[^\n.;:]{0,35}?\b(?P<kind>Section|Sections|Article|Articles)\s+(?P<provision>\d+[A-Z]?(?:\([0-9A-Za-z]+\))*)",
    re.IGNORECASE,
)
_NEUTRAL_CITATION = re.compile(r"\b(?:19|20)\d{2}\s+INSC\s+\d+\b", re.IGNORECASE)
_REPORTER_CITATION = re.compile(r"\((?:19|20)\d{2}\)\s+\d+\s+SCC\s+\d+", re.IGNORECASE)


class JudgmentTextParser:
    """Paragraph-first parser. It never treats an official summary as judgment text."""

    _numbered = re.compile(r"^\s*(?P<number>\d{1,4}[A-Z]?(?:\.\d+)?)\s*[.)]?\s+(?P<text>\S.*)$")

    def parse(self, judgment: Judgment, version: JudgmentVersion, text: str) -> JudgmentParseResult:
        normalized = text.replace("\r\n", "\n").replace("\r", "\n")
        paragraphs: list[JudgmentParagraph] = []
        pending: list[str] = []
        current_number: str | None = None
        current_lines: list[str] = []
        number_occurrences: dict[str, int] = {}

        def add(number: str | None, body: str) -> None:
            body = " ".join(body.split()).strip()
            if len(body) < 20:
                return
            sequence = len(paragraphs) + 1
            if number:
                number_occurrences[number] = number_occurrences.get(number, 0) + 1
                occurrence = number_occurrences[number]
                label = number if occurrence == 1 else f"{number}-{occurrence}"
            else:
                label = f"seq-{sequence}"
            path = f"{judgment.court_id}/{judgment.judgment_id}/para-{label.lower()}"
            paragraphs.append(JudgmentParagraph(
                paragraph_id=uuid5(NAMESPACE_URL, path), judgment_id=judgment.judgment_id,
                version_id=version.version_id, paragraph_number=number, text=body,
                sequence=sequence, stable_path=path, content_hash=_hash(body),
            ))

        def flush_current() -> None:
            nonlocal current_number, current_lines
            if current_lines:
                add(current_number, " ".join(current_lines))
            current_number, current_lines = None, []

        for raw_line in normalized.splitlines():
            line = re.sub(r"\s+", " ", raw_line).strip()
            if not line or re.fullmatch(r"(?:Page\s+)?\d+(?:\s+of\s+\d+)?", line, re.IGNORECASE):
                continue
            match = self._numbered.match(line)
            if match:
                if current_lines:
                    flush_current()
                elif pending:
                    add(None, " ".join(pending)); pending.clear()
                current_number = match.group("number")
                current_lines = [match.group("text")]
            elif current_lines:
                current_lines.append(line)
            else:
                pending.append(line)
        flush_current()
        if pending:
            add(None, " ".join(pending))
        if not paragraphs:
            raise ValueError("No judgment paragraphs could be parsed.")

        statute_refs: dict[tuple[str, str, str], StatuteReference] = {}
        judgment_refs: dict[str, JudgmentReference] = {}
        for paragraph in paragraphs:
            for match in _PROVISION.finditer(paragraph.text):
                act = " ".join(match.group("act").split()).strip(" ,")
                kind = match.group("kind").rstrip("s").title()
                provision = match.group("provision")
                key = (act.lower(), kind.lower(), provision.lower())
                if key not in statute_refs:
                    statute_refs[key] = StatuteReference(
                        judgment_id=judgment.judgment_id, act_name=act,
                        provision_type=kind, provision=provision,
                        referenced_paragraph_ids=[paragraph.paragraph_id],
                    )
                elif paragraph.paragraph_id not in statute_refs[key].referenced_paragraph_ids:
                    statute_refs[key].referenced_paragraph_ids.append(paragraph.paragraph_id)
            for pattern in (_NEUTRAL_CITATION, _REPORTER_CITATION):
                for match in pattern.finditer(paragraph.text):
                    label = " ".join(match.group(0).upper().split())
                    if judgment.neutral_citation and label.lower() == judgment.neutral_citation.lower():
                        continue
                    if label not in judgment_refs:
                        judgment_refs[label] = JudgmentReference(
                            from_judgment_id=judgment.judgment_id, cited_label=label,
                            referenced_paragraph_ids=[paragraph.paragraph_id],
                        )
                    elif paragraph.paragraph_id not in judgment_refs[label].referenced_paragraph_ids:
                        judgment_refs[label].referenced_paragraph_ids.append(paragraph.paragraph_id)
        return JudgmentParseResult(
            paragraphs=paragraphs,
            statute_references=list(statute_refs.values()),
            judgment_references=list(judgment_refs.values()),
        )


class JudgmentParagraphChunker:
    def __init__(self, max_paragraphs: int = 3, max_characters: int = 2400):
        self.max_paragraphs = max_paragraphs
        self.max_characters = max_characters

    def chunk(self, judgment: Judgment, court: Court, version: JudgmentVersion, paragraphs: list[JudgmentParagraph], references: list[StatuteReference]) -> list[JudgmentChunk]:
        by_paragraph: dict[UUID, list[str]] = {}
        for reference in references:
            label = f"{reference.act_name} {reference.provision_type} {reference.provision}"
            for paragraph_id in reference.referenced_paragraph_ids:
                by_paragraph.setdefault(paragraph_id, []).append(label)
        groups: list[list[JudgmentParagraph]] = []
        current: list[JudgmentParagraph] = []
        for paragraph in paragraphs:
            projected = sum(len(item.text) for item in current) + len(paragraph.text)
            if current and (len(current) >= self.max_paragraphs or projected > self.max_characters):
                groups.append(current); current = []
            current.append(paragraph)
        if current:
            groups.append(current)
        chunks: list[JudgmentChunk] = []
        for group in groups:
            exact = "\n\n".join(f"{p.paragraph_number}. {p.text}" if p.paragraph_number else p.text for p in group)
            paragraph_ids = [p.paragraph_id for p in group]
            refs = sorted({label for paragraph_id in paragraph_ids for label in by_paragraph.get(paragraph_id, [])})
            identity = f"{judgment.judgment_id}|{'|'.join(str(item) for item in paragraph_ids)}|{_hash(exact)}"
            chunks.append(JudgmentChunk(
                chunk_id=uuid5(NAMESPACE_URL, identity), judgment_id=judgment.judgment_id,
                version_id=version.version_id, paragraph_ids=paragraph_ids, exact_text=exact,
                retrieval_context=f"{judgment.citation_label}\n{court.name}\n{' ; '.join(refs)}\n{exact}",
                court_id=court.court_id, court_level=court.court_level,
                decision_date=judgment.decision_date, case_name=judgment.case_name,
                citation_label=judgment.citation_label, statute_references=refs,
                precedent_status=judgment.precedent_status, source_url=judgment.canonical_url,
                authority_class=judgment.authority_class, content_hash=_hash(exact),
            ))
        return chunks


def classify_binding_authority(court: Court, current_case_jurisdiction: str | None) -> BindingStatus:
    if court.court_level == CourtLevel.SUPREME_COURT and court.jurisdiction.lower() == "india":
        return BindingStatus.BINDING
    if court.court_level == CourtLevel.HIGH_COURT:
        if not current_case_jurisdiction:
            return BindingStatus.UNKNOWN
        court_jurisdiction = court.jurisdiction.casefold()
        case_jurisdiction = current_case_jurisdiction.casefold()
        return BindingStatus.BINDING if court_jurisdiction in case_jurisdiction or case_jurisdiction in court_jurisdiction else BindingStatus.PERSUASIVE
    if court.court_level in {CourtLevel.TRIBUNAL, CourtLevel.DISTRICT_COURT, CourtLevel.OTHER}:
        return BindingStatus.PERSUASIVE if current_case_jurisdiction else BindingStatus.UNKNOWN
    return BindingStatus.UNKNOWN


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if len(left) != len(right) or not left:
        return 0.0
    denominator = math.sqrt(sum(x * x for x in left)) * math.sqrt(sum(x * x for x in right))
    return sum(x * y for x, y in zip(left, right, strict=True)) / denominator if denominator else 0.0


def is_official_judgment_url(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return host == "sci.gov.in" or host.endswith(".sci.gov.in") or host.endswith(".gov.in")
