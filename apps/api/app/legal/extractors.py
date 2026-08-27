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


def normalize_text(value: str) -> str:
    return "\n".join(line.rstrip() for line in value.replace("\r\n", "\n").replace("\r", "\n").split("\n")).strip() + "\n"
