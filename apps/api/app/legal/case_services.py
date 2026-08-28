from __future__ import annotations

import hashlib
from pathlib import Path
from urllib.parse import urlparse

from app.legal.case_law import (
    CaseLawIngestionResult, Court, Judgment, JudgmentParagraphChunker,
    JudgmentTextParser, JudgmentVersion, is_official_judgment_url,
)
from app.legal.case_repositories import CaseLawRepository
from app.legal.embeddings import EmbeddingProvider
from app.legal.extractors import PdfTextExtractor
from app.legal.acquisition import RawLegalArtifact
from app.legal.models import StoredEmbedding


class JudgmentIngestionService:
    def __init__(self, repository: CaseLawRepository, parser: JudgmentTextParser | None = None, chunker: JudgmentParagraphChunker | None = None):
        self.repository = repository
        self.parser = parser or JudgmentTextParser()
        self.chunker = chunker or JudgmentParagraphChunker()

    async def ingest_official_pdf(self, judgment: Judgment, court: Court, path: Path, *, embedding_provider: EmbeddingProvider | None = None) -> CaseLawIngestionResult:
        if not is_official_judgment_url(judgment.canonical_url):
            raise ValueError("Judgment provenance must be an official judicial or government source.")
        content = path.read_bytes()
        if not content.startswith(b"%PDF-"):
            raise ValueError("Official judgment artifact is not a valid PDF.")
        source_hash = hashlib.sha256(content).hexdigest()
        existing = self.repository.get_version_by_source_hash(judgment.judgment_id, source_hash)
        if existing:
            chunks = [c for c in self.repository.list_chunks() if c.version_id == existing.version_id]
            paragraphs = {pid for c in chunks for pid in c.paragraph_ids}
            return CaseLawIngestionResult(judgment_id=judgment.judgment_id, outcome="unchanged", version_id=existing.version_id, paragraphs=len(paragraphs), chunks=len(chunks), statute_references=0, judgment_references=0)
        artifact = RawLegalArtifact(judgment.canonical_url, path, content, source_hash, "application/pdf")
        text = PdfTextExtractor().extract(artifact)
        identity = " ".join(judgment.case_name.casefold().replace("versus", "v").replace("vs.", "v").split())
        text_identity = " ".join(text[:12000].casefold().replace("versus", "v").replace("vs.", "v").split())
        name_tokens = {token for token in re_words(identity) if len(token) > 3 and token not in {"union", "state", "india"}}
        if name_tokens and not name_tokens.intersection(re_words(text_identity)):
            raise ValueError("Artifact identity does not match the curated judgment metadata.")
        normalized_header = " ".join(text[:20000].casefold().split())
        if "supreme court of india" not in normalized_header and court.court_level.value == "supreme_court":
            raise ValueError("Artifact does not identify the Supreme Court of India.")
        version = JudgmentVersion(judgment_id=judgment.judgment_id, source_url=judgment.canonical_url, source_hash=source_hash, content_hash=hashlib.sha256(text.encode()).hexdigest())
        parsed = self.parser.parse(judgment, version, text)
        if len(parsed.paragraphs) < 3:
            raise ValueError("Judgment artifact did not yield enough paragraph structure.")
        chunks = self.chunker.chunk(judgment, court, version, parsed.paragraphs, parsed.statute_references)
        if embedding_provider:
            vectors = await embedding_provider.embed_texts([c.retrieval_context for c in chunks], input_type="passage")
            for chunk, vector in zip(chunks, vectors, strict=True):
                space = embedding_provider.space(len(vector))
                chunk.embeddings[space.profile_id] = StoredEmbedding(space=space, vector=vector)
        self.repository.save_court(court); self.repository.save_judgment(judgment); self.repository.save_version(version)
        self.repository.save_paragraphs(parsed.paragraphs); self.repository.save_chunks(chunks)
        self.repository.save_statute_references(parsed.statute_references); self.repository.save_judgment_references(parsed.judgment_references)
        return CaseLawIngestionResult(judgment_id=judgment.judgment_id, outcome="ingested", version_id=version.version_id, paragraphs=len(parsed.paragraphs), chunks=len(chunks), statute_references=len(parsed.statute_references), judgment_references=len(parsed.judgment_references))


def re_words(text: str) -> set[str]:
    import re
    return set(re.findall(r"[a-z0-9]+", text.casefold()))
