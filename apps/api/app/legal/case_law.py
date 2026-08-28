from __future__ import annotations

import hashlib
import math
import re
from datetime import date, datetime, timezone
from enum import Enum
from urllib.parse import urlparse
from uuid import UUID, NAMESPACE_URL, uuid4, uuid5

from pydantic import BaseModel, Field, field_validator, model_validator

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


class StatuteReferenceSource(str, Enum):
    DETERMINISTIC = "deterministic"
    CURATED = "curated"
    VALIDATED_MODEL = "validated_model"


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
