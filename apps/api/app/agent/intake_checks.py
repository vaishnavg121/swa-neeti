"""Deterministic checks on what case intake recorded.

A model sometimes lists something in the timeline and leaves it out of the facts, and later
stages read only the facts. These checks copy it across. They use only text the user wrote,
make no model calls and never add law.
"""
from __future__ import annotations

import re
from collections.abc import Iterable

from app.agent.grounding import _COMMON, _OTHER_SAYS, _content, _stems
from app.domain.models import CaseEvent, CaseState, FactStatus, MaterialFact

_UPDATES = "LATER UPDATES FROM THE USER"
_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
_FULL_DATE = re.compile(rf"\b\d{{1,2}}(?:st|nd|rd|th)? {_MONTH},? \d{{4}}\b", re.IGNORECASE)
_QUOTE = re.compile(r"[\"\u201c]([^\"\u201c\u201d]{8,300})[\"\u201d]")
_SMALL = _COMMON | {"on", "by", "in", "is", "of", "to", "at", "as", "he", "she", "it", "they", "me", "my", "we", "i", "only"}
# "The agreement says ..." reports a document, not the other side's claim.
_DOCUMENT_SAYS = re.compile(r"^[^.]*?\b(?:agreement|contract|deed|policy|warranty|notice|letter|e-?mail|message|invoice|bill|receipt|it) (?:also |now )?(?:says|states)\b", re.IGNORECASE)


def _plain(text: str) -> str:
    """Letters and digits only, so spacing, quote marks and punctuation do not matter."""
    return " ".join(re.findall(r"\w+", text.lower()))


def _within(part: str, whole: str) -> bool:
    return bool(part) and f" {part} " in f" {whole} "


def _words(text: str) -> set[str]:
    return _content(text) - _SMALL


def _covers(fact: MaterialFact, event: CaseEvent) -> bool:
    """The fact already says what the event says: the same passage, or nearly all its words."""
    event_source, date = _plain(event.source_text), _plain(event.date_text or "")
    if _within(event_source, _plain(fact.source_text)):
        return True
    # A quote may skip words: "On 10 August 2025 I bought a washing machine ... and paid by UPI".
    parts = [part for part in map(_plain, re.split(r"\.\.\.|\u2026", fact.source_text)) if part]
    if parts and all(_within(part, event_source) for part in parts):
        if sum(map(len, parts)) >= 0.6 * len(event_source) or _within(date, _plain(fact.statement)):
            return True
    words = _words(event.description)
    return len(words & _words(fact.statement)) >= 0.75 * len(words)


def _statement(event: CaseEvent) -> str:
    """The event's own description, with its date and any words the user quoted."""
    text = event.description.strip().rstrip(".")
    date = (event.date_text or "").strip()
    if date and _within(_plain(date), _plain(event.source_text)) and not _within(_plain(date), _plain(text)):
        text += f" ({date})"
    quoted = [quote for quote in _QUOTE.findall(event.source_text) if not _within(_plain(quote), _plain(text))]
    return text + "".join(f': "{quote.strip()}"' for quote in quoted[:1]) + ("" if quoted else ".")


def restore_timeline_facts(facts: list[MaterialFact], events: Iterable[CaseEvent], raw_intake: str, superseded: Iterable[MaterialFact] = ()) -> list[MaterialFact]:
    """Facts plus what the timeline has and the facts lack.

    Cautious: the event must quote the user's own text, must bring no number that is not in that
    quote, and must not touch anything the user corrected or updated later.
    """
    description, _, updates = raw_intake.partition(_UPDATES)
    everything, original, later = _plain(raw_intake), _plain(description), _stems(updates.partition(":")[2])
    kept = [fact.model_copy() for fact in facts]
    replaced = list(superseded)
    taken = {fact.id for fact in [*kept, *replaced]}
    for event in events:
        source = _plain(event.source_text)
        if not _within(source, everything) or len(source.split()) < 4:
            continue
        if _within(source, original) and len(_stems(event.source_text) & later) >= 2:
            continue  # the user said something later about this
        if any(_covers(fact, event) for fact in replaced):
            continue
        covering = [fact for fact in kept if _covers(fact, event)]
        if covering:
            # The fact is there but lost its date: "You bought a washing machine" (10 August 2025).
            dates = _FULL_DATE.findall(event.source_text)
            same = [fact for fact in covering if _within(_plain(fact.source_text), source) or _within(source, _plain(fact.source_text))]
            if len(dates) == 1 and same and not any(_within(_plain(dates[0]), _plain(fact.statement)) for fact in covering) and _FULL_DATE.findall(same[0].source_text) == dates:
                same[0].statement = f"{same[0].statement.strip().rstrip('.')} ({dates[0]})."
            continue
        if not set(re.findall(r"\d+", event.description)) <= set(re.findall(r"\d+", f"{event.source_text} {event.date_text or ''}")):
            continue
        number = 1
        while f"fact-timeline-{number}" in taken:
            number += 1
        taken.add(f"fact-timeline-{number}")
        contested = _OTHER_SAYS.search(event.description) and not _DOCUMENT_SAYS.search(event.description)
        kept.append(MaterialFact(
            id=f"fact-timeline-{number}", statement=_statement(event), source_text=event.source_text,
            status=FactStatus.DISPUTED if contested else FactStatus.ESTABLISHED))
    return kept


# --- A debt acknowledged in writing ----------------------------------------------------------

_ACKNOWLEDGES = re.compile(r"\b(?:acknowledg(?:e|es|ed|ing)|admit(?:s|ted|ting)?|(?:still|know i|knows he|knows she|knows they) owes?|owes? (?:you|me|the|him|her|them)|i owe)\b", re.IGNORECASE)
_IN_WRITING = re.compile(r"\b(?:e-?mail(?:s|ed)?|whats ?app|sms|text(?:ed| messages?)|messages?|messaged|letters?|wrote|writes|in writing|written (?:acknowledge?ment|admission|note))\b", re.IGNORECASE)
_DEBT = re.compile(r"\b(?:ow(?:e|es|ed|ing)|debts?|loans?|dues|liabilit(?:y|ies)|borrowed|repay(?:ment)?)\b", re.IGNORECASE)
_NOT_DONE = re.compile(r"\b(?:not|never|no|refus\w+|den(?:y|ies|ied|ying)|without|\w+n't|if|whether|unless)\b[^.;\"]*?\b(?:acknowledg\w*|admit\w*|admission|owes?)\b", re.IGNORECASE)


def written_acknowledgment(state: CaseState) -> bool:
    """Whether the case records that someone acknowledged a debt in writing."""
    passages = [f"{fact.statement} {fact.source_text}" for fact in state.current_facts] + [f"{event.description} {event.source_text}" for event in state.events]
    return any(_ACKNOWLEDGES.search(text) and _IN_WRITING.search(text) and _DEBT.search(text) and not _NOT_DONE.search(text) for text in (item.replace("\u2019", "'") for item in passages))


_LIMITATION = re.compile(r"\blimitation\b|\btime[- ]?(?:limit|bar)", re.IGNORECASE)
_RECOVERY = re.compile(r"\b(?:recover\w*|repay\w*|debts?|loans?|dues)\b", re.IGNORECASE)
ACKNOWLEDGMENT_QUERY = "Section 18 Limitation Act acknowledgment of liability in writing"


def acknowledgment_issue_id(state: CaseState) -> str | None:
    """The issue that a written acknowledgment matters to: limitation, otherwise recovery of the debt."""
    if not written_acknowledgment(state):
        return None
    for pattern in (_LIMITATION, _RECOVERY):
        for texts in ([(issue.id, issue.category) for issue in state.legal_issues], [(issue.id, issue.explanation) for issue in state.legal_issues]):
            match = next((issue_id for issue_id, text in texts if pattern.search(text)), None)
            if match:
                return match
    return None
