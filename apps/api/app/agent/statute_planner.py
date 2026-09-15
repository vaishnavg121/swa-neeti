from typing import List
from app.legal.research_models import ResearchQuestion, ResearchQuery, QueryCategory

class StatutePlanner:
    """
    Translates a ResearchQuestion into bounded executable ResearchQuery objects (max 4).
    Enforces EXACT_REFERENCE first strategy.
    """
    
    def plan_queries(self, question: ResearchQuestion) -> List[ResearchQuery]:
        queries = []
        
        # 1. Exact Reference First
        # In reality, this would look for exact section/act strings using a regex or LLM extraction.
        import re
        if re.search(r"\bsection\b|\bact\b", question.text.lower()):
            queries.append(
                ResearchQuery(
                    canonical_query=question.text,
                    query_category=QueryCategory.EXACT_REFERENCE,
                    originating_research_question_id=question.research_question_id,
                    originating_issue_id=question.issue_id,
                    source_domain="STATUTE"
                )
            )
            
        # 2. Canonical Legal Concept
        queries.append(
            ResearchQuery(
                canonical_query=question.text,
                query_category=QueryCategory.LEGAL_CONCEPT,
                originating_research_question_id=question.research_question_id,
                originating_issue_id=question.issue_id,
                source_domain="STATUTE"
            )
        )
        
        # 3. Fact Pattern Variant
        if question.relevant_fact_keys:
            queries.append(
                ResearchQuery(
                    canonical_query=" ".join(question.relevant_fact_keys),
                    query_category=QueryCategory.FACT_PATTERN,
                    originating_research_question_id=question.research_question_id,
                    originating_issue_id=question.issue_id,
                    source_domain="STATUTE"
                )
            )
            
        # Bound at max 4 variants
        return queries[:4]
