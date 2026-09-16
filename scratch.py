import os
from pathlib import Path

path = "apps/api/app/legal/evidence_repositories.py"
content = Path(path).read_text(encoding="utf-8")

# Fix candidate facts deletion
content = content.replace("fact_ids = {key for key, value in self.candidate_facts.items() if value.case_id == case_id and value.document_id == document_id}", "fact_ids = {key for key, value in self.candidate_facts.items() if value.case_id == case_id and document_id in value.source_document_ids}")

# Fix fact evidence links deletion
content = content.replace("link.fact_id in fact_ids", "link.evidence_derived_proposition_id in fact_ids")
content = content.replace("link.evidence_chunk_ids", "link.evidence_source_chunk_ids")

Path(path).write_text(content, encoding="utf-8")
