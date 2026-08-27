# Embedding spaces

M5 stores vectors by an explicit profile identity. `deterministic-v1` uses `deterministic-hash-v1` at 64 dimensions for offline tests. `nvidia-nemotron-3-embed-1b-v1` is reserved for `nvidia/nemotron-3-embed-1b`; its dimension is learned from a successful response and is never hard-coded. `bge-m3-local-v1` uses `BAAI/bge-m3` at 1024 dimensions for local GPU inference.

Each stored record includes provider, model, dimension, profile ID, configuration version, vector, and creation time. Retrieval reads only the selected profile. A missing NVIDIA profile produces an explicit dense-retrieval warning and never falls back to deterministic vectors. Embedding jobs skip records already present in the exact profile, so interrupted runs resume from missing chunks.

Current durable coverage:
- deterministic-v1: 7,417/7,417 chunks (100%, 64 dimensions)
- bge-m3-local-v1: 7,417/7,417 chunks (100%, 1024 dimensions)
- nvidia-nemotron-3-embed-1b-v1: 0/7,417 (endpoint unavailable; implementation preserved for future comparison)

## BGE-M3 local provider

- Model: BAAI/bge-m3
- Profile: bge-m3-local-v1
- Provider: local
- Dimension: 1024
- Normalization: L2-normalized dense vectors (CLS token), cosine similarity via dot product
- Device: NVIDIA RTX 4060 Laptop GPU (8 GB VRAM) when CUDA available; CPU fallback explicit
- Precision: fp16 on GPU
- Batch size: 16 (adaptive on OOM)
- Max sequence length: 8192 tokens
- Semantic roles: explicit passage/query distinction preserved at abstraction boundary
- Space isolation: strict - BGE vectors never mixed with deterministic or NVIDIA vectors

## NVIDIA Nemotron provider (preserved)

NVIDIA coverage is 0/7,417 because the authenticated POST to `https://integrate.api.nvidia.com/v1/embeddings` with model `nvidia/nemotron-3-embed-1b` establishes a TCP/TLS connection but times out waiting for the inference response (read timeout after 60-120s). This was reproduced with both `httpx` and `openai.OpenAI` clients, with multiple API keys. Other models on the same endpoint respond immediately (404/410). The NVIDIA profile implementation is complete and ready; full workload intentionally not started.

## Intended future workflow

1. BGE-M3 now (local, production-quality semantic embeddings)
2. When NVIDIA endpoint recovers: embed corpus with Nemotron 3 Embed
3. Run same benchmarks against both profiles
4. Select empirically based on retrieval quality