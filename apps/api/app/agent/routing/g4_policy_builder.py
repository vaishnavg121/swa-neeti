import json
import os
from typing import Dict
from .models import ModelRole, RoleModelPolicy
from .policy import RoutingPolicyConfig, RoleSafetyVeto

def load_g4_policy(manifest_path: str = "routing_policy_g4_free_v1.json") -> RoutingPolicyConfig:
    with open(manifest_path, 'r') as f:
        data = json.load(f)
        
    policies = {}
    vetoes = []
    
    # Port over G2 vetoes but ensure we also enforce the new policy constraints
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
        reason="Status overstatement on uncertain requirements",
        benchmark_version="v1.0.0",
        severity="HIGH"
    ))

    version = (data.get("_meta") or {}).get("version", "routing_policy_g4_free_v1")
    for role_name, selection in data.items():
        if role_name.startswith("_"):
            continue
        role = ModelRole[role_name]
        primary = selection["profile_id"]
        fallbacks = list(selection.get("fallback_profile_ids") or ([selection["fallback_profile_id"]] if selection.get("fallback_profile_id") else []))
            
        policies[role] = RoleModelPolicy(
            role=role,
            primary_profile_id=primary,
            fallback_profile_ids=fallbacks
        )
        
    return RoutingPolicyConfig(
        version=version,
        policies=policies,
        vetoes=vetoes
    )
