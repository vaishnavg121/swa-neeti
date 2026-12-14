from __future__ import annotations

import re
import time
from functools import lru_cache
from sys import intern
from uuid import UUID

from app.legal.case_law import (
    BindingStatus, CaseLawRetrievalPacket, CaseLawRetrievalResult, CaseLawSearchQuery,
    CourtLevel, JudgmentChunk, PrecedentStatus, classify_binding_authority,
    cosine_similarity, is_legal_domain_query, classify_no_result_reason, NoResultReason,
)
from app.legal.case_repositories import CaseLawRepository
from app.legal.embeddings import EmbeddingProvider
from app.legal.vector_index import corpus_index
from app.legal.models import StoredEmbedding
from app.legal.trace import SEMANTIC_UNAVAILABLE, RetrievalTrace, TraceCandidate, choose_candidates
from app.providers.base import LLMProviderError


_STOP = {"a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have", "in", "is", "it", "of", "on", "or", "that", "the", "this", "to", "was", "were", "with", "v", "vs", "versus"}


@lru_cache(maxsize=4096)  # every search reads every passage, and passages do not change
def _tokens(text: str) -> frozenset[str]:
    return frozenset(intern(token) for token in re.findall(r"[a-z0-9]+", text.casefold()) if len(token) > 1 and token not in _STOP)


def _normalise_identity(text: str) -> str:
    return " ".join(text.casefold().replace("versus", "v").replace("vs.", "v").replace("vs", "v").split())


class CaseLawRetrievalService:
    """Shared retrieval pattern: exact identity, lexical/dense candidates, then authority-aware reranking."""
    def __init__(self, repository: CaseLawRepository, embedding_provider: EmbeddingProvider | None = None):
        self.repository = repository
        self.embedding_provider = embedding_provider

    def _filtered(self, query: CaseLawSearchQuery) -> list[JudgmentChunk]:
        chunks = self.repository.list_chunks()
        return [chunk for chunk in chunks if
            (not query.authority_types or chunk.authority_class in query.authority_types) and
            (not query.court_levels or chunk.court_level in query.court_levels) and
            (not query.court_ids or chunk.court_id in query.court_ids) and
            (not query.decision_date_from or chunk.decision_date >= query.decision_date_from) and
            (not query.decision_date_to or chunk.decision_date <= query.decision_date_to) and
            (not query.case_name or _normalise_identity(query.case_name) in _normalise_identity(chunk.case_name)) and
            (not query.citation or _normalise_identity(query.citation) in _normalise_identity(chunk.citation_label)) and
            (not query.statute_refs or any(any(ref.casefold() in candidate.casefold() for candidate in chunk.statute_references) for ref in query.statute_refs)) and
            (not query.precedent_status or chunk.precedent_status in query.precedent_status)
        ]

    async def search(self, query: CaseLawSearchQuery) -> CaseLawRetrievalPacket:
        started = time.perf_counter()
        chunks = self._filtered(query)
        
        # Check if query appears to be in legal domain
        has_legal_tokens = is_legal_domain_query(query.query_text)
        
        if not chunks:
            reason = classify_no_result_reason(query.query_text, 0, has_legal_tokens)
            return CaseLawRetrievalPacket(
                query=query, results=[], candidates_considered=0, 
                warnings=["No matching judicial authority found in the curated case-law corpus."],
                no_result_reason=reason
            )
        
        # Suppress results for clearly non-legal queries
        if not has_legal_tokens:
            return CaseLawRetrievalPacket(
                query=query, results=[], candidates_considered=len(chunks),
                warnings=["Query does not appear to be a legal question; no precedent retrieved."],
                no_result_reason=NoResultReason.NO_RELEVANT_PRECEDENT
            )
        
        query_identity = _normalise_identity(" ".join(filter(None, [query.query_text, query.case_name, query.citation])))
        query_tokens = _tokens(query.query_text)
        dense_scores: dict | None = None
        semantic_failed = False
        if self.embedding_provider:
            profile = self.embedding_provider.profile_id
            stored = [c for c in self.repository.list_chunks() if profile in c.embeddings]
            index = corpus_index(self.repository, profile, self.embedding_provider.dimension, lambda: ((c.chunk_id, c.embeddings[profile].vector) for c in stored), len(stored))
            if index and any(chunk.chunk_id in index.rows for chunk in chunks):
                try:
                    dense_scores = index.scores((await self.embedding_provider.embed_texts([query.query_text], input_type="query"))[0])
                except LLMProviderError:  # a hosted service can be down; keyword search still answers
                    dense_scores, semantic_failed = {}, True
        scored: list[tuple[float, JudgmentChunk, dict[str, float]]] = []
        for chunk in chunks:
            name_identity = _normalise_identity(chunk.case_name)
            citation_identity = _normalise_identity(chunk.citation_label)
            exact = 1.0 if name_identity in query_identity or query_identity in name_identity or any(token in query_identity for token in re.findall(r"\b(?:19|20)\d{2}\s+insc\s+\d+\b", citation_identity)) else 0.0
            document_tokens = _tokens(f"{chunk.case_name} {chunk.citation_label} {chunk.retrieval_context} {' '.join(chunk.statute_references)}")
            lexical = len(query_tokens & document_tokens) / max(len(query_tokens), 1)
            dense = 0.0
            if dense_scores is not None:
                dense = max(0.0, dense_scores.get(chunk.chunk_id, 0.0))
            relevance = max(exact, 0.58 * lexical + 0.42 * dense)
            statutory_overlap = 1.0 if query.statute_refs and any(any(ref.casefold() in candidate.casefold() for candidate in chunk.statute_references) for ref in query.statute_refs) else 0.0
            court_signal = {CourtLevel.SUPREME_COURT: 1.0, CourtLevel.HIGH_COURT: 0.7, CourtLevel.TRIBUNAL: 0.45, CourtLevel.DISTRICT_COURT: 0.25, CourtLevel.OTHER: 0.1}[chunk.court_level]
            status_signal = 0.0 if chunk.precedent_status == PrecedentStatus.UNKNOWN else (1.0 if chunk.precedent_status == PrecedentStatus.GOOD_LAW else -1.0 if chunk.precedent_status == PrecedentStatus.OVERRULED else -0.25)
            provenance = 1.0 if ".gov.in" in chunk.source_url or "sci.gov.in" in chunk.source_url else 0.0
            score = 0.72 * relevance + 0.10 * exact + 0.07 * statutory_overlap + 0.045 * court_signal + 0.025 * provenance + 0.02 * status_signal
            signals = {"score": score, "relevance": relevance, "exact_identity": exact, "lexical": lexical, "dense": dense, "statutory_overlap": statutory_overlap, "court_level": court_signal, "precedent_status": status_signal, "official_provenance": provenance}
            if exact or lexical >= 0.12 or dense >= 0.2:
                scored.append((score, chunk, signals))
        scored.sort(key=lambda item: (item[0], item[2]["relevance"], item[1].decision_date), reverse=True)
        results: list[CaseLawRetrievalResult] = []
        for rank, (_, chunk, signals) in enumerate(scored[:query.limit], 1):
            judgment = getattr(self.repository, "judgments", {}).get(chunk.judgment_id)
            court = getattr(self.repository, "courts", {}).get(chunk.court_id)
            if not judgment or not court:
                continue
            binding = classify_binding_authority(court, query.current_case_jurisdiction)
            warnings = []
            if chunk.precedent_status == PrecedentStatus.UNKNOWN:
                warnings.append("Later treatment has not been established by the curated corpus.")
            if binding == BindingStatus.UNKNOWN:
                warnings.append("Binding status is conservative because the current-case jurisdiction is unknown.")
            results.append(CaseLawRetrievalResult(
                rank=rank, judgment_id=chunk.judgment_id, chunk_id=chunk.chunk_id,
                case_name=chunk.case_name, citation_label=chunk.citation_label, court=court,
                decision_date=chunk.decision_date, bench_size=judgment.bench_size,
                binding_status=binding, precedent_status=chunk.precedent_status,
                paragraph_ids=chunk.paragraph_ids, exact_text=chunk.exact_text,
                statute_references=chunk.statute_references, source_url=chunk.source_url,
                provenance={"judgment_id": chunk.judgment_id, "version_id": str(chunk.version_id), "chunk_id": str(chunk.chunk_id), "paragraph_ids": ",".join(str(value) for value in chunk.paragraph_ids), "source_url": chunk.source_url},
                relevance_signals=signals, warnings=warnings,
            ))
        warnings: list[str] = [SEMANTIC_UNAVAILABLE] if semantic_failed else []
        if self.embedding_provider and dense_scores is None:
            warnings.append(f"Dense case-law retrieval unavailable: profile {self.embedding_provider.profile_id} has no judgment vectors; exact and lexical retrieval remained active.")
        trace = self._trace(query, query_tokens, scored, len(chunks), warnings, {item.chunk_id for item in results}, started)
        if not results:
            reason = classify_no_result_reason(query.query_text, len(chunks), has_legal_tokens)
            return CaseLawRetrievalPacket(
                query=query, results=[], candidates_considered=len(chunks),
                warnings=["No sufficiently relevant precedent found for the query."],
                no_result_reason=reason, trace=trace,
            )
        return CaseLawRetrievalPacket(query=query, results=results, candidates_considered=len(chunks), warnings=warnings, no_result_reason=None, trace=trace)

    def _trace(self, query: CaseLawSearchQuery, terms: set[str], scored: list, searched: int, warnings: list[str], retained: set[UUID], started: float) -> RetrievalTrace:
        keyword = [item[1].chunk_id for item in sorted(scored, key=lambda item: item[2]["lexical"], reverse=True) if item[2]["lexical"] > 0]
        semantic = [item[1].chunk_id for item in sorted(scored, key=lambda item: item[2]["dense"], reverse=True) if item[2]["dense"] > 0]
        final = [item[1].chunk_id for item in scored]
        keyword_rank, semantic_rank = ({value: rank for rank, value in enumerate(order, 1)} for order in (keyword, semantic))
        by_id = {item[1].chunk_id: (rank, *item) for rank, item in enumerate(scored, 1)}
        rows = []
        for chunk_id in choose_candidates(final, keyword, semantic):
            rank, score, chunk, signals = by_id[chunk_id]
            rows.append(TraceCandidate(
                authority_id=str(chunk_id), label=chunk.citation_label, exact_reference=signals["exact_identity"] > 0,
                keyword_score=signals["lexical"] if chunk_id in keyword_rank else None, keyword_rank=keyword_rank.get(chunk_id),
                semantic_score=signals["dense"] if chunk_id in semantic_rank else None, semantic_rank=semantic_rank.get(chunk_id),
                final_score=score, final_rank=rank, retained=chunk_id in retained,
            ))
        return RetrievalTrace(
            corpus="judgments", query=query.query_text, terms=sorted(terms), semantic_model=self.embedding_provider.model if self.embedding_provider and semantic else None,
            ranking_method="Weighted score: 0.58 keyword + 0.42 semantic (or an exact case-name match), then court level, precedent status and official source",
            passages_searched=searched, keyword_matches=len(keyword), semantic_matches=len(semantic),
            latency_ms=round((time.perf_counter() - started) * 1000, 2), warnings=list(warnings), candidates=rows,
        )

    async def embed_missing(self, batch_size: int = 16) -> int:
        if not self.embedding_provider:
            raise ValueError("Embedding provider is not configured.")
        profile = self.embedding_provider.profile_id
        missing = [chunk for chunk in self.repository.list_chunks() if profile not in chunk.embeddings]
        for start in range(0, len(missing), batch_size):
            batch = missing[start:start + batch_size]
            vectors = await self.embedding_provider.embed_texts([item.retrieval_context for item in batch], input_type="passage")
            for chunk, vector in zip(batch, vectors, strict=True):
                space = self.embedding_provider.space(len(vector))
                chunk.embeddings[profile] = StoredEmbedding(space=space, vector=vector)
            self.repository.save_chunks(batch)
        return len(missing)


def validate_precedent_support(repository: CaseLawRepository, judgment_id: str, paragraph_ids: list[UUID], proposition: str, *, supporting_text: str | None = None) -> list[str]:
    errors: list[str] = []
    judgments = getattr(repository, "judgments", {})
    paragraphs = getattr(repository, "paragraphs", {})
    if judgment_id not in judgments:
        errors.append("unknown_judgment")
    unknown = [paragraph_id for paragraph_id in paragraph_ids if paragraph_id not in paragraphs or paragraphs[paragraph_id].judgment_id != judgment_id]
    if unknown:
        errors.append("unknown_paragraph")
    if not proposition.strip() or not paragraph_ids:
        errors.append("unsupported_holding")
    elif supporting_text is not None:
        source_tokens = _tokens(" ".join(paragraphs[p].text for p in paragraph_ids if p in paragraphs))
        proposition_tokens = _tokens(proposition)
        if not proposition_tokens or len(proposition_tokens & source_tokens) / len(proposition_tokens) < 0.2:
            errors.append("unsupported_holding")
    return errors