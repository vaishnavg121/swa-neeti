from uuid import UUID, uuid4
from typing import List, Dict, Set, Tuple, Optional
from pydantic import BaseModel, Field
from datetime import datetime, timezone
from collections import defaultdict

from app.domain.models import CaseState, FactVersion, Correction, ClarificationRecord, MaterialFact, FactStatus
from app.legal.evidence import CandidateFactualProposition, FactEvidenceLink, EvidenceRelation
from app.legal.factual_models import FactCandidate, DerivedFactualState, EpistemicState

class CorrectionTargetResolver:
    """
    Determines if a correction safely maps to exactly one fact.
    """
    
    @classmethod
    def resolve_target(cls, 
                       correction_statement: str, 
                       active_facts: List[FactVersion], 
                       semantic_key: Optional[str] = None) -> Tuple[str, Optional[FactVersion]]:
        """
        Returns (resolution_status, target_version)
        resolution_status is EXACT_TARGET, AMBIGUOUS_TARGET, or NO_TARGET
        """
        # If semantic key is provided, try exact match
        if semantic_key:
            candidates = [f for f in active_facts if f.semantic_key == semantic_key]
        else:
            # Very primitive heuristic matching, real app might use embeddings
            correction_lower = correction_statement.lower()
            candidates = [f for f in active_facts if f.statement.lower() in correction_lower or 
                         any(word in f.statement.lower() for word in correction_lower.split() if len(word) > 4)]
        
        if len(candidates) == 1:
            return "EXACT_TARGET", candidates[0]
        elif len(candidates) > 1:
            return "AMBIGUOUS_TARGET", None
        else:
            return "NO_TARGET", None


class FactualStateResolver:
    """
    Deterministically processes case assertions, evidence relations, and version history
    into a final DerivedFactualState without letting LLM dictate canonical truth.
    """

    @classmethod
    def resolve(cls, 
                state: CaseState, 
                propositions: List[CandidateFactualProposition], 
                links: List[FactEvidenceLink]) -> DerivedFactualState:
        
        derived = DerivedFactualState(
            case_id=state.case_id,
            generated_from_case_revision=state.case_revision
        )
        
        # 1. Gather all active fact versions
        active_versions: Dict[str, FactVersion] = {}
        for fv in state.fact_versions:
            if fv.version_id not in [c.previous_version_id for c in state.corrections]:
                # Simplified active logic: if it is not superseded. 
                # Better: Check if it's superseded by looking at supersedes_version_id of OTHERS
                is_superseded = any(other.supersedes_version_id == fv.version_id for other in state.fact_versions)
                if not is_superseded:
                    active_versions[fv.fact_id] = fv
                    
        # Add legacy MaterialFacts if missing from FactVersions (backward compat)
        for mf in state.established_facts:
            if mf.id not in active_versions:
                fv = FactVersion(
                    version_id=uuid4(),
                    fact_id=mf.id,
                    statement=mf.statement,
                    created_at=datetime.now(timezone.utc)
                )
                active_versions[mf.id] = fv

        # 2. Map Evidence Relations
        support_map = defaultdict(list)
        contradict_map = defaultdict(list)
        
        for link in links:
            if link.relation == EvidenceRelation.SUPPORTS:
                support_map[str(link.target_proposition_id)].extend(link.evidence_source_chunk_ids)
            elif link.relation == EvidenceRelation.CONTRADICTS:
                contradict_map[str(link.target_proposition_id)].extend(link.evidence_source_chunk_ids)

        # 3. Build Candidates
        for fact_id, version in active_versions.items():
            supports = list(set(support_map.get(fact_id, [])))
            contradicts = list(set(contradict_map.get(fact_id, [])))
            
            # Determine Epistemic State
            if contradicts:
                epistemic = EpistemicState.CONTRADICTED
            elif supports:
                epistemic = EpistemicState.SUPPORTED
            else:
                epistemic = EpistemicState.UNASSESSED
                
            candidate = FactCandidate(
                case_id=state.case_id,
                semantic_key=version.semantic_key,
                proposition_id=version.version_id,
                value=version.statement,
                support_sources=supports,
                contradiction_sources=contradicts,
                epistemic_state=epistemic,
                provenance="user_assertion" if version.source_type == "user_assertion" else "evidence_derived"
            )
            
            if epistemic == EpistemicState.CONTRADICTED:
                derived.contradicted_facts.append(candidate)
                derived.disputed_facts.append(candidate)
            elif epistemic == EpistemicState.SUPPORTED:
                derived.active_facts.append(candidate)
            else:
                derived.uncertain_facts.append(candidate)
                
        # 4. Handle Clarifications
        for missing in state.missing_facts:
            # Check if resolved by evidence (a link targeting this missing fact)
            supports = list(set(support_map.get(missing.id, [])))
            if supports:
                # Evidence resolves this missing fact
                pass
            else:
                derived.unresolved_fact_keys.append(missing.id)

        return derived
