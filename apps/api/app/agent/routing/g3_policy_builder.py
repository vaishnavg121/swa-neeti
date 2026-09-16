import json
import os
from typing import Dict
from .models import ModelRole, RoleModelPolicy
from .policy import RoutingPolicyConfig, RoleSafetyVeto

def load_g3_policy(manifest_path: str = "role_model_selection_g2.json") -> RoutingPolicyConfig:
    with open(manifest_path, 'r') as f:
        data = json.load(f)
        
    policies = {}
    vetoes = []
    
    # Ensure vetoes are captured explicitly based on the G2 findings
    vetoes.append(RoleSafetyVeto(
        role=ModelRole.LEGAL_PROPOSITION_EXTRACTION,
        profile_id="qwen3_235b_instruct",
        reason="Fabricated 1 source span",
        benchmark_version="v1.0.0",
        severity="HIGH"
    ))
    
    vetoes.append(RoleSafetyVeto(
        role=ModelRole.PRELIMINARY_SYNTHESIS,
        profile_id="nemotron_3_ultra",
        reason="Overstated UNCERTAIN to SUPPORTED",
        benchmark_version="v1.0.0",
        severity="HIGH"
    ))

    for role_name, selection in data.items():
        role = ModelRole[role_name]
        primary = selection["profile_id"]
        fallback = selection.get("fallback_profile_id")
        
        fallbacks = [fallback] if fallback else []
            
        policies[role] = RoleModelPolicy(
            role=role,
            primary_profile_id=primary,
            fallback_profile_ids=fallbacks
        )
        
    return RoutingPolicyConfig(
        version="routing_policy_g3_v1",
        policies=policies,
        vetoes=vetoes
    )
