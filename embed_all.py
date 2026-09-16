import asyncio
from pathlib import Path
from app.legal.repositories import SqliteLegalCorpusRepository
from app.legal.embeddings import BGEM3EmbeddingProvider, NvidiaEmbeddingProvider
from app.legal.retrieval import LegalRetrievalService
from app.core.config import get_settings
import time

async def embed_corpus():
    print("Connecting to DB...")
    db_path = Path("artifacts/supreme_court_corpus_d3c_v1.db")
    repo = SqliteLegalCorpusRepository(db_path)
    
    # 1. Embed BGE-M3
    print("Loading BGE-M3 model...")
    try:
        bge = BGEM3EmbeddingProvider(batch_size=8)
        retriever_bge = LegalRetrievalService(repository=repo, embedding_provider=bge)
        
        chunks = repo.list_chunks()
        missing_bge = [c for c in chunks if bge.profile_id not in c.embeddings]
        print(f"BGE-M3 missing: {len(missing_bge)} / {len(chunks)}")
        
        if missing_bge:
            t0 = time.time()
            await retriever_bge.embed_missing(batch_size=8)
            print(f"BGE-M3 finished in {time.time() - t0:.1f}s")
            repo.connection.commit()
    except Exception as e:
        print(f"BGE-M3 failed: {e}")
        
    # 2. Embed Nemotron
    print("Loading Nemotron...")
    try:
        settings = get_settings()
        nemotron = NvidiaEmbeddingProvider(settings)
        retriever_nem = LegalRetrievalService(repository=repo, embedding_provider=nemotron)
        
        chunks = repo.list_chunks()
        missing_nem = [c for c in chunks if nemotron.profile_id not in c.embeddings]
        print(f"Nemotron missing: {len(missing_nem)} / {len(chunks)}")
        
        if missing_nem:
            t0 = time.time()
            # The Nvidia API accepts up to some batch size. We'll use 32.
            await retriever_nem.embed_missing(batch_size=32)
            print(f"Nemotron finished in {time.time() - t0:.1f}s")
            repo.connection.commit()
    except Exception as e:
        print(f"Nemotron failed: {e}")

if __name__ == '__main__':
    asyncio.run(embed_corpus())
