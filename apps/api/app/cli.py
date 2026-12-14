import argparse
import asyncio
import json
from datetime import date
from pathlib import Path
from uuid import UUID

from app.legal.acquisition import LocalFileAdapter
from app.legal.embeddings import DeterministicEmbeddingProvider, NvidiaEmbeddingProvider, BGEM3EmbeddingProvider
from app.core.config import get_settings
from app.legal.extractors import PdfTextExtractor, PlainTextExtractor
from app.legal.parsers import IndianStatuteTextParser
from app.legal.registry import INDIA_CODE, INITIAL_DOCUMENTS, LEGISLATIVE_DEPARTMENT
from app.legal.repositories import SqliteLegalCorpusRepository
from app.legal.services import LegalIngestionService, ProvenanceService
from app.legal.retrieval import LegalRetrievalService, LegalSearchQuery
from app.legal.evaluation import EvaluationCase, evaluate
from app.legal.validation import validate_parsed_nodes
from app.legal.case_law import CaseLawSearchQuery, SUPREME_COURT_OF_INDIA
from app.legal.case_registry import INITIAL_JUDGMENTS, registry_artifact_path
from app.legal.case_repositories import SqliteCaseLawRepository
from app.legal.case_retrieval import CaseLawRetrievalService
from app.legal.case_services import JudgmentIngestionService
from app.legal.case_evaluation import CaseLawEvaluationCase, evaluate_case_law
from app.legal.evidence import EvidenceSearchQuery, EvidenceType, DocumentUploadRequest
from app.legal.evidence_repositories import SqliteEvidenceRepository
from app.legal.evidence_services import DocumentIngestionService, EvidenceRetrievalService
from app.legal.reasoning_evaluation import run_m8_evaluation


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="python -m app.cli legal")
    root.add_argument("legal", choices=["legal"])
    root.add_argument("command", choices=["ingest", "list-documents", "inspect-document", "inspect-section", "validate-corpus", "corpus-stats", "search", "inspect-ranking", "embed-missing", "embedding-stats", "verify-embedding-space", "evaluate", "case-law-ingest", "case-law-stats", "case-law-search", "case-law-embed-missing", "case-law-evaluate", "evidence-upload", "evidence-list", "evidence-search", "evidence-extract-facts", "evidence-link-fact", "evidence-stats", "reasoning-graph-evaluate"])
    root.add_argument("--query-text", default=None)
    root.add_argument("--database", default="../../data/legal/corpus-v1.sqlite3")
    root.add_argument("--document", choices=sorted(INITIAL_DOCUMENTS))
    root.add_argument("--file")
    root.add_argument("--source-url")
    root.add_argument("--effective-from")
    root.add_argument("--version-label", default="local official artifact")
    root.add_argument("--section")
    root.add_argument("--case-id")
    root.add_argument("--evidence-doc")
    root.add_argument("--embed", action="store_true")
    root.add_argument("--profile", choices=["deterministic", "nvidia", "bge-m3"], default="deterministic")
    root.add_argument("--evidence-type", choices=[e.value for e in EvidenceType], default=None)
    root.add_argument("--fixture", choices=["original", "expanded"], default="original")
    return root


async def run(args: argparse.Namespace) -> int:
    repository = SqliteLegalCorpusRepository(Path(args.database)); command = args.command
    if command == "reasoning-graph-evaluate":
        metrics = run_m8_evaluation(); print(json.dumps(metrics, indent=2)); return 0 if metrics["cases_passed"] == metrics["cases_total"] else 1
    if command.startswith("evidence-"):
        evidence_repository = SqliteEvidenceRepository(Path(args.database))
        if args.profile == "nvidia":
            evidence_provider = NvidiaEmbeddingProvider(get_settings())
        elif args.profile == "bge-m3":
            evidence_provider = BGEM3EmbeddingProvider()
        else:
            evidence_provider = DeterministicEmbeddingProvider()
        evidence_ingestion = DocumentIngestionService(evidence_repository, embedding_provider=evidence_provider)
        evidence_retrieval = EvidenceRetrievalService(evidence_repository, embedding_provider=evidence_provider)

        if command == "evidence-upload":
            if not args.file or not args.case_id:
                raise SystemExit("evidence-upload requires --file and --case-id")
            import base64
            content = Path(args.file).read_bytes()
            request = DocumentUploadRequest(
                case_id=UUID(args.case_id),
                file_content=content,
                original_filename=Path(args.file).name,
                media_type="application/pdf" if args.file.endswith(".pdf") else "text/plain",
            )
            result = await evidence_ingestion.upload_document(request)
            print(result.model_dump_json(indent=2))
            return 0
        if command == "evidence-list":
            if not args.case_id:
                raise SystemExit("evidence-list requires --case-id")
            docs = evidence_repository.list_documents(UUID(args.case_id))
            for doc in docs:
                print(f"{doc.document_id}\t{doc.display_name}\t{doc.extraction_status.value}\t{doc.inspection_status.value}")
            return 0
        if command == "evidence-search":
            if not args.query_text or not args.case_id:
                raise SystemExit("evidence-search requires --query-text and --case-id")
            packet = await evidence_retrieval.search(EvidenceSearchQuery(
                query_text=args.query_text,
                case_id=UUID(args.case_id),
                limit=10,
            ))
            print(packet.model_dump_json(indent=2))
            return 0
        if command == "evidence-extract-facts":
            if not args.case_id or not args.evidence_doc:
                raise SystemExit("evidence-extract-facts requires --case-id and --evidence-doc")
            facts = await evidence_ingestion.extract_candidate_facts(UUID(args.case_id), UUID(args.evidence_doc))
            print(json.dumps([f.model_dump(mode="json") for f in facts], indent=2))
            return 0
        if command == "evidence-link-fact":
            if not args.case_id or not args.fact_id or not args.chunk_ids:
                raise SystemExit("evidence-link-fact requires --case-id, --fact-id, --chunk-ids")
            link = evidence_ingestion.link_fact_to_evidence(
                case_id=UUID(args.case_id),
                fact_id=UUID(args.fact_id),
                chunk_ids=[UUID(cid) for cid in args.chunk_ids.split(",")],
                relation="supports",
            )
            print(link.model_dump_json(indent=2))
            return 0
        if command == "evidence-stats":
            print(evidence_repository.stats())
            return 0

    if command.startswith("case-law-"):
        case_repository = SqliteCaseLawRepository(Path(args.database))
        if command == "case-law-ingest":
            service = JudgmentIngestionService(case_repository, legal_repository=repository)
            failures = 0
            for entry in INITIAL_JUDGMENTS:
                path = registry_artifact_path(entry)
                if not path.exists():
                    print({"artifact": entry.artifact_name, "outcome": "missing"}); failures += 1; continue
                try:
                    result = await service.ingest_official_pdf(entry.judgment, SUPREME_COURT_OF_INDIA, path)
                    print(result.model_dump(mode="json"))
                except Exception as exc:
                    print({"artifact": entry.artifact_name, "outcome": "failed", "error_type": type(exc).__name__, "error": str(exc)}); failures += 1
            print(case_repository.stats()); return 1 if failures else 0
        if command == "case-law-stats": print(case_repository.stats()); return 0
        if args.profile == "nvidia": case_provider = NvidiaEmbeddingProvider(get_settings())
        elif args.profile == "bge-m3": case_provider = BGEM3EmbeddingProvider()
        else: case_provider = DeterministicEmbeddingProvider()
        case_retrieval = CaseLawRetrievalService(case_repository, case_provider)
        if command == "case-law-embed-missing": print({"embedded": await case_retrieval.embed_missing()}); return 0
        if command == "case-law-evaluate":
            fixture = Path(__file__).resolve().parent / "tests" / "fixtures" / "case_law_eval.json"
            metrics = await evaluate_case_law(case_retrieval, [CaseLawEvaluationCase(**item) for item in json.loads(fixture.read_text())])
            print(json.dumps(metrics, indent=2)); return 0
        if not args.query_text: raise SystemExit("case-law-search requires --query-text")
        packet = await case_retrieval.search(CaseLawSearchQuery(query_text=args.query_text, current_case_jurisdiction="India"))
        print(packet.model_dump_json(indent=2)); return 0
    if command == "ingest":
        if not args.document or not args.file: raise SystemExit("ingest requires --document and --file")
        path, document = Path(args.file), INITIAL_DOCUMENTS[args.document]
        extractor = PdfTextExtractor() if path.suffix.lower() == ".pdf" else PlainTextExtractor()
        source = LEGISLATIVE_DEPARTMENT if document.source_id == LEGISLATIVE_DEPARTMENT.source_id else INDIA_CODE
        embed_provider = None
        if args.embed:
            if args.profile == "nvidia":
                embed_provider = NvidiaEmbeddingProvider(get_settings())
            elif args.profile == "bge-m3":
                embed_provider = BGEM3EmbeddingProvider()
            else:
                embed_provider = DeterministicEmbeddingProvider()
        run = await LegalIngestionService(repository, IndianStatuteTextParser()).ingest(document, source, LocalFileAdapter(path, args.source_url or document.canonical_url, "application/pdf" if path.suffix.lower() == ".pdf" else "text/plain"), extractor, version_label=args.version_label, effective_from=date.fromisoformat(args.effective_from) if args.effective_from else None, embed=args.embed, embedding_provider=embed_provider, raw_storage_dir=Path("data/legal/raw_sources"))
        print(run.model_dump_json(indent=2)); return 0 if run.outcome.value != "failed" else 1
    if command in {"search", "inspect-ranking", "embed-missing", "embedding-stats", "verify-embedding-space"}:
        if args.profile == "nvidia":
            provider = NvidiaEmbeddingProvider(get_settings())
        elif args.profile == "bge-m3":
            provider = BGEM3EmbeddingProvider()
        else:
            provider = DeterministicEmbeddingProvider()
        retrieval = LegalRetrievalService(repository, provider)
    if command in {"search", "inspect-ranking"}:
        if not args.query_text: raise SystemExit("search requires --query-text")
        packet = await retrieval.search(LegalSearchQuery(query_text=args.query_text, document_ids=[args.document] if args.document else [], relevant_date=date.fromisoformat(args.effective_from) if args.effective_from else None))
        if command == "inspect-ranking": print(packet.model_dump_json(indent=2))
        elif not packet.results: print("No sufficiently relevant legal authority found in the current corpus.")
        else:
            for result in packet.results: print(f"{result.rank}. {result.citation_label}\n   {result.legal_path} | score={result.relevance_features.get('rrf', 0):.4f} | {result.temporal_status.value}\n   {result.source_url}")
        return 0
    if command == "embed-missing": print({"embedded": await retrieval.embed_missing()}); return 0
    if command in {"embedding-stats", "verify-embedding-space"}:
        chunks = repository.list_chunks(); profile = provider.profile_id; records = [item.embeddings[profile] for item in chunks if profile in item.embeddings]
        payload = {"profile": profile, "provider": provider.provider, "model": provider.model, "embedded_chunks": len(records), "unembedded_chunks": len(chunks)-len(records), "coverage_percent": round(100*len(records)/max(len(chunks),1),2), "dimensions": sorted({record.space.dimension for record in records}), "identity_valid": all(record.space.profile_id == profile and len(record.vector) == record.space.dimension for record in records)}
        print(payload); return 0 if command == "embedding-stats" or payload["identity_valid"] else 1
    if command == "evaluate":
        if args.profile == "nvidia":
            provider = NvidiaEmbeddingProvider(get_settings())
        elif args.profile == "bge-m3":
            provider = BGEM3EmbeddingProvider()
        else:
            provider = DeterministicEmbeddingProvider()
        retrieval = LegalRetrievalService(repository, provider)
        name = "retrieval_eval_expanded.json" if args.fixture == "expanded" else "retrieval_eval.json"
        fixture = Path(__file__).resolve().parent / "tests" / "fixtures" / name
        metrics = await evaluate(retrieval, [EvaluationCase(**item) for item in json.loads(fixture.read_text())]); print(metrics); return 0
    if command == "list-documents": print("\n".join(f"{item.document_id}\t{item.title}" for item in repository.documents.values()))
    elif command == "inspect-document":
        item = repository.documents.get(args.document or ""); print(item.model_dump_json(indent=2) if item else "not found")
    elif command == "inspect-section":
        candidates = [node for node in repository.nodes.values() if node.legal_path == f"{args.document}/section-{args.section}" or node.legal_path == f"{args.document}/article-{args.section}"]
        item = max(candidates, key=lambda node: repository.versions[node.document_version_id].ingested_at) if candidates else None; print(item.model_dump_json(indent=2) if item else "not found")
    elif command == "validate-corpus":
        failures = validate_parsed_nodes(list(repository.nodes.values())); print("valid" if not failures else "\n".join(f"{item.code}: {item.message}" for item in failures)); return 0 if not failures else 1
    else: print(repository.stats())
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(run(parser().parse_args())))
