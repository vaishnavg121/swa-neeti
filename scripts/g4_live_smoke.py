import asyncio
import os
import sys
from dotenv import load_dotenv

sys.path.insert(0, os.path.abspath('apps/api'))
load_dotenv('apps/api/.env')

from app.agent.routing.adapters import NvidiaProvider
from app.agent.routing.models import ModelProfile, StructuredOutputMode, CostClass

async def main():
    api_key = os.getenv("NVIDIA_API_KEY")
    provider = NvidiaProvider(api_key=api_key)
    
    profile = ModelProfile(
        profile_id="nemotron_3_ultra",
        provider="nvidia",
        model_id=os.getenv("NVIDIA_LLM_MODEL", "meta/llama-3.2-11b-vision-instruct"),
        structured_output_mode=StructuredOutputMode.JSON_OBJECT,
        cost_class=CostClass.FREE,
        free_endpoint_verified=True,
        timeout_seconds=30
    )
    
    print("Testing generation...")
    resp = await provider.generate_text(profile, "Hi")
    print(f"Response: {resp.raw_content[:50]}...")
    
if __name__ == '__main__':
    asyncio.run(main())
