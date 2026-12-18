from __future__ import annotations

import logging
import sqlite3
import threading
from pathlib import Path
from typing import Protocol
from uuid import UUID

from pydantic import ValidationError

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

logger = logging.getLogger("app.legal.evidence_repositories")


class EvidenceRepository(Protocol):
    def save_document(self, document: CaseDocument) -> None: ...
    def get_document(self, document_id: UUID) -> CaseDocument | None: ...
    def list_documents(self, case_id: UUID) -> list[CaseDocument]: ...
    def save_version(self, version: DocumentVersion) -> None: ...
    def save_extraction(self, document: CaseDocument, version: DocumentVersion, chunks: list[EvidenceChunk] | None = None) -> None: ...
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

    def save_extraction(self, document: CaseDocument, version: DocumentVersion, chunks: list[EvidenceChunk] | None = None) -> None:
        self.save_document(document)
        self.save_version(version)
        if chunks:
            self.save_chunks(chunks)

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
        return self.candidate_facts.get(proposition_id)

    def list_candidate_facts(self, case_id: UUID, document_id: UUID | None = None) -> list[CandidateFactualProposition]:
        result = [f for f in self.candidate_facts.values() if f.case_id == case_id]
        if document_id:
            result = [f for f in result if document_id in f.source_document_ids]
        return result

    def save_fact_evidence_links(self, links: list[FactEvidenceLink]) -> None:
        for link in links:
            self.fact_evidence_links[link.link_id] = link

    def list_fact_evidence_links(self, case_id: UUID, proposition_id: UUID | None = None) -> list[FactEvidenceLink]:
        result = [l for l in self.fact_evidence_links.values() if l.case_id == case_id]
        if proposition_id:
            result = [l for l in result if l.target_proposition_id == proposition_id]
        return result

    def stats(self) -> dict[str, int]:
        return {
            "documents": len(self.documents),
            "versions": len(self.versions),
            "chunks": len(self.chunks),
            "candidate_facts": len(self.candidate_facts),
            "fact_evidence_links": len(self.fact_evidence_links),
        }

    def _records_of(self, case_id: UUID, document_id: UUID) -> list[tuple[str, UUID]]:
        """Everything stored because of one document: its versions, passages, candidate facts and links."""
        document = self.documents.get(document_id)
        if not document or document.case_id != case_id:
            return []
        versions = [key for key, value in self.versions.items() if value.case_id == case_id and value.document_id == document_id]
        chunks = {key for key, value in self.chunks.items() if value.case_id == case_id and value.document_id == document_id}
        facts = {key for key, value in self.candidate_facts.items() if value.case_id == case_id and document_id in value.source_document_ids}
        links = [key for key, link in self.fact_evidence_links.items() if link.case_id == case_id and (link.evidence_derived_proposition_id in facts or any(chunk_id in chunks for chunk_id in link.evidence_source_chunk_ids))]
        return [("document", document_id), *(("version", key) for key in versions), *(("chunk", key) for key in chunks),
                *(("candidate_fact", key) for key in facts), *(("fact_evidence_link", key) for key in links)]

    def _collections(self) -> dict[str, dict]:
        return {"document": self.documents, "version": self.versions, "chunk": self.chunks,
                "candidate_fact": self.candidate_facts, "fact_evidence_link": self.fact_evidence_links}

    def delete_document(self, case_id: UUID, document_id: UUID) -> bool:
        records = self._records_of(case_id, document_id)
        for kind, key in records:
            self._collections()[kind].pop(key, None)
        return bool(records)

    def _remember(self, kind: str, payload: str) -> None:
        if kind not in _RECORDS:
            return
        model, id_field = _RECORDS[kind]
        try:
            item = model.model_validate_json(payload)
        except ValidationError:  # one unreadable legacy record must not take every case down
            logger.warning("[EVIDENCE_RECORD_SKIPPED] kind=%s", kind)
            return
        self._collections()[kind][getattr(item, id_field)] = item


_RECORDS = {
    "document": (CaseDocument, "document_id"),
    "version": (DocumentVersion, "version_id"),
    "chunk": (EvidenceChunk, "chunk_id"),
    "candidate_fact": (CandidateFactualProposition, "proposition_id"),
    "fact_evidence_link": (FactEvidenceLink, "link_id"),
}


class _WriteThrough(InMemoryEvidenceRepository):
    """Keeps the in-memory behaviour and stores every change with ``_write``."""

    def _write(self, kind: str, value, record_id) -> None:
        raise NotImplementedError

    def save_document(self, document: CaseDocument) -> None:
        super().save_document(document)
        self._write("document", document, document.document_id)

    def save_version(self, version: DocumentVersion) -> None:
        super().save_version(version)
        self._write("version", version, version.version_id)

    def save_chunks(self, chunks: list[EvidenceChunk]) -> None:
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


class SqliteEvidenceRepository(_WriteThrough):
    def __init__(self, path: Path):
        super().__init__()
        path.parent.mkdir(parents=True, exist_ok=True)
        # Uploads arrive on request threads; reads and writes are serialised by a lock.
        self.connection = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.RLock()
        self.connection.executescript(EVIDENCE_SCHEMA)
        for kind, payload in self.connection.execute("SELECT record_type, payload FROM evidence_records"):
            self._remember(kind, payload)

    def _write(self, kind: str, value, record_id) -> None:
        with self._lock:
            self.connection.execute("INSERT OR REPLACE INTO evidence_records VALUES (?, ?, ?)", (kind, str(record_id), value.model_dump_json()))
            self.connection.commit()

    def delete_document(self, case_id: UUID, document_id: UUID) -> bool:
        records = self._records_of(case_id, document_id)
        with self._lock:
            self.connection.executemany("DELETE FROM evidence_records WHERE record_type = ? AND record_id = ?", [(kind, str(key)) for kind, key in records])
            self.connection.commit()
        return super().delete_document(case_id, document_id)

    def close(self) -> None:
        self.connection.close()


class PostgresEvidenceRepository(_WriteThrough):
    """One owner's documents, read case by case. Made for a single request or analysis run."""

    def __init__(self, database):
        super().__init__()
        self.database = database
        self._loaded: set[UUID] = set()

    async def run(self, fn, *args, **kwargs):
        return await self.database.run(fn, *args, **kwargs)

    def save_extraction(self, document: CaseDocument, version: DocumentVersion, chunks: list[EvidenceChunk] | None = None) -> None:
        with self.database.transaction():
            super().save_extraction(document, version, chunks)

    def _load(self, case_id: UUID) -> None:
        if case_id in self._loaded:
            return
        for kind, payload in self.database.execute("SELECT record_type, payload FROM evidence_records WHERE case_id = ?", (str(case_id),)).fetchall():
            self._remember(kind, payload)
        self._loaded.add(case_id)

    def _fetch(self, kind: str, record_id: UUID):
        found = self._collections()[kind].get(record_id)
        if found is None:
            row = self.database.execute("SELECT payload FROM evidence_records WHERE record_type = ? AND record_id = ?", (kind, str(record_id))).fetchone()
            if row:
                self._remember(kind, row[0])
        return self._collections()[kind].get(record_id)

    def get_document(self, document_id: UUID) -> CaseDocument | None:
        return self._fetch("document", document_id)

    def get_version(self, version_id: UUID) -> DocumentVersion | None:
        return self._fetch("version", version_id)

    def get_chunk(self, chunk_id: UUID) -> EvidenceChunk | None:
        return self._fetch("chunk", chunk_id)

    def get_candidate_fact(self, proposition_id: UUID) -> CandidateFactualProposition | None:
        return self._fetch("candidate_fact", proposition_id)

    def list_documents(self, case_id: UUID) -> list[CaseDocument]:
        self._load(case_id)
        return super().list_documents(case_id)

    def list_chunks(self, case_id: UUID, document_id: UUID | None = None) -> list[EvidenceChunk]:
        self._load(case_id)
        return super().list_chunks(case_id, document_id)

    def list_candidate_facts(self, case_id: UUID, document_id: UUID | None = None) -> list[CandidateFactualProposition]:
        self._load(case_id)
        return super().list_candidate_facts(case_id, document_id)

    def list_fact_evidence_links(self, case_id: UUID, proposition_id: UUID | None = None) -> list[FactEvidenceLink]:
        self._load(case_id)
        return super().list_fact_evidence_links(case_id, proposition_id)

    def save_chunks(self, chunks: list[EvidenceChunk]) -> None:
        with self.database.transaction():
            super().save_chunks(chunks)

    def _write(self, kind: str, value, record_id) -> None:
        with self.database.transaction():
            self.database.execute("""
                INSERT INTO evidence_records (record_type, record_id, case_id, payload) VALUES (?, ?, ?, ?)
                ON CONFLICT (record_type, record_id) DO UPDATE SET payload = excluded.payload
            """, (kind, str(record_id), str(value.case_id), value.model_dump_json()))

    def delete_document(self, case_id: UUID, document_id: UUID) -> bool:
        self._load(case_id)
        with self.database.transaction():
            for kind, key in self._records_of(case_id, document_id):
                self.database.execute("DELETE FROM evidence_records WHERE record_type = ? AND record_id = ? AND case_id = ?", (kind, str(key), str(case_id)))
        return super().delete_document(case_id, document_id)
