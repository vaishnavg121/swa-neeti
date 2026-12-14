"""Resolve the facts an issue analysis names back to facts in the case record.

The analyst returns facts as text (or as ids). A relationship is only drawn when the text can
be matched to a recorded statement; anything else is left unlinked rather than guessed.
"""
from __future__ import annotations

import re
from collections.abc import Iterable

from app.domain.models import MaterialFact

_STOP = {"a", "an", "and", "as", "at", "be", "by", "for", "from", "in", "is", "it", "of", "on", "or", "that", "the", "this", "to", "was", "were", "with", "user", "you", "your", "i", "my", "has", "have", "had"}
MATCH_THRESHOLD = 0.5


def _terms(text: str) -> set[str]:
    return {word for word in re.findall(r"[a-z0-9₹]+", text.casefold().replace(",", "")) if word not in _STOP}


def link_facts(references: Iterable[str], facts: list[MaterialFact]) -> list[str]:
    """Ids of the recorded facts named by ``references`` (ids or text), without duplicates."""
    by_id = {fact.id: fact for fact in facts}
    terms = {fact.id: _terms(fact.statement) for fact in facts}
    linked: list[str] = []
    for reference in references:
        if reference in by_id:
            linked.append(reference)
            continue
        words = _terms(reference)
        scored = [(len(words & other) / max(len(words | other), 1), fact_id) for fact_id, other in terms.items()]
        best = max(scored, default=(0.0, ""))
        if best[0] >= MATCH_THRESHOLD:
            linked.append(best[1])
    return list(dict.fromkeys(linked))
