import sqlite3
from collections import Counter
from app.legal.benchmark_fixtures import STATUTE_FIXTURES
from app.legal.benchmark_fixtures_v3 import PRECEDENT_FIXTURES_V3

def check_db():
    conn = sqlite3.connect("artifacts/supreme_court_corpus_d3c_v1.db")
    cur = conn.cursor()
    
    cur.execute("SELECT count(*) FROM legal_records WHERE record_type='document'")
    docs = cur.fetchone()[0]
    
    cur.execute("SELECT count(*) FROM legal_records WHERE record_type='chunk'")
    chunks = cur.fetchone()[0]
    
    # Check embedding coverage
    cur.execute("SELECT payload FROM legal_records WHERE record_type='chunk'")
    import json
    bge_count = 0
    nemotron_count = 0
    
    for (payload,) in cur.fetchall():
        data = json.loads(payload)
        embs = data.get("embeddings", {})
        if "bge-m3-local-v1" in embs:
            bge_count += 1
        if "nvidia-nemotron-3-embed-1b-v1" in embs:
            nemotron_count += 1
            
    print(f"Corpus: {docs} judgments, {chunks} chunks")
    print(f"Embeddings: BGE-M3: {bge_count}/{chunks}, Nemotron: {nemotron_count}/{chunks}")
    
    print(f"Benchmark: {len(STATUTE_FIXTURES)} statute queries, {len(PRECEDENT_FIXTURES_V3)} precedent queries")
    
if __name__ == '__main__':
    check_db()
