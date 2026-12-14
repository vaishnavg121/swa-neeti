"""Content of one corpus search, recorded exactly as the retrieval services computed it.

The workspace shows these records under "Keyword retrieval", "Semantic retrieval" and
"Hybrid ranking". Nothing here is derived for display: a score that was not computed is None.
"""
from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

SEMANTIC_UNAVAILABLE = "Semantic search was not available for this search, so only keywords were used."
KEYWORD_METHOD = "Term coverage: the share of the search terms that appear in the passage"


class TraceCandidate(BaseModel):
    authority_id: str
    label: str
    exact_reference: bool = False
    keyword_score: float | None = None
    keyword_rank: int | None = None
    semantic_score: float | None = None
    semantic_rank: int | None = None
    fusion_score: float | None = None
    final_score: float | None = None
    final_rank: int | None = None
    retained: bool = False


class RetrievalTrace(BaseModel):
    corpus: Literal["statutes", "judgments"]
    query: str
    terms: list[str] = Field(default_factory=list)
    keyword_method: str = KEYWORD_METHOD
    semantic_model: str | None = None  # None when semantic search did not run
    ranking_method: str
    passages_searched: int = 0
    keyword_matches: int = 0
    semantic_matches: int = 0
    latency_ms: float | None = None
    filters: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    candidates: list[TraceCandidate] = Field(default_factory=list)
    # Set by the research loop, which knows why the search was made.
    purpose: Literal["research", "follow_up"] = "research"
    question_id: str | None = None
    question: str | None = None
    issue_id: str | None = None
    iteration: int | None = None
    reused: bool = False  # identical query already answered earlier in the same run


TOP_FINAL, TOP_SIGNAL = 8, 3


def choose_candidates(final: list[UUID], keyword: list[UUID], semantic: list[UUID]) -> list[UUID]:
    """The top of the final ranking plus the top of each signal, without duplicates."""
    return list(dict.fromkeys([*final[:TOP_FINAL], *keyword[:TOP_SIGNAL], *semantic[:TOP_SIGNAL]]))
