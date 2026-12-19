"""Deterministic checks that keep an analysis consistent with its own record.

These run on what the models are given and what they return. They make no model calls and
never add a legal proposition.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Iterable

from app.domain.models import IssueAnalysis

# --- Sources shared between related issues ---------------------------------------------------

_COMMON = {"the", "and", "for", "from", "with", "this", "that", "was", "were", "are", "been", "has", "have", "had", "not", "any", "his", "her", "its", "their", "your", "you", "who", "may", "shall", "such", "under", "which", "whether", "section", "act", "law"}
_SECTION = re.compile(r"\b(section|article)\s+(\d+[a-z]?)", re.IGNORECASE)
_ANY_ACT = re.compile(r"\b(act|sanhita|adhiniyam|constitution|code)\b", re.IGNORECASE)
_ABSENCE = re.compile(
    r"^(?:no (?:\w+ ){0,3}(?:passage|authority|material|source|provision)s?(?: \w+)?|the (?:supplied|retrieved) (?:passages|authorities|material|sources)(?: do| does) not(?: directly)?)"
    r" (?:address(?:es)?|covers?|states?|sets? out|explains?|discuss(?:es)?) (?P<topic>.+?)\.?$",
    re.IGNORECASE,
)
_DENIES = re.compile(r"\b(no|not|missing|absent|without)\b", re.IGNORECASE)


def _stems(text: str) -> set[str]:
    return {word[:7] for word in re.findall(r"[a-z]{3,}", text.lower()) if word not in _COMMON}


def related_source_ids(issue_text: str, own: Iterable[str], packets: dict[str, tuple[str, str]], precedents: set[str], limit: int = 6, excerpt: int = 700) -> list[str]:
    """Sources retained for other issues that share the most distinctive words with this one.

    A third of the places are kept for judgments: paragraphs of one long judgment otherwise
    crowd out the short statutory section that decides the point.
    """
    taken = set(own)
    words = {key: _stems(f"{label} {text[:excerpt]}") for key, (label, text) in packets.items()}
    frequency = Counter(word for found in words.values() for word in found)
    wanted = _stems(issue_text)
    scores = {
        key: sum(math.log(1 + len(words) / frequency[word]) for word in wanted & found) / math.sqrt(len(found) + 1)
        for key, found in words.items() if key not in taken
    }
    ranked = sorted((key for key, score in scores.items() if score > 0), key=lambda key: -scores[key])
    judgments = [key for key in ranked if key in precedents][: limit // 3]
    statutes = [key for key in ranked if key not in precedents][: limit - len(judgments)]
    return statutes + judgments


def reconcile_gaps(analyses: list[IssueAnalysis], packets: dict[str, tuple[str, str]]) -> None:
    """A gap must not call a source missing when another issue of the same case cites it.

    The open point is kept; only the claim that the source was not retrieved is corrected.
    """
    cited: dict[str, tuple[str, str, str]] = {}
    for analysis in analyses:
        for support in analysis.authority_support:
            for key in support.chunk_ids:
                if key in packets:
                    cited.setdefault(key, (packets[key][0], packets[key][1], analysis.issue))

    def find(kind: str, number: str, gap: str) -> tuple[str, str] | None:
        lowered = gap.lower()
        for label, text, issue in cited.values():
            reference = _SECTION.search(label)
            if not reference or (reference[1].lower(), reference[2].lower()) != (kind.lower(), number.lower()):
                continue
            act = re.split(r" act\b| sanhita| adhiniyam|,", label.lower())[0].removeprefix("indian ").strip()
            # Without an act's name the number alone is ambiguous, so the subject must match too.
            if (act and act in lowered) or (not _ANY_ACT.search(gap) and len(_stems(gap) & _stems(text)) >= 2):
                return label, issue
        return None

    for analysis in analyses:
        corrected: list[str] = []
        for gap in analysis.research_gaps:
            references = list(dict.fromkeys(match.groups() for match in _SECTION.finditer(gap)))
            found = [find(kind, number, gap) for kind, number in references]
            sources = list(dict.fromkeys(item for item in found if item))
            if sources and _DENIES.search(gap):
                note = "; ".join(f"{label} was retrieved and is cited under '{issue}'" for label, issue in sources)
                absence = _ABSENCE.match(gap.strip())
                gap = f"Not settled for this issue: {absence['topic']} ({note})." if absence and all(found) else f"{gap.rstrip('. ')} ({note})."
            corrected.append(gap)
        analysis.research_gaps = corrected
