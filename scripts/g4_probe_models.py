import asyncio
import os
import sys
from dotenv import load_dotenv
import httpx

sys.path.insert(0, os.path.abspath('apps/api'))
load_dotenv('apps/api/.env')

async def probe_nvidia(model_id):
    api_key = os.getenv("NVIDIA_API_KEY")
    async with httpx.AsyncClient(timeout=30) as client:
        try:
            resp = await client.post(
                "https://integrate.api.nvidia.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={"model": model_id, "messages": [{"role": "user", "content": "Hi"}], "max_tokens": 5}
            )
            return f"HTTP {resp.status_code} - {resp.text[:50]}"
        except Exception as e:
            import traceback
            return f"ERROR: {e}\n{traceback.format_exc()}"

async def main():
    nvidia_models = [
        "nvidia/nemotron-3-ultra-550b-a55b",
        "nvidia/nemotron-3.5-lightning-30b-a3b",
        "moonshotai/kimi-k3",
        "meta/llama-3.2-11b-vision-instruct"
    ]
    
    for m in nvidia_models:
        print(f"--- {m} ---")
        print(f"{await probe_nvidia(m)}")
        
if __name__ == '__main__':
    asyncio.run(main())
