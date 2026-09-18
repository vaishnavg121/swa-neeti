import sqlite3
import json

conn = sqlite3.connect('e2e_data/cases/cases_v2.sqlite3')
cursor = conn.cursor()
cursor.execute("SELECT derived_factual_state FROM analysis_runs ORDER BY created_at DESC LIMIT 1")
row = cursor.fetchone()
if row and row[0]:
    state = json.loads(row[0])
    print(json.dumps(state.get("manifest", {}), indent=2))
