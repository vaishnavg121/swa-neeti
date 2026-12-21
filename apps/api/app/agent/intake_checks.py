"""Deterministic checks on what case intake recorded.

A model sometimes leaves a statement out of the facts, and later stages read only the facts.
These checks copy it across from the timeline or from the description itself. They use only text the user wrote,
make no model calls and never add law.
"""
from __future__ import annotations

import re
from collections.abc import Iterable

from app.agent.grounding import _ATTRIBUTION, _COMMON, _OTHER_SAYS, _content, _stems
from app.domain.models import CaseEvent, CaseState, FactStatus, MaterialFact, Party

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


# --- Statements in the description that no fact covers -----------------------------------------

_ABBREVIATION = re.compile(r"(?:\b(?:mr|mrs|ms|dr|prof|adv|shri|smt|rs|no|nos|st|sr|jr|co|ltd|pvt|vs?|sec|approx|m/s)|\b[a-z])\.$", re.IGNORECASE)
_WHEN = r"(?:(?:on|in|by|since|after|from|around) (?:[\w/-]+ ){0,3}\d{2,4},? )?"
_CLAIMS = r"(?:says|claims|maintains|insists|contends|alleges|argues|disputes|denies|are (?:saying|claiming)|is (?:saying|claiming)|say|claim|insist|argue|dispute|deny|claimed|alleged|denied|disputed|argued|insisted)"
_TOLD = r"(?:said|replied|promised|admitted|told (?:me|us)|(?:sent|wrote) (?:me |us )?(?:an? )?(?:[\w-]+ ){0,2}(?:e-?mail|message|letter|text|reply|notice)s? (?:saying|stating|that says))"
_OTHER_SENTENCE = re.compile(rf"^(?:(?:and|but|however|then),? )?(?P<when>{_WHEN})(?P<who>[\w.'& -]{{2,60}}?) (?:has |have )?(?:also |now |still |then |later |only ){{0,2}}(?P<verb>{_CLAIMS}|{_TOLD})\b", re.IGNORECASE)
_REPLY_SENTENCE = re.compile(r"^(?:(?:and|but|however),? )?i (?:also |now |still |do |strongly ){0,2}(?:say|dispute|deny|disagree|maintain|insist|reject|contest)\b", re.IGNORECASE)
_PEOPLE_VERBS = r"(?:pay|respond|reply|answer|tak|pick|com|talk|attend|giv|send|speak|liv|contact|visit|deliver|supply|go|call)"
_DEFECT_SENTENCE = re.compile(rf"\b(?:stop(?:s|ped) (?!{_PEOPLE_VERBS}\w*ing\b)\w+ing|(?:is|was|are|were|has been) (?:defective|faulty|broken|leaking|cracked|overheating)|(?:is|was) not working|(?:does|did)(?: not|n't) (?:work|turn on|switch on|start)|won't (?:turn on|switch on|start)|broke down|keeps? (?:leaking|breaking|overheating|tripping)|(?:started|began) (?:leaking|cracking|overheating))\b", re.IGNORECASE)
_PLURAL_VERBS = {"say", "claim", "insist", "argue", "dispute", "deny"}
_PRONOUNS = {"he", "she", "they"}
_ROLES = {"landlord", "landlady", "owner", "tenant", "licensor", "licensee", "borrower", "lender", "seller", "buyer", "dealer", "builder", "developer", "company", "employer", "bank", "insurer", "shop", "store", "contractor", "centre", "center", "manufacturer", "airline", "hospital", "agency", "platform", "hr"}
# Someone else may have been speaking: "he" after a sentence about a lawyer is not the other side.
_OUTSIDERS = re.compile(r"\b(?:lawyer|advocate|police|officer|neighbou?r|witness|doctor|technician|plumber|electrician|mechanic|friend|father|mother|brother|sister|wife|husband|uncle|aunt|cousin|son|daughter|colleague|judge|court)s?\b", re.IGNORECASE)
_LEAD_WORDS = {"The", "It", "From", "In", "On", "My", "After", "Since", "A", "An", "This", "That", "These", "Its", "His", "Her", "Their", "Within", "When", "Both", "One", "Two"}
_DISPUTED_ALREADY = re.compile(r"\b(?:deduct|alleg|refus|reject|claim|charg)", re.IGNORECASE)  # something the user can be answering
_MAX_ADDED = 8


def _sentences(text: str) -> list[str]:
    found: list[str] = []
    for line in text.splitlines():
        start = 0
        for stop in re.finditer(r"[.!?][\"\u201d')]*(?=\s|$)", line):
            if stop.group().startswith(".") and _ABBREVIATION.search(line[start:stop.start() + 1]) and stop.end() < len(line):
                continue
            found.append(line[start:stop.end()].strip())
            start = stop.end()
        found.append(line[start:].strip())
    return [item for item in found if item]


def _to_second_person(text: str) -> str:
    """"when I moved in" -> "when you moved in", outside quotation marks."""
    swaps = (("I was", "you were"), ("I am", "you are"), ("I'm", "you are"), ("I", "you"), ("me", "you"), ("my", "your"), ("mine", "yours"), ("myself", "yourself"))
    pieces = re.split(r"([\"\u201c][^\"\u201c\u201d]*[\"\u201d])", text.replace("\u2019", "'"))
    for index in range(0, len(pieces), 2):
        for old, new in swaps:
            pieces[index] = re.sub(rf"(?<![\w']){re.escape(old)}(?![\w])", new, pieces[index], flags=re.IGNORECASE)
    return "".join(pieces)


def _is_other_side(who: str, others: list[Party]) -> bool:
    words = set(re.findall(r"[a-z]+", who.lower())) - _COMMON - {"mr", "mrs", "ms", "dr", "a", "an", "my"}
    if not words or re.search(r"\S\s+(?:my|our|your|his|her|their)\b", who, re.IGNORECASE) or words & {"i", "we", "agreement", "contract", "policy", "warranty", "law", "act"}:
        return False
    known = {word for party in others for word in re.findall(r"[a-z]+", f"{party.name_or_description} {party.role}".lower())} - _COMMON
    return bool(words & (known | _ROLES)) and not (_OUTSIDERS.search(who) and not words & known)


def _states(fact: MaterialFact, clause: str) -> bool:
    words = _stems(clause) - _stems(" ".join(_ATTRIBUTION) + " now still also himself myself yourself")
    words |= set(re.findall(r"\d[\d,]*", clause))
    recorded = _stems(fact.statement) | set(re.findall(r"\d[\d,]*", fact.statement))
    return not words or len(words & recorded) >= 0.6 * len(words)


def _reports_same_message(fact: MaterialFact, sentence: str) -> bool:
    """A paraphrase of the same dated passage: "He emailed on 20 June 2025 acknowledging the debt"."""
    source, passage = _plain(fact.source_text), _plain(sentence)
    dates = [_plain(date) for date in _FULL_DATE.findall(sentence)]
    return (_within(source, passage) or _within(passage, source)) and any(_within(date, _plain(fact.statement)) for date in dates)


def restore_reported_statements(facts: list[MaterialFact], raw_intake: str, parties: Iterable[Party] = (), superseded: Iterable[MaterialFact] = ()) -> list[MaterialFact]:
    """Facts plus what the description plainly reports and no fact covers.

    Only three kinds of sentence count: what the other side says, the user's reply to it, and a
    defect. Each is kept in the user's own words, names who says it, and draws no conclusion.
    Anything unclear is left out: questions, conditions, other speakers, and whatever the user
    corrected or updated later.
    """
    description, _, updates = raw_intake.partition(_UPDATES)
    later = _stems(updates.partition(":")[2])
    others = [party for party in parties if party.role.lower() != "user" and not re.match(r"(?:you|the user|user|i|me|person seeking analysis)\b", party.name_or_description.strip(), re.IGNORECASE)]
    kept, replaced = list(facts), list(superseded)
    taken = {fact.id for fact in [*kept, *replaced]}
    previous, added, heard = "", 0, False
    for sentence in _sentences(description):
        before, previous = previous, sentence
        plain = sentence.replace("\u2019", "'")
        if added >= _MAX_ADDED or plain.endswith("?") or len(plain) > 500 or re.search(r"\bwe\b|\bus\b|\bours?\b", re.sub(r"[\"\u201c].*?[\"\u201d]", "", plain), re.IGNORECASE):
            continue
        other = _OTHER_SENTENCE.match(plain)
        if other:
            pronoun = other["who"].lower() in _PRONOUNS
            if pronoun and len(others) != 1:
                continue  # unclear who is speaking
            if pronoun and _OUTSIDERS.search(before) and not any(_is_other_side(name, others) for name in _OUTSIDERS.findall(before)):
                continue
            if not pronoun and not _is_other_side(other["who"], others):
                continue
            if other["verb"].lower() in _PLURAL_VERBS and other["who"].lower() != "they" and not other["who"].lower().endswith("s"):
                continue  # "The insurer rejected my claim" reports no statement
            who, rest = other["who"], plain[other.end("who"):]
            if pronoun:
                who = others[0].name_or_description
                if other["verb"].lower() in _PLURAL_VERBS:  # "They say" -> "Zenith Ltd says"
                    rest = re.sub(rf"\b{other['verb']}\b", "denies" if other["verb"].lower() == "deny" else f"{other['verb']}s", rest, count=1)
            text = plain[other.start("when"):other.start("who")] + who + rest
            status = FactStatus.DISPUTED if re.fullmatch(_CLAIMS, other["verb"], re.IGNORECASE) else FactStatus.ESTABLISHED
            heard = True
        elif _REPLY_SENTENCE.match(plain) and (heard or _DISPUTED_ALREADY.search(description[:description.find(sentence)])):
            text, status = re.sub(r"^(?:and|but|however),? ", "", plain, flags=re.IGNORECASE), FactStatus.DISPUTED
            answered = _OTHER_SENTENCE.match(before.replace("\u2019", "'"))
            if answered and not (answered["who"].lower() in _PRONOUNS or _is_other_side(answered["who"], others)):
                answered = None
            if not answered and re.match(r"i (?:\w+ )?\w+ (?:this|that|it)\b(?=\W|$| (?:because|as|since)\b)", text, re.IGNORECASE):
                continue  # unclear what is disputed
            if answered:  # "I dispute this" -> what is disputed
                who = answered["who"][0].lower() + answered["who"][1:] if re.match(r"(?:the|my|he|she|they)\b", answered["who"], re.IGNORECASE) else answered["who"]
                text = re.sub(r"^(i (?:\w+ )?(?:dispute|deny|reject|contest)) (?:this|that|it)\b", rf"\1 what {who} said", text, flags=re.IGNORECASE)
        elif _DEFECT_SENTENCE.search(plain) and not re.match(r"(?:if|unless|whether|i|he|she|they|can|please)\b", plain, re.IGNORECASE):
            first = plain.split()[0]
            text, status = f"You say that {first.lower() if first in _LEAD_WORDS else first}{plain[len(first):]}", FactStatus.ESTABLISHED
        else:
            continue
        if len(_stems(sentence) & later) >= 2:
            continue
        # "X and that Y" makes two statements; keep only what is missing.
        clauses = re.split(r",? and that ", text) if not _QUOTE.search(text) else [text]
        lead = re.match(r"(?P<lead>.*?\b(?:says?|claims?|told (?:me|us)|insists?|maintains?|said))\b(?: that)? ", clauses[0], re.IGNORECASE) if len(clauses) > 1 else None
        if len(clauses) > 1 and not lead:
            clauses = [text]
        missing = [clause for clause in clauses if not any(_states(fact, clause) for fact in [*kept, *replaced])]
        if status == FactStatus.ESTABLISHED and any(_reports_same_message(fact, sentence) for fact in kept):
            continue
        if not missing:
            continue
        if lead and clauses[0] not in missing:
            missing[0] = f"{lead['lead']} that {missing[0]}"
        text = _to_second_person(" and that ".join(missing)).strip()
        text = text[0].upper() + text[1:]
        # "I dispute this because ..." needs the sentence before it to make sense.
        source = sentence
        if re.match(r"(?:and |but )?i \w+ (?:this|that|it)\b", plain, re.IGNORECASE) and f"{before} {sentence}" in description:
            source = f"{before} {sentence}"
        number = 1
        while f"fact-said-{number}" in taken:
            number += 1
        taken.add(f"fact-said-{number}")
        added += 1
        kept.append(MaterialFact(id=f"fact-said-{number}", statement=text if text[-1] in ".!\"\u201d" else f"{text}.", source_text=source, status=status))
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
