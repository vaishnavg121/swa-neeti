import re

from app.legal.models import LegalChunk, LegalDocument, LegalDocumentVersion, LegalNode, LegalSource, NodeType, sha256_text


def _tokens(value: str) -> int:
    return len(re.findall(r"\S+", value))


def build_chunks(document: LegalDocument, version: LegalDocumentVersion, source: LegalSource, nodes: list[LegalNode]) -> list[LegalChunk]:
    by_id = {node.node_id: node for node in nodes}
    chunks: list[LegalChunk] = []
    eligible = {NodeType.SECTION, NodeType.ARTICLE, NodeType.SUBSECTION, NodeType.CLAUSE, NodeType.PROVISO, NodeType.EXPLANATION, NodeType.ILLUSTRATION}
    for node in nodes:
        if node.node_type not in eligible or not node.exact_text.strip():
            continue
        ancestors: list[LegalNode] = []
        parent_id = node.parent_node_id
        while parent_id:
            parent = by_id.get(parent_id)
            if not parent: break
            ancestors.append(parent); parent_id = parent.parent_node_id
        context_lines = [document.title] + [f"{item.label}{' — ' + item.heading if item.heading else ''}" for item in reversed(ancestors)] + [f"{node.label}{' — ' + node.heading if node.heading else ''}"]
        section = next((item.ordinal for item in [node, *ancestors] if item.node_type in (NodeType.SECTION, NodeType.ARTICLE)), None)
        chunks.append(LegalChunk(document_id=document.document_id, version_id=version.version_id, node_id=node.node_id, chunk_type=node.node_type.value, exact_text=node.exact_text, retrieval_context="\n".join(context_lines + [node.exact_text]), token_count=_tokens(node.exact_text), jurisdiction=document.jurisdiction, document_type=document.document_type, section_or_article=section, legal_path=node.legal_path, effective_from=version.effective_from, effective_to=version.effective_to, source_id=source.source_id, canonical_url=document.canonical_url, authority_rank=source.authority_rank, content_hash=sha256_text(node.exact_text)))
    return chunks

