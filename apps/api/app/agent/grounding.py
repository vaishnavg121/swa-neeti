"""Deterministic checks that keep an analysis consistent with its own record.

These run on what the models are given and what they return. They make no model calls and
never add a legal proposition.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Iterable

from app.domain.models import CaseState, FactStatus, IssueAnalysis, MaterialFact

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


# --- Whose point is it -----------------------------------------------------------------------

_SAYS = r"(?:say|state|claim|maintain|insist|contend|assert|believe|dispute|deny)"
_USER_SAYS = re.compile(rf"^you (?:also |now |still )?{_SAYS}\b", re.IGNORECASE)
_OTHER_SAYS = re.compile(r"^(?!you\b).*?\b(?:says|states|claims|maintains|insists|contends|asserts|believes|disputes|denies|alleges|argues|say|claim|allege)\b", re.IGNORECASE)
_FIRST_PERSON = re.compile(r"^(?:that )?(?:I|my|we|our)\b")
_MARK = re.compile(r"\s*[\[(]disputed[\])]", re.IGNORECASE)
_THEIR_WEAKNESS = re.compile(r"\b(?:his|her|its|their) (?:\w+ ){0,2}(?:account|claim|version|defence|explanation)s? (?:\w+ ){0,2}(?:unproven|unsupported|uncorroborated)\b", re.IGNORECASE)
_ATTRIBUTION = {"say", "says", "said", "state", "claim", "claims", "maintain", "insist", "contend", "assert", "believe", "dispute", "deny", "that", "the", "a", "an", "you", "your", "now", "also", "still"}


def asserted_by_user(fact: MaterialFact) -> bool:
    """True when the statement is the user's own account rather than a report of the other side's."""
    if _OTHER_SAYS.search(fact.statement):
        return False
    return bool(_USER_SAYS.search(fact.statement) or _FIRST_PERSON.search(fact.source_text.strip()))


def disputed_facts(state: CaseState) -> tuple[list[MaterialFact], list[MaterialFact]]:
    """Disputed facts the user asserts, and disputed facts the other side asserts."""
    disputed = [fact for fact in state.current_facts if fact.status == FactStatus.DISPUTED]
    disputed += [fact for fact in state.disputed_facts if fact.id not in {item.id for item in disputed}]
    mine = [fact for fact in disputed if asserted_by_user(fact)]
    return mine, [fact for fact in disputed if fact not in mine]


def _content(text: str) -> set[str]:
    return {word for word in re.findall(r"[a-z0-9]+", _MARK.sub("", text).lower()) if word not in _ATTRIBUTION}


def _restates(point: str, fact: MaterialFact) -> bool:
    """The point is the fact itself, with nothing added (an added weakness is a different point)."""
    said, recorded = _content(point), _content(fact.statement)
    return point.strip() == fact.id or bool(said) and said <= recorded and len(said) >= 0.6 * len(recorded)


def place_user_points(for_user: list[str], against_user: list[str], state: CaseState) -> tuple[list[str], list[str]]:
    """Put each side's disputed statements, and weaknesses in the other side's case, where they belong.

    That the other side contests a statement makes it disputed, not a point against the user.
    """
    mine, others = disputed_facts(state)
    theirs = [fact for fact in others if _OTHER_SAYS.search(fact.statement)]  # only clear reports of the other side

    def own(point: str) -> bool:
        return not _OTHER_SAYS.search(point) and any(_restates(point, fact) for fact in mine)

    def contested(point: str) -> bool:
        """Someone's assertion, or close to a recorded dispute. A model may mark every fact as disputed."""
        words = _content(point)
        return bool(_USER_SAYS.search(point) or _OTHER_SAYS.search(point)) or any(len(words & _content(fact.statement)) >= 0.5 * len(words) for fact in mine + others)

    def mark(point: str) -> str:
        plain = _MARK.sub("", point).strip()
        if own(point) or plain != point.strip() and contested(plain):
            return f"{plain} (disputed)"
        return plain

    def helps_user(point: str) -> bool:
        return own(point) or bool(_THEIR_WEAKNESS.search(point)) and not re.search(r"\byou", point, re.IGNORECASE)

    def helps_other(point: str) -> bool:
        # "You dispute the dealer's claim that X" records X as the dealer's claim too.
        return any(_restates(point, fact) for fact in (theirs + mine if _OTHER_SAYS.search(point) else theirs))

    def combine(stay: list[str], arrive: list[str]) -> list[str]:
        have = [_content(point) for point in stay]
        return [mark(point) for point in stay + [point for point in arrive if _content(point) not in have]]

    return (combine([point for point in for_user if not helps_other(point)], [point for point in against_user if helps_user(point)]),
            combine([point for point in against_user if not helps_user(point)], [point for point in for_user if helps_other(point)]))


# --- Admissions ------------------------------------------------------------------------------

_ADMITS = re.compile(r"\b(?:admits?|admitted|concedes?|conceded)\b(?! (?:to|into) (?:a |the )?hospital)", re.IGNORECASE)
_USER_ADMITS = re.compile(r"\byou(?:rself)?(?: \w+){0,2} (?:admit|concede)", re.IGNORECASE)
_HYPOTHETICAL = re.compile(r"\b(?:if|unless|whether|may|might|could|would|should|not|never|no|nor|has yet)\b", re.IGNORECASE)
_RECORDED = re.compile(r"\b(?:admit\w*|conced\w*|confess\w*|acknowledg\w*|accept(?:s|ed)|agreed|owes?|my (?:fault|mistake))\b", re.IGNORECASE)
_ADMITS_OWN_ACT = re.compile(r",?\s+(?:admits?|admitted|concedes?|conceded) (?:that )?(?:it|he|she|they)(?= )", re.IGNORECASE)


def attribute_admissions(text: str, record: str) -> str:
    """Give an invented admission back to the user, who is the only one who said it.

    "The centre admits it never tested X" becomes "The centre, you say, never tested X".
    """
    for sentence in unrecorded_admissions([text], record):
        text = text.replace(sentence, _ADMITS_OWN_ACT.sub(", you say,", sentence))
    return text


def unrecorded_admissions(passages: Iterable[str], record: str) -> list[str]:
    """Sentences saying the other party admits something when the case record has no admission.

    Deliberately cautious: any wording in the record that could be an admission settles it.
    """
    if _RECORDED.search(record):
        return []
    found = []
    for passage in passages:
        for sentence in re.split(r"(?<=[.!?])\s+", passage):
            match = _ADMITS.search(sentence)
            if match and not _USER_ADMITS.search(sentence) and not _HYPOTHETICAL.search(sentence[:match.start()]):
                found.append(sentence.strip())
    return found
