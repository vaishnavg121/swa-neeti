from app.agent.adversarial import AdversarialReasoningService, validate_adversarial_support
from app.domain.models import CaseState


async def evaluate_m4(states: list[CaseState]) -> dict[str, int]:
    keys = ("cases_evaluated", "issues_analyzed", "primary_arguments_generated", "opposing_arguments_generated", "valid_authority_references", "invalid_authority_references", "contradictions_detected", "false_contradiction_cases", "material_facts_identified", "scenarios_generated", "scenarios_with_valid_material_fact_origin", "invented_facts", "invented_evidence_claims", "fabricated_citations", "unknown_corpus_authority_fabrication")
    metrics = {key: 0 for key in keys}
    for state in states:
        async for _ in AdversarialReasoningService().run(state):
            pass
        metrics["cases_evaluated"] += 1; metrics["issues_analyzed"] += len(state.balanced_assessments)
        metrics["primary_arguments_generated"] += sum(item.side.value == "primary" for item in state.legal_arguments)
        metrics["opposing_arguments_generated"] += sum(item.side.value == "opposing" for item in state.legal_arguments)
        invalid = validate_adversarial_support(state)
        metrics["invalid_authority_references"] += len(invalid)
        metrics["valid_authority_references"] += sum(len(item.authority_ids) for item in state.case_turn_scenarios if item.id not in invalid)
        metrics["contradictions_detected"] += len(state.contradictions); metrics["material_facts_identified"] += len(state.material_fact_analyses)
        metrics["scenarios_generated"] += len(state.case_turn_scenarios)
        origins = {item.id for item in state.material_fact_analyses}
        metrics["scenarios_with_valid_material_fact_origin"] += sum(item.triggering_fact in origins for item in state.case_turn_scenarios)
    return metrics
