import sqlite3
import json

conn = sqlite3.connect("artifacts/supreme_court_corpus_d3c_v1.db")
cur = conn.cursor()
cur.execute("SELECT payload FROM legal_records WHERE record_type='chunk'")
bge_count = 0
for (payload,) in cur.fetchall():
    embs = json.loads(payload).get("embeddings", {})
    if "bge-m3-local-v1" in embs: bge_count += 1
print(f"BGE count: {bge_count} / 8781")
