import json
from typing import Dict, List, Optional
from pydantic import BaseModel, Field
from .models import ModelRole, RoleModelPolicy, ModelProfile

class RoleSafetyVeto(BaseModel):
    role: ModelRole
    profile_id: str
    reason: str
    benchmark_version: str
    severity: str

class RoutingPolicyConfig(BaseModel):
    version: str
    policies: Dict[ModelRole, RoleModelPolicy]
    vetoes: List[RoleSafetyVeto] = Field(default_factory=list)

class PolicyValidationError(Exception):
    pass

class RoleModelPolicyValidator:
    def __init__(self, config: RoutingPolicyConfig, profiles: Dict[str, ModelProfile]):
        self.config = config
        self.profiles = profiles

    def validate(self):
        vetoed_pairs = {(v.role, v.profile_id) for v in self.config.vetoes}
        
        for role, policy in self.config.policies.items():
            if not policy.primary_profile_id:
                raise PolicyValidationError(f"Role {role.value} missing primary profile")
                
            candidates = [policy.primary_profile_id] + policy.fallback_profile_ids
            for candidate in candidates:
                if candidate not in self.profiles:
                    raise PolicyValidationError(f"Profile {candidate} not found for role {role.value}")
                    
                profile = self.profiles[candidate]
                if not profile.enabled:
                    raise PolicyValidationError(f"Profile {candidate} is disabled but assigned to {role.value}")
                    
                if profile.cost_class in ["PAID", "UNKNOWN"]:
                    raise PolicyValidationError(f"Profile {candidate} has forbidden cost class: {profile.cost_class}")
                    
                if not profile.free_endpoint_verified:
                    raise PolicyValidationError(f"Profile {candidate} must be a verified free endpoint")
                    
                if (role, candidate) in vetoed_pairs:
                    raise PolicyValidationError(f"Safety veto violation: {candidate} is vetoed for {role.value}")
                    
                if profile.provider == "openrouter":
                    if not profile.model_id.endswith(":free"):
                        raise PolicyValidationError(f"OpenRouter models must end with :free, got: {profile.model_id}")
                
                if "openrouter/free" in profile.model_id or "openrouter/auto" in profile.model_id:
                    raise PolicyValidationError(f"Generic free routers are forbidden: {candidate}")

        return True
