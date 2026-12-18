import re
from uuid import uuid4

from app.agent.nodes import IntakeExtraction, IssueSpottingOutput, MissingFactsOutput, SpottedIssue
from app.agent.research_nodes import CaseAnswerOutput, FollowUpAnswerOutput, PreliminarySynthesisOutput
from app.domain.models import (
    AuthoritySupport,
    CaseEvent,
    EvidenceItem,
    FactStatus,
    LegalIssue,
    MaterialFact,
    Materiality,
    MissingFact,
    Party,
    ResearchGap,
    ResearchPlan,
    ResearchPriority,
    ResearchQuestion,
    ResearchSufficiency,
    SufficiencyLevel,
)


_global_failed_prompts = set()

class DeterministicProvider:
    """Safe local development provider. It only emits information found in the input."""
    
    def __init__(self):
        self.failed_prompts = _global_failed_prompts

    async def structured(self, *, system_prompt: str, user_prompt: str, schema):  # type: ignore[no-untyped-def]
        text = user_prompt.split("CASE DESCRIPTION:", 1)[-1].strip()
        if "TRIGGER_TIMEOUT" in text:
            import re
            match = re.search(r"TRIGGER_TIMEOUT\s+(\d+)", text)
            if match:
                timeout_id = match.group(1)
                if timeout_id not in self.failed_prompts:
                    self.failed_prompts.add(timeout_id)
                    class ReadTimeout(Exception):
                        pass
                    raise ReadTimeout("Mock deterministic timeout")
            
        if schema is IntakeExtraction:
            return self._intake(text)
        if schema is MissingFactsOutput:
            return self._missing(text)
        if schema is IssueSpottingOutput:
            return self._issues(text)
        if schema is ResearchPlan:
            return self._research_plan(text)
        if schema.__name__ == "IssueAnalysis":
            return self._issue_analysis(text, user_prompt)
        if schema is ResearchSufficiency:
            return self._sufficiency(text, user_prompt)
        if schema is PreliminarySynthesisOutput:
            return PreliminarySynthesisOutput(summary=self._synthesis(text, user_prompt), answer=self._answer(user_prompt))
        if schema is FollowUpAnswerOutput:
            return self._follow_up(user_prompt)
        if schema is str:
            return self._synthesis(text, user_prompt)
        raise ValueError(f"Unsupported schema: {schema.__name__}")

    def _intake(self, text: str) -> IntakeExtraction:
        lower = text.lower()
        parties = [Party(id="party-user", role="user", name_or_description="person seeking analysis", source_text=text)]
        if any(word in lower for word in ("friend", "seller", "landlord", "employer", "recipient", "company")):
            match = next((word for word in ("friend", "seller", "landlord", "employer", "recipient", "company") if word in lower), "other party")
            parties.append(Party(id="party-other", role="other party", name_or_description=match, source_text=match))
        facts: list[MaterialFact] = []
        events: list[CaseEvent] = []
        clauses = [x.strip() for x in re.split(r"(?<=[.!?])\s+|\n+", text) if x.strip()]
        for index, clause in enumerate(clauses[:8], 1):
            if any(word in clause.lower() for word in ("paid", "transfer", "gave", "loan", "return", "refus", "agreement", "promis", "month", "notice")):
                facts.append(MaterialFact(id=f"fact-{index}", statement=clause, source_text=clause, status=FactStatus.ESTABLISHED))
                events.append(CaseEvent(id=f"event-{index}", description=clause, source_text=clause))
        if not facts:
            facts.append(MaterialFact(id="fact-1", statement=text, source_text=text, status=FactStatus.ESTABLISHED))
        evidence: list[EvidenceItem] = []
        for label, words in (("bank transaction", ("bank", "transfer", "upi")), ("WhatsApp messages", ("whatsapp", "message", "chat")), ("written agreement", ("written agreement", "contract", "signed")), ("email", ("email",))):
            source = next((c for c in clauses if any(w in c.lower() for w in words)), None)
            if source:
                evidence.append(EvidenceItem(id=f"evidence-{len(evidence)+1}", description=label, source_text=source))
        return IntakeExtraction(case_summary=text[:500], parties=parties, events=events, established_facts=facts, evidence=evidence)

    def _missing(self, text: str) -> MissingFactsOutput:
        lower = text.lower()
        questions: list[MissingFact] = []
        def add(key: str, question: str, reason: str, materiality: Materiality) -> None:
            questions.append(MissingFact(id=key, question=question, reason=reason, materiality=materiality))
        if not re.search(r"\b\d{1,2}[/-]\d{1,2}|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)|\b20\d{2}", lower):
            add("missing-date", "When did the relevant payment, agreement, or event occur?", "Timing may affect limitation and the sequence of obligations.", Materiality.HIGH)
        if not any(word in lower for word in ("city", "state", "district", "india", "delhi", "mumbai", "bengaluru", "kolkata", "chennai")):
            add("missing-jurisdiction", "What city and state were the transaction and agreement connected to?", "Jurisdiction may affect the appropriate forum and procedure.", Materiality.HIGH)
        if any(word in lower for word in ("loan", "transfer", "paid", "gave")) and not any(word in lower for word in ("repay", "return", "due", "month", "deadline")):
            add("missing-terms", "What exactly was agreed about repayment or performance, including timing?", "The terms may be material to whether an obligation is established.", Materiality.HIGH)
        if any(word in lower for word in ("whatsapp", "message", "bank", "transfer")) and not any(word in lower for word in ("acknowledg", "admit", "refus")):
            add("missing-content", "What do the relevant messages or records say about the agreement and any acknowledgement?", "The contents may affect how the available evidence supports the account.", Materiality.MEDIUM)
        return MissingFactsOutput(missing_facts=questions[:4])

    def _issues(self, text: str) -> IssueSpottingOutput:
        lower = text.lower()
        issues: list[LegalIssue] = []
        def add(identifier: str, category: str, explanation: str) -> None:
            issues.append(LegalIssue(id=identifier, category=category, explanation=explanation, confidence="preliminary; authoritative research required"))
        if any(word in lower for word in ("loan", "transfer", "repay", "return", "paid", "agreement")):
            add("issue-repayment", "Repayment or contractual dispute", "The described transfer and alleged obligation may require analysis of whether enforceable repayment terms existed.")
        if any(word in lower for word in ("whatsapp", "message", "email", "bank", "transfer")):
            add("issue-electronic-evidence", "Electronic or transaction evidence", "Messages and transaction records may be relevant to establishing what was communicated or paid.")
        if any(word in lower for word in ("lied", "false", "deceiv", "fraud", "dishonest")):
            add("issue-inducement", "Possible dishonest inducement question", "The account may raise a question about intent at the time of inducement; factual and authoritative research is required.")
        return IssueSpottingOutput(legal_issues=[SpottedIssue.model_validate(issue.model_dump()) for issue in issues])

    def _research_plan(self, text: str) -> ResearchPlan:
        lower = text.lower()
        questions: list[ResearchQuestion] = []
        qid = 0
        if any(word in lower for word in ("loan", "transfer", "repay", "return", "paid", "agreement")):
            qid += 1
            questions.append(ResearchQuestion(
                id=f"rq-{qid}",
                issue_id="issue-repayment",
                question="What statutory requirements govern whether the alleged agreement can be a contract?",
                purpose="Identify authoritative central-law principles relevant to enforceability without deciding whether they are met.",
                priority=ResearchPriority.HIGH,
                search_queries=["Indian Contract Act Section 10", "agreement free consent lawful consideration"],
            ))
        if any(word in lower for word in ("lied", "false", "deceiv", "fraud", "dishonest")):
            qid += 1
            questions.append(ResearchQuestion(
                id=f"rq-{qid}",
                issue_id="issue-inducement",
                question="What statutory elements govern cheating and dishonest inducement?",
                purpose="Identify authoritative BNS text and facts that may require further investigation.",
                priority=ResearchPriority.HIGH,
                search_queries=["BNS Section 318", "cheating dishonest inducement delivery property"],
            ))
        if any(word in lower for word in ("whatsapp", "message", "email", "bank", "transfer")):
            qid += 1
            questions.append(ResearchQuestion(
                id=f"rq-{qid}",
                issue_id="issue-electronic-evidence",
                question="What central-law rules govern the use of the mentioned electronic and transaction records?",
                purpose="Identify whether the current corpus contains authoritative evidence-law material.",
                priority=ResearchPriority.MEDIUM,
                search_queries=["Bharatiya Sakshya electronic evidence", "electronic records evidence"],
            ))
        if not questions:
            qid += 1
            questions.append(ResearchQuestion(
                id=f"rq-{qid}",
                issue_id="issue-general",
                question="What central-law provisions may be relevant to the identified issues?",
                purpose="Identify available authoritative material without assuming a conclusion.",
                search_queries=["contract law"],
            ))
        return ResearchPlan(summary="Bounded preliminary research plan based on the current factual record and candidate issues.", questions=questions)

    def _issue_analysis(self, text: str, user_prompt: str) -> "IssueAnalysis":
        from app.domain.models import IssueAnalysis
        import re
        chunk_ids = re.findall(r"\[([^\]]+)\]", user_prompt)
        lower = text.lower()
        principles = []
        supports = []
        if "contract" in lower or "repay" in lower or "agreement" in lower:
            principles.append("An agreement enforceable by law is a contract under the Indian Contract Act.")
            contract_chunks = [cid for cid in chunk_ids if "contract" in cid.lower()]
            supports.append(AuthoritySupport(
                proposition="An agreement enforceable by law is a contract.",
                chunk_ids=contract_chunks[:1] if contract_chunks else chunk_ids[:1],
                citation_labels=["Indian Contract Act, Section 10"],
                support_strength="direct statutory text",
            ))
        if "deceiv" in lower or "dishonest" in lower or "false" in lower:
            principles.append("Cheating requires dishonest inducement leading to delivery of property under BNS.")
            bns_chunks = [cid for cid in chunk_ids if "bns" in cid.lower() or "318" in cid.lower()]
            supports.append(AuthoritySupport(
                proposition="Cheating requires dishonest inducement leading to delivery of property.",
                chunk_ids=bns_chunks[:1] if bns_chunks else (chunk_ids[1:2] if len(chunk_ids) > 1 else chunk_ids[:1]),
                citation_labels=["Bharatiya Nyaya Sanhita, Section 318"],
                support_strength="direct statutory text",
            ))
        if not principles:
            principles.append("General legal principles may apply.")
        return IssueAnalysis(
            issue_id="issue-1",
            issue="Repayment or contractual dispute",
            applicable_principles=principles,
            supporting_facts=[f for f in re.split(r"(?<=[.!?])\s+|\n+", text) if any(w in f.lower() for w in ("transfer", "agree", "repay", "return"))][:3],
            adverse_facts=[],
            unresolved_facts=[q for q in ["Was the transfer a gift or a loan?", "What city did the transaction occur in?"] if any(w in text.lower() for w in q.lower().split())][:3],
            authority_support=supports,
            preliminary_assessment="This is a preliminary, authority-grounded research observation. It does not determine whether statutory requirements are satisfied on the present facts.",
            uncertainty="Further factual clarification and broader corpus/case-law research may be required.",
            research_gaps=[],
        )

    def _sufficiency(self, text: str, user_prompt: str) -> ResearchSufficiency:
        lower = text.lower()
        # Check for corpus coverage gaps in the user_prompt (which includes gaps summary)
        if "corpus_coverage_gap" in lower or "corpus coverage gap" in lower:
            return ResearchSufficiency(level=SufficiencyLevel.PARTIAL, gaps=["gap-corpus-coverage"], reasons=["Required corpus coverage unavailable."], next_queries=[])
        if "evidence" in lower and "sakshya" not in lower:
            return ResearchSufficiency(level=SufficiencyLevel.PARTIAL, gaps=["gap-evidence"], reasons=["Evidence law not in current corpus."], next_queries=["Bharatiya Sakshya electronic evidence"])
        if not any(word in lower for word in ("contract", "bns", "section", "318", "10")):
            return ResearchSufficiency(level=SufficiencyLevel.INSUFFICIENT, gaps=["gap-none"], reasons=["No relevant statutory authority retrieved."], next_queries=[])
        return ResearchSufficiency(level=SufficiencyLevel.SUFFICIENT, reasons=["Relevant statutory authority was retrieved for the planned questions; analysis remains preliminary."])

    def _synthesis(self, text: str, user_prompt: str) -> str:
        return "Preliminary legal research analysis based on Indian Contract Act 1872 and BNS 2023. Corpus does not include evidence law, procedural law, or case law. Analysis is authority-grounded but preliminary."

    def _answer(self, user_prompt: str) -> "CaseAnswerOutput":
        def section(name: str) -> list[str]:
            body = user_prompt.split(f"{name}:\n", 1)[-1].split("\n\n", 1)[0] if f"{name}:\n" in user_prompt else ""
            return [line[2:].strip() for line in body.splitlines() if line.startswith("- ") and line[2:].strip() != "None."]
        issues = [line.split(":", 1)[0] for line in section("LEGAL ISSUES IDENTIFIED")]
        facts = section("CURRENT FACTS (these include the user's later corrections and prevail over the summary wherever they differ)")
        missing = section("UNRESOLVED FACTS")
        ids = re.findall(r"^- \[([^\]]+)\]", user_prompt, re.MULTILINE)
        kind = issues[0] if issues else "a civil dispute"
        return CaseAnswerOutput(
            bottom_line=f"On your account, this is most likely {kind.lower()}. Your position depends mainly on proving what was agreed and what was paid.",
            likely_classification="; ".join(issues[:3]) or "Civil dispute",
            core_problem="Whether the records you have show the agreement you describe.",
            outlook="Too early to say: the key terms still need to be confirmed.",
            your_side=facts[:3],
            other_side=["The other side may say the terms were different from your account."],
            options=["Collect the agreement, payment records and messages, with their dates.", "Send a written demand that sets out what you are owed.", "Take these documents to a lawyer or legal aid clinic before acting."],
            turning_points=[f"If {question.rstrip('?').lower()} is answered, the assessment could change." for question in missing[:2]],
            authority_ids=ids[:3],
        )

    def _follow_up(self, user_prompt: str) -> "FollowUpAnswerOutput":
        authority_ids = re.findall(r"\[([^\]]+)\]", user_prompt.split("FOLLOW-UP QUESTION:")[0])
        grounded = (
            "Based on the current case record, this question can only be addressed from the authorities retrieved so far. "
            "The current corpus is limited to the Indian Contract Act 1872 and the Bharatiya Nyaya Sanhita 2023; "
            "procedural law, limitation law, and judicial interpretation are not available in this environment."
        )
        if authority_ids:
            grounded += f" Relevant retrieved material: {', '.join(authority_ids[:3])}."
        else:
            grounded += " No relevant authority was retrieved for this question, so no grounded legal proposition can be offered."
        return FollowUpAnswerOutput(
            answer=f"{grounded} This is preliminary legal research support, not legal advice. A qualified lawyer should assess the specific question against complete facts and current law.",
            authority_ids=authority_ids[:3],
        )






