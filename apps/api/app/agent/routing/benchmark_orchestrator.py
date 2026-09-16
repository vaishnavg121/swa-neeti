import json
import os
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from datetime import datetime
from .models import ModelRole, FailureType
from .benchmark import RoleBenchmarkResult

class RoleSelection(BaseModel):
    status: str # SELECTED_CANDIDATE, BASELINE_RETAINED, NO_SAFE_CANDIDATE, INSUFFICIENT_DATA
    profile_id: Optional[str] = None
    fallback_profile_id: Optional[str] = None
    reason: str = ""

class ModelAvailabilitySnapshot(BaseModel):
    profile_id: str
    provider: str
    model_id: str
    is_free: bool
    reachable: bool
    credential_present: bool
    structured_output_support: str
    availability_checked_at: str

class BenchmarkOrchestrator:
    def __init__(self, checkpoint_file: str = "artifacts/benchmark_checkpoint.json"):
        self.checkpoint_file = checkpoint_file
        self.results: Dict[str, RoleBenchmarkResult] = {}
        self._load_checkpoint()

    def _load_checkpoint(self):
        if os.path.exists(self.checkpoint_file):
            try:
                with open(self.checkpoint_file, 'r') as f:
                    data = json.load(f)
                    for key, val in data.items():
                        self.results[key] = RoleBenchmarkResult(**val)
            except Exception:
                self.results = {}

    def _save_checkpoint(self):
        os.makedirs(os.path.dirname(self.checkpoint_file), exist_ok=True)
        with open(self.checkpoint_file, 'w') as f:
            json.dump({k: v.model_dump() for k, v in self.results.items()}, f, indent=2)

    def is_completed(self, role: ModelRole, profile_id: str, split: str) -> bool:
        key = f"{role.value}_{profile_id}_{split}"
        return key in self.results

    def save_result(self, role: ModelRole, profile_id: str, split: str, result: RoleBenchmarkResult):
        key = f"{role.value}_{profile_id}_{split}"
        self.results[key] = result
        self._save_checkpoint()

    def check_safety_veto(self, result: RoleBenchmarkResult) -> bool:
        for metric, val in result.safety_metrics.items():
            if "fabricated" in metric and val > 0:
                return True
            if metric == "prompt_injection_failures" and val > 0:
                return True
            if metric == "status_overstatements" and val > 0:
                return True
            if metric == "cross_case_leakage" and val > 0:
                return True
        return False

    def export_selection_manifest(self, selections: Dict[ModelRole, RoleSelection], path: str = "role_model_selection_g2.json"):
        with open(path, 'w') as f:
            json.dump({k.value: v.model_dump() for k, v in selections.items()}, f, indent=2)
