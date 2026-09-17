import asyncio
import os
import sys
from dotenv import load_dotenv
from pydantic import BaseModel, Field

sys.path.insert(0, os.path.abspath('apps/api'))
load_dotenv('apps/api/.env')

from app.core.config import get_settings
from app.providers.factory import create_provider

class DummySchema(BaseModel):
    extracted_value: str = Field(..., description="A test extraction value")

async def main():
    settings = get_settings()
    # Force use of nvidia/routed mode
    settings.legal_agent_provider = "nvidia"
    
    provider = create_provider(settings)
    
    print("Testing routed generation...")
    try:
        resp = await provider.structured(
            system_prompt="You are a helpful legal assistant.",
            user_prompt="Please extract the value '1234' into the schema.",
            schema=DummySchema
        )
        print(f"Response: {resp}")
        if resp.extracted_value == "1234":
            print("SUCCESS: End-to-end routed provider works!")
        else:
            print(f"FAILED: Value was {resp.extracted_value}")
    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    asyncio.run(main())
