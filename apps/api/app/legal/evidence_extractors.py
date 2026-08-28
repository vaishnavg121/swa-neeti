from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from app.legal.acquisition import RawLegalArtifact


class TextExtractor(Protocol):
    def extract(self, artifact: RawLegalArtifact) -> str: ...


class PlainTextExtractor:
    def extract(self, artifact: RawLegalArtifact) -> str:
        return artifact.content.decode("utf-8")


class PdfTextExtractor:
    def extract(self, artifact: RawLegalArtifact) -> str:
        from io import BytesIO
        from pypdf import PdfReader
        return "\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(artifact.content)).pages)


@dataclass
class ExtractedPage:
    page_number: int
    text: str


@dataclass
class ExtractedDocument:
    pages: list[ExtractedPage]
    total_pages: int
    has_extractable_text: bool
    media_type: str


class EvidenceTextExtractor:
    """Extract text from evidence documents with page/line provenance."""

    SUPPORTED_MIME_TYPES = {
        "text/plain",
        "text/markdown",
        "application/pdf",
    }

    MAGIC_BYTES = {
        "application/pdf": b"%PDF",
        "text/plain": None,
        "text/markdown": None,
    }

    MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB

    def validate(self, content: bytes, media_type: str) -> list[str]:
        warnings = []
        if not content:
            warnings.append("Empty file")
        if len(content) > self.MAX_FILE_SIZE:
            warnings.append(f"File size exceeds {self.MAX_FILE_SIZE} bytes")
        if media_type not in self.SUPPORTED_MIME_TYPES:
            warnings.append(f"Unsupported media type: {media_type}")
        magic = self.MAGIC_BYTES.get(media_type)
        if magic and not content.startswith(magic):
            warnings.append(f"File signature does not match {media_type}")
        return warnings

    def extract(self, artifact: RawLegalArtifact) -> ExtractedDocument:
        warnings = self.validate(artifact.content, artifact.media_type)
        if artifact.media_type == "application/pdf":
            return self._extract_pdf(artifact.content)
        else:
            text = artifact.content.decode("utf-8", errors="replace")
            return ExtractedDocument(
                pages=[ExtractedPage(page_number=1, text=text)],
                total_pages=1,
                has_extractable_text=bool(text.strip()),
                media_type=artifact.media_type,
            )

    def _extract_pdf(self, content: bytes) -> ExtractedDocument:
        from io import BytesIO
        from pypdf import PdfReader

        reader = PdfReader(BytesIO(content))
        pages = []
        for i, page in enumerate(reader.pages, 1):
            text = page.extract_text() or ""
            pages.append(ExtractedPage(page_number=i, text=text))

        has_text = any(p.text.strip() for p in pages)
        return ExtractedDocument(
            pages=pages,
            total_pages=len(pages),
            has_extractable_text=has_text,
            media_type="application/pdf",
        )


def normalize_text(value: str) -> str:
    return "\n".join(
        line.rstrip() for line in value.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    ).strip() + "\n"


def chunk_text(
    text: str,
    max_chars: int = 2000,
    overlap_chars: int = 200,
) -> list[str]:
    """Split text into overlapping chunks."""
    if max_chars <= 0:
        raise ValueError("max_chars must be strictly positive")
    if overlap_chars < 0:
        raise ValueError("overlap_chars must be non-negative")
    if overlap_chars >= max_chars:
        raise ValueError("overlap_chars must be strictly less than max_chars")

    if not text:
        return []

    if len(text) <= max_chars:
        return [text]

    chunks = []
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        # Try to break at sentence boundary
        if end < len(text):
            last_period = text.rfind(".", start, end)
            last_newline = text.rfind("\n", start, end)
            break_point = max(last_period, last_newline)
            if break_point > start:
                end = break_point + 1
        chunks.append(text[start:end])
        
        if end >= len(text):
            break
            
        next_start = end - overlap_chars
        # Defensive progress invariant: must make strict forward progress
        if next_start <= start:
            next_start = start + 1
            
        start = next_start
        
    return chunks