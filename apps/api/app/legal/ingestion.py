import hashlib
import re
from datetime import datetime, timezone
from typing import List, Dict, Optional, Tuple
from uuid import uuid4, UUID
from pydantic import BaseModel, Field

from app.legal.models import (
    LegalSource,
    LegalDocument,
    DocumentType, SourceType, AuthorityClass,
    LegalDocumentVersion,
    LegalNode,
    NodeType,
    LegalChunk,
    IngestionRun,
)
from app.legal.corpus import PrecedentCapabilities, CorpusCapabilities

class PrecedentCoverageManifest(BaseModel):
    total_judgments: int = 0
    total_paragraphs: int = 0
    total_chunks: int = 0
    by_statute: Dict[str, int] = Field(default_factory=dict)
    missing_or_weak_domains: List[str] = Field(default_factory=list)
    citation_relationship_count: int = 0
    statute_link_count: int = 0


def deterministic_judgment_id(case_name: str, date: str) -> str:
    """Generate a stable, deterministic ID for a judgment based on name and date."""
    normalized = re.sub(r'[^a-z0-9]', '', case_name.lower())
    base = f"{normalized}_{date}"
    return hashlib.sha1(base.encode('utf-8')).hexdigest()[:12]


def extract_statute_references(text: str) -> List[str]:
    """Lightweight deterministic legal-reference parser."""
    refs = []
    # E.g., Section 73 of the Indian Contract Act, 1872
    matches = re.finditer(r'(Section|Article|Art\.|s\.)\s+(\d+[A-Z]?)\s+(?:of the )?([A-Za-z\s]+Act)', text, flags=re.IGNORECASE)
    for match in matches:
        refs.append(match.group(0).strip())
    return refs


class PrecedentIngestionPipeline:
    def __init__(self, repository):
        self.repository = repository
        
    def validate_extraction(self, text: str) -> bool:
        if not text or len(text.strip()) < 100:
            return False
        # Reject simple parser errors
        if text.startswith("<html>") or "Page 1 of" in text * 50:
            return False
        return True
        
    def process_judgment(self, raw_metadata: dict, text_blocks: List[str]) -> Tuple[bool, str]:
        """
        Process a single downloaded judgment text into Document, Version, Nodes, and Chunks.
        idempotent and resumable.
        """
        case_name = raw_metadata.get("case_name", "UNKNOWN")
        date_str = raw_metadata.get("date", "UNKNOWN")
        doc_id = deterministic_judgment_id(case_name, date_str)
        
        # Hash document bytes to prevent duplicate ingestion
        full_text = "\n".join(text_blocks)
        doc_hash = hashlib.sha256(full_text.encode('utf-8')).hexdigest()
        
        existing_version = self.repository.get_version_by_source_hash(doc_id, doc_hash)
        if existing_version:
            # Already ingested this exact byte match
            return True, "DUPLICATE_BYTES_IGNORED"
            
        if not self.validate_extraction(full_text):
            return False, "EXTRACTION_VALIDATION_FAILED"
            
        
        # Create Source
        source = LegalSource(
            source_id=f"sci_{doc_id}",
            name="Supreme Court of India Official",
            
            source_type=SourceType.MIRROR if raw_metadata.get("is_mirror") else SourceType.PRIMARY_COURT,
            publisher="Supreme Court of India", 
            base_url="https://sci.gov.in", 
            authority_rank=1, 
            authority_class=AuthorityClass.SUPREME_COURT, 
            is_official=True,
            transport_source=raw_metadata.get("transport_source"),
            upstream_source=raw_metadata.get("upstream_source"),
            transport_uri=raw_metadata.get("transport_uri")
        )

        self.repository.save_source(source)
        
        # Create Document
        doc = LegalDocument(
            document_id=doc_id,
            document_type=DocumentType.JUDGMENT,
            title=case_name,
            short_title=case_name[:50], canonical_url=source.base_url, source_id=source.source_id
        )
        self.repository.save_document(doc)
        
        
        # Create Version
        version = LegalDocumentVersion(
            document_id=doc_id,
            version_label="v1",
            source_url=source.base_url,
            source_hash=doc_hash, 
            content_hash=doc_hash,
            official_source_locator=raw_metadata.get("official_source_locator"),
            official_metadata_match_status=raw_metadata.get("official_metadata_match_status"),
            official_metadata_match_method=raw_metadata.get("official_metadata_match_method")
        )
        self.repository.save_version(version)
        
        # Create Paragraph Nodes and Chunks
        nodes = []
        chunks = []
        
        for idx, block in enumerate(text_blocks):
            node_id = uuid4()
            node = LegalNode(
                node_id=node_id,
                document_version_id=version.version_id,
                node_type=NodeType.OTHER, # fallback for PARAGRAPH if not existing
                label=f"Paragraph {idx+1}",
                exact_text=block,
                legal_path=f"{doc_id}/para_{idx+1}", depth=1, sequence=idx
            )
            nodes.append(node)
            
            chunk = LegalChunk(
                document_id=doc_id,
                version_id=version.version_id,
                node_id=node_id,
                chunk_type="paragraph",
                exact_text=block,
                retrieval_context=block,
                token_count=len(block.split()),
                jurisdiction="IN-CENTRAL",
                document_type=DocumentType.JUDGMENT,
                section_or_article=None,
                legal_path=node.legal_path,
                source_id=source.source_id, canonical_url=source.base_url, authority_rank=source.authority_rank, content_hash=hashlib.sha256(block.encode("utf-8")).hexdigest()
            )
            chunks.append(chunk)
            
        self.repository.save_nodes(nodes)
        self.repository.save_chunks(chunks)
        
        return True, "SUCCESS"










