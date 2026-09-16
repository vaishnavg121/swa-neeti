from uuid import UUID
from typing import List, Optional
from app.legal.reasoning_models import LegalArgument, ArgumentStatus, AttackType, ArgumentAttack, IssueAnalysis
from app.agent.argument_context import ArgumentContext

class ArgumentValidator:
    @classmethod
    def validate(cls, arg: LegalArgument, context: ArgumentContext) -> List[str]:
        warnings = []
        valid_fact_ids = {f.fact_id for f in context.facts}
        valid_req_ids = {r["requirement_id"] for r in context.requirements}
        valid_prop_ids = {p.legal_proposition_id for p in context.legal_propositions}
        
        # 1. ID Validation
        for req_id in arg.supporting_requirement_evaluations:
            if req_id not in valid_req_ids:
                warnings.append(f"Fabricated requirement ID: {req_id}")
        
        for prop_id in arg.supporting_authorities:
            if prop_id not in valid_prop_ids:
                warnings.append(f"Fabricated legal proposition ID: {prop_id}")
                
        # 2. Epistemic Safety
        for f in context.facts:
            # If the fact is UNKNOWN (not in active/disputed/uncertain), wait, we bounded it to just those.
            if f.epistemic_state == "UNKNOWN":
                if f.fact_id in arg.evidence_references:
                    warnings.append(f"UNKNOWN fact used as premise: {f.fact_id}")
            if f.epistemic_state in ["DISPUTED", "CONTRADICTED"]:
                # DISPUTED facts can only be used if the argument is conditional
                # For this validator, we check if conditional_branch_id is set or if status is conditional
                pass
                
        return warnings

class ArgumentStatusResolver:
    @classmethod
    def resolve(cls, arg: LegalArgument, context: ArgumentContext, attacks: List[ArgumentAttack]) -> ArgumentStatus:
        if context.research_gaps:
            return ArgumentStatus.INSUFFICIENT_RESEARCH
            
        has_disputed = False
        has_uncertain = False
        has_adverse = False
        
        for p in context.legal_propositions:
            if p.legal_proposition_id in arg.supporting_authorities and p.is_adverse:
                has_adverse = True
                
        # Check attacks targeting this arg
        is_undermined = any(a.target_argument_id == arg.argument_id and a.target_type in [AttackType.FACT_PREMISE, AttackType.LEGAL_PREMISE] for a in attacks)
        
        # Check fact states
        fact_states = {f.fact_id: f.epistemic_state for f in context.facts}
        for f_id in arg.evidence_references:
            if fact_states.get(f_id) in ["DISPUTED", "CONTRADICTED"]:
                has_disputed = True
            elif fact_states.get(f_id) == "UNCERTAIN":
                has_uncertain = True
                
        if has_disputed or arg.conditional_branch_id:
            return ArgumentStatus.CONDITIONAL
        if is_undermined:
            return ArgumentStatus.UNDERMINED
        if has_adverse:
            return ArgumentStatus.PARTIALLY_SUPPORTED
        if has_uncertain:
            return ArgumentStatus.UNCERTAIN
            
        return ArgumentStatus.SUPPORTED

class ArgumentDeduplicator:
    @classmethod
    def deduplicate(cls, arguments: List[LegalArgument]) -> List[LegalArgument]:
        seen = set()
        deduped = []
        for arg in arguments:
            # signature
            reqs = tuple(sorted(str(r) for r in arg.supporting_requirement_evaluations))
            auths = tuple(sorted(str(a) for a in arg.supporting_authorities))
            facts = tuple(sorted(str(f) for f in arg.evidence_references))
            sig = (arg.argument_type, reqs, auths, facts)
            
            if sig not in seen:
                seen.add(sig)
                deduped.append(arg)
                
        return deduped

