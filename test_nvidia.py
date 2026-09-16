import asyncio
import os
from app.core.config import get_settings
from app.legal.embeddings import NvidiaEmbeddingProvider

async def test_nemotron():
    settings = get_settings()
    try:
        provider = NvidiaEmbeddingProvider(settings)
        print("Provider initialized. Key starts with:", provider.key[:5] if provider.key else "NONE")
        vectors = await provider.embed_texts(["This is a test of the Nemotron embedding model."], input_type="passage")
        print(f"Success! Vector dimension: {len(vectors[0])}")
    except Exception as e:
        print(f"Nemotron Test Failed: {e}")

if __name__ == '__main__':
    asyncio.run(test_nemotron())
