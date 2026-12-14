from __future__ import annotations

import math
import re
import time
from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from functools import lru_cache
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel, Field

from app.legal.embeddings import EmbeddingProvider
from app.legal.vector_index import corpus_index
from app.legal.models import AuthorityClass, DocumentType, LegalChunk, StoredEmbedding
from app.legal.repositories import CorpusCoverageService, LegalCorpusRepository
from app.legal.trace import SEMANTIC_UNAVAILABLE, RetrievalTrace, TraceCandidate, choose_candidates
from app.providers.base import LLMProviderError


class QueryCategory(str, Enum):
    EXACT_REFERENCE = "exact_reference"
    SECTION_LOOKUP = "section_lookup"
    CONCEPT_SEARCH = "concept_search"
    FACT_PATTERN = "fact_pattern"
    MIXED = "mixed"


from app.legal.candidates import (
    TemporalStatus,
    PassageRole,
    LegalEffect,
    StatuteCandidate,
    PrecedentCandidate
)

class SectionReference(BaseModel):
    document_hint: str | None = None
    section: str | None = None
    article: str | None = None
    subsection: str | None = None


class LegalSearchQuery(BaseModel):
    query_text: str = Field(min_length=2, max_length=2000)
    jurisdiction: str = "IN-CENTRAL"
    relevant_date: date | None = None
    document_types: list[DocumentType] = Field(default_factory=list)
    document_ids: list[str] = Field(default_factory=list)
    acts: list[str] = Field(default_factory=list)
    section_refs: list[SectionReference] = Field(default_factory=list)
    legal_concepts: list[str] = Field(default_factory=list)
    include_historical: bool = False
    limit: int = Field(default=5, ge=1, le=20)
    authority_classes: list[AuthorityClass] = Field(default_factory=list)


class InterpretedQuery(BaseModel):
    category: QueryCategory
    exact_references: list[SectionReference] = Field(default_factory=list)
    terms: list[str] = Field(default_factory=list)


@dataclass(slots=True)
class RetrievalCandidate:
    """A passage being ranked. Plain, because every search makes one for every passage in the corpus."""
    chunk_id: UUID
    document_id: str
    version_id: UUID
    node_id: UUID
    exact_text: str
    retrieval_context: str
    legal_path: str
    authority_class: AuthorityClass
    temporal_status: TemporalStatus
    authority_rank: int = 0
    lexical_score: float | None = None
    dense_score: float | None = None
    rrf_score: float = 0.0
    final_score: float = 0.0
    exact_reference_score: float = 0.0
    ranking_features: dict[str, float] = field(default_factory=dict)


class LegalRetrievalResult(BaseModel):
    rank: int
    citation_label: str
    document_id: str
    legal_path: str
    exact_text: str
    context_text: str
    authority_class: AuthorityClass
    authority_rank: int
    temporal_status: TemporalStatus
    source_url: str
    provenance: dict[str, str]
    relevance_features: dict[str, float]
    warnings: list[str] = Field(default_factory=list)


class RetrievalDiagnostics(BaseModel):
    classification: QueryCategory
    exact_references: list[SectionReference]
    filters_applied: list[str]
    lexical_candidate_count: int
    dense_candidate_count: int
    fusion_candidate_count: int
    latency_ms: float


class LegalRetrievalPacket(BaseModel):
    query: LegalSearchQuery
    interpreted_query: InterpretedQuery
    filters_applied: list[str]
    candidates_considered: int
    results: list[LegalRetrievalResult]
    warnings: list[str] = Field(default_factory=list)
    diagnostics: RetrievalDiagnostics
    trace: RetrievalTrace | None = None


_STOP = {"the", "a", "an", "what", "are", "is", "of", "for", "to", "in", "and", "or", "does", "with", "from", "that", "may", "have", "after"}
_SYNONYMS = {"contract": ["agreement", "consent"], "valid": ["lawful", "competent"], "enforceable": ["agreement", "lawful", "consent"], "enter": ["competent"], "agreement": ["lawful", "consent"], "false": ["deceiv", "dishonest", "cheat"], "promise": ["induc", "deceiv"], "money": ["property"], "deceive": ["deceiv", "cheat", "dishonest"]}


@lru_cache(maxsize=16_384)  # every search reads every passage, and passages do not change
def _lowered(text: str) -> str:
    return text.lower()


def _obviously_nonlegal(text: str) -> bool:
    lowered = text.lower()
    return bool(re.search(r"\b(capital of [a-z]+|bake|recipe|weather forecast|cricket score|sports score)\b", lowered))


def parse_query(query: LegalSearchQuery) -> InterpretedQuery:
    text = query.query_text.lower()
    hints = {"bnss": "bnss-2023", "bsa": "bsa-2023", "bns": "bns-2023", "bharatiya nagarik suraksha sanhita": "bnss-2023", "bharatiya sakshya adhiniyam": "bsa-2023", "bharatiya nyaya sanhita": "bns-2023", "contract act": "contract-act-1872", "indian contract act": "contract-act-1872", "information technology act": "it-act-2000", "it act": "it-act-2000", "limitation act": "limitation-act-1963", "consumer protection act": "consumer-protection-act-2019", "constitution": "constitution-of-india"}
    document_hint = next((value for key, value in hints.items() if key in text), None)
    pattern = re.search(r"(?:section|sec\.?|s\.?)\s*(\d+[a-z]?)\s*(?:\(\s*(\d+)\s*\))?", text) or re.search(r"\bbns\s+(\d+[a-z]?)(?:\s*\(\s*(\d+)\s*\))?", text)
    article = re.search(r"article\s+(\d+[a-z]?)(?:\s*\(\s*(\d+)\s*\))?(?:\s*\(\s*([a-z])\s*\))?", text)
    refs = list(query.section_refs)
    if pattern: refs.append(SectionReference(document_hint=document_hint, section=pattern.group(1), subsection=pattern.group(2)))
    if article: refs.append(SectionReference(document_hint=document_hint or "constitution-of-india", article=article.group(1), subsection=article.group(2)))
    terms = [token for token in re.findall(r"[a-z0-9]+", text) if token not in _STOP and len(token) > 2]
    if document_hint: terms = [term for term in terms if term not in {"bns", "contract", "act", "indian", "bharatiya", "nyaya", "sanhita"}]
    for term in list(terms): terms.extend(_SYNONYMS.get(term, []))
    category = QueryCategory.EXACT_REFERENCE if refs and (document_hint or pattern or article) else QueryCategory.FACT_PATTERN if any(term in text for term in ("someone", "person", "false promise", "obtained money")) else QueryCategory.CONCEPT_SEARCH
    return InterpretedQuery(category=category, exact_references=refs, terms=list(dict.fromkeys(terms)))


def _cosine(left: list[float], right: list[float]) -> float:
    if len(left) != len(right): return 0
    return sum(a * b for a, b in zip(left, right, strict=True)) / ((math.sqrt(sum(a * a for a in left)) * math.sqrt(sum(b * b for b in right))) or 1)


class CandidateFusionStrategy(Protocol):
    def fuse(self, ranked_lists: list[list[UUID]]) -> dict[UUID, float]: ...


class ReciprocalRankFusion:
    def __init__(self, k: int = 60): self.k = k
    def fuse(self, ranked_lists: list[list[UUID]]) -> dict[UUID, float]:
        scores: dict[UUID, float] = {}
        for candidates in ranked_lists:
            for rank, candidate_id in enumerate(candidates, 1): scores[candidate_id] = scores.get(candidate_id, 0) + 1 / (self.k + rank)
        return scores


class LegalReranker(Protocol):
    async def rerank(self, query: LegalSearchQuery, candidates: list[RetrievalCandidate]) -> list[RetrievalCandidate]: ...


class DeterministicLegalReranker:
    async def rerank(self, query: LegalSearchQuery, candidates: list[RetrievalCandidate]) -> list[RetrievalCandidate]:
        for candidate in candidates:
            relevance = max(candidate.lexical_score or 0, candidate.dense_score or 0)
            temporal = 0.15 if candidate.temporal_status == TemporalStatus.APPLICABLE else 0.04 if candidate.temporal_status == TemporalStatus.POSSIBLY_APPLICABLE else 0
            authority = candidate.authority_rank / 1000 if relevance >= 0.08 else 0
            candidate.final_score = candidate.rrf_score + candidate.exact_reference_score + (candidate.lexical_score or 0) * 0.30 + max(candidate.dense_score or 0, 0) * 0.16 + temporal + authority
            candidate.ranking_features = {"rrf": candidate.rrf_score, "exact": candidate.exact_reference_score, "lexical": candidate.lexical_score or 0, "dense": candidate.dense_score or 0, "temporal": temporal, "authority": authority}
        return sorted(candidates, key=lambda item: item.final_score, reverse=True)


class LegalRetrievalService:
    def __init__(self, repository: LegalCorpusRepository, embedding_provider: EmbeddingProvider | None = None, fusion: CandidateFusionStrategy | None = None, reranker: LegalReranker | None = None):
        self.repository, self.embedding_provider, self.fusion, self.reranker = repository, embedding_provider, fusion or ReciprocalRankFusion(), reranker or DeterministicLegalReranker()

    def _stored_embedding(self, chunk: LegalChunk) -> StoredEmbedding | None:
        if not self.embedding_provider: return None
        stored = chunk.embeddings.get(self.embedding_provider.profile_id)
        if stored:
            return stored
        # Migrate legacy deterministic records only when model identity matches.
        if chunk.embedding and chunk.embedding_model == self.embedding_provider.model and self.embedding_provider.provider == "deterministic":
            space = self.embedding_provider.space(len(chunk.embedding))
            return StoredEmbedding(space=space, vector=chunk.embedding)
        return None

    def _temporal(self, chunk: LegalChunk, query: LegalSearchQuery) -> TemporalStatus:
        version = getattr(self.repository, "versions", {}).get(chunk.version_id)
        if not query.relevant_date: return TemporalStatus.POSSIBLY_APPLICABLE
        if chunk.effective_from and query.relevant_date < chunk.effective_from: return TemporalStatus.NOT_APPLICABLE
        if chunk.effective_to and query.relevant_date > chunk.effective_to: return TemporalStatus.NOT_APPLICABLE
        if not chunk.effective_from: return TemporalStatus.UNKNOWN_VERSION_COVERAGE
        return TemporalStatus.APPLICABLE

    def _filtered(self, query: LegalSearchQuery) -> tuple[list[LegalChunk], list[str]]:
        filters = [f"jurisdiction={query.jurisdiction}"]
        documents = set(query.document_ids + query.acts)
        if documents: filters.append("document_ids=" + ",".join(sorted(documents)))
        if query.document_types: filters.append("document_types=" + ",".join(item.value for item in query.document_types))
        chunks = []
        for chunk in self.repository.list_chunks():
            if chunk.jurisdiction != query.jurisdiction: continue
            if documents and chunk.document_id not in documents: continue
            if query.document_types and chunk.document_type not in query.document_types: continue
            if self._temporal(chunk, query) == TemporalStatus.NOT_APPLICABLE: continue
            chunks.append(chunk)
        if not query.include_historical:
            versions = getattr(self.repository, "versions", {})
            latest_by_document: dict[str, UUID] = {}
            for chunk in chunks:
                current = latest_by_document.get(chunk.document_id)
                if current is None or versions[chunk.version_id].ingested_at > versions[current].ingested_at:
                    latest_by_document[chunk.document_id] = chunk.version_id
            chunks = [chunk for chunk in chunks if latest_by_document.get(chunk.document_id) == chunk.version_id]
            filters.append("version=current_known")
        return chunks, filters

    async def search(self, query: LegalSearchQuery) -> LegalRetrievalPacket:
        started = time.perf_counter(); interpreted = parse_query(query); chunks, filters = self._filtered(query)
        coverage_gaps = CorpusCoverageService(self.repository).missing_domains_for_query(query.query_text)
        referenced_documents = {reference.document_hint for reference in interpreted.exact_references if reference.document_hint}
        if referenced_documents and not query.document_ids and not query.acts:
            chunks = [chunk for chunk in chunks if chunk.document_id in referenced_documents]
            filters.append("exact_reference_document=" + ",".join(sorted(referenced_documents)))
        health = None
        health_errors = []
        if hasattr(self.repository, "get_health"):
            health = self.repository.get_health(self.embedding_provider.profile_id if self.embedding_provider else "none")
            
        if health and health.status.value == "PROFILE_MISMATCH":
            self.embedding_provider = None
            health_errors.extend(health.fatal_errors)
        
        candidates: dict[UUID, RetrievalCandidate] = {}
        for chunk in chunks:
            provenance = self.repository.get_chunk_provenance(chunk.chunk_id)
            if not provenance: continue
            candidates[chunk.chunk_id] = RetrievalCandidate(chunk_id=chunk.chunk_id, document_id=chunk.document_id, version_id=chunk.version_id, node_id=chunk.node_id, exact_text=chunk.exact_text, retrieval_context=chunk.retrieval_context, legal_path=chunk.legal_path, authority_class=provenance.source.authority_class, authority_rank=chunk.authority_rank, temporal_status=self._temporal(chunk, query))
        exact_ids: list[UUID] = []
        for ref in interpreted.exact_references:
            for candidate in candidates.values():
                if ref.document_hint and candidate.document_id != ref.document_hint: continue
                section = ref.section or ref.article
                if ref.section and "/schedule/" in candidate.legal_path: continue  # the Limitation Act has a Section 18 and an Article 18
                if section and not re.search(rf"/(?:section|article)-{re.escape(section)}(?:/|$)", candidate.legal_path): continue
                if ref.subsection and f"/subsection-{ref.subsection}" not in candidate.legal_path: continue
                direct_path = candidate.legal_path.rstrip("/") in {f"{candidate.document_id}/section-{section}", f"{candidate.document_id}/article-{section}", f"{candidate.document_id}/schedule/article-{section}"}
                candidate.exact_reference_score = 6.0 if ref.subsection else (5.0 if direct_path else 4.0); exact_ids.append(candidate.chunk_id)
        lexical: list[tuple[UUID, float]] = []
        for candidate in candidates.values():
            haystack = _lowered(candidate.retrieval_context)
            matched = sum(1 for term in interpreted.terms if term in haystack)
            score = matched / max(len(interpreted.terms), 1)
            if score > 0: candidate.lexical_score = score; lexical.append((candidate.chunk_id, score))
        dense: list[tuple[UUID, float]] = []
        embedded: list[RetrievalCandidate] = []
        if self.embedding_provider:
            profile_id = self.embedding_provider.profile_id
            all_chunks = getattr(self.repository, "chunks", {})

            def stored_vectors():
                for chunk_id, chunk in all_chunks.items():
                    stored = self._stored_embedding(chunk)
                    if stored and stored.space.profile_id == profile_id:
                        yield chunk_id, stored.vector

            count = sum(1 for chunk in all_chunks.values() if profile_id in chunk.embeddings or chunk.embedding)
            index = corpus_index(self.repository, profile_id, self.embedding_provider.dimension, stored_vectors, count)
            embedded = [candidate for candidate in candidates.values() if index and candidate.chunk_id in index.rows]
        semantic_failed = False
        if embedded:
            try:
                scores = index.scores((await self.embedding_provider.embed_texts([query.query_text], input_type="query"))[0])
            except LLMProviderError:  # a hosted service can be down; keyword search still answers
                scores, semantic_failed = {}, True
            for candidate in embedded:
                score = scores.get(candidate.chunk_id)
                if score is not None and score > 0: candidate.dense_score = score; dense.append((candidate.chunk_id, score))
        lexical.sort(key=lambda item: item[1], reverse=True); dense.sort(key=lambda item: item[1], reverse=True)
        rrf = self.fusion.fuse([exact_ids, [item[0] for item in lexical], [item[0] for item in dense]])
        selected = [candidate for candidate in candidates.values() if candidate.chunk_id in rrf]
        for candidate in selected: candidate.rrf_score = rrf[candidate.chunk_id]
        ranked = await self.reranker.rerank(query, selected)
        ranked_before_checks = ranked
        warnings: list[str] = [SEMANTIC_UNAVAILABLE] if semantic_failed else []
        if self.embedding_provider and chunks and not embedded:
            warnings.append(f"Dense retrieval unavailable: no vectors exist in embedding profile '{self.embedding_provider.profile_id}'.")
        if interpreted.exact_references and not exact_ids:
            ranked = []; warnings.append("No applicable exact reference was found in the current corpus.")
        elif not ranked or (not exact_ids and not lexical):
            # Hash embeddings are a bounded development fallback. Without lexical
            # corroboration or an explicit citation, they must not create a confident
            # legal answer for an unrelated query.
            ranked = []; warnings.append("No sufficiently relevant legal authority found in the current corpus.")
        if coverage_gaps:
            ranked = []
            warnings.append("Corpus coverage gap: " + "; ".join(coverage_gaps) + ".")
        if _obviously_nonlegal(query.query_text):
            ranked = []
            warnings.append("Query appears unrelated to the legal corpus.")
        if any(identifier not in {chunk.document_id for chunk in chunks} for identifier in query.document_ids): warnings.append("Requested document is not present in the current corpus.")
        if not query.document_ids and any(word in query.query_text.lower() for word in ("consumer", "limitation", "information technology", "constitution")): warnings.append("Current corpus coverage may be insufficient for this query.")
        warnings.extend(health_errors)
        results: list[LegalRetrievalResult] = []
        for rank, candidate in enumerate(ranked[:query.limit], 1):
            provenance = self.repository.get_chunk_provenance(candidate.chunk_id)
            if not provenance: continue
            node = provenance.node; parent = getattr(self.repository, "nodes", {}).get(node.parent_node_id) if node.parent_node_id else None
            context = f"{parent.label}: {parent.heading}\n" if parent else ""
            citation = _citation_label(provenance, candidate.exact_text)
            item_warnings = ["Historical coverage is not complete for this version."] if provenance.version.historical_coverage.value in {"unknown", "current_only"} else []
            results.append(LegalRetrievalResult(rank=rank, citation_label=citation, document_id=candidate.document_id, legal_path=candidate.legal_path, exact_text=candidate.exact_text, context_text=context + candidate.retrieval_context, authority_class=candidate.authority_class, authority_rank=candidate.authority_rank, temporal_status=candidate.temporal_status, source_url=provenance.version.source_url, provenance={"source_id": provenance.source.source_id, "document_id": provenance.document.document_id, "version_id": str(provenance.version.version_id), "node_id": str(provenance.node.node_id), "chunk_id": str(provenance.chunk.chunk_id)}, relevance_features=candidate.ranking_features, warnings=item_warnings))
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        trace = self._trace(query, interpreted, filters, warnings, len(candidates), ranked_before_checks, lexical, dense, {item.provenance["chunk_id"] for item in results}, latency_ms)
        return LegalRetrievalPacket(query=query, trace=trace, interpreted_query=interpreted, filters_applied=filters, candidates_considered=len(candidates), results=results, warnings=warnings, diagnostics=RetrievalDiagnostics(classification=interpreted.category, exact_references=interpreted.exact_references, filters_applied=filters, lexical_candidate_count=len(lexical), dense_candidate_count=len(dense), fusion_candidate_count=len(selected), latency_ms=latency_ms))

    def _trace(self, query, interpreted, filters, warnings, searched, ranked, lexical, dense, retained: set[str], latency_ms: float) -> RetrievalTrace:
        keyword_rank = {chunk_id: rank for rank, (chunk_id, _) in enumerate(lexical, 1)}
        semantic_rank = {chunk_id: rank for rank, (chunk_id, _) in enumerate(dense, 1)}
        final_rank = {item.chunk_id: rank for rank, item in enumerate(ranked, 1)}
        by_id = {item.chunk_id: item for item in ranked}
        rows: list[TraceCandidate] = []
        for chunk_id in choose_candidates(list(final_rank), list(keyword_rank), list(semantic_rank)):
            candidate, provenance = by_id.get(chunk_id), self.repository.get_chunk_provenance(chunk_id)
            if not candidate or not provenance:
                continue
            rows.append(TraceCandidate(
                authority_id=str(chunk_id), label=_citation_label(provenance, candidate.exact_text), exact_reference=candidate.exact_reference_score > 0,
                keyword_score=candidate.lexical_score if chunk_id in keyword_rank else None, keyword_rank=keyword_rank.get(chunk_id),
                semantic_score=candidate.dense_score if chunk_id in semantic_rank else None, semantic_rank=semantic_rank.get(chunk_id),
                fusion_score=candidate.rrf_score, final_score=candidate.final_score, final_rank=final_rank.get(chunk_id), retained=str(chunk_id) in retained,
            ))
        return RetrievalTrace(
            corpus="statutes", query=query.query_text, terms=interpreted.terms, semantic_model=self.embedding_provider.model if self.embedding_provider and dense else None,
            ranking_method="Reciprocal rank fusion of exact-citation, keyword and semantic rankings, then a fixed-weight rerank (fusion, exact citation, keyword, semantic, date applicability, authority)",
            passages_searched=searched, keyword_matches=len(lexical), semantic_matches=len(dense), latency_ms=latency_ms, filters=filters, warnings=list(warnings), candidates=rows,
        )

    async def embed_missing(self, batch_size: int = 32) -> int:
        if not self.embedding_provider: raise ValueError("Embedding provider is not configured.")
        missing = [chunk for chunk in self.repository.list_chunks() if self.embedding_provider.profile_id not in chunk.embeddings]
        for index in range(0, len(missing), batch_size):
            batch = missing[index:index + batch_size]; vectors = await self.embedding_provider.embed_texts([item.retrieval_context for item in batch])
            for chunk, vector in zip(batch, vectors, strict=True):
                space = self.embedding_provider.space(len(vector))
                chunk.embeddings[space.profile_id] = StoredEmbedding(space=space, vector=vector)
                if self.embedding_provider.provider == "deterministic": chunk.embedding, chunk.embedding_model = vector, self.embedding_provider.model
            self.repository.save_chunks(batch)
        return len(missing)


def _citation_label(provenance, exact_text: str) -> str:
    node = provenance.node
    unit = next((piece for piece in node.legal_path.split('/') if piece.startswith(('section-', 'article-'))), None)
    is_article = node.node_type.value == 'article' or (unit or "").startswith("article-") or "constitution" in provenance.document.document_id.lower()
    number = (unit or str(node.ordinal or '')).split('-', 1)[-1].upper()
    citation = f"{provenance.document.short_title}, {'Article' if is_article else 'Section'} {number}"
    if "/schedule/" in node.legal_path:
        return f"{citation} of the Schedule"
    path = f"{node.legal_path}/"
    subsection = re.search(r"/subsection-(\w+)/", path) or re.match(r"\((\d+[A-Z]?)\)", exact_text.strip())
    clause = re.search(r"/clause-([a-z]+)/", path)
    if subsection:
        citation += f"({subsection.group(1).upper()})"
    if clause:
        citation += f"({clause.group(1)})" if subsection else f", clause ({clause.group(1)})"
    if part := re.search(r"/(proviso|explanation|illustration)(?:-\d+)?/$", path):
        citation += f", {part.group(1)}"
    return citation
