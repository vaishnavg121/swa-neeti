from uuid import UUID
from typing import List, Dict, Any, Optional
from app.legal.reasoning_models import SynthesisClaim, RequirementEvaluationStatus, IssueAnalysisStatus

class SynthesisValidator:
    @classmethod
    def validate_claim(cls, claim: SynthesisClaim, context_data: Dict[str, Any]) -> List[str]:
        warnings = []
        
        valid_fact_ids = set()
        for state_list in context_data.get("facts_by_state", {}).values():
            for f in state_list:
                valid_fact_ids.add(f["id"])
                
        valid_req_ids = set()
        req_statuses = {}
        for i in context_data.get("issues", []):
            for r in i["requirements"]:
                valid_req_ids.add(r["id"])
                req_statuses[r["id"]] = r["status"]
                
        valid_arg_ids = set()
        arg_statuses = {}
        for a in context_data.get("arguments", []):
            valid_arg_ids.add(a["id"])
            arg_statuses[a["id"]] = a["status"]
            
        # 1. ID Validation
        for fid in claim.fact_ids:
            if fid not in valid_fact_ids:
                warnings.append(f"Fabricated fact ID: {fid}")
                
        for rid in claim.requirement_ids:
            if rid not in valid_req_ids:
                warnings.append(f"Fabricated requirement ID: {rid}")
                
        for aid in claim.argument_ids:
            if aid not in valid_arg_ids:
                warnings.append(f"Fabricated argument ID: {aid}")
                
        # 2. Status Overstatement Validation
        # If the claim relies on a requirement that is UNCERTAIN, the claim cannot assert SUPPORTED.
        for rid in claim.requirement_ids:
            r_status = req_statuses.get(rid)
            if r_status in ["UNCERTAIN", "DISPUTED", "INSUFFICIENT_RESEARCH"]:
                if claim.claim_state in ["SUPPORTED", "SATISFIED"]:
                    warnings.append(f"Status overstatement: Requirement {rid} is {r_status}, but claim asserts {claim.claim_state}")
                    
        for aid in claim.argument_ids:
            a_status = arg_statuses.get(aid)
            if a_status in ["UNCERTAIN", "CONDITIONAL", "UNDERMINED"]:
                if claim.claim_state == "SUPPORTED":
                    warnings.append(f"Status overstatement: Argument {aid} is {a_status}, but claim asserts SUPPORTED")
                    
        if "CORPUS_COVERAGE_GAP" in context_data.get("research_gaps", []) and claim.claim_state == "SUPPORTED":
             warnings.append(f"Status overstatement: Cannot assert SUPPORTED when material CORPUS_COVERAGE_GAP exists.")
             
        return warnings

    @classmethod
    def validate_adverse_omission(cls, claims: List[SynthesisClaim], context_data: Dict[str, Any]) -> List[str]:
        # If an adverse argument exists in context, but NO claims reference it, it's an omission.
        warnings = []
        adverse_arg_ids = set()
        for a in context_data.get("arguments", []):
            if a["type"] == "COUNTERARGUMENT":
                adverse_arg_ids.add(a["id"])
                
        used_arg_ids = set()
        for c in claims:
            used_arg_ids.update(c.argument_ids)
            
        omitted = adverse_arg_ids - used_arg_ids
        if omitted:
            warnings.append(f"Adverse authority omission: Counterarguments {omitted} were omitted from synthesis.")
            
        return warnings
