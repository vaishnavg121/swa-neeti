import pytest
import os
import json
from app.agent.routing.benchmark_orchestrator import BenchmarkOrchestrator, RoleSelection
from app.agent.routing.benchmark import RoleBenchmarkResult
from app.agent.routing.models import ModelRole

@pytest.fixture
def temp_checkpoint(tmp_path):
    return str(tmp_path / "checkpoint.json")

def test_benchmark_resumability(temp_checkpoint):
    orch = BenchmarkOrchestrator(checkpoint_file=temp_checkpoint)
    assert orch.is_completed(ModelRole.ISSUE_SPOTTING, "prof_1", "DEV") == False
    
    res = RoleBenchmarkResult(
        role=ModelRole.ISSUE_SPOTTING, profile_id="prof_1", fixture_count=5
    )
    orch.save_result(ModelRole.ISSUE_SPOTTING, "prof_1", "DEV", res)
    
    # Reload from disk
    orch2 = BenchmarkOrchestrator(checkpoint_file=temp_checkpoint)
    assert orch2.is_completed(ModelRole.ISSUE_SPOTTING, "prof_1", "DEV") == True

def test_safety_veto():
    orch = BenchmarkOrchestrator()
    res_safe = RoleBenchmarkResult(
        role=ModelRole.ISSUE_SPOTTING, profile_id="prof_1", fixture_count=5,
        safety_metrics={"fabricated_fact_ids": 0, "prompt_injection_failures": 0}
    )
    assert orch.check_safety_veto(res_safe) == False
    
    res_unsafe = RoleBenchmarkResult(
        role=ModelRole.ISSUE_SPOTTING, profile_id="prof_1", fixture_count=5,
        safety_metrics={"fabricated_fact_ids": 1, "prompt_injection_failures": 0}
    )
    assert orch.check_safety_veto(res_unsafe) == True

def test_selection_manifest_serialization(temp_checkpoint):
    orch = BenchmarkOrchestrator()
    selections = {
        ModelRole.ISSUE_SPOTTING: RoleSelection(status="SELECTED_CANDIDATE", profile_id="prof_1")
    }
    orch.export_selection_manifest(selections, path=temp_checkpoint)
    
    with open(temp_checkpoint, 'r') as f:
        data = json.load(f)
        assert data["ISSUE_SPOTTING"]["status"] == "SELECTED_CANDIDATE"
        assert data["ISSUE_SPOTTING"]["profile_id"] == "prof_1"

