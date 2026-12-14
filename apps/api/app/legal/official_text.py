"""Reads the enacted text of an Act out of its official PDF.

The official PDFs number many things the way they number sections: footnotes, entries in schedules,
paragraphs of the statement of objects, amendments made by a State. Reading every "18. ..." as a
section replaced real sections with those. Here the Act's own table of contents says which sections
exist and in what order, and a line starts a section only when it is the next one in that list and
carries the same heading. Nothing that has been read is ever replaced.

Footnotes, State amendments, schedules and the Hindi pages of the Constitution are left out, except
the Schedule of the Limitation Act, whose articles set the limitation periods.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from uuid import uuid5

from app.legal.acquisition import RawLegalArtifact
from app.legal.models import DocumentType, LegalDocument, LegalDocumentVersion, LegalNode, NodeType
from app.legal.parsers import LegalDocumentParser, ParsedLegalDocument

PAGE = "\f"
_BEGINS = re.compile(r"^\s*(?:be\s+it\s+enacted\b|whereas it is expedient)", re.I)
_ENDS = re.compile(r"^\s*(?:\d*\[)?\s*(?:THE\s+)?(?:FIRST\s+)?SCHEDULE\b|^\s*STATEMENT OF OBJECTS AND REASONS")
_SEPARATOR = re.compile(r"^(?:\s{30,}|\s*_{15,}\s*)$")
_NUMBERED = re.compile(r"^\s*(?:\d*\*?\[)*\s*(\d{1,4}[A-Z]{0,3})\.\s*(.*)$")
_PART = re.compile(r"^\s*(?:\d*\[)?\s*(PART|CHAPTER)\s+([IVXLC]+[A-Z]?)\b[\s.—–-]*(.*)$")
_SUBSECTION = re.compile(r"^\s*(?:\d*\[)?\((\d{1,3}[A-Z]{0,2})\)\s*(.+)$")
_INLINE_SUBSECTION = re.compile(r"^(.{0,400}?[—–-]+\s*(?:\d*\[)?)\((1)\)\s*(.+)$")
_CLAUSE = re.compile(r"^\s*(?:\d*\[)?\(([a-z]{1,2})\)\s*(.+)$")
_PROVISO = re.compile(r"^\s*(?:\d*\[)?Provided\s+(?:further\s+|also\s+)?that\b")
_EXPLANATION = re.compile(r"^\s*(?:\d*\[)?(Explanation|Exception)\b", re.I)
_ILLUSTRATION = re.compile(r"^\s*(?:\d*\[)?Illustrations?\b\.?", re.I)
_STATE_AMENDMENT = re.compile(r"^\s*STATE AMENDMENTS?\b")
# Article 370 is printed with its old text, which a 2019 order replaced in a footnote. The old text is not the law.
NOT_IN_FORCE_AS_PRINTED = {"constitution-of-india": {"370"}}
_RUNNING_LINE = re.compile(r"^\s*(?:\d{1,3}|THE CONSTITUTION OF INDIA|\(Part\b.*\)|Description of (?:suit|appeal|application)s?\b.*)\s*$", re.I)


class OfficialPdfExtractor:
    """Plain text of a PDF with the page breaks kept, so that footnotes can be told from the Act."""

    def extract(self, artifact: RawLegalArtifact) -> str:
        from io import BytesIO

        from pypdf import PdfReader
        return f"\n{PAGE}\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(artifact.content)).pages)


@dataclass
class Provision:
    ordinal: str
    heading: str


def _letters(value: str) -> str:
    return re.sub(r"[^a-z]", "", value.casefold())


def _same_heading(line: str, heading: str) -> bool:
    wanted = _letters(heading)[:28]
    found = _letters(line)[:len(wanted)]
    return not wanted or SequenceMatcher(None, wanted, found, autojunk=False).ratio() >= 0.7


def _is_hindi(line: str) -> bool:
    return any("ऀ" <= character <= "ॿ" or character == "�" for character in line)


def without_footnotes(text: str) -> list[str]:
    """Lines of the Act itself: no footnotes, page numbers, running titles or Hindi."""
    kept: list[str] = []
    for page in text.split(PAGE):
        lines, footnotes = page.split("\n"), False
        for position, line in enumerate(lines):
            following = next((item for item in lines[position + 1:] if item.strip()), "")
            if "_" * 15 in line or (_SEPARATOR.match(line) and position > 2 and re.match(r"^\s*(?:\d{1,2}|\*+)\s*\.?\s*\S", following)):
                footnotes = True
            if re.match(r"^\s*Description of ", line):  # the next page of a table, in the same extracted page
                footnotes = False
            line = re.sub(r"\s+", " ", re.sub(r"[\ue000-\uf8ff]", "", line)).strip()  # some PDFs print marks from a private font
            if line and not footnotes and not _is_hindi(line) and not _RUNNING_LINE.match(line):
                kept.append(line)
    return kept


def table_of_contents(lines: list[str]) -> list[Provision]:
    """Sections named in the arrangement of sections, in order."""
    provisions: list[Provision] = []
    for line in lines:
        match = _NUMBERED.match(line) or re.match(r"^\s*\[(\d{1,3}[A-Z]{0,3})\.\s*(.*)$", line)
        if match and (not provisions or _after(match.group(1), provisions[-1].ordinal)):
            provisions.append(Provision(match.group(1), match.group(2)))
        elif provisions and not _PART.match(line) and not line.isupper() and not provisions[-1].heading.rstrip().endswith((".", "]")):
            provisions[-1].heading += f" {line}"
    return provisions


def _after(ordinal: str, previous: str) -> bool:
    def key(value: str) -> tuple[int, int, str]:
        number, letters = re.match(r"(\d+)([A-Z]*)", value).groups()
        return int(number), len(letters), letters
    return key(previous) < key(ordinal) and key(ordinal)[0] - key(previous)[0] <= 20


def split_document(document: LegalDocument, lines: list[str]) -> tuple[list[Provision], list[str], list[str]]:
    """The table of contents, the enacted body and what follows it."""
    start = None
    if document.document_type != DocumentType.CONSTITUTION:
        start = next((i + 1 for i, line in enumerate(lines) if _BEGINS.match(line)), None)
    if start is None:  # the Constitution and old Acts: the body is where section 1 appears again, with its text
        first = next((i for i, line in enumerate(lines) if re.match(r"^1\.\s", line)), 0)
        heading = _NUMBERED.match(lines[first]).group(2) if lines and _NUMBERED.match(lines[first]) else ""
        start = next((i for i in range(first + 1, len(lines)) if re.match(r"^1\.\s", lines[i]) and _same_heading(lines[i][2:], heading)), None)
        if start is None:
            raise ValueError("The body of the Act was not found.")
    provisions = table_of_contents(lines[:start])
    last = provisions[-1].ordinal if provisions else ""
    seen_last = next((i for i in range(len(lines) - 1, start, -1) if (m := _NUMBERED.match(lines[i])) and m.group(1) == last and _same_heading(m.group(2), provisions[-1].heading)), start)
    end = next((i for i in range(seen_last, len(lines)) if _ENDS.match(lines[i])), len(lines))
    return provisions, lines[start:end], lines[end:]


class OfficialActParser(LegalDocumentParser):
    """Parser for the text made by ``OfficialPdfExtractor``."""

    def __init__(self) -> None:
        self.missing: list[str] = []  # sections named in the table of contents but not found in the body

    def parse(self, document: LegalDocument, version: LegalDocumentVersion, normalized_text: str) -> ParsedLegalDocument:
        provisions, body, rest = split_document(document, without_footnotes(normalized_text))
        self._document, self._version = document, version
        self._nodes: list[LegalNode] = []
        self._paths: set[str] = set()
        article = document.document_type == DocumentType.CONSTITUTION
        self._read_body(provisions, body, NodeType.ARTICLE if article else NodeType.SECTION)
        if document.document_id == "limitation-act-1963":
            self._read_limitation_schedule(rest)
        for node in self._nodes:
            node.exact_text = node.exact_text.strip()
        return ParsedLegalDocument(nodes=self._nodes, normalized_text=normalized_text)

    def _add(self, kind: NodeType, ordinal: str | None, label: str, heading: str | None, text: str, parent: LegalNode | None, path: str) -> LegalNode:
        unique, copy = path, 2
        while unique in self._paths:
            unique, copy = f"{path}-{copy}", copy + 1
        self._paths.add(unique)
        node = LegalNode(node_id=uuid5(self._version.version_id, unique), document_version_id=self._version.version_id, parent_node_id=parent.node_id if parent else None, node_type=kind, ordinal=ordinal, label=label,
                         heading=heading, exact_text=text, legal_path=unique, depth=parent.depth + 1 if parent else 0, sequence=len(self._nodes) + 1)
        self._nodes.append(node)
        return node

    def _read_body(self, provisions: list[Provision], lines: list[str], kind: NodeType) -> None:
        word, root = ("Article" if kind == NodeType.ARTICLE else "Section"), self._document.document_id
        part = chapter = section = subsection = holder = leaf = None
        previous_clause, position, amended_by_state = "", 0, False
        found: set[str] = set()
        for index, line in enumerate(lines):
            numbered = _NUMBERED.match(line)
            if numbered:
                text = f"{numbered.group(2)} {lines[index + 1] if index + 1 < len(lines) else ''}"
                # A footnote mark printed before the number runs into it: "1151." is footnote 1 and section 151.
                match = next((i for i in range(position, min(position + 60, len(provisions))) if provisions[i].ordinal in (numbered.group(1), numbered.group(1)[1:]) and _same_heading(text, provisions[i].heading)), None)
                if match is None and position < len(provisions) and provisions[position].ordinal == numbered.group(1) and numbered.group(1)[-1].isalpha():
                    match = position  # an inserted section whose heading was changed later
                if match is not None:
                    position, amended_by_state, ordinal = match + 1, False, provisions[match].ordinal
                    found.add(ordinal)
                    if numbered.group(1) != ordinal:
                        line = line.replace(numbered.group(1), ordinal, 1)
                    section = leaf = self._add(kind, ordinal, f"{word} {ordinal}", _heading(" ".join(lines[index:index + 4]), provisions[match]), line, chapter or part, f"{root}/{word.casefold()}-{ordinal.casefold()}")
                    subsection, holder, previous_clause = None, None, ""
                    continue
            if amended_by_state:
                continue
            if _STATE_AMENDMENT.match(line):
                amended_by_state = True
                continue
            division = _PART.match(line)
            if division and (section is None or line.split()[0].isupper()):
                name, ordinal = division.group(1).title(), division.group(2)
                title = division.group(3).strip() or _title_after(lines, index)
                parent = part if name == "Chapter" else None
                node = self._add(NodeType(name.casefold()), ordinal, f"{name} {ordinal}", title or None, line, parent, f"{parent.legal_path if parent else root}/{name.casefold()}-{ordinal.casefold()}")
                part, chapter = (part, node) if name == "Chapter" else (node, None)
                leaf, section, subsection, holder, previous_clause = node, None, None, None, ""
                continue
            if section is None:
                if leaf:
                    leaf.exact_text += f"\n{line}"
                continue
            if _ILLUSTRATION.match(line):
                holder = leaf = self._add(NodeType.ILLUSTRATION, None, "Illustration", None, line, subsection or section, f"{(subsection or section).legal_path}/illustration")
                continue
            if holder and holder.node_type == NodeType.ILLUSTRATION and (_CLAUSE.match(line) or not (_EXPLANATION.match(line) or _PROVISO.match(line) or _SUBSECTION.match(line))):
                leaf.exact_text += f"\n{line}"
                continue
            explanation = _EXPLANATION.match(line)
            if explanation or _PROVISO.match(line):
                label = explanation.group(1).title() if explanation else "Proviso"
                parent = subsection or section
                holder = leaf = self._add(NodeType.EXPLANATION if label == "Explanation" else NodeType.PROVISO, None, label, None, line, parent, f"{parent.legal_path}/{label.casefold()}")
                previous_clause = ""
                continue
            sub = _SUBSECTION.match(line)
            if sub and _next_subsection(int(subsection.ordinal.rstrip("ABCDEFGH")) if subsection else 1 if "(1)" in section.exact_text else 0, sub.group(1), sub.group(2)):
                subsection = leaf = self._add(NodeType.SUBSECTION, sub.group(1), f"Subsection ({sub.group(1)})", None, line, section, f"{section.legal_path}/subsection-{sub.group(1).casefold()}")
                holder, previous_clause = None, ""
                continue
            clause = _CLAUSE.match(line)
            if clause and _next_clause(previous_clause, clause.group(1)):
                parent = holder or subsection or section
                previous_clause = clause.group(1)
                leaf = self._add(NodeType.CLAUSE, previous_clause, f"Clause ({previous_clause})", None, line, parent, f"{parent.legal_path}/clause-{previous_clause}")
                continue
            leaf.exact_text += f"\n{line}"
        superseded = NOT_IN_FORCE_AS_PRINTED.get(self._document.document_id, set())
        self._nodes = [node for node in self._nodes if not any(f"{node.legal_path}/".startswith(f"{root}/{word.casefold()}-{item}/") for item in superseded)]
        self.missing = [f"{item.ordinal}. {item.heading}" for item in provisions if item.ordinal not in found and not re.search(r"Repealed|Omitted", item.heading)]

    def _read_limitation_schedule(self, lines: list[str]) -> None:
        root = f"{self._document.document_id}/schedule"
        schedule = leaf = self._add(NodeType.SCHEDULE, None, "The Schedule", "Periods of limitation", "THE SCHEDULE\n(PERIODS OF LIMITATION)", None, root)
        division, expected = schedule, 1
        for line in lines[1:]:
            numbered = _NUMBERED.match(line)
            if numbered and numbered.group(1) == str(expected):
                leaf = self._add(NodeType.ARTICLE, str(expected), f"Article {expected} of the Schedule", None, line, division, f"{root}/article-{expected}")
                expected += 1
            elif re.match(r"^(?:FIRST|SECOND|THIRD) DIVISION\b|^PART [IVX]+\b", line):
                leaf = division = self._add(NodeType.PART, None, line.title(), None, line, schedule, f"{root}/{re.sub(r'[^a-z0-9]+', '-', line.casefold()).strip('-')}")
            elif not line.startswith("(PERIODS") and expected > 1:
                leaf.exact_text += f"\n{line}"


def _heading(text: str, provision: Provision) -> str:
    """The heading as printed before the dash, or as listed in the table of contents."""
    printed = re.split(r"\s*\.?\s*[—–―]|\.\s*-", _NUMBERED.match(text).group(2), maxsplit=1)[0]
    value = printed if len(printed) <= 200 else provision.heading
    return re.sub(r"\s+", " ", re.sub(r"\d*\[|\]", "", value)).strip(" .")


def _title_after(lines: list[str], index: int) -> str:
    title: list[str] = []
    for line in lines[index + 1:index + 4]:
        if not line.isupper() or _PART.match(line) or _NUMBERED.match(line):
            break
        title.append(line)
    return " ".join(title)


def _next_subsection(previous: int, current: str, text: str) -> bool:
    """Whether (current) is the next sub-section, not a reference such as "(4) of section 35" at the start of a line."""
    number = int(re.match(r"\d+", current).group())
    return previous <= number <= previous + 3 and (number > previous or current[-1].isalpha()) and not text[0].islower()


def _next_clause(previous: str, current: str) -> bool:
    """Whether (current) continues the list (a), (b), ... Roman sub-clauses such as (ii) do not."""
    if current in ("a", "aa"):
        return current == "a" or previous == "a"
    if not previous:
        return False
    if len(current) == 1:
        return ord(current) - ord(previous[0]) in (1, 2) or (previous == "z" and current == "a")
    return current[0] in (previous[0], chr(ord(previous[0]) + 1)) and current not in ("ii", "iv", "vi", "ix", "xi", "xv", "xx")
