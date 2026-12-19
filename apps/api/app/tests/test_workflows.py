"""The GitHub workflows are valid YAML, and the one that keeps the API awake can only do that."""
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")
WORKFLOWS = Path(__file__).resolve().parents[4] / ".github" / "workflows"


@pytest.mark.parametrize("path", sorted(WORKFLOWS.glob("*.yml")), ids=lambda path: path.name)
def test_every_workflow_parses(path):
    workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert workflow["jobs"] and workflow[True]  # YAML reads the key "on" as true


def test_the_keep_awake_workflow_is_small_and_has_no_access():
    text = (WORKFLOWS / "keep-api-awake.yml").read_text(encoding="utf-8")
    workflow = yaml.safe_load(text)
    assert workflow["permissions"] == {} and "secrets." not in text
    assert workflow[True]["schedule"] == [{"cron": "*/10 * * * *"}] and "workflow_dispatch" in workflow[True]
    (job,) = workflow["jobs"].values()
    assert job["timeout-minutes"] == 3 and len(job["steps"]) == 1
    assert job["steps"][0]["run"].endswith("https://swa-neeti-api.onrender.com/health")
