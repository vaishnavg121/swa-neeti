"""The legal corpus as one small, versioned, read-only file for deployment.

Statutes are read again from their official PDFs (see ``official_text``). Judgments, and the vector of
every passage whose text did not change, come from the previous working corpus.

The working corpus keeps every vector as JSON text inside its record. A release keeps the same
records without vectors, and the vectors in one 16-bit block per collection. It is about a tenth
of the size, loads in a fraction of the memory, and contains nothing but public legal material.

    python -m app.legal.corpus_release statutes --sources data/legal/raw_sources --output working-v1.sqlite3
    python -m app.legal.corpus_release build   --output corpus-v1.sqlite3
    python -m app.legal.corpus_release fetch   # download the file named in the manifest
    python -m app.legal.corpus_release verify  # hash, counts, vectors and source spans
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import lzma
import os
import shutil
import sqlite3
import sys
import urllib.request
from collections import Counter
from datetime import date
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

import numpy as np

from app.legal.vector_index import VectorIndex

MANIFEST = Path(__file__).resolve().parents[2] / "corpus-manifest.json"
VECTOR_SCHEMA = "CREATE TABLE corpus_vectors (collection TEXT NOT NULL, profile TEXT NOT NULL, dimension INTEGER NOT NULL, ids BLOB NOT NULL, vectors BLOB NOT NULL, PRIMARY KEY (collection, profile))"
# Articles listed in the Constitution's contents that have no text of their own, or are left out (see official_text).
ACCEPTED_GAPS = {"constitution-of-india": ("232", "370")}
IN_FORCE_FROM = {"constitution-of-india": date(1950, 1, 26)}
_VECTOR_FIELDS = ("embedding", "embedding_model", "embeddings")
# Everything in the working file that is public. Uploaded evidence also has a table there and must never be copied.
_RECORDS = {"legal_records": ("statutes", "chunk", ("source", "document", "version", "node", "chunk")),
            "case_law_records": ("judgments", "judgment_chunk", None)}


def prepare_schema(connection: sqlite3.Connection, table: str, schema: str) -> None:
    """Create the tables of a new corpus. An existing one is left untouched, byte for byte."""
    if not connection.execute("SELECT 1 FROM sqlite_master WHERE name = ?", (table,)).fetchone():
        connection.executescript(schema)


def load_packed_vectors(connection: sqlite3.Connection, collection: str) -> dict[str, VectorIndex]:
    """Vector blocks of a release file. A working corpus has none and returns an empty result."""
    if not connection.execute("SELECT 1 FROM sqlite_master WHERE name = 'corpus_vectors'").fetchone():
        return {}
    result = {}
    for profile, dimension, ids, vectors in connection.execute("SELECT profile, dimension, ids, vectors FROM corpus_vectors WHERE collection = ?", (collection,)):
        matrix = np.frombuffer(vectors, dtype="<f2").reshape(-1, dimension).astype(np.float32)
        matrix /= np.linalg.norm(matrix, axis=1, keepdims=True)
        result[profile] = VectorIndex([UUID(bytes=ids[i:i + 16]) for i in range(0, len(ids), 16)], matrix)
    return result


def rebuild_statutes(previous: Path, sources: Path, output: Path) -> None:
    """Make a working corpus with statutes read from the official PDFs. Needs the local BGE-M3 runtime.

    Vectors are saved as they are made, so a run that was stopped continues where it ended."""
    from app.legal.acquisition import RawLegalArtifact
    from app.legal.chunking import build_chunks
    from app.legal.embeddings import BGEM3EmbeddingProvider
    from app.legal.models import StoredEmbedding, sha256_text
    from app.legal.official_text import OfficialActParser, OfficialPdfExtractor
    from app.legal.repositories import SqliteLegalCorpusRepository
    from app.legal.validation import validate_parsed_nodes
    model = BGEM3EmbeddingProvider()
    old, new = SqliteLegalCorpusRepository(previous), SqliteLegalCorpusRepository(output)
    reusable = {chunk.retrieval_context: chunk.embeddings[model.profile_id] for repository in (old, new) for chunk in repository.chunks.values() if model.profile_id in chunk.embeddings}
    new.connection.execute("DELETE FROM legal_records")
    files = {_sha256(path): path for path in sources.glob("*.pdf")}
    for source in old.sources.values():
        new.save_source(source)
    chunks = []
    for version in old.versions.values():
        document, path = old.documents[version.document_id], files.get(version.source_hash)
        if path is None:
            raise SystemExit(f"The official PDF of {document.title} is not in {sources}.")
        text = OfficialPdfExtractor().extract(RawLegalArtifact(version.source_url, path, path.read_bytes(), version.source_hash, "application/pdf"))
        version = version.model_copy(update={"version_id": uuid5(NAMESPACE_URL, f"{version.source_url}#{version.source_hash}"), "content_hash": sha256_text(text), "effective_from": version.effective_from or IN_FORCE_FROM.get(version.document_id)})
        parser = OfficialActParser()
        nodes = parser.parse(document, version, text).nodes
        problems = [failure.message for failure in validate_parsed_nodes(nodes)] + [f"Not found: {item}" for item in parser.missing if item.split(".")[0] not in ACCEPTED_GAPS.get(document.document_id, ())]
        if problems:
            raise SystemExit(f"{document.title}: {'; '.join(problems)}")
        new.save_document(document)
        new.save_version(version)
        new.save_nodes(nodes)
        chunks += [chunk.model_copy(update={"chunk_id": uuid5(chunk.node_id, "passage")}) for chunk in build_chunks(document, version, old.sources[document.source_id], nodes)]
        print(f"{document.title}: {sum(node.node_type.value in ('section', 'article') for node in nodes)} sections, {len(nodes)} parts", flush=True)
    for chunk in chunks:
        if chunk.retrieval_context in reusable:
            chunk.embeddings = {model.profile_id: reusable[chunk.retrieval_context]}
    old.close()
    new.save_chunks(chunks)  # in the order of the Acts, which later searches rely on for ties
    del old, reusable
    missing = sorted((chunk for chunk in chunks if not chunk.embeddings), key=lambda chunk: len(chunk.retrieval_context))
    for start in range(0, len(missing), 8):
        batch = missing[start:start + 8]
        vectors = asyncio.run(model.embed_texts([chunk.retrieval_context for chunk in batch]))
        for chunk, vector in zip(batch, vectors, strict=True):
            chunk.embeddings = {model.profile_id: StoredEmbedding(space=model.space(len(vector)), vector=vector)}
            new.connection.execute("UPDATE legal_records SET payload = ? WHERE record_type = 'chunk' AND record_id = ?", (chunk.model_dump_json(), str(chunk.chunk_id)))
        new.connection.commit()
        print(f"embedded {start + len(batch)} of {len(missing)} new passages", flush=True)
    with sqlite3.connect(f"{previous.resolve().as_uri()}?mode=ro", uri=True) as reader:
        rows = reader.execute("SELECT record_type, record_id, payload FROM case_law_records ORDER BY rowid").fetchall()
    reader.close()
    from app.legal.case_repositories import SqliteCaseLawRepository
    cases = SqliteCaseLawRepository(output)
    cases.connection.execute("DELETE FROM case_law_records")
    cases.connection.executemany("INSERT INTO case_law_records VALUES (?, ?, ?)", rows)
    cases.connection.commit()
    cases.close()
    new.close()


def build(source: Path, output: Path, profile: str) -> None:
    output.unlink(missing_ok=True)
    old = sqlite3.connect(f"{source.resolve().as_uri()}?mode=ro", uri=True)
    new = sqlite3.connect(output)
    new.execute(VECTOR_SCHEMA)
    for table, (collection, chunk_type, kinds) in _RECORDS.items():
        new.execute(f"CREATE TABLE {table} (record_type TEXT NOT NULL, record_id TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(record_type, record_id))")  # rows keep their order: ranking breaks ties by it
        ids, vectors = [], []
        for kind, record_id, payload in old.execute(f"SELECT record_type, record_id, payload FROM {table} ORDER BY rowid"):
            if kinds and kind not in kinds:
                continue
            record = json.loads(payload)
            if kind == chunk_type:
                stored = record.get("embeddings", {}).get(profile)
                if not stored:
                    raise SystemExit(f"{kind} {record_id} has no '{profile}' vector. Embed the corpus before building a release.")
                ids.append(UUID(record_id).bytes)
                vectors.append(stored["vector"])
                for field in _VECTOR_FIELDS:
                    record.pop(field, None)
            new.execute(f"INSERT INTO {table} VALUES (?, ?, ?)", (kind, record_id, json.dumps({k: v for k, v in record.items() if v is not None}, ensure_ascii=False, separators=(",", ":"))))
        matrix = np.asarray(vectors, dtype="<f2")
        new.execute("INSERT INTO corpus_vectors VALUES (?, ?, ?, ?, ?)", (collection, profile, matrix.shape[1], b"".join(ids), matrix.tobytes()))
    new.commit()
    new.execute("VACUUM")
    new.close()
    old.close()


def describe(path: Path) -> dict:
    """Counts and sources, read back from the file itself."""
    connection = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    try:
        counts = Counter()
        for table in _RECORDS:
            counts.update(dict(connection.execute(f"SELECT record_type, COUNT(*) FROM {table} GROUP BY record_type")))
        vectors = [{"collection": c, "profile": p, "dimension": d, "count": size // 16} for c, p, d, size in connection.execute("SELECT collection, profile, dimension, LENGTH(ids) FROM corpus_vectors ORDER BY collection")]
        def records(table: str, kind: str) -> list[dict]:
            return [json.loads(row[0]) for row in connection.execute(f"SELECT payload FROM {table} WHERE record_type = ? ORDER BY record_id", (kind,))]
        documents = {item["document_id"]: item for item in records("legal_records", "document")}
        judgments = {item["judgment_id"]: item for item in records("case_law_records", "judgment")}
        sources = [{"title": documents[v["document_id"]]["title"], "version": v["version_label"], "url": v["source_url"], "source_sha256": v["source_hash"]} for v in records("legal_records", "version")]
        sources += [{"title": judgments[v["judgment_id"]]["case_name"], "version": judgments[v["judgment_id"]].get("neutral_citation") or judgments[v["judgment_id"]]["decision_date"], "url": v["source_url"], "source_sha256": v["source_hash"]} for v in records("case_law_records", "judgment_version")]
        return {"counts": dict(sorted(counts.items())), "vectors": vectors, "sources": sorted(sources, key=lambda item: item["title"])}
    finally:
        connection.close()


def _sha256(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def write_manifest(path: Path, archive: Path, version: str, url: str) -> None:
    from app.legal.embeddings import BGEM3EmbeddingProvider as model
    MANIFEST.write_text(json.dumps({
        "version": version, "url": url,
        "archive": {"sha256": _sha256(archive), "bytes": archive.stat().st_size},
        "file": {"sha256": _sha256(path), "bytes": path.stat().st_size},
        "embedding": {"profile": model.profile_id, "model": model.model, "revision": model.revision, "pooling": "first token", "normalised": True, "instruction": None, "stored_as": "16-bit floats"},
        **describe(path),
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def verify(path: Path) -> list[str]:
    """Everything wrong with the file, compared with the manifest. Empty means it is the released corpus."""
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if not path.is_file():
        return [f"{path} does not exist."]
    if _sha256(path) != manifest["file"]["sha256"]:
        return [f"{path.name} is not the released file (its SHA-256 differs from the manifest)."]
    problems = [f"{key} differ from the manifest." for key, value in describe(path).items() if value != manifest[key]]
    from app.legal.case_repositories import SqliteCaseLawRepository
    from app.legal.repositories import SqliteLegalCorpusRepository
    statutes, cases = SqliteLegalCorpusRepository(path), SqliteCaseLawRepository(path)
    try:
        profile = manifest["embedding"]["profile"]
        for name, repository in (("statute", statutes), ("judgment", cases)):
            index = repository.packed_vectors.get(profile)
            if index is None or set(index.rows) != set(repository.chunks) or not np.isfinite(index.matrix).all():
                problems.append(f"{name} vectors do not match the {name} passages.")
        broken = sum(statutes.get_chunk_provenance(chunk_id) is None for chunk_id in statutes.chunks)
        broken += sum(chunk.exact_text not in statutes.nodes[chunk.node_id].exact_text for chunk in statutes.chunks.values() if chunk.node_id in statutes.nodes)
        broken += sum(any(item not in cases.paragraphs for item in chunk.paragraph_ids) for chunk in cases.chunks.values())
        if broken:
            problems.append(f"{broken} passages cannot be traced to their source text.")
    finally:
        statutes.close()
        cases.close()
    return problems


def fetch(destination: Path, opener=urllib.request.urlopen) -> None:
    """Download and unpack the released corpus. An existing correct file is kept."""
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if destination.is_file() and _sha256(destination) == manifest["file"]["sha256"]:
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    archive, unpacked = destination.with_suffix(".download"), destination.with_suffix(".unpacked")
    try:
        with opener(manifest["url"], timeout=120) as response, archive.open("wb") as target:
            shutil.copyfileobj(response, target)
        if _sha256(archive) != manifest["archive"]["sha256"]:
            raise SystemExit("The downloaded corpus does not match the manifest.")
        with lzma.open(archive) as packed, unpacked.open("wb") as target:
            shutil.copyfileobj(packed, target)
        if _sha256(unpacked) != manifest["file"]["sha256"]:
            raise SystemExit("The unpacked corpus does not match the manifest.")
        os.replace(unpacked, destination)
    finally:
        archive.unlink(missing_ok=True)
        unpacked.unlink(missing_ok=True)


def main() -> int:
    from app.core.config import get_settings
    from app.legal.embeddings import BGEM3EmbeddingProvider
    current = Path(get_settings().swaneeti_corpus_path)
    parser = argparse.ArgumentParser(prog="python -m app.legal.corpus_release")
    commands = parser.add_subparsers(dest="command", required=True)
    maker = commands.add_parser("build", help="pack the working corpus and write the manifest")
    maker.add_argument("--source", type=Path, default=current)
    maker.add_argument("--output", type=Path, required=True)
    maker.add_argument("--version", required=True)
    maker.add_argument("--url", required=True, help="where the .xz archive will be published")
    reader = commands.add_parser("statutes", help="read the statutes again from their official PDFs")
    reader.add_argument("--previous", type=Path, default=current)
    reader.add_argument("--sources", type=Path, required=True)
    reader.add_argument("--output", type=Path, required=True)
    for name in ("fetch", "verify"):
        commands.add_parser(name).add_argument("--path", type=Path, default=current)
    args = parser.parse_args()
    if args.command == "statutes":
        rebuild_statutes(args.previous, args.sources, args.output)
        return 0
    if args.command == "build":
        build(args.source, args.output, BGEM3EmbeddingProvider.profile_id)
        archive = args.output.with_name(args.output.name + ".xz")
        with args.output.open("rb") as original, lzma.open(archive, "wb", preset=9) as packed:
            shutil.copyfileobj(original, packed)
        write_manifest(args.output, archive, args.version, args.url)
        args.path = args.output
    if args.command == "fetch":
        fetch(args.path)
    problems = verify(args.path)
    print("\n".join(problems) or f"{args.path.name} is complete and matches the manifest.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
