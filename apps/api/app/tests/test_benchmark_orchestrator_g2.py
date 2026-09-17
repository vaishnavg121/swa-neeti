import pytest
import os
import json
from app.agent.routing.benchmark_orchestrator import BenchmarkOrchestrator, RoleSelection
from app.agent.routing.benchmark import RoleBenchmarkResult
from app.agent.routing.models import ModelRole, ModelProfile, StructuredOutputMode, CostClass

@pytest.fixture
def temp_checkpoint(tmp_path):
    return str(tmp_path / "checkpoint.json")

@pytest.fixture
def mock_profiles():
    return {
        "qwen3_235b_instruct": ModelProfile(cost_class=CostClass.FREE, free_endpoint_verified=True, profile_id="qwen3_235b_instruct", provider="openrouter", model_id="qwen", structured_output_mode=StructuredOutputMode.STRICT_SCHEMA),
        "gemini_3_1_pro": ModelProfile(cost_class=CostClass.FREE, free_endpoint_verified=True, profile_id="gemini_3_1_pro", provider="google", model_id="gemini", structured_output_mode=StructuredOutputMode.STRICT_SCHEMA),
        "nemotron_3_ultra": ModelProfile(cost_class=CostClass.FREE, free_endpoint_verified=True, profile_id="nemotron_3_ultra", provider="nvidia", model_id="nemotron", structured_output_mode=StructuredOutputMode.STRICT_SCHEMA),
        "kimi_k2_6": ModelProfile(cost_class=CostClass.FREE, free_endpoint_verified=True, profile_id="kimi_k2_6", provider="moonshot", model_id="kimi", structured_output_mode=StructuredOutputMode.STRICT_SCHEMA)
    }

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

def test_benchmark_orchestrator_manifest_generation(mock_profiles, tmp_path):
    orchestrator = BenchmarkOrchestrator(checkpoint_file=str(tmp_path / "checkpoint.json"))
    
    selections = {
        ModelRole.ISSUE_SPOTTING: RoleSelection(status="SELECTED_CANDIDATE", profile_id="qwen3_235b_instruct", fallback_profile_id="gemini_3_1_pro", reason="Qwen3 achieved 100% schema success..."),
        ModelRole.LEGAL_PROPOSITION_EXTRACTION: RoleSelection(status="BASELINE_RETAINED", profile_id="gemini_3_1_pro", reason="Qwen3 fabricated 1 source span...")
    }
    
    target_file = tmp_path / "test_manifest.json"
    orchestrator.export_selection_manifest(selections, str(target_file))
    
    assert os.path.exists(str(target_file))
    with open(str(target_file)) as f:
        data = json.load(f)
        
    assert data["ISSUE_SPOTTING"]["profile_id"] == "qwen3_235b_instruct"
    assert data["ISSUE_SPOTTING"]["fallback_profile_id"] == "gemini_3_1_pro"
    assert data["LEGAL_PROPOSITION_EXTRACTION"]["status"] == "BASELINE_RETAINED"
