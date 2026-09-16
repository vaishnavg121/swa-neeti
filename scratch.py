import os
from pathlib import Path

path = "apps/api/app/legal/reasoning_graph.py"
content = Path(path).read_text(encoding="utf-8")
content = content.replace("fact_nodes[str(fact.candidate_id)] = node(ReasoningNodeType.CASE_FACT, fact.candidate_id", "fact_nodes[str(fact.proposition_id)] = node(ReasoningNodeType.CASE_FACT, fact.proposition_id")
Path(path).write_text(content, encoding="utf-8")
