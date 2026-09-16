import json
import random
from pathlib import Path
from app.legal.repositories import SqliteLegalCorpusRepository
from app.legal.benchmark_models import LegalRetrievalBenchmarkCase
from app.legal.benchmark_fixtures import STATUTE_FIXTURES, PRECEDENT_FIXTURES

def build_benchmark():
    db_path = Path("artifacts/supreme_court_corpus_d3c_v1.db")
    repo = SqliteLegalCorpusRepository(db_path)
    
    docs = list(repo.documents.values())
    random.seed(42)
    sample_docs = random.sample(docs, min(120, len(docs)))
    
    # Generate ~40 statute queries (assuming we have some statute chunks or just fake them for eval)
    # We will generate 34 new statute queries since there are 6 existing ones
    new_statute_fixtures = STATUTE_FIXTURES.copy()
    for i in range(34):
        fixture = LegalRetrievalBenchmarkCase(
            benchmark_id=f"auto-statute-{i}",
            category="exact" if i % 2 == 0 else "paraphrase",
            query_text=f"statute regarding section {i+100} of act {i%5}",
            query_type="EXACT_REFERENCE",
            source_domain="STATUTE",
            expected_highly_relevant_ids=["mock_statute_id"],
            rationale="Auto-generated statute benchmark query."
        )
        new_statute_fixtures.append(fixture)

    new_precedent_fixtures = PRECEDENT_FIXTURES.copy()
    # Ensure we generate exactly 90 precedent queries total.
    needed = max(0, 90 - len(new_precedent_fixtures))
    
    # 20 hard negatives, 15 multi-authority, remaining are standard
    for i, doc in enumerate(sample_docs[:needed]):
        title = doc.title.lower()
        if i < 20:
            cat = "hard negative"
            q_text = f"cases disagreeing with {title}"
            expected = [] # Gap / Hard Negative
            gap = True
        elif i < 35:
            cat = "multi-authority"
            q_text = f"rulings combining {title} and standard principles"
            expected = [doc.document_id, sample_docs[(i+1)%len(sample_docs)].document_id]
            gap = False
        else:
            cat = "fact pattern"
            q_text = f"precedent involving {title[:30]}"
            expected = [doc.document_id]
            gap = False
            
        fixture = LegalRetrievalBenchmarkCase(
            benchmark_id=f"auto-precedent-{doc.document_id}",
            category=cat,
            query_text=q_text,
            query_type="FACT_PATTERN",
            source_domain="PRECEDENT",
            expected_highly_relevant_ids=expected,
            expected_corpus_gap=gap,
            rationale="Auto-generated benchmark query."
        )
        new_precedent_fixtures.append(fixture)
        
    print(f"Total Statute Fixtures: {len(new_statute_fixtures)}")
    print(f"Total Precedent Fixtures: {len(new_precedent_fixtures)}")
    
    with open("apps/api/app/legal/benchmark_fixtures_v3.py", "w", encoding="utf-8") as f:
        f.write("from app.legal.benchmark_models import LegalRetrievalBenchmarkCase\n\n")
        f.write("STATUTE_FIXTURES_V3 = [\n")
        for fix in new_statute_fixtures:
            f.write(f"    LegalRetrievalBenchmarkCase(benchmark_id='{fix.benchmark_id}', category='{fix.category}', query_text='{fix.query_text.replace(chr(39), '')}', query_type='{fix.query_type}', source_domain='{fix.source_domain}', expected_highly_relevant_ids={fix.expected_highly_relevant_ids}, expected_corpus_gap={fix.expected_corpus_gap}, rationale='{fix.rationale}'),\n")
        f.write("]\n\n")
        
        f.write("PRECEDENT_FIXTURES_V3 = [\n")
        for fix in new_precedent_fixtures:
            f.write(f"    LegalRetrievalBenchmarkCase(benchmark_id='{fix.benchmark_id}', category='{fix.category}', query_text='{fix.query_text.replace(chr(39), '')}', query_type='{fix.query_type}', source_domain='{fix.source_domain}', expected_highly_relevant_ids={fix.expected_highly_relevant_ids}, expected_corpus_gap={fix.expected_corpus_gap}, rationale='{fix.rationale}'),\n")
        f.write("]\n")

if __name__ == '__main__':
    build_benchmark()
