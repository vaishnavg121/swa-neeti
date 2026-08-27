from datetime import date, datetime, timezone
from pathlib import Path
import re
from urllib.parse import urlparse

from app.legal.acquisition import LegalSourceAdapter
from app.legal.chunking import build_chunks
from app.legal.embeddings import EmbeddingProvider
from app.legal.extractors import TextExtractor, normalize_text
from app.legal.models import IngestionError, IngestionOutcome, IngestionRun, LegalDocument, LegalDocumentVersion, LegalSource, StoredEmbedding, sha256_text
from app.legal.parsers import LegalDocumentParser
from app.legal.repositories import LegalCorpusRepository
from app.legal.validation import validate_parsed_nodes


class LegalIngestionService:
    def __init__(self, repository: LegalCorpusRepository, parser: LegalDocumentParser): self.repository, self.parser = repository, parser
    async def ingest(self, document: LegalDocument, source: LegalSource, adapter: LegalSourceAdapter, extractor: TextExtractor, *, version_label: str, effective_from: date | None = None, embed: bool = False, embedding_provider: EmbeddingProvider | None = None, raw_storage_dir: Path | None = None) -> IngestionRun:
        run = IngestionRun(source_id=source.source_id, document_id=document.document_id)
        try:
            artifact = await adapter.fetch_document(document, source)
            if raw_storage_dir:
                raw_storage_dir.mkdir(parents=True, exist_ok=True)
                suffix = artifact.local_path.suffix if artifact.local_path else ".bin"
                (raw_storage_dir / f"{document.document_id}-{artifact.source_hash[:16]}{suffix}").write_bytes(artifact.content)
            previous = self.repository.get_version_by_source_hash(document.document_id, artifact.source_hash)
            if previous:
                run.outcome = IngestionOutcome.UNCHANGED; run.completed_at = datetime.now(timezone.utc); run.stats = {"nodes": 0, "chunks": 0}; self.repository.save_run(run); return run
            normalized = normalize_text(extractor.extract(artifact))
            if artifact.media_type == "application/pdf":
                if urlparse(artifact.source_url).hostname not in {"www.indiacode.nic.in", "indiacode.nic.in", "www.legislative.gov.in", "legislative.gov.in", "lddashboard.legislative.gov.in"}:
                    raise ValueError("PDF source URL is not a registered official Government of India host.")
                haystack = re.sub(r"[^a-z0-9]+", " ", normalized.lower())
                identity_words = [word for word in re.findall(r"[a-z]+", document.short_title.lower()) if word not in {"the", "of", "india"}]
                if not all(word in haystack for word in identity_words) or (document.year and str(document.year) not in normalized):
                    raise ValueError("Official artifact identity does not match the expected document title/year.")
            version = LegalDocumentVersion(document_id=document.document_id, version_label=version_label, effective_from=effective_from, source_url=artifact.source_url, source_hash=artifact.source_hash, content_hash=sha256_text(normalized))
            parsed = self.parser.parse(document, version, normalized)
            if artifact.media_type == "application/pdf" and sum(node.node_type.value in {"section", "article"} for node in parsed.nodes) < 5:
                raise ValueError("Official artifact has an implausibly small provision count.")
            failures = validate_parsed_nodes(parsed.nodes)
            if failures:
                run.errors = [IngestionError(stage="validation", message=f.message, details=f.code) for f in failures]; run.outcome = IngestionOutcome.FAILED; run.completed_at = datetime.now(timezone.utc); self.repository.save_run(run); return run
            chunks = build_chunks(document, version, source, parsed.nodes)
            if embed:
                if not embedding_provider: raise ValueError("Embedding provider is required when embed=True.")
                vectors = await embedding_provider.embed_texts([chunk.retrieval_context for chunk in chunks])
                if len(vectors) != len(chunks): raise ValueError("Embedding count does not match chunks.")
                for chunk, vector in zip(chunks, vectors, strict=True):
                    chunk.embedding = vector
                    chunk.embedding_model = getattr(embedding_provider, "model", "unknown")
                    space = embedding_provider.space(len(vector))
                    chunk.embeddings[space.profile_id] = StoredEmbedding(space=space, vector=vector)
            self.repository.save_source(source); self.repository.save_document(document); self.repository.save_version(version); self.repository.save_nodes(parsed.nodes); self.repository.save_chunks(chunks)
            run.outcome = IngestionOutcome.NEW if not any(v.document_id == document.document_id for v in getattr(self.repository, "versions", {}).values() if v.version_id != version.version_id) else IngestionOutcome.UPDATED
            run.completed_at = datetime.now(timezone.utc); run.stats = {"nodes": len(parsed.nodes), "chunks": len(chunks), "sections_or_articles": sum(node.node_type.value in {"section", "article"} for node in parsed.nodes)}; self.repository.save_run(run); return run
        except Exception as exc:
            run.outcome = IngestionOutcome.FAILED; run.completed_at = datetime.now(timezone.utc); run.errors = [IngestionError(stage="ingestion", message="Ingestion failed safely.", details=type(exc).__name__)]; self.repository.save_run(run); return run


class ProvenanceService:
    def __init__(self, repository: LegalCorpusRepository): self.repository = repository
    def get_chunk_provenance(self, chunk_id): return self.repository.get_chunk_provenance(chunk_id)
    @staticmethod
    def citation_label(provenance) -> str:
        node = provenance.node; document = provenance.document
        label = "Article" if node.node_type.value == "article" else "Section"
        if node.node_type.value not in {"section", "article"}:
            parent = provenance.node
            # Legal path remains deterministic for child references.
            return f"{document.short_title}, {node.label}"
        return f"{document.short_title}, {label} {node.ordinal}"
