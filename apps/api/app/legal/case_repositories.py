from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Protocol
from uuid import UUID

from app.legal.case_law import (
    Court, Judgment, JudgmentChunk, JudgmentParagraph, JudgmentReference,
    JudgmentTreatment, JudgmentVersion, StatuteReference,
    ResolvedStatuteReference, ResolvedJudgmentReference,
)

from app.legal.corpus_release import load_packed_vectors, prepare_schema
from app.legal.vector_index import VectorIndex


class CaseLawRepository(Protocol):
    def save_court(self, court: Court) -> None: ...
    def save_judgment(self, judgment: Judgment) -> None: ...
    def save_version(self, version: JudgmentVersion) -> None: ...
    def save_paragraphs(self, paragraphs: list[JudgmentParagraph]) -> None: ...
    def save_chunks(self, chunks: list[JudgmentChunk]) -> None: ...
    def save_statute_references(self, references: list[StatuteReference]) -> None: ...
    def save_judgment_references(self, references: list[JudgmentReference]) -> None: ...
    def save_treatments(self, treatments: list[JudgmentTreatment]) -> None: ...
    def save_resolved_statute_references(self, references: list[ResolvedStatuteReference]) -> None: ...
    def save_resolved_judgment_references(self, references: list[ResolvedJudgmentReference]) -> None: ...
    def get_version_by_source_hash(self, judgment_id: str, source_hash: str) -> JudgmentVersion | None: ...
    def get_chunk(self, chunk_id: UUID) -> JudgmentChunk | None: ...
    def list_chunks(self) -> list[JudgmentChunk]: ...
    def list_resolved_statute_references(self) -> list[ResolvedStatuteReference]: ...
    def list_resolved_judgment_references(self) -> list[ResolvedJudgmentReference]: ...


class InMemoryCaseLawRepository:
    def __init__(self) -> None:
        self.courts: dict[str, Court] = {}
        self.judgments: dict[str, Judgment] = {}
        self.versions: dict[UUID, JudgmentVersion] = {}
        self.paragraphs: dict[UUID, JudgmentParagraph] = {}
        self.chunks: dict[UUID, JudgmentChunk] = {}
        self.statute_references: dict[UUID, StatuteReference] = {}
        self.judgment_references: dict[UUID, JudgmentReference] = {}
        self.treatments: dict[UUID, JudgmentTreatment] = {}
        self.resolved_statute_references: dict[UUID, ResolvedStatuteReference] = {}
        self.resolved_judgment_references: dict[UUID, ResolvedJudgmentReference] = {}
        # Filled when the corpus is a release file, where vectors are not stored with each chunk.
        self.packed_vectors: dict[str, VectorIndex] = {}

    def save_court(self, court: Court) -> None: self.courts[court.court_id] = court
    def save_judgment(self, judgment: Judgment) -> None: self.judgments[judgment.judgment_id] = judgment
    def save_version(self, version: JudgmentVersion) -> None: self.versions[version.version_id] = version
    def save_paragraphs(self, paragraphs: list[JudgmentParagraph]) -> None: self.paragraphs.update({p.paragraph_id: p for p in paragraphs})
    def save_chunks(self, chunks: list[JudgmentChunk]) -> None: self.chunks.update({c.chunk_id: c for c in chunks})
    def save_statute_references(self, references: list[StatuteReference]) -> None: self.statute_references.update({r.reference_id: r for r in references})
    def save_judgment_references(self, references: list[JudgmentReference]) -> None: self.judgment_references.update({r.reference_id: r for r in references})
    def save_treatments(self, treatments: list[JudgmentTreatment]) -> None: self.treatments.update({r.treatment_id: r for r in treatments})
    def save_resolved_statute_references(self, references: list[ResolvedStatuteReference]) -> None: self.resolved_statute_references.update({r.reference_id: r for r in references})
    def save_resolved_judgment_references(self, references: list[ResolvedJudgmentReference]) -> None: self.resolved_judgment_references.update({r.reference_id: r for r in references})
    def get_version_by_source_hash(self, judgment_id: str, source_hash: str) -> JudgmentVersion | None:
        return next((v for v in self.versions.values() if v.judgment_id == judgment_id and v.source_hash == source_hash), None)
    def get_chunk(self, chunk_id: UUID) -> JudgmentChunk | None: return self.chunks.get(chunk_id)
    def list_chunks(self) -> list[JudgmentChunk]: return list(self.chunks.values())
    def list_resolved_statute_references(self) -> list[ResolvedStatuteReference]: return list(self.resolved_statute_references.values())
    def list_resolved_judgment_references(self) -> list[ResolvedJudgmentReference]: return list(self.resolved_judgment_references.values())
    def stats(self) -> dict[str, int]:
        return {"courts": len(self.courts), "judgments": len(self.judgments), "versions": len(self.versions), "paragraphs": len(self.paragraphs), "chunks": len(self.chunks), "statute_references": len(self.statute_references), "judgment_references": len(self.judgment_references), "treatments": len(self.treatments), "resolved_statute_references": len(self.resolved_statute_references), "resolved_judgment_references": len(self.resolved_judgment_references), "embeddings": sum(len(c.embeddings) for c in self.chunks.values()) + sum(len(index.keys) for index in self.packed_vectors.values())}


CASE_RECORD_SCHEMA = """
CREATE TABLE IF NOT EXISTS case_law_records (
    record_type TEXT NOT NULL,
    record_id TEXT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY(record_type, record_id)
);
CREATE INDEX IF NOT EXISTS ix_case_law_records_type ON case_law_records(record_type);
"""


class SqliteCaseLawRepository(InMemoryCaseLawRepository):
    """SQLite development adapter sharing the configured legal corpus database."""
    def __init__(self, path: Path):
        super().__init__()
        path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(path, check_same_thread=False)
        prepare_schema(self.connection, "case_law_records", CASE_RECORD_SCHEMA)
        self._load()

    def _load(self) -> None:
        models = {
            "court": Court, "judgment": Judgment, "judgment_version": JudgmentVersion,
            "judgment_paragraph": JudgmentParagraph, "judgment_chunk": JudgmentChunk,
            "judgment_statute_ref": StatuteReference, "judgment_reference": JudgmentReference,
            "judgment_treatment": JudgmentTreatment,
            "resolved_statute_ref": ResolvedStatuteReference, "resolved_judgment_ref": ResolvedJudgmentReference,
        }
        for kind, payload in self.connection.execute("SELECT record_type, payload FROM case_law_records"):
            item = models[kind].model_validate_json(payload)
            target = {
                "court": self.courts, "judgment": self.judgments, "judgment_version": self.versions,
                "judgment_paragraph": self.paragraphs, "judgment_chunk": self.chunks,
                "judgment_statute_ref": self.statute_references, "judgment_reference": self.judgment_references,
                "judgment_treatment": self.treatments,
                "resolved_statute_ref": self.resolved_statute_references, "resolved_judgment_ref": self.resolved_judgment_references,
            }[kind]
            key = getattr(item, {"court": "court_id", "judgment": "judgment_id", "judgment_version": "version_id", "judgment_paragraph": "paragraph_id", "judgment_chunk": "chunk_id", "judgment_statute_ref": "reference_id", "judgment_reference": "reference_id", "judgment_treatment": "treatment_id", "resolved_statute_ref": "reference_id", "resolved_judgment_ref": "reference_id"}[kind])
            target[key] = item
        self.packed_vectors = load_packed_vectors(self.connection, "judgments")

    def _write(self, kind: str, value: object, record_id: object) -> None:
        self.connection.execute("INSERT OR REPLACE INTO case_law_records VALUES (?, ?, ?)", (kind, str(record_id), value.model_dump_json()))  # type: ignore[attr-defined]
        self.connection.commit()

    def save_court(self, court: Court) -> None: super().save_court(court); self._write("court", court, court.court_id)
    def save_judgment(self, judgment: Judgment) -> None: super().save_judgment(judgment); self._write("judgment", judgment, judgment.judgment_id)
    def save_version(self, version: JudgmentVersion) -> None: super().save_version(version); self._write("judgment_version", version, version.version_id)
    def save_paragraphs(self, paragraphs: list[JudgmentParagraph]) -> None:
        super().save_paragraphs(paragraphs)
        for item in paragraphs: self._write("judgment_paragraph", item, item.paragraph_id)
    def save_chunks(self, chunks: list[JudgmentChunk]) -> None:
        super().save_chunks(chunks)
        for item in chunks: self._write("judgment_chunk", item, item.chunk_id)
    def save_statute_references(self, references: list[StatuteReference]) -> None:
        super().save_statute_references(references)
        for item in references: self._write("judgment_statute_ref", item, item.reference_id)
    def save_judgment_references(self, references: list[JudgmentReference]) -> None:
        super().save_judgment_references(references)
        for item in references: self._write("judgment_reference", item, item.reference_id)
    def save_treatments(self, treatments: list[JudgmentTreatment]) -> None:
        super().save_treatments(treatments)
        for item in treatments: self._write("judgment_treatment", item, item.treatment_id)
    def save_resolved_statute_references(self, references: list[ResolvedStatuteReference]) -> None:
        super().save_resolved_statute_references(references)
        for item in references: self._write("resolved_statute_ref", item, item.reference_id)
    def save_resolved_judgment_references(self, references: list[ResolvedJudgmentReference]) -> None:
        super().save_resolved_judgment_references(references)
        for item in references: self._write("resolved_judgment_ref", item, item.reference_id)
    def close(self) -> None: self.connection.close()
