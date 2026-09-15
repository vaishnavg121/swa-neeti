from typing import List, Dict
from app.domain.models import CaseState
from app.legal.corpus import CorpusCapabilities
from app.agent.context_builder import ResearchContextBuilder
from app.agent.issue_planner import IssuePlanner
from app.agent.statute_planner import StatutePlanner
from app.legal.relevance import RelevanceEvaluator, ValidatedStatuteAuthority
from app.legal.sufficiency import ResearchSufficiencyService
from app.legal.research_models import PrecedentResearchSeed

async def run_c2_issue_directed_research(state: CaseState, provider, retrieval_tool, capabilities: CorpusCapabilities):
    """
    Executes the C2 structured research pipeline.
    Does NOT mutate canonical CaseState.case_revision.
    """
    ctx = ResearchContextBuilder.for_case(state, capabilities)
    
    issue_planner = IssuePlanner(provider)
    candidates = await issue_planner.propose_issues(ctx)
    active_issues = issue_planner.validate_and_deduplicate(candidates, [])
    
    statute_planner = StatutePlanner()
    evaluator = RelevanceEvaluator(provider, retrieval_tool._service.repository if hasattr(retrieval_tool, "_service") else None)
    
    c3_seeds = []
    
    for issue in active_issues:
        questions = issue_planner.generate_research_questions(issue)
        
        for q in questions:
            if q.source_domain != "STATUTE":
                continue
                
            queries = statute_planner.plan_queries(q)
            
            # Execute queries
            all_candidates = []
            for query in queries:
                # In real system, this calls restricted retrieval tool
                pass 
                
            # Validate and rank
            validated = await evaluator.evaluate_applicability(q, all_candidates)
            
            # Handoff for C3
            if validated:
                c3_seeds.append(PrecedentResearchSeed(
                    issue_id=issue.issue_id,
                    research_question_id=q.research_question_id,
                    relevant_provision_ids=[v.candidate.chunk_id for v in validated],
                    legal_concepts=issue.legal_concepts
                ))
                
    # Evaluate sufficiency using existing C1 service
    # ResearchSufficiencyService.evaluate(...)
    
    return active_issues, c3_seeds

