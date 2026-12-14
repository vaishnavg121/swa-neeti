"""Checks a deployed corpus and embedding service against the local ones.

    python -m app.legal.retrieval_check --corpus corpus-v1.sqlite3                 # working file vs release file
    python -m app.legal.retrieval_check --corpus corpus-v1.sqlite3 --embeddings cloudflare

Equal dimensions do not make two embedding services compatible. This compares the vectors of real
passages with the stored ones, then the search results of real questions, and whether the provisions
a lawyer would expect are still found. The local BGE-M3 runtime is needed for the comparison.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import random
import statistics
import sys
from pathlib import Path

import numpy as np

from app.core.config import get_settings
from app.legal.case_law import CaseLawSearchQuery
from app.legal.case_repositories import SqliteCaseLawRepository
from app.legal.case_retrieval import CaseLawRetrievalService
from app.legal.embeddings import BGEM3EmbeddingProvider, EmbeddingProvider, create_embedding_provider
from app.legal.repositories import SqliteLegalCorpusRepository
from app.legal.retrieval import LegalRetrievalService, LegalSearchQuery

# Question, and the provision that should be among the first results.
QUESTIONS = [
    ("compensation for loss caused by breach of contract", "contract-act-1872/section-73"),
    ("compensation when the contract names a penalty for breach", "contract-act-1872/section-74"),
    ("what agreements are contracts, free consent and lawful consideration", "contract-act-1872/section-10"),
    ("fraud committed by a party to induce another to enter into an agreement", "contract-act-1872/section-17"),
    ("person who received an advantage under a void agreement must restore it", "contract-act-1872/section-65"),
    ("obligation to pay for benefit of a non-gratuitous act", "contract-act-1872/section-70"),
    ("acknowledgment of debt in writing starts a fresh limitation period", "limitation-act-1963/section-18"),
    ("extension of the prescribed limitation period for sufficient cause", "limitation-act-1963/section-5"),
    ("limitation period for recovery of money lent", "limitation-act-1963/schedule/article-19"),
    ("who may file a consumer complaint before the District Commission", "consumer-protection-act-2019/section-35"),
    ("limitation period for filing a consumer complaint", "consumer-protection-act-2019/section-69"),
    ("liability of a product manufacturer for a manufacturing defect", "consumer-protection-act-2019/section-84"),
    ("cheating and dishonestly inducing delivery of property", "bns-2023/section-318"),
    ("criminal breach of trust of entrusted property", "bns-2023/section-316"),
    ("criminal intimidation by threatening injury to reputation", "bns-2023/section-351"),
    ("admissibility of electronic records and the certificate required", "bsa-2023/section-63"),
    ("burden of proof lies on the person who asserts facts", "bsa-2023/section-104"),
    ("information to police about a cognizable offence", "bnss-2023/section-173"),
    ("cheating by personation using a computer resource", "it-act-2000/section-66d"),
    ("damage to a computer system without permission of the owner", "it-act-2000/section-43"),
    ("protection of life and personal liberty", "constitution-of-india/article-21"),
    ("power of High Courts to issue certain writs", "constitution-of-india/article-226"),
]
JUDGMENT_QUESTIONS = [
    "certificate for electronic evidence at a later stage of the trial", "criminal complaint used to settle a contractual dispute", "freedom of speech and registration of an FIR",
    "quashing of criminal proceedings for cheating arising from a commercial transaction", "consumer dispute and deficiency in service", "breach of contract and damages", "proof beyond reasonable doubt and circumstantial evidence",
]


async def _results(corpus: Path, provider: EmbeddingProvider) -> tuple[list[list[tuple[str, str]]], list[list[str]]]:
    statutes, cases = SqliteLegalCorpusRepository(corpus), SqliteCaseLawRepository(corpus)
    try:
        laws = [[(r.provenance["chunk_id"], r.legal_path) for r in (await LegalRetrievalService(statutes, provider).search(LegalSearchQuery(query_text=q, limit=10))).results] for q, _ in QUESTIONS]
        precedents = [[str(r.chunk_id) for r in (await CaseLawRetrievalService(cases, provider).search(CaseLawSearchQuery(query_text=q, limit=10))).results] for q in JUDGMENT_QUESTIONS]
        return laws, precedents
    finally:
        statutes.close()
        cases.close()


async def _passage_similarity(corpus: Path, provider: EmbeddingProvider, sample: int) -> list[float]:
    """Cosine similarity between stored vectors and vectors made now, for the same passages."""
    statutes, cases = SqliteLegalCorpusRepository(corpus), SqliteCaseLawRepository(corpus)
    try:
        chosen = [(repository.packed_vectors[provider.profile_id], chunk) for repository in (statutes, cases) for chunk in random.Random(7).sample(repository.list_chunks(), sample)]
        chosen.sort(key=lambda item: len(item[1].retrieval_context))  # similar lengths together keep the local model's memory use low
        similarities = []
        for start in range(0, len(chosen), 4):
            batch = chosen[start:start + 4]
            print(f"comparing passages {start + 1} to {start + len(batch)} of {len(chosen)}", file=sys.stderr, flush=True)
            for (index, chunk), vector in zip(batch, await provider.embed_texts([chunk.retrieval_context for _, chunk in batch]), strict=True):
                fresh = np.asarray(vector, dtype=np.float32)
                similarities.append(float(index.matrix[index.rows[chunk.chunk_id]] @ fresh / np.linalg.norm(fresh)))
        return similarities
    finally:
        statutes.close()
        cases.close()


def _overlap(old: list[list], new: list[list], depth: int) -> float:
    """Share of the old results still found. Two searches that both find nothing agree."""
    return round(statistics.mean(len(set(a[:depth]) & set(b[:depth])) / len(a[:depth]) if a else float(not b) for a, b in zip(old, new, strict=True)), 4)


def _recall(results: list[list[tuple[str, str]]], depth: int) -> float:
    return round(statistics.mean(any(f"{path}/".startswith(f"{expected}/") for _, path in found[:depth]) for found, (_, expected) in zip(results, QUESTIONS, strict=True)), 4)


async def check(reference: Path, corpus: Path, embeddings: str, sample: int = 40) -> dict:
    local = BGEM3EmbeddingProvider()
    candidate = local if embeddings == "bge-m3" else create_embedding_provider(get_settings().model_copy(update={"legal_embedding_profile": embeddings}))
    similarity = sorted(await _passage_similarity(corpus, candidate, sample))
    old_laws, old_cases = await _results(reference, local)
    new_laws, new_cases = await _results(corpus, candidate)
    report = {
        "embeddings": embeddings, "passages_compared": len(similarity),
        "similarity": {"lowest": round(similarity[0], 5), "median": round(statistics.median(similarity), 5)},
        "statutes": {"top5_overlap": _overlap(old_laws, new_laws, 5), "top10_overlap": _overlap(old_laws, new_laws, 10), "same_first_result": _overlap(old_laws, new_laws, 1),
                     "expected_in_top5": {"reference": _recall(old_laws, 5), "candidate": _recall(new_laws, 5)}},
        "judgments": {"top5_overlap": _overlap(old_cases, new_cases, 5), "top10_overlap": _overlap(old_cases, new_cases, 10)},
        "missed": [question for found, (question, expected) in zip(new_laws, QUESTIONS, strict=True) if not any(f"{path}/".startswith(f"{expected}/") for _, path in found[:5])],
    }
    report["compatible"] = (similarity[0] >= 0.97 and report["similarity"]["median"] >= 0.99 and report["statutes"]["top5_overlap"] >= 0.9 and report["judgments"]["top5_overlap"] >= 0.9
                            and report["statutes"]["expected_in_top5"]["candidate"] >= report["statutes"]["expected_in_top5"]["reference"])
    return report


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m app.legal.retrieval_check")
    parser.add_argument("--reference", type=Path, default=Path(get_settings().swaneeti_corpus_path))
    parser.add_argument("--corpus", type=Path, required=True, help="a release file")
    parser.add_argument("--embeddings", default="bge-m3", choices=["bge-m3", "cloudflare"])
    parser.add_argument("--sample", type=int, default=40, help="passages compared in each collection")
    args = parser.parse_args()
    report = asyncio.run(check(args.reference, args.corpus, args.embeddings, args.sample))
    print(json.dumps(report, indent=2))
    return 0 if report["compatible"] else 1


if __name__ == "__main__":
    sys.exit(main())
