import re
from dataclasses import dataclass

from app.legal.models import DocumentType, LegalDocument, LegalDocumentVersion, LegalNode, NodeType


@dataclass
class ParsedLegalDocument:
    nodes: list[LegalNode]
    normalized_text: str


class LegalDocumentParser:
    def parse(self, document: LegalDocument, version: LegalDocumentVersion, normalized_text: str) -> ParsedLegalDocument:
        raise NotImplementedError


class IndianStatuteTextParser(LegalDocumentParser):
    """Deterministic, conservative parser for extracted Indian statute text.

    It only recognises headings that are present in the artifact; unrecognised text
    remains in its nearest legal node instead of being discarded.
    """
    _chapter = re.compile(r"^(CHAPTER\s+([IVXLCDM]+|\d+[A-Z]?)\.?\s*(.*))$", re.I)
    _part = re.compile(r"^(PART\s+([IVXLCDM]+|\d+[A-Z]?)\.?\s*(.*))$", re.I)
    _section = re.compile(r"^(?:(?:Article|Section)\s+)?(\d+[A-Z]?)\.\s*(.+)$", re.I)
    _subsection = re.compile(r"^\((\d+)\)\s*(.+)$")
    _clause = re.compile(r"^\(([a-z])\)\s*(.+)$")

    def parse(self, document: LegalDocument, version: LegalDocumentVersion, normalized_text: str) -> ParsedLegalDocument:
        nodes: list[LegalNode] = []
        by_path: dict[str, LegalNode] = {}
        current_parent: LegalNode | None = None
        current_leaf: LegalNode | None = None
        active_section: LegalNode | None = None
        active_subsection: LegalNode | None = None
        sequence = 0
        section_kind = NodeType.ARTICLE if document.document_type == DocumentType.CONSTITUTION else NodeType.SECTION

        def add(node_type: NodeType, ordinal: str | None, label: str, heading: str | None, text: str, parent: LegalNode | None, path: str) -> LegalNode:
            nonlocal sequence
            # India Code PDF text commonly starts with a table of contents. When the
            # body repeats a structural heading, retain one stable node and replace
            # the short TOC stub with the authoritative body occurrence.
            if path in by_path:
                existing = by_path[path]
                existing.heading, existing.exact_text = heading, text
                return existing
            sequence += 1
            node = LegalNode(document_version_id=version.version_id, parent_node_id=parent.node_id if parent else None, node_type=node_type, ordinal=ordinal, label=label, heading=heading, exact_text=text, legal_path=path, depth=(parent.depth + 1 if parent else 0), sequence=sequence)
            nodes.append(node)
            by_path[path] = node
            return node

        lines = [line.strip() for line in normalized_text.splitlines() if line.strip()]
        buffer: list[str] = []
        def flush() -> None:
            nonlocal buffer, current_leaf
            if current_leaf and buffer:
                current_leaf.exact_text = (current_leaf.exact_text + "\n" + "\n".join(buffer)).strip()
            buffer = []

        for line in lines:
            matched_part, matched_chapter, matched_section = self._part.match(line), self._chapter.match(line), self._section.match(line)
            if matched_part:
                flush(); ordinal, heading = matched_part.group(2), matched_part.group(3).strip() or None
                current_parent = add(NodeType.PART, ordinal, f"Part {ordinal}", heading, line, None, f"{document.document_id}/part-{ordinal.lower()}"); current_leaf = current_parent; active_section = None; active_subsection = None; continue
            if matched_chapter:
                flush(); ordinal, heading = matched_chapter.group(2), matched_chapter.group(3).strip() or None
                current_parent = add(NodeType.CHAPTER, ordinal, f"Chapter {ordinal}", heading, line, current_parent if current_parent and current_parent.node_type == NodeType.PART else None, f"{(current_parent.legal_path if current_parent and current_parent.node_type == NodeType.PART else document.document_id)}/chapter-{ordinal.lower()}"); current_leaf = current_parent; active_section = None; active_subsection = None; continue
            if matched_section:
                flush(); ordinal, heading = matched_section.group(1), matched_section.group(2).strip()
                label_word = "Article" if section_kind == NodeType.ARTICLE else "Section"
                current_leaf = add(section_kind, ordinal, f"{label_word} {ordinal}", heading, line, current_parent, f"{document.document_id}/{label_word.lower()}-{ordinal.lower()}"); active_section = current_leaf; active_subsection = None; continue
            if active_section:
                sub, clause = self._subsection.match(line), self._clause.match(line)
                if sub:
                    flush(); ordinal = sub.group(1); current_leaf = add(NodeType.SUBSECTION, ordinal, f"Subsection ({ordinal})", None, line, active_section, f"{active_section.legal_path}/subsection-{ordinal}"); active_subsection = current_leaf; continue
                if clause:
                    flush(); ordinal = clause.group(1); clause_parent = active_subsection or active_section; current_leaf = add(NodeType.CLAUSE, ordinal, f"Clause ({ordinal})", None, line, clause_parent, f"{clause_parent.legal_path}/clause-{ordinal}"); continue
                if line.lower().startswith("provided that"):
                    flush(); current_leaf = add(NodeType.PROVISO, None, "Proviso", None, line, active_section, f"{active_section.legal_path}/proviso-{sequence + 1}"); continue
                if line.lower().startswith("explanation"):
                    flush(); current_leaf = add(NodeType.EXPLANATION, None, "Explanation", None, line, active_section, f"{active_section.legal_path}/explanation-{sequence + 1}"); continue
            buffer.append(line)
        flush()
        return ParsedLegalDocument(nodes=nodes, normalized_text=normalized_text)
