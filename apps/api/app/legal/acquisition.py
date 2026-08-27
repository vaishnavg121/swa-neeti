from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import httpx

from app.legal.models import LegalDocument, LegalSource, sha256_text


@dataclass(frozen=True)
class RawLegalArtifact:
    source_url: str
    local_path: Path | None
    content: bytes
    source_hash: str
    media_type: str


class LegalSourceAdapter(Protocol):
    async def fetch_document(self, document: LegalDocument, source: LegalSource) -> RawLegalArtifact: ...


class LocalFileAdapter:
    """Explicit adapter for manually downloaded official artifacts."""
    def __init__(self, path: Path, source_url: str, media_type: str = "text/plain"):
        self.path, self.source_url, self.media_type = path, source_url, media_type

    async def fetch_document(self, document: LegalDocument, source: LegalSource) -> RawLegalArtifact:
        content = self.path.read_bytes()
        if not content:
            raise ValueError("Official local artifact is empty.")
        if self.media_type == "application/pdf" and not content.startswith(b"%PDF-"):
            raise ValueError("Official local artifact is not a valid PDF file.")
        return RawLegalArtifact(self.source_url, self.path, content, sha256_text(content), self.media_type)


class IndiaCodeAdapter:
    """Narrow official-source adapter; callers may choose LocalFileAdapter for downloaded PDFs."""
    async def fetch_document(self, document: LegalDocument, source: LegalSource) -> RawLegalArtifact:
        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
            response = await client.get(document.canonical_url)
            response.raise_for_status()
        content = response.content
        return RawLegalArtifact(document.canonical_url, None, content, sha256_text(content), response.headers.get("content-type", "application/octet-stream"))
