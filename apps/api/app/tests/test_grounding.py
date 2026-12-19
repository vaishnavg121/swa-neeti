"""Deterministic checks that keep an analysis consistent with its own record."""
from __future__ import annotations

import pytest

from app.agent.grounding import reconcile_gaps
from app.agent.research_nodes import LLMBasedLegalAnalyst, LLMBasedPreliminarySynthesis
from app.domain.models import AuthoritySupport, CaseState, IssueAnalysis, LegalAuthority, LegalIssue

SECTION_18 = ("Limitation Act, 1963, Section 18", "Where, before the expiration of the prescribed period for a suit, an acknowledgment of liability has been made in writing signed by the party, a fresh period of limitation shall be computed.")
FILLER = {f"judgment-{n}": ("Long Judgment v. State, 2021", f"The limitation period for a suit for recovery was considered at length in paragraph {n}.") for n in range(12)}


def _analysis(issue: LegalIssue, chunk_ids: list[str], gaps: list[str] | None = None) -> IssueAnalysis:
    return IssueAnalysis(issue_id=issue.id, issue=issue.category, preliminary_assessment="Conditional.", uncertainty="Open.", research_gaps=gaps or [],
                         authority_support=[AuthoritySupport(proposition="A rule.", chunk_ids=chunk_ids, citation_labels=[], support_strength="direct")])


@pytest.mark.asyncio
async def test_an_issue_sees_and_may_cite_a_source_retrieved_for_a_related_issue():
    acknowledgment = LegalIssue(id="issue-1", category="Acknowledgment of debt", explanation="He emailed that he still owes the money.", confidence="high")
    limitation = LegalIssue(id="issue-2", category="Limitation period for a recovery suit", explanation="Whether the acknowledgment restarts the period.", confidence="high")
    packets = {"s18": SECTION_18, "art19": ("Limitation Act, 1963, Article 19 of the Schedule", "For money lent: three years from when the loan is made."), **FILLER}
    state = CaseState(raw_intake="I lent money.", legal_issues=[acknowledgment, limitation],
                      retrieved_authorities=[LegalAuthority(id=key, title=label, provenance="corpus", citation=label) for key, (label, _) in packets.items()])
    prompts: dict[str, str] = {}

    class Analyst:
        async def structured(self, *, system_prompt, user_prompt, schema, **kwargs):
            issue = acknowledgment if "ISSUE: Acknowledgment" in user_prompt else limitation
            prompts[issue.id] = user_prompt
            analysis = _analysis(issue, ["s18"])
            analysis.authority_support.append(AuthoritySupport(proposition="Invented.", chunk_ids=["never-retrieved"], citation_labels=[], support_strength="direct"))
            return analysis

    analyst = LLMBasedLegalAnalyst(Analyst())
    analyses = await analyst.analyse(state, {}, [], authority_texts=FILLER | {k: v for k, v in packets.items() if k not in FILLER},
                                     issue_authority_ids={"issue-1": ["s18"], "issue-2": ["art19", "art19"]})
    own, related = prompts["issue-2"].split("ALSO RETRIEVED FOR RELATED ISSUES")
    assert "[art19]" in own and own.count("[art19]") == 1 and "[s18]" not in own
    assert "[s18]" in related
    assert related.count("[judgment-") <= analyst.max_related_authorities
    known = {authority.id for authority in state.retrieved_authorities}
    for analysis in analyses:
        assert [support.chunk_ids for support in analysis.authority_support] == [["s18"]]
        assert {key for support in analysis.authority_support for key in support.chunk_ids} <= known


@pytest.mark.parametrize(("gap", "expected"), [
    # Wording taken from a live run on 2026-12-19.
    ("No supplied passage addresses Section 18 acknowledgment of debt or its effect on limitation.", "Not settled for this issue: Section 18 acknowledgment of debt or its effect on limitation ("),
    ("The retrieved passages do not address the effect of part payment under Section 18 of the Limitation Act, 1963.", "Not settled for this issue: the effect of part payment under Section 18 of the Limitation Act, 1963 ("),
])
def test_a_gap_never_calls_a_source_missing_that_another_issue_cites(gap, expected):
    first = LegalIssue(id="issue-1", category="Acknowledgment of debt", explanation="", confidence="high")
    second = LegalIssue(id="issue-2", category="Limitation", explanation="", confidence="high")
    analyses = [_analysis(first, ["s18"]), _analysis(second, [], [gap])]
    reconcile_gaps(analyses, {"s18": SECTION_18})
    corrected = analyses[1].research_gaps[0]
    assert corrected.startswith(expected)
    assert "Limitation Act, 1963, Section 18 was retrieved and is cited under 'Acknowledgment of debt'" in corrected


@pytest.mark.parametrize("gap", [
    "No supplied passage addresses Section 5 condonation of delay.",
    "No supplied passage addresses Section 18 of the Consumer Protection Act.",
    "No supplied passage addresses Section 18 on the passing of property in goods.",
    "Whether the email is a signed acknowledgment under Section 18 of the Limitation Act.",
])
def test_real_gaps_are_left_alone(gap):
    issue = LegalIssue(id="issue-1", category="Acknowledgment of debt", explanation="", confidence="high")
    analyses = [_analysis(issue, ["s18"], [gap])]
    reconcile_gaps(analyses, {"s18": SECTION_18})
    assert analyses[0].research_gaps == [gap]


def test_the_summary_is_told_which_sources_each_issue_cites():
    issue = LegalIssue(id="issue-1", category="Acknowledgment of debt", explanation="", confidence="high")
    analysis = _analysis(issue, ["s18"])
    analysis.authority_support[0].citation_labels = [SECTION_18[0]]
    prompt = LLMBasedPreliminarySynthesis(None).build_prompt(CaseState(raw_intake="I lent money.", legal_issues=[issue], issue_analyses=[analysis]))
    assert "SOURCES CITED: Limitation Act, 1963, Section 18" in prompt
