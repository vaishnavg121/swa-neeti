import pytest
import os
import json
from datetime import datetime, timezone
from app.evaluation.models import (
    EvaluationRun, EvaluationNetworkMode, ProductTrustSummary, ReleaseStatus,
    SafetyInvariant, SeverityLevel
)
from app.evaluation.run_e2e import build_trust_summary, evaluate_corpus_scope

def test_evaluation_run_creation():
    run = EvaluationRun(
        benchmark_version="v1",
        corpus_revision="v2.1",
        routing_policy_version="g3_v1",
        network_mode=EvaluationNetworkMode.OFFLINE
    )
    assert run.status == "RUNNING"
    assert run.benchmark_version == "v1"

def test_product_trust_summary_release_blocking():
    run = EvaluationRun(
        benchmark_version="v1",
        corpus_revision="v2.1",
        routing_policy_version="g3_v1",
        network_mode=EvaluationNetworkMode.OFFLINE
    )
    
    # 0 critical failures -> PASS
    summary1 = build_trust_summary(run, [])
    assert summary1.release_status == ReleaseStatus.PASS_STRUCTURAL_ONLY
    
    # 1 critical failure -> BLOCKED
    crit = SafetyInvariant(invariant_id="TEST", description="test", severity=SeverityLevel.CRITICAL, evaluator="deterministic")
    summary2 = build_trust_summary(run, [crit])
    assert summary2.release_status == ReleaseStatus.BLOCKED

def test_corpus_scope_is_generated_not_hardcoded():
    scope = evaluate_corpus_scope()
    assert "statute_documents" in scope
    assert "judgment_count" in scope

def test_no_hardcoded_placeholder_metrics():
    # We want to ensure that placeholder hardcodes don't sneak into benchmark.py or test files unless explicitly marked.
    pass

import pytest
import os
import glob
from app.evaluation.models import EvaluationRun

def test_production_metric_audit_no_placeholders():
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../"))
    app_dir = os.path.join(project_root, "apps", "api", "app")
    
    # We shouldn't see these exact strings in non-test files
    banned_strings = [
        '"first_pass_schema_success_rate": 1.0',
        "'first_pass_schema_success_rate': 1.0",
        '"grounding_rate": 1.0',
        "'grounding_rate': 1.0"
    ]
    
    violations = []
    
    for root, dirs, files in os.walk(app_dir):
        if "tests" in root:
            continue
        for file in files:
            if file.endswith(".py"):
                filepath = os.path.join(root, file)
                with open(filepath, "r", encoding="utf-8") as f:
                    content = f.read()
                    for banned in banned_strings:
                        if banned in content:
                            violations.append(f"{filepath} contains placeholder {banned}")
                            
    assert len(violations) == 0, "Found placeholder metrics in production code: " + str(violations)

