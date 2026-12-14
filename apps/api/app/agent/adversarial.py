from __future__ import annotations

import re
from dataclasses import dataclass

from app.legal.fact_links import link_facts
from app.domain.models import (
    ArgumentAssessment, ArgumentPair, ArgumentSide, AuthoritySupport, BalancedIssueAssessment,
    CaseState, CaseTurnScenario, Contradiction, ContradictionStatus, ContradictionType,
    LegalArgument, MaterialFactAnalysis, Materiality, ResearchStatus,
)


@dataclass(frozen=True)
class ReasoningActivity:
    kind: str
    title: str
    summary: str
    metadata: dict[str, object]


def validate_adversarial_support(state: CaseState) -> list[str]:
    """Return propositions/scenarios carrying IDs absent from retained research."""
    known = {authority.id for authority in state.retrieved_authorities}
    invalid: list[str] = []
    for argument in state.legal_arguments:
        for support in argument.authority_support:
            if not support.chunk_ids or any(chunk_id not in known for chunk_id in support.chunk_ids):
                invalid.append(argument.id)
    for contradiction in state.contradictions:
        if any(authority_id not in known for authority_id in contradiction.authority_ids):
            invalid.append(contradiction.id)
    for fact in state.material_fact_analyses:
        if not fact.authority_ids or any(authority_id not in known for authority_id in fact.authority_ids):
            invalid.append(fact.id)
    for scenario in state.case_turn_scenarios:
        if not scenario.authority_ids or any(authority_id not in known for authority_id in scenario.authority_ids):
            invalid.append(scenario.id)
    return invalid


class AdversarialReasoningService:
    """Bounded, deterministic M4 stages sharing the M3 research packet."""
    def __init__(self, max_material_facts: int = 5, max_scenarios_per_issue: int = 3, max_total_scenarios: int = 8):
        self.max_material_facts = max_material_facts
        self.max_scenarios_per_issue = max_scenarios_per_issue
        self.max_total_scenarios = max_total_scenarios

    @staticmethod
    def _supports(state: CaseState, issue_id: str) -> list[AuthoritySupport]:
        analysis = next((item for item in state.issue_analyses if item.issue_id == issue_id), None)
        if not analysis:
            return []
        known = {authority.id for authority in state.retrieved_authorities}
        return [support for support in analysis.authority_support if support.chunk_ids and all(item in known for item in support.chunk_ids)]

    @staticmethod
    def _issue_text(state: CaseState, issue_id: str) -> str:
        issue = next((item for item in state.legal_issues if item.id == issue_id), None)
        return issue.category if issue else "the preliminary issue"

    def _detect_contradictions(self, state: CaseState) -> list[Contradiction]:
        # Deliberately narrow lexical test: an unresolved gift/loan question is uncertainty, not conflict.
        # One statement cannot contradict itself ("a loan rather than a gift"), and a denied gift is not a gift.
        facts = state.current_facts + state.disputed_facts
        denied = re.compile(r"\b(not|never|rather than|instead of|no)\b[^.]{0,20}\bgift")
        gifts = [fact for fact in facts if "gift" in fact.statement.lower() and "loan" not in fact.statement.lower() and not denied.search(fact.statement.lower())]
        loans = [fact for fact in facts if "loan" in fact.statement.lower() and "gift" not in fact.statement.lower()]
        if not loans or not gifts:
            return []
        return [Contradiction(
            id="contradiction-loan-gift", contradiction_type=ContradictionType.FACT_VS_FACT,
            left_ref=loans[0].id, right_ref=gifts[0].id,
            related_fact_ids=[loans[0].id, gifts[0].id], materiality=Materiality.HIGH,
            status=ContradictionStatus.UNRESOLVED,
            description="The current facts characterize the transfer both as a loan and as a gift.",
            explanation="These competing factual characterizations may affect whether a repayment obligation can be established.",
        )]

    async def run(self, state: CaseState):
        if state.research_status not in {ResearchStatus.COMPLETE, ResearchStatus.INCOMPLETE} or not state.retrieved_authorities:
            return

        state.legal_arguments.clear(); state.argument_pairs.clear(); state.argument_assessments.clear()
        state.material_fact_analyses.clear(); state.case_turn_scenarios.clear(); state.balanced_assessments.clear(); state.contradictions.clear()
        yield ReasoningActivity("argument_started", "Testing the current theory", "Constructing grounded primary and opposing interpretations from the same research packet.", {})

        for analysis in state.issue_analyses:
            supports = self._supports(state, analysis.issue_id)
            if not supports:
                continue
            issue_name = self._issue_text(state, analysis.issue_id)
            dependencies = list(dict.fromkeys(analysis.unresolved_facts + [item.question for item in state.missing_facts if analysis.issue_id in item.related_issue_ids]))
            recorded = state.current_facts + state.disputed_facts
            helpful, harmful = link_facts(analysis.supporting_facts, recorded), link_facts(analysis.adverse_facts, recorded)
            primary = LegalArgument(id=f"argument-{analysis.issue_id}-primary", issue_id=analysis.issue_id, side=ArgumentSide.PRIMARY,
                claim=f"The current account may support a {issue_name} theory, subject to the unresolved facts identified below.",
                supporting_fact_ids=helpful, adverse_fact_ids=harmful, authority_support=supports, assumptions=[], unresolved_dependencies=dependencies,
                strength="conditional", warnings=["This is grounded preliminary analysis, not an outcome prediction."])
            opposing = LegalArgument(id=f"argument-{analysis.issue_id}-opposing", issue_id=analysis.issue_id, side=ArgumentSide.OPPOSING,
                claim=f"The current facts do not yet establish every element relevant to the {issue_name} theory; the account may admit another interpretation.",
                supporting_fact_ids=harmful, adverse_fact_ids=helpful, authority_support=supports, assumptions=[], unresolved_dependencies=dependencies,
                strength="conditional", warnings=["Reported evidence descriptions have not been treated as inspected evidence."])
            state.legal_arguments.extend([primary, opposing])
            state.argument_pairs.append(ArgumentPair(id=f"pair-{analysis.issue_id}", issue_id=analysis.issue_id, primary_argument_id=primary.id, opposing_argument_id=opposing.id))
            state.argument_assessments.append(ArgumentAssessment(issue_id=analysis.issue_id, strongest_supporting_points=analysis.supporting_facts, strongest_weakening_points=analysis.adverse_facts, unresolved_questions=dependencies))
            yield ReasoningActivity("primary_argument", "Primary interpretation prepared", issue_name, {"issue_id": analysis.issue_id, "argument_id": primary.id})
            yield ReasoningActivity("opposing_argument", "Opposing interpretation prepared", issue_name, {"issue_id": analysis.issue_id, "argument_id": opposing.id})

        yield ReasoningActivity("contradiction_started", "Checking factual consistency", "Checking only for direct, referenced conflicts; unanswered questions remain uncertainties.", {})
        state.contradictions.extend(self._detect_contradictions(state))
        for item in state.contradictions:
            yield ReasoningActivity("contradiction", "Potential inconsistency identified", item.description, {"contradiction_id": item.id})
        yield ReasoningActivity("contradiction_completed", "Consistency check complete", f"Identified {len(state.contradictions)} direct contradiction(s).", {})

        yield ReasoningActivity("material_started", "Identifying key uncertainties", "Tracing unresolved facts to preliminary issues and retained authority.", {})
        candidates = list(state.missing_facts)
        for analysis in state.issue_analyses:
            supports = self._supports(state, analysis.issue_id)
            ids = sorted({chunk_id for support in supports for chunk_id in support.chunk_ids})
            for missing in candidates:
                if len(state.material_fact_analyses) >= self.max_material_facts:
                    break
                related = missing.related_issue_ids or [analysis.issue_id]
                if analysis.issue_id not in related:
                    continue
                existing = {item.fact_ref for item in state.material_fact_analyses}
                if missing.id in existing:
                    continue
                relevant_args = [arg.id for arg in state.legal_arguments if arg.issue_id == analysis.issue_id]
                item = MaterialFactAnalysis(id=f"material-{missing.id}", fact_ref=missing.id, issue_ids=[analysis.issue_id], description=missing.question,
                    current_status=missing.status, materiality=missing.materiality, why_material=f"It may alter the preliminary {self._issue_text(state, analysis.issue_id)} analysis under retained authority.",
                    authority_ids=ids, affects_arguments=relevant_args, potential_effect="May strengthen or weaken the competing conditional interpretations.")
                state.material_fact_analyses.append(item)
                yield ReasoningActivity("material_fact", "Material uncertainty identified", item.description, {"material_fact_id": item.id, "issue_id": analysis.issue_id})

        yield ReasoningActivity("scenario_started", "Exploring how the case could turn", "Generating a small set of conditional, authority-linked scenarios from material uncertainties.", {})
        seen: set[tuple[str, str, str]] = set()
        for material in state.material_fact_analyses:
            for changed_state, impact in (("supports the stated obligation or relevant element", "The primary interpretation may strengthen."), ("supports an alternative characterization or leaves the element unestablished", "The opposing interpretation may strengthen.")):
                if len(state.case_turn_scenarios) >= self.max_total_scenarios:
                    break
                issue_id = material.issue_ids[0]
                key = (issue_id, material.fact_ref, changed_state)
                if key in seen or sum(issue_id in scenario.issue_ids for scenario in state.case_turn_scenarios) >= self.max_scenarios_per_issue:
                    continue
                seen.add(key)
                number = len(state.case_turn_scenarios) + 1
                scenario = CaseTurnScenario(id=f"scenario-{number}", title=f"If {material.description.rstrip('?').lower()} is clarified",
                    issue_ids=[issue_id], triggering_fact=material.id, assumption=f"IF reliable material establishes that {changed_state}.", changed_fact_state=changed_state,
                    affected_arguments=material.affects_arguments, authority_ids=material.authority_ids, legal_impact=impact,
                    strengthens=[material.affects_arguments[0]] if "primary" in impact.lower() and material.affects_arguments else [],
                    weakens=[material.affects_arguments[-1]] if "primary" in impact.lower() and material.affects_arguments else [],
                    new_questions=["What do the actual communications or other material state?"], warnings=["No described evidence has been treated as inspected or conclusive."])
                state.case_turn_scenarios.append(scenario)
                yield ReasoningActivity("scenario", "Conditional case turn identified", scenario.title, {"scenario_id": scenario.id, "material_fact_id": material.id})
        yield ReasoningActivity("scenario_completed", "Case-turn review complete", f"Generated {len(state.case_turn_scenarios)} conditional scenario(s).", {})

        yield ReasoningActivity("balanced_started", "Balancing the interpretations", "Summarising both sides without predicting an outcome.", {})
        for pair in state.argument_pairs:
            primary = next(item for item in state.legal_arguments if item.id == pair.primary_argument_id)
            opposing = next(item for item in state.legal_arguments if item.id == pair.opposing_argument_id)
            material_ids = [item.id for item in state.material_fact_analyses if pair.issue_id in item.issue_ids]
            scenario_ids = [item.id for item in state.case_turn_scenarios if pair.issue_id in item.issue_ids]
            contradiction_ids = [item.id for item in state.contradictions if pair.issue_id in item.issue_ids]
            state.balanced_assessments.append(BalancedIssueAssessment(issue_id=pair.issue_id, primary_theory=primary.claim, opposing_theory=opposing.claim,
                strongest_supporting_points=next((item.strongest_supporting_points for item in state.argument_assessments if item.issue_id == pair.issue_id), []),
                strongest_weakening_points=next((item.strongest_weakening_points for item in state.argument_assessments if item.issue_id == pair.issue_id), []),
                material_fact_ids=material_ids, contradiction_ids=contradiction_ids, scenario_ids=scenario_ids,
                unresolved_questions=primary.unresolved_dependencies,
                preliminary_assessment="Both interpretations remain conditional on the unresolved, authority-linked material facts."))
            yield ReasoningActivity("balanced", "Balanced assessment completed", self._issue_text(state, pair.issue_id), {"issue_id": pair.issue_id})

        invalid = validate_adversarial_support(state)
        if invalid:
            state.legal_arguments = [item for item in state.legal_arguments if item.id not in invalid]
            state.case_turn_scenarios = [item for item in state.case_turn_scenarios if item.id not in invalid]
            state.warnings.append(f"Removed {len(invalid)} M4 item(s) with unsupported authority references.")
