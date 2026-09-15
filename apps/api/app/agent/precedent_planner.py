from typing import List
from app.legal.research_models import PrecedentResearchSeed, ResearchQuery, QueryCategory

class PrecedentQueryPlanner:
    """
    Plans bounded queries from a PrecedentResearchSeed.
    """
    
    def plan_queries(self, seed: PrecedentResearchSeed) -> List[ResearchQuery]:
        queries = []
        
        # 1. Statutory Interpretation Query
        if seed.statute_names:
            queries.append(
                ResearchQuery(
                    canonical_query=" ".join(seed.statute_names),
                    query_category=QueryCategory.CROSS_REFERENCE, # Close enough for STATUTORY_INTERPRETATION
                    originating_research_question_id=seed.research_question_id,
                    originating_issue_id=seed.issue_id,
                    source_domain="PRECEDENT"
                )
            )
            
        # 2. Fact Pattern Similarity
        if seed.relevant_fact_keys:
            queries.append(
                ResearchQuery(
                    canonical_query=" ".join(seed.relevant_fact_keys),
                    query_category=QueryCategory.FACT_PATTERN,
                    originating_research_question_id=seed.research_question_id,
                    originating_issue_id=seed.issue_id,
                    source_domain="PRECEDENT"
                )
            )
            
        # 3. Legal Concept
        if seed.legal_concepts:
            queries.append(
                ResearchQuery(
                    canonical_query=" ".join(seed.legal_concepts),
                    query_category=QueryCategory.LEGAL_CONCEPT,
                    originating_research_question_id=seed.research_question_id,
                    originating_issue_id=seed.issue_id,
                    source_domain="PRECEDENT"
                )
            )
            
        return queries[:4]
