from __future__ import annotations

import sqlite3
import threading
from pathlib import Path
from typing import Protocol
from uuid import UUID

from app.legal.evidence import (
    CandidateFactualProposition,
    CaseDocument,
    DocumentVersion,
    EvidenceChunk,
    EvidenceType,
    FactEvidenceLink,
    DocumentExtractionStatus,
    DocumentInspectionStatus,
)


class EvidenceRepository(Protocol):
    def save_document(self, document: CaseDocument) -> None: ...
    def get_document(self, document_id: UUID) -> CaseDocument | None: ...
    def list_documents(self, case_id: UUID) -> list[CaseDocument]: ...
    def save_version(self, version: DocumentVersion) -> None: ...
    def get_version(self, version_id: UUID) -> DocumentVersion | None: ...
    def save_chunks(self, chunks: list[EvidenceChunk]) -> None: ...
    def get_chunk(self, chunk_id: UUID) -> EvidenceChunk | None: ...
    def list_chunks(self, case_id: UUID, document_id: UUID | None = None) -> list[EvidenceChunk]: ...
    def save_candidate_facts(self, facts: list[CandidateFactualProposition]) -> None: ...
    def get_candidate_fact(self, proposition_id: UUID) -> CandidateFactualProposition | None: ...
    def list_candidate_facts(self, case_id: UUID, document_id: UUID | None = None) -> list[CandidateFactualProposition]: ...
    def save_fact_evidence_links(self, links: list[FactEvidenceLink]) -> None: ...
    def list_fact_evidence_links(self, case_id: UUID, proposition_id: UUID | None = None) -> list[FactEvidenceLink]: ...
    def delete_document(self, case_id: UUID, document_id: UUID) -> bool: ...
    def stats(self) -> dict[str, int]: ...


class InMemoryEvidenceRepository:
    def __init__(self) -> None:
        self.documents: dict[UUID, CaseDocument] = {}
        self.versions: dict[UUID, DocumentVersion] = {}
        self.chunks: dict[UUID, EvidenceChunk] = {}
        self.candidate_facts: dict[UUID, CandidateFactualProposition] = {}
        self.fact_evidence_links: dict[UUID, FactEvidenceLink] = {}

    def save_document(self, document: CaseDocument) -> None:
        self.documents[document.document_id] = document

    def get_document(self, document_id: UUID) -> CaseDocument | None:
        return self.documents.get(document_id)

    def list_documents(self, case_id: UUID) -> list[CaseDocument]:
        return [d for d in self.documents.values() if d.case_id == case_id]

    def save_version(self, version: DocumentVersion) -> None:
        self.versions[version.version_id] = version

    def get_version(self, version_id: UUID) -> DocumentVersion | None:
        return self.versions.get(version_id)

    def save_chunks(self, chunks: list[EvidenceChunk]) -> None:
        for chunk in chunks:
            self.chunks[chunk.chunk_id] = chunk

    def get_chunk(self, chunk_id: UUID) -> EvidenceChunk | None:
        return self.chunks.get(chunk_id)

    def list_chunks(self, case_id: UUID, document_id: UUID | None = None) -> list[EvidenceChunk]:
        result = [c for c in self.chunks.values() if c.case_id == case_id]
        if document_id:
            result = [c for c in result if c.document_id == document_id]
        return result

    def save_candidate_facts(self, facts: list[CandidateFactualProposition]) -> None:
        for fact in facts:
            self.candidate_facts[fact.proposition_id] = fact

    def get_candidate_fact(self, proposition_id: UUID) -> CandidateFactualProposition | None:
        return self.candidate_facts.get(fact_id)

    def list_candidate_facts(self, case_id: UUID, document_id: UUID | None = None) -> list[CandidateFactualProposition]:
        result = [f for f in self.candidate_facts.values() if f.case_id == case_id]
        if document_id:
            result = [f for f in result if f.document_id == document_id]
        return result

    def save_fact_evidence_links(self, links: list[FactEvidenceLink]) -> None:
        for link in links:
            self.fact_evidence_links[link.link_id] = link

    def list_fact_evidence_links(self, case_id: UUID, proposition_id: UUID | None = None) -> list[FactEvidenceLink]:
        result = [l for l in self.fact_evidence_links.values() if l.case_id == case_id]
        if proposition_id:
            result = [l for l in result if l.fact_id == fact_id]
        return result

    def stats(self) -> dict[str, int]:
        return {
            "documents": len(self.documents),
            "versions": len(self.versions),
            "chunks": len(self.chunks),
            "candidate_facts": len(self.candidate_facts),
            "fact_evidence_links": len(self.fact_evidence_links),
        }

    def delete_document(self, case_id: UUID, document_id: UUID) -> bool:
        document = self.documents.get(document_id)
        if not document or document.case_id != case_id:
            return False
        version_ids = {key for key, value in self.versions.items() if value.case_id == case_id and value.document_id == document_id}
        chunk_ids = {key for key, value in self.chunks.items() if value.case_id == case_id and value.document_id == document_id}
        fact_ids = {key for key, value in self.candidate_facts.items() if value.case_id == case_id and document_id in value.source_document_ids}
        del self.documents[document_id]
        for key in version_ids: self.versions.pop(key, None)
        for key in chunk_ids: self.chunks.pop(key, None)
        for key in fact_ids: self.candidate_facts.pop(key, None)
        for key, link in list(self.fact_evidence_links.items()):
            if link.case_id == case_id and (link.evidence_derived_proposition_id in fact_ids or any(chunk_id in chunk_ids for chunk_id in link.evidence_source_chunk_ids)):
                self.fact_evidence_links.pop(key, None)
        return True


EVIDENCE_SCHEMA = """
CREATE TABLE IF NOT EXISTS evidence_records (
    record_type TEXT NOT NULL,
    record_id TEXT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY(record_type, record_id)
);
CREATE INDEX IF NOT EXISTS ix_evidence_records_type ON evidence_records(record_type);
CREATE INDEX IF NOT EXISTS ix_evidence_records_case ON evidence_records(record_type, json_extract(payload, '$.case_id'));
"""


class SqliteEvidenceRepository(InMemoryEvidenceRepository):
    def __init__(self, path: Path):
        super().__init__()
        path.parent.mkdir(parents=True, exist_ok=True)
        # Uploads arrive on request threads; reads and writes are serialised by a lock.
        self.connection = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.RLock()
        self.connection.executescript(EVIDENCE_SCHEMA)
        self._load()

    def _load(self) -> None:
        models = {
            "document": self.documents,
            "version": self.versions,
            "chunk": self.chunks,
            "candidate_fact": self.candidate_facts,
            "fact_evidence_link": self.fact_evidence_links,
        }
        for kind, payload in self.connection.execute("SELECT record_type, payload FROM evidence_records"):
            if kind in models:
                import json
                data = json.loads(payload)
                # Convert UUID strings back to UUID objects
                data = self._deserialize_uuids(data, kind)
                item = self._instantiate_model(kind, data)
                models[kind][getattr(item, self._get_id_field(kind))] = item

    def _deserialize_uuids(self, data: dict, kind: str) -> dict:
        import json
        uuid_fields = {
            "document": ["document_id", "case_id", "version_id"],
            "version": ["version_id", "document_id", "case_id"],
            "chunk": ["chunk_id", "case_id", "document_id", "version_id"],
            "candidate_fact": ["fact_id", "case_id", "document_id", "chunk_ids"],
            "fact_evidence_link": ["link_id", "case_id", "fact_id", "evidence_chunk_ids"],
        }
        for field in uuid_fields.get(kind, []):
            if field in data:
                if isinstance(data[field], list):
                    data[field] = [UUID(v) for v in data[field]]
                else:
                    data[field] = UUID(data[field])
        return data

    def _instantiate_model(self, kind: str, data: dict):
        model_map = {
            "document": lambda d: __import__("app.legal.evidence", fromlist=["CaseDocument"]).CaseDocument(**d),
            "version": lambda d: __import__("app.legal.evidence", fromlist=["DocumentVersion"]).DocumentVersion(**d),
            "chunk": lambda d: __import__("app.legal.evidence", fromlist=["EvidenceChunk"]).EvidenceChunk(**d),
            "candidate_fact": lambda d: __import__("app.legal.evidence", fromlist=["CandidateFactualProposition"]).CandidateFactualProposition(**d),
            "fact_evidence_link": lambda d: __import__("app.legal.evidence", fromlist=["FactEvidenceLink"]).FactEvidenceLink(**d),
        }
        return model_map[kind](data)

    def _get_id_field(self, kind: str) -> str:
        return {
            "document": "document_id",
            "version": "version_id",
            "chunk": "chunk_id",
            "candidate_fact": "fact_id",
            "fact_evidence_link": "link_id",
        }[kind]

    def _write(self, kind: str, value: object, record_id: object) -> None:
        with self._lock:
            self.connection.execute(
                "INSERT OR REPLACE INTO evidence_records VALUES (?, ?, ?)",
                (kind, str(record_id), value.model_dump_json()),
            )
            self.connection.commit()

    def save_document(self, document: object) -> None:
        super().save_document(document)
        self._write("document", document, document.document_id)

    def save_version(self, version: object) -> None:
        super().save_version(version)
        self._write("version", version, version.version_id)

    def save_chunks(self, chunks: list) -> None:
        super().save_chunks(chunks)
        for chunk in chunks:
            self._write("chunk", chunk, chunk.chunk_id)

    def save_candidate_facts(self, facts: list[CandidateFactualProposition]) -> None:
        super().save_candidate_facts(facts)
        for fact in facts:
            self._write("candidate_fact", fact, fact.proposition_id)

    def save_fact_evidence_links(self, links: list[FactEvidenceLink]) -> None:
        super().save_fact_evidence_links(links)
        for link in links:
            self._write("fact_evidence_link", link, link.link_id)

    def close(self) -> None:
        self.connection.close()

    def delete_document(self, case_id: UUID, document_id: UUID) -> bool:
        document = self.documents.get(document_id)
        if not document or document.case_id != case_id:
            return False
        version_ids = {key for key, value in self.versions.items() if value.case_id == case_id and value.document_id == document_id}
        chunk_ids = {key for key, value in self.chunks.items() if value.case_id == case_id and value.document_id == document_id}
        fact_ids = {key for key, value in self.candidate_facts.items() if value.case_id == case_id and document_id in value.source_document_ids}
        link_ids = {key for key, link in self.fact_evidence_links.items() if link.case_id == case_id and (link.evidence_derived_proposition_id in fact_ids or any(chunk_id in chunk_ids for chunk_id in link.evidence_source_chunk_ids))}
        removed = super().delete_document(case_id, document_id)
        targets = [("document", document_id), *[("version", key) for key in version_ids], *[("chunk", key) for key in chunk_ids], *[("candidate_fact", key) for key in fact_ids], *[("fact_evidence_link", key) for key in link_ids]]
        with self._lock:
            self.connection.executemany("DELETE FROM evidence_records WHERE record_type = ? AND record_id = ?", [(kind, str(key)) for kind, key in targets])
            self.connection.commit()
        return removed
