from app.legal.benchmark_models import LegalRetrievalBenchmarkCase

STATUTE_FIXTURES = [
    LegalRetrievalBenchmarkCase(
        benchmark_id="statute-exact-1",
        category="exact",
        query_text="BNS Section 318",
        query_type="EXACT_REFERENCE",
        source_domain="STATUTE",
        expected_highly_relevant_ids=["bns-2023-318"],
        expected_statute_ids=["bns-2023"],
        expected_provision_ids=["318"],
        rationale="Exact citation to BNS 318."
    ),
    LegalRetrievalBenchmarkCase(
        benchmark_id="statute-exact-2",
        category="exact",
        query_text="Contract Act Section 10",
        query_type="EXACT_REFERENCE",
        source_domain="STATUTE",
        expected_highly_relevant_ids=["contract-act-1872-10"],
        expected_statute_ids=["contract-act-1872"],
        expected_provision_ids=["10"],
        rationale="Exact citation to Contract Act 10."
    ),
    LegalRetrievalBenchmarkCase(
        benchmark_id="statute-concept-1",
        category="concept",
        query_text="requirements for a valid contract",
        query_type="LEGAL_TERMINOLOGY",
        source_domain="STATUTE",
        expected_highly_relevant_ids=["contract-act-1872-10"],
        expected_relevant_ids=["contract-act-1872-11"],
        expected_statute_ids=["contract-act-1872"],
        rationale="Concept maps to validity of contracts."
    ),
    LegalRetrievalBenchmarkCase(
        benchmark_id="statute-fact-1",
        category="fact_pattern",
        query_text="a person obtained money after a deceptive representation",
        query_type="FACT_PATTERN",
        source_domain="STATUTE",
        expected_highly_relevant_ids=["bns-2023-318"],
        expected_statute_ids=["bns-2023"],
        rationale="Fact pattern maps to cheating."
    ),
    LegalRetrievalBenchmarkCase(
        benchmark_id="statute-gap-1",
        category="coverage_gap",
        query_text="criminal arrest procedure under BNSS",
        query_type="LEGAL_TERMINOLOGY",
        source_domain="STATUTE",
        expected_corpus_gap=True,
        explicitly_irrelevant_ids=["bns-2023-318"],
        rationale="BNSS is not in current corpus."
    ),
    LegalRetrievalBenchmarkCase(
        benchmark_id="statute-distractor-1",
        category="distractor",
        query_text="best pasta recipe for a summer picnic",
        query_type="FACT_PATTERN",
        source_domain="STATUTE",
        expected_corpus_gap=True,
        rationale="Completely irrelevant."
    )
]

PRECEDENT_FIXTURES = [
    LegalRetrievalBenchmarkCase(
        benchmark_id="precedent-exact-1",
        category="exact",
        query_text="Chief Manager, Central Bank of India v. Ad Bureau Advertising Pvt. Ltd.",
        query_type="EXACT_REFERENCE",
        source_domain="PRECEDENT",
        expected_highly_relevant_ids=["judg-central-bank-ad-bureau"],
        rationale="Exact case name."
    ),
    LegalRetrievalBenchmarkCase(
        benchmark_id="precedent-statute-interp-1",
        category="statutory_interpretation",
        query_text="Section 65B certificate electronic evidence stage of proceedings",
        query_type="STATUTORY_INTERPRETATION",
        source_domain="PRECEDENT",
        expected_highly_relevant_ids=["judg-karnataka-naseer", "judg-chandrabhan"],
        rationale="Interpretation of Section 65B."
    ),
    LegalRetrievalBenchmarkCase(
        benchmark_id="precedent-adverse-1",
        category="adverse_precedent",
        query_text="criminal complaint abuse of process contractual dispute no mens rea",
        query_type="PRECEDENT_QUESTION",
        source_domain="PRECEDENT",
        expected_highly_relevant_ids=["judg-naresh-kumar", "judg-kunti"],
        rationale="Adverse precedent showing quashing of FIRs."
    )
]
