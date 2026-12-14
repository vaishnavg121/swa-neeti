import json
import sqlite3
from pathlib import Path
from typing import Protocol
from uuid import UUID

from app.legal.corpus import (
    CorpusCapabilities,
    EmbeddingCoverage,
    LegalRetrievalHealth,
    PrecedentCapabilities,
    RetrievalHealthStatus,
    StatuteCapabilities,
)
from app.legal.corpus_release import load_packed_vectors, prepare_schema
from app.legal.vector_index import VectorIndex
from app.legal.models import (
    ChunkProvenance,
    DocumentType,
    IngestionRun,
    LegalChunk,
    LegalDocument,
    LegalDocumentVersion,
    LegalNode,
    LegalSource,
)


class LegalCorpusRepository(Protocol):
    def get_source(self, source_id: str) -> LegalSource | None: ...
    def save_source(self, source: LegalSource) -> None: ...
    def get_document(self, document_id: str) -> LegalDocument | None: ...
    def save_document(self, document: LegalDocument) -> None: ...
    def get_version_by_source_hash(self, document_id: str, source_hash: str) -> LegalDocumentVersion | None: ...
    def save_version(self, version: LegalDocumentVersion) -> None: ...
    def save_nodes(self, nodes: list[LegalNode]) -> None: ...
    def save_chunks(self, chunks: list[LegalChunk]) -> None: ...
    def save_run(self, run: IngestionRun) -> None: ...
    def get_chunk_provenance(self, chunk_id: UUID) -> ChunkProvenance | None: ...
    def stats(self) -> dict[str, int]: ...
    def list_chunks(self) -> list[LegalChunk]: ...
    def has_document(self, document_id: str) -> bool: ...
    def list_documents(self) -> list[LegalDocument]: ...
    def get_capabilities(self) -> CorpusCapabilities: ...
    def get_health(self, active_profile: str) -> LegalRetrievalHealth: ...


class InMemoryLegalCorpusRepository:
    def __init__(self) -> None:
        self.sources: dict[str, LegalSource] = {}
        self.documents: dict[str, LegalDocument] = {}
        self.versions: dict[UUID, LegalDocumentVersion] = {}
        self.nodes: dict[UUID, LegalNode] = {}
        self.chunks: dict[UUID, LegalChunk] = {}
        self.runs: dict[UUID, IngestionRun] = {}
        # Filled when the corpus is a release file, where vectors are not stored with each chunk.
        self.packed_vectors: dict[str, VectorIndex] = {}

    def get_capabilities(self) -> CorpusCapabilities:
        statute_doc_count = 0
        statute_chunk_count = 0
        statute_node_count = 0
        statute_domains = set()
        
        precedent_sc_count = 0
        precedent_chunk_count = 0
        has_hc = False
        has_tribunal = False
        
        for doc in self.documents.values():
            if doc.document_type == DocumentType.ACT or doc.document_type == DocumentType.CONSTITUTION:
                statute_doc_count += 1
                source = self.sources.get(doc.source_id)
                domains = getattr(source, "legal_domain", None) if source else None
                if domains:
                    statute_domains.update(domains)
            elif doc.document_type == DocumentType.JUDGMENT:
                # Mock precedent tracking, Swa.Neeti v2 usually puts supreme court cases here
                precedent_sc_count += 1
                
        for node in self.nodes.values():
            # For simplicity, if it belongs to a statute doc, we count it.
            # In a real impl, we'd check the document_type of the parent doc.
            statute_node_count += 1
            
        profile_counts = {}
        for chunk in self.chunks.values():
            doc = self.documents.get(chunk.document_id)
            if doc and doc.document_type == DocumentType.ACT:
                statute_chunk_count += 1
            elif doc and doc.document_type == DocumentType.JUDGMENT:
                precedent_chunk_count += 1
                
            for profile_id, emb in chunk.embeddings.items():
                if profile_id not in profile_counts:
                    profile_counts[profile_id] = {"count": 0, "dim": len(emb.vector)}
                profile_counts[profile_id]["count"] += 1

        for profile_id, index in self.packed_vectors.items():
            profile_counts[profile_id] = {"count": len(index.keys), "dim": index.matrix.shape[1]}

        embeddings_list = [
            EmbeddingCoverage(profile_id=pid, model_identifier=pid, dimensions=data["dim"], vector_count=data["count"])
            for pid, data in profile_counts.items()
        ]
        
        return CorpusCapabilities(
            corpus_revision="v2",
            statutes=StatuteCapabilities(
                document_count=statute_doc_count,
                provision_count=statute_node_count,
                chunk_count=statute_chunk_count,
                covered_domains=list(statute_domains)
            ),
            precedent=PrecedentCapabilities(
                supreme_court_count=precedent_sc_count,
                high_court_available=has_hc,
                tribunal_available=has_tribunal,
                chunk_count=precedent_chunk_count
            ),
            embedding_profiles=embeddings_list,
            source_domains=list(statute_domains)
        )

    def get_health(self, active_profile: str) -> LegalRetrievalHealth:
        caps = self.get_capabilities()
        warnings = []
        fatal_errors = []
        
        has_statutes = caps.statutes.document_count > 0
        has_precedent = caps.precedent.supreme_court_count > 0
        has_corpus = has_statutes or has_precedent
        
        dense_coverage = False
        dense_enabled = False
        status = RetrievalHealthStatus.CORPUS_UNAVAILABLE
        
        if not has_corpus:
            status = RetrievalHealthStatus.CORPUS_UNAVAILABLE
            fatal_errors.append("No legal corpus documents found.")
        else:
            profile = next((p for p in caps.embedding_profiles if p.profile_id == active_profile), None)
            if profile:
                dense_coverage = True
                dense_enabled = True
                status = RetrievalHealthStatus.READY_HYBRID
            else:
                dense_enabled = False
                status = RetrievalHealthStatus.PROFILE_MISMATCH
                fatal_errors.append(f"Configured embedding profile '{active_profile}' has no vectors in the corpus.")
        
        return LegalRetrievalHealth(
            status=status,
            corpus_available=has_corpus,
            statute_corpus_available=has_statutes,
            precedent_corpus_available=has_precedent,
            configured_embedding_profile=active_profile,
            dense_coverage=dense_coverage,
            dense_enabled=dense_enabled,
            warnings=warnings,
            fatal_errors=fatal_errors
        )

    def get_source(self, source_id: str) -> LegalSource | None: return self.sources.get(source_id)
    def save_source(self, source: LegalSource) -> None: self.sources[source.source_id] = source
    def get_document(self, document_id: str) -> LegalDocument | None: return self.documents.get(document_id)
    def save_document(self, document: LegalDocument) -> None: self.documents[document.document_id] = document
    def get_version_by_source_hash(self, document_id: str, source_hash: str) -> LegalDocumentVersion | None: return next((v for v in self.versions.values() if v.document_id == document_id and v.source_hash == source_hash), None)
    def save_version(self, version: LegalDocumentVersion) -> None: self.versions[version.version_id] = version
    def save_nodes(self, nodes: list[LegalNode]) -> None: self.nodes.update({node.node_id: node for node in nodes})
    def save_chunks(self, chunks: list[LegalChunk]) -> None: self.chunks.update({chunk.chunk_id: chunk for chunk in chunks})
    def save_run(self, run: IngestionRun) -> None: self.runs[run.run_id] = run
    def get_chunk_provenance(self, chunk_id: UUID) -> ChunkProvenance | None:
        chunk = self.chunks.get(chunk_id)
        if not chunk: return None
        node, version, document = self.nodes.get(chunk.node_id), self.versions.get(chunk.version_id), self.documents.get(chunk.document_id)
        source = self.sources.get(chunk.source_id)
        return ChunkProvenance(chunk=chunk, node=node, version=version, document=document, source=source) if all((node, version, document, source)) else None
    def stats(self) -> dict[str, int]:
        return {"documents": len(self.documents), "versions": len(self.versions), "nodes": len(self.nodes), "chunks": len(self.chunks), "embedding_coverage": sum(chunk.embedding is not None for chunk in self.chunks.values())}
    def list_chunks(self) -> list[LegalChunk]: return list(self.chunks.values())
    def has_document(self, document_id: str) -> bool: return document_id in self.documents
    def list_documents(self) -> list[LegalDocument]: return list(self.documents.values())


class CorpusCoverageService:
    """Centralized corpus coverage queries."""

    EVIDENCE_LAW_DOMAINS = {
        "bharatiya-sakshya-adhiniyam",
        "bharatiya-sakshya",
        "indian-evidence-act",
        "evidence-act",
        "sakshya",
    }
    PROCEDURAL_LAW_DOMAINS = {
        "bharatiya-nagarik-suraksha-sanhita",
        "bnss",
        "code-of-criminal-procedure",
        "crpc",
        "civil-procedure-code",
        "cpc",
    }
    LIMITATION_LAW_DOMAINS = {
        "limitation-act",
    }
    CONSTITUTIONAL_LAW_DOMAINS = {
        "constitution-of-india",
    }
    DOMAIN_DOCUMENTS = {
        "evidence": {"bsa-2023", "indian-evidence-act"},
        "criminal procedure": {"bnss-2023", "code-of-criminal-procedure"},
        "limitation": {"limitation-act-1963"},
        "constitutional law": {"constitution-of-india"},
        "contracts": {"contract-act-1872"},
        "criminal substantive law": {"bns-2023"},
        "information technology": {"it-act-2000"},
        "consumer law": {"consumer-protection-act-2019"},
    }

    def __init__(self, repository: InMemoryLegalCorpusRepository):
        self.repository = repository

    def has_document(self, document_id: str) -> bool:
        return self.repository.has_document(document_id)

    def has_domain(self, domain: str) -> bool:
        domain_lower = domain.lower()
        expected = self.DOMAIN_DOCUMENTS.get(domain_lower, set())
        if expected and any(self.repository.has_document(document_id) for document_id in expected):
            return True
        for doc in self.repository.list_documents():
            doc_id_lower = doc.document_id.lower()
            if domain_lower in doc_id_lower or doc_id_lower in domain_lower:
                return True
            short_title_lower = doc.short_title.lower()
            if domain_lower in short_title_lower or short_title_lower in domain_lower:
                return True
        return False

    def has_evidence_law(self) -> bool:
        return self.has_domain("evidence") or any(self.has_domain(d) for d in self.EVIDENCE_LAW_DOMAINS)

    def has_procedural_law(self) -> bool:
        return self.has_domain("criminal procedure") or any(self.has_domain(d) for d in self.PROCEDURAL_LAW_DOMAINS)

    def has_limitation_law(self) -> bool:
        return self.has_domain("limitation") or any(self.has_domain(d) for d in self.LIMITATION_LAW_DOMAINS)

    def has_constitutional_law(self) -> bool:
        return any(self.has_domain(d) for d in self.CONSTITUTIONAL_LAW_DOMAINS)

    def missing_domains_for_query(self, query: str) -> list[str]:
        query_lower = query.lower()
        missing = []
        if any(term in query_lower for term in ("evidence", "sakshya", "electronic record", "admissibility", "proof", "burden of proof")):
            if not self.has_evidence_law():
                missing.append("evidence law (Bharatiya Sakshya Adhiniyam)")
        if any(term in query_lower for term in ("procedure", "crpc", "bnss", "cpc", "limitation", "jurisdiction", "forum", "court")):
            if not self.has_procedural_law():
                missing.append("procedural law (BNSS/CrPC/CPC)")
            if not self.has_limitation_law():
                missing.append("limitation law")
        if any(term in query_lower for term in ("constitution", "fundamental right", "article 14", "article 19", "article 21")):
            if not self.has_constitutional_law():
                missing.append("constitutional law")
        if any(term in query_lower for term in ("consumer complaint", "consumer dispute", "consumer protection")):
            if not self.has_domain("consumer law"):
                missing.append("consumer law (Consumer Protection Act)")
        return missing


SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS legal_records (record_type TEXT NOT NULL, record_id TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(record_type, record_id));
CREATE INDEX IF NOT EXISTS ix_legal_records_type ON legal_records(record_type);
"""


class SqliteLegalCorpusRepository(InMemoryLegalCorpusRepository):
    """Durable development adapter; PostgreSQL production DDL lives in migrations/001_legal_corpus.sql."""
    def __init__(self, path: Path):
        super().__init__(); path.parent.mkdir(parents=True, exist_ok=True); self.connection = sqlite3.connect(path, check_same_thread=False); prepare_schema(self.connection, "legal_records", SQLITE_SCHEMA); self._load()
    def _load(self) -> None:
        models = {"source": LegalSource, "document": LegalDocument, "version": LegalDocumentVersion, "node": LegalNode, "chunk": LegalChunk, "run": IngestionRun}
        for kind, payload in self.connection.execute("SELECT record_type, payload FROM legal_records"):
            item = models[kind].model_validate_json(payload)
            if kind == "source": self.sources[item.source_id] = item
            elif kind == "document": self.documents[item.document_id] = item
            elif kind == "version": self.versions[item.version_id] = item
            elif kind == "node": self.nodes[item.node_id] = item
            elif kind == "chunk": self.chunks[item.chunk_id] = item
            elif kind == "run": self.runs[item.run_id] = item
        self.packed_vectors = load_packed_vectors(self.connection, "statutes")
    def _write(self, kind: str, value: object, record_id: str) -> None:
        self.connection.execute("INSERT OR REPLACE INTO legal_records VALUES (?, ?, ?)", (kind, record_id, value.model_dump_json()))  # type: ignore[attr-defined]
        self.connection.commit()
    def save_source(self, source: LegalSource) -> None: super().save_source(source); self._write("source", source, source.source_id)
    def save_document(self, document: LegalDocument) -> None: super().save_document(document); self._write("document", document, document.document_id)
    def save_version(self, version: LegalDocumentVersion) -> None: super().save_version(version); self._write("version", version, str(version.version_id))
    def save_nodes(self, nodes: list[LegalNode]) -> None:
        super().save_nodes(nodes)
        for node in nodes: self._write("node", node, str(node.node_id))
    def save_chunks(self, chunks: list[LegalChunk]) -> None:
        super().save_chunks(chunks)
        for chunk in chunks: self._write("chunk", chunk, str(chunk.chunk_id))
    def save_run(self, run: IngestionRun) -> None: super().save_run(run); self._write("run", run, str(run.run_id))
    def close(self) -> None: self.connection.close()
