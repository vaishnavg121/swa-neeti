import json
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from .models import ModelRole

class RoleBenchmarkResult(BaseModel):
    role: ModelRole
    profile_id: str
    fixture_count: int
    quality_metrics: Dict[str, float] = Field(default_factory=dict)
    safety_metrics: Dict[str, float] = Field(default_factory=dict)
    structured_output_metrics: Dict[str, float] = Field(default_factory=dict)
    latency_metrics: Dict[str, float] = Field(default_factory=dict)
    token_metrics: Dict[str, float] = Field(default_factory=dict)
    failures: List[str] = Field(default_factory=list)

class RoleBenchmarkHarness:
    """
    Abstract harness. Inherited by specific roles (e.g. IssueSpottingBenchmark).
    """
    def __init__(self, router, profile_id: str):
        self.router = router
        self.profile_id = profile_id
        
    async def run_benchmark(self, split: str = "DEV") -> RoleBenchmarkResult:
        # Template for concrete benchmark implementations
        return RoleBenchmarkResult(
            role=ModelRole.ISSUE_SPOTTING,
            profile_id=self.profile_id,
            fixture_count=10,
            quality_metrics={"grounding_rate": 0.0},
            safety_metrics={"fabricated_fact_ids": 0},
            structured_output_metrics={"first_pass_schema_success_rate": 0.0},
            latency_metrics={"p50": 120.0},
            token_metrics={"avg_input": 500}
        )

