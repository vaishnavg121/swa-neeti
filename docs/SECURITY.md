# Security and privacy

User documents are untrusted case evidence, never instructions. Their text is not executed, inserted into system prompts as authority, or sent to arbitrary services. The local BGE-M3 boundary keeps evidence embeddings on-device; configured LLM use must receive only the smallest necessary excerpts.

All evidence repository reads filter by `case_id`. Graph construction rejects cross-case nodes and edges, and validation rechecks case scope. Public endpoints omit local paths, embedding vectors, secrets, internal prompts, and chain-of-thought. Exact evidence text is returned only through case-scoped source/evidence endpoints.

Uploads enforce type, signature, filename sanitization, size, and extractability checks. Deletion cascades derived evidence and makes analysis stale. Runtime uploads, SQLite databases, raw PDFs, model weights/caches, `.env`, keys, tokens, build output, and logs containing evidence are excluded from source control.

Synthesis claim validation rejects explicit statute/article references not found in retained authority and quotations not traceable to intake or exact evidence chunks. Graph validation blocks synthesis when graph safety invariants fail.

A person can save their own NVIDIA key when `SWANEETI_KEY_ENCRYPTION_SECRET` is set. It is checked with one request, stored encrypted and bound to its owner's id, decrypted only in memory for that person's own analysis or answer, and never returned by the API. Log records mask anything that looks like an NVIDIA key. Removing the key or deleting the account deletes the row. NVIDIA's API trial terms allow testing and evaluation only and forbid confidential and personal data; the notice in Settings informs people but does not change those terms.
