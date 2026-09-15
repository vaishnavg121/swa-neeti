from app.legal.benchmark_models import LegalRetrievalBenchmarkCase
from app.legal.benchmark_fixtures import STATUTE_FIXTURES, PRECEDENT_FIXTURES

STATUTE_FIXTURES_V2 = STATUTE_FIXTURES.copy()

# Add a query reflecting the newly ingested precedents (though this is STATUTE, the precedents cite Article 19 / Section 65B)
PRECEDENT_FIXTURES_V2 = PRECEDENT_FIXTURES.copy()

PRECEDENT_FIXTURES_V2.extend([
    LegalRetrievalBenchmarkCase(
        benchmark_id="precedent-evidence-65b",
        category="statutory_interpretation",
        query_text="admissibility of electronic records secondary evidence certificate under evidence act",
        query_type="STATUTORY_INTERPRETATION",
        source_domain="PRECEDENT",
        expected_highly_relevant_ids=["a02641401d58"],
        expected_statute_ids=["evidence-act"],
        expected_provision_ids=["65b"],
        rationale="Anwar PV is the leading case on 65B."
    ),
    LegalRetrievalBenchmarkCase(
        benchmark_id="precedent-const-19-1-g",
        category="constitutional",
        query_text="right to trade and profession hotel restaurants article 19 1 g restrictions",
        query_type="EXACT_REFERENCE",
        source_domain="PRECEDENT",
        expected_highly_relevant_ids=["10cd01fd7bed"],
        expected_statute_ids=["constitution"],
        expected_provision_ids=["19(1)(g)"],
        rationale="Direct ruling on Art 19(1)(g) relating to hotel restaurants."
    )
])
