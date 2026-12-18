from __future__ import annotations

import asyncio
import hashlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import UUID

from app.domain.execution import run_database
from app.legal.acquisition import RawLegalArtifact

from app.legal.evidence import (
    CaseDocument,
    DocumentUploadRequest,
    DocumentUploadResponse,
    DocumentVersion,
    EvidenceChunk,
    EvidenceType,
    DocumentExtractionStatus,
    DocumentInspectionStatus,
    CandidateFactualProposition,
    CandidateFactStatus,
    FactEvidenceLink,
    EvidenceRelation,
    DocumentProvenance,
)
from app.legal.evidence_extractors import (
    EvidenceTextExtractor,
    ExtractedDocument,
    chunk_text,
    normalize_text,
)
from app.legal.evidence_repositories import EvidenceRepository
from app.legal.embeddings import EmbeddingProvider
from app.legal.models import StoredEmbedding


_document_workers = ThreadPoolExecutor(max_workers=2, thread_name_prefix="swaneeti-document")


class DocumentIngestionService:
    def __init__(
        self,
        repository: EvidenceRepository,
        extractor: EvidenceTextExtractor | None = None,
        embedding_provider: EmbeddingProvider | None = None,
        max_chunk_chars: int = 2000,
    ):
        self.repository = repository
        self.extractor = extractor or EvidenceTextExtractor()
        self.embedding_provider = embedding_provider
        self.max_chunk_chars = max_chunk_chars

    def _generate_id(self) -> str:
        import uuid
        return str(uuid.uuid4())

    def _compute_hash(self, content: bytes) -> str:
        return hashlib.sha256(content).hexdigest()

    def _detect_evidence_type(self, filename: str, text: str) -> EvidenceType:
        filename_lower = filename.lower()
        text_lower = text.lower()

        if any(kw in filename_lower for kw in ["agreement", "contract"]):
            return EvidenceType.AGREEMENT
        if any(kw in filename_lower for kw in ["message", "chat", "whatsapp", "sms"]):
            return EvidenceType.MESSAGE
        if any(kw in filename_lower for kw in ["email", "mail"]):
            return EvidenceType.EMAIL
        if any(kw in filename_lower for kw in ["bank", "statement", "transfer"]):
            return EvidenceType.BANK_RECORD
        if any(kw in filename_lower for kw in ["invoice", "bill"]):
            return EvidenceType.INVOICE
        if any(kw in filename_lower for kw in ["notice", "legal_notice"]):
            return EvidenceType.NOTICE
        if any(kw in filename_lower for kw in ["court", "order", "judgment", "filing"]):
            return EvidenceType.COURT_DOCUMENT
        if any(kw in filename_lower for kw in ["id", "passport", "pan", "aadhar", "identity"]):
            return EvidenceType.IDENTITY_DOCUMENT
        if any(kw in filename_lower for kw in ["receipt", "payment"]):
            return EvidenceType.RECEIPT

        if any(kw in text_lower for kw in ["agreement", "contract", "whereas", "party of the first part"]):
            return EvidenceType.AGREEMENT
        if any(kw in text_lower for kw in ["dear sir", "dear madam", "regards", "sincerely"]):
            return EvidenceType.EMAIL
        if any(kw in text_lower for kw in ["account", "balance", "transaction", "transfer", "credited", "debited"]):
            return EvidenceType.BANK_RECORD

        return EvidenceType.OTHER

    async def upload_document(
        self,
        request: DocumentUploadRequest,
    ) -> DocumentUploadResponse:
        validation_errors = self.extractor.validate(request.file_content, request.media_type)
        if validation_errors:
            raise ValueError("; ".join(validation_errors))

        sha256_hash = self._compute_hash(request.file_content)

        # Check for duplicate
        existing_docs = await run_database(self.repository, self.repository.list_documents, request.case_id)
        for doc in existing_docs:
            if doc.sha256 == sha256_hash:
                return DocumentUploadResponse(
                    document_id=doc.document_id,
                    version_id=doc.version_id,
                    extraction_status=doc.extraction_status,
                    inspection_status=doc.inspection_status,
                    warnings=["Document with identical content already exists in this case"],
                )

        # Create document
        document = CaseDocument(
            document_id=UUID(self._generate_id()),
            case_id=request.case_id,
            display_name=request.display_name or request.original_filename,
            original_filename=request.original_filename,
            media_type=request.media_type,
            size_bytes=len(request.file_content),
            sha256=sha256_hash,
        )

        version = DocumentVersion(
            version_id=UUID(self._generate_id()),
            document_id=document.document_id,
            case_id=request.case_id,
            sha256=sha256_hash,
            size_bytes=len(request.file_content),
            media_type=request.media_type,
        )

        document.version_id = version.version_id
        document.provenance = None  # Will be set after extraction

        await run_database(self.repository, self.repository.save_extraction, document, version)

        # Extract text
        await self._extract_and_index(document, version, request.file_content, request.media_type)

        return DocumentUploadResponse(
            document_id=document.document_id,
            version_id=version.version_id,
            extraction_status=version.extraction_status,
            inspection_status=version.inspection_status,
            warnings=document.warnings,
        )

    async def _extract_and_index(
        self,
        document: CaseDocument,
        version: DocumentVersion,
        content: bytes,
        media_type: str,
    ) -> None:
        artifact = RawLegalArtifact(
            source_url=f"user_upload://{document.document_id}",
            local_path=None,
            content=content,
            source_hash=document.sha256,
            media_type=media_type,
        )

        try:
            extracted, chunks = await asyncio.get_running_loop().run_in_executor(
                _document_workers, self._extract_chunks, document, version, artifact
            )
        except Exception:
            version.extraction_status = DocumentExtractionStatus.FAILED
            document.extraction_status = DocumentExtractionStatus.FAILED
            document.warnings.append("Text extraction failed; no evidence was indexed.")
            await run_database(self.repository, self.repository.save_extraction, document, version)
            return

        if not extracted.has_extractable_text:
            version.extraction_status = DocumentExtractionStatus.OCR_REQUIRED
            document.extraction_status = DocumentExtractionStatus.OCR_REQUIRED
            document.warnings.append("No extractable text found; OCR required")
            await run_database(self.repository, self.repository.save_extraction, document, version)
            return

        version.extraction_status = DocumentExtractionStatus.EXTRACTED
        version.inspection_status = DocumentInspectionStatus.EXTRACTED
        version.page_count = extracted.total_pages
        document.extraction_status = DocumentExtractionStatus.EXTRACTED
        document.inspection_status = DocumentInspectionStatus.EXTRACTED
        document.page_count = extracted.total_pages

        # Provider I/O happens outside the repository write.
        if self.embedding_provider and chunks:
            try:
                texts = [c.normalized_text for c in chunks]
                vectors = await self.embedding_provider.embed_texts(texts, input_type="passage")
                for chunk, vector in zip(chunks, vectors, strict=True):
                    from app.legal.models import EmbeddingSpace
                    space = EmbeddingSpace(
                        profile_id=self.embedding_provider.profile_id,
                        provider=self.embedding_provider.provider,
                        model=self.embedding_provider.model,
                        dimension=len(vector),
                    )
                    chunk.embeddings[space.profile_id] = StoredEmbedding(space=space, vector=vector)
            except Exception:
                document.warnings.append("Dense evidence indexing failed; lexical evidence retrieval remains active.")

        await run_database(self.repository, self.repository.save_extraction, document, version, chunks)

    def _extract_chunks(self, document: CaseDocument, version: DocumentVersion, artifact: RawLegalArtifact) -> tuple[ExtractedDocument, list[EvidenceChunk]]:
        extracted = self.extractor.extract(artifact)
        # Create chunks from extracted pages
        chunks = []
        for page in extracted.pages:
            page_text = page.text.strip()
            if not page_text:
                continue

            text_chunks = chunk_text(page_text)
            for chunk_text_content in text_chunks:
                normalized = normalize_text(chunk_text_content)
                chunk = EvidenceChunk(
                    chunk_id=self._generate_id(),
                    case_id=document.case_id,
                    document_id=document.document_id,
                    version_id=version.version_id,
                    sequence=len(chunks) + 1,
                    page_start=page.page_number,
                    page_end=page.page_number,
                    line_start=1,
                    line_end=len(chunk_text_content.split("\n")),
                    exact_text=chunk_text_content,
                    normalized_text=normalized,
                    content_hash=hashlib.sha256(normalized.encode()).hexdigest(),
                    evidence_type=self._detect_evidence_type(document.original_filename, chunk_text_content),
                )
                chunks.append(chunk)
        return extracted, chunks

    def _generate_id(self) -> str:
        import uuid
        return str(uuid.uuid4())

    def _compute_hash(self, content: bytes) -> str:
        return hashlib.sha256(content).hexdigest()

    def _detect_evidence_type(self, filename: str, text: str) -> EvidenceType:
        filename_lower = filename.lower()
        text_lower = text.lower()

        if any(kw in filename_lower for kw in ["agreement", "contract"]):
            return EvidenceType.AGREEMENT
        if any(kw in filename_lower for kw in ["message", "chat", "whatsapp", "sms"]):
            return EvidenceType.MESSAGE
        if any(kw in filename_lower for kw in ["email", "mail"]):
            return EvidenceType.EMAIL
        if any(kw in filename_lower for kw in ["bank", "statement", "transfer"]):
            return EvidenceType.BANK_RECORD
        if any(kw in filename_lower for kw in ["invoice", "bill"]):
            return EvidenceType.INVOICE
        if any(kw in filename_lower for kw in ["notice", "legal_notice"]):
            return EvidenceType.NOTICE
        if any(kw in filename_lower for kw in ["court", "order", "judgment", "filing"]):
            return EvidenceType.COURT_DOCUMENT
        if any(kw in filename_lower for kw in ["id", "passport", "pan", "aadhar", "identity"]):
            return EvidenceType.IDENTITY_DOCUMENT
        if any(kw in filename_lower for kw in ["receipt", "payment"]):
            return EvidenceType.RECEIPT

        if any(kw in text_lower for kw in ["agreement", "contract", "whereas", "party of the first part"]):
            return EvidenceType.AGREEMENT
        if any(kw in text_lower for kw in ["dear sir", "dear madam", "regards", "sincerely"]):
            return EvidenceType.EMAIL
        if any(kw in text_lower for kw in ["account", "balance", "transaction", "transfer", "credited", "debited"]):
            return EvidenceType.BANK_RECORD

        return EvidenceType.OTHER

    async def extract_candidate_facts(
        self,
        case_id: UUID,
        document_id: UUID,
        max_facts: int = 10,
    ) -> list[CandidateFactualProposition]:
        return await run_database(self.repository, self._extract_candidate_facts, case_id, document_id, max_facts)

    def _extract_candidate_facts(self, case_id: UUID, document_id: UUID, max_facts: int) -> list[CandidateFactualProposition]:
        """Extract candidate facts from document chunks using simple heuristics."""
        chunks = self.repository.list_chunks(case_id, document_id)
        if not chunks:
            return []

        facts = []
        for chunk in chunks[:max_facts]:
            # Simple heuristic: look for factual statements
            text = chunk.exact_text
            if len(text) < 50:
                continue

            # Look for patterns that indicate factual claims
            if any(kw in text.lower() for kw in [
                "i paid", "i paid", "i transferred", "i sent", "i received",
                "he agreed", "she agreed", "they agreed", "we agreed",
                "promised to", "promised that", "agreed to", "agreed that",
                "repay", "repayment", "loan", "borrowed", "lent",
                "on date", "on or about", "dated", "signed on",
            ]):
                # A statement found in a document stays a pending candidate, traceable to its passage.
                fact = CandidateFactualProposition(
                    case_id=case_id,
                    source_document_ids=[document_id],
                    source_chunk_ids=[chunk.chunk_id],
                    normalized_proposition=text[:500],
                    provenance="keyword_heuristic",
                )
                facts.append(fact)
                if len(facts) >= max_facts:
                    break

        if facts:
            self.repository.save_candidate_facts(facts)

        return facts

    def link_fact_to_evidence(
        self,
        case_id: UUID,
        proposition_id: UUID,
        chunk_ids: list[UUID],
        relation: str,
        confidence: float = 0.5,
        explanation: str | None = None,
    ) -> FactEvidenceLink:
        link = FactEvidenceLink(
            case_id=case_id,
            proposition_id=proposition_id,
            evidence_chunk_ids=chunk_ids,
            relation=EvidenceRelation(relation),
            confidence=confidence,
            explanation=explanation,
        )
        self.repository.save_fact_evidence_links([link])
        return link


class EvidenceRetrievalService:
    def __init__(
        self,
        repository: EvidenceRepository,
        embedding_provider: EmbeddingProvider | None = None,
    ):
        self.repository = repository
        self.embedding_provider = embedding_provider

    def _cosine_similarity(self, a: list[float], b: list[float]) -> float:
        if len(a) != len(b) or not a:
            return 0.0
        import math
        dot = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(y * y for y in b))
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return dot / (norm_a * norm_b)

    async def search(self, query) -> object:
        from app.legal.evidence import EvidenceSearchQuery, EvidenceSearchPacket, EvidenceSearchResult
        from uuid import UUID

        case_id = query.case_id
        chunks = await run_database(self.repository, self.repository.list_chunks, case_id)
        if not chunks:
            return EvidenceSearchPacket(
                query=query,
                results=[],
                candidates_considered=0,
                warnings=["No evidence chunks found for this case"],
            )

        query_vector = None
        if self.embedding_provider:
            query_vector = (await self.embedding_provider.embed_texts([query.query_text], input_type="query"))[0]

        scored = []
        for chunk in chunks:
            lexical_score = self._lexical_score(query.query_text, chunk.normalized_text)
            dense_score = 0.0
            if query_vector and self.embedding_provider:
                stored = chunk.embeddings.get(self.embedding_provider.profile_id)
                if stored and stored.space.dimension == len(query_vector):
                    dense_score = self._cosine_similarity(query_vector, stored.vector)

            # Combined score
            score = 0.4 * lexical_score + 0.6 * dense_score
            if score > 0.1:
                scored.append((score, chunk))

        scored.sort(key=lambda x: x[0], reverse=True)
        results = []
        for rank, (score, chunk) in enumerate(scored[:query.limit], 1):
            # Get document info
            from app.legal.evidence import EvidenceSearchResult
            results.append(EvidenceSearchResult(
                rank=rank,
                chunk_id=chunk.chunk_id,
                document_id=chunk.document_id,
                version_id=chunk.version_id,
                page_start=chunk.page_start,
                page_end=chunk.page_end,
                line_start=chunk.line_start,
                line_end=chunk.line_end,
                exact_text=chunk.exact_text,
                evidence_type=chunk.evidence_type,
                inspection_status=DocumentInspectionStatus.EXTRACTED,
                relevance_score=score,
                provenance={
                    "chunk_id": str(chunk.chunk_id),
                    "document_id": str(chunk.document_id),
                    "version_id": str(chunk.version_id),
                    "page_start": str(chunk.page_start) if chunk.page_start else "",
                    "page_end": str(chunk.page_end) if chunk.page_end else "",
                },
            ))

        return EvidenceSearchPacket(
            query=query,
            results=results,
            candidates_considered=len(chunks),
            warnings=[],
        )

    def _lexical_score(self, query: str, text: str) -> float:
        query_tokens = set(query.lower().split())
        text_tokens = set(text.lower().split())
        if not query_tokens:
            return 0.0
        return len(query_tokens & text_tokens) / len(query_tokens)
