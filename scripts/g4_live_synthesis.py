import asyncio
import os
import sys
import json
from uuid import uuid4

sys.path.insert(0, os.path.abspath('apps/api'))
from app.core.config import get_settings
from app.providers.factory import create_provider
from app.agent.routing.models import ModelRole
from app.legal.reasoning_models import PreliminaryAssessment
from app.legal.synthesis_validator import SynthesisValidator

async def main():
    settings = get_settings()
    settings.legal_agent_provider = "nvidia"
    provider = create_provider(settings)

    print("Testing PRELIMINARY_SYNTHESIS routing and validation...")
    
    # Fake synthetic grounded context
    case_id = uuid4()
    req_id = uuid4()
    
    prompt = f"""
    You are an expert legal synthesizer.
    CASE ID: {case_id}
    Analyze the following facts and requirements.
    Issue 1: Liability
    Requirement 1 (ID: {req_id}): Was there a breach?
    Fact 1: There was no breach.
    
    Provide your output in JSON format adhering strictly to the PreliminaryAssessment schema.
    DO NOT include reasoning or Chain of Thought outside the JSON.
    DO NOT fabricate UUIDs.
    """
    
    try:
        record, response = await provider.structured(
            system_prompt="You are a legal synthesis expert.",
            user_prompt=prompt,
            schema=PreliminaryAssessment
        )
        
        print(f"Role used: {record.role}")
        print(f"Model ID used: {record.actual_model_id}")
        
        # Test Validator
        context = {
            "facts_by_state": {},
            "issues": [{"issue_id": uuid4(), "status": "UNKNOWN", "requirements": [{"id": req_id, "status": "UNKNOWN"}]}],
            "arguments": [],
            "research_gaps": []
        }
        
        warnings = []
        for claim in response.supporting_points:
            warnings.extend(SynthesisValidator.validate_claim(claim, context))
            
        print(f"Validator Warnings: {warnings}")
        if len(warnings) == 0:
            print("SUCCESS: F3 Synthesis successful and validated!")
        else:
            print("FAILURE: Validation generated warnings.")
            
    except Exception as e:
        import traceback
        print(f"ERROR: {e}")
        traceback.print_exc()

if __name__ == '__main__':
    asyncio.run(main())
