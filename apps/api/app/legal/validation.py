from dataclasses import dataclass

from app.legal.models import LegalNode, NodeType


@dataclass(frozen=True)
class ValidationFailure:
    code: str
    message: str


def validate_parsed_nodes(nodes: list[LegalNode], minimum_characters: int = 100) -> list[ValidationFailure]:
    failures: list[ValidationFailure] = []
    if not nodes:
        return [ValidationFailure("zero_nodes", "Parser produced zero legal nodes."), ValidationFailure("zero_sections", "Parser produced zero sections or articles.")]
    paths = [node.legal_path for node in nodes]
    if len(paths) != len(set(paths)):
        failures.append(ValidationFailure("duplicate_paths", "Legal paths must be unique."))
    sections = [node for node in nodes if node.node_type in (NodeType.SECTION, NodeType.ARTICLE)]
    if not sections:
        failures.append(ValidationFailure("zero_sections", "Parser produced zero sections or articles."))
    if sum(len(node.exact_text) for node in nodes) < minimum_characters:
        failures.append(ValidationFailure("suspiciously_short", "Extracted legal text is suspiciously short."))
    ids = {node.node_id for node in nodes}
    if any(node.parent_node_id and node.parent_node_id not in ids for node in nodes):
        failures.append(ValidationFailure("orphan_node", "A child node has no valid parent."))
    from collections import defaultdict
    by_version: dict[str, list[int]] = defaultdict(list)
    for node in nodes:
        by_version[str(node.document_version_id)].append(node.sequence)
    for version_id, sequences in by_version.items():
        if sequences != sorted(sequences) or len(sequences) != len(set(sequences)):
            failures.append(ValidationFailure("non_monotonic_sequence", f"Node sequence must be strictly increasing within version {version_id}."))
            break
    if any(not node.exact_text.strip() for node in nodes):
        failures.append(ValidationFailure("empty_node", "A legal node is empty."))
    return failures

