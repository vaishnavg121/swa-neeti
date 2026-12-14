"""Reading an Act out of its official PDF text: only real sections become sections."""
from app.legal.models import LegalDocumentVersion
from app.legal.official_text import PAGE, OfficialActParser
from app.legal.registry import INITIAL_DOCUMENTS
from app.legal.retrieval import _citation_label
from app.legal.validation import validate_parsed_nodes

LIMITATION = f"""ARRANGEMENT OF SECTIONS
PART I
PRELIMINARY
SECTIONS
1. Short title.
2. Definitions.
PART II
COMPUTATION OF PERIOD OF LIMITATION
18. Effect of acknowledgment in writing.
19. Effect of payment on account of debt or of interest on
legacy.
28. [Repealed.]
30. Savings.
THE SCHEDULE.
{PAGE}
1
THE LIMITATION ACT, 1963
BE it enacted by Parliament in the Fourteenth Year of the Republic of India as follows:—
PART I
PRELIMINARY
1. Short title.—(1) This Act may be called the Limitation Act, 1963.
(2) It extends to the whole of India 1***.
2. Definitions.—In this Act,—
(a) “applicant” includes a petitioner and
(ii) any person whose estate is represented under sub-section
(1) of section 18;
(b) “bond” includes an instrument.
{' ' * 60}
1. The words “except the State of Jammu and Kashmir” omitted by Act 34 of 2019.
2. 1st January, 1964, vide notification No. S.O. 3118.
{PAGE}
PART II
COMPUTATION OF PERIOD OF LIMITATION
118. Effect of acknowledgment in writing .—(1) Where an acknowledgment of liability
has been made in writing, a fresh period of limitation shall be computed.
(2) Where the writing is undated, oral evidence may be given.
Explanation.—For the purposes of this section,—
(a) an acknowledgment may be sufficient though it omits the exact nature of the right.
Provided that nothing here applies to the State of Sikkim.
19. Effect of payment on account of debt or of interest on legacy.—Where payment is made
before three years have passed, a fresh period shall be computed.
Illustrations
(a) A pays B.
30. Savings.—Nothing in this Act shall affect section 25 of the Contract Act.
STATE AMENDMENT
Uttar Pradesh
(2) A State rule that is not the central law.
{PAGE}
THE SCHEDULE
(PERIODS OF LIMITATION)
PART II.—SUITS RELATING TO CONTRACTS
1. For the balance due on an account. Three years. The close of the year.
2. Against a factor for an account. Three years. When the account is demanded.
"""


def parse(document_id: str, text: str):
    version = LegalDocumentVersion(document_id=document_id, version_label="test", source_url="https://official.test", source_hash="a", content_hash="b")
    parser = OfficialActParser()
    nodes = parser.parse(INITIAL_DOCUMENTS[document_id], version, text).nodes
    assert validate_parsed_nodes(nodes) == []
    return {node.legal_path.split("/", 1)[1]: node for node in nodes}, parser.missing


def test_footnotes_schedules_and_references_never_replace_a_section():
    nodes, missing = parse("limitation-act-1963", LIMITATION)
    assert missing == []  # section 28 is listed as repealed
    assert [path for path in nodes if path.startswith("section-") and "/" not in path] == ["section-1", "section-2", "section-18", "section-19", "section-30"]
    assert "may be called the Limitation Act" in nodes["section-1"].exact_text
    assert not any("notification" in node.exact_text or "omitted by Act" in node.exact_text for node in nodes.values())
    assert nodes["section-18"].exact_text.startswith("18. Effect of acknowledgment") and nodes["section-18"].heading == "Effect of acknowledgment in writing"
    assert nodes["section-2/clause-a"].exact_text.endswith("(1) of section 18;") and "section-2/clause-b" in nodes
    assert "section-18/subsection-2/explanation/clause-a" in nodes and "section-18/subsection-2/proviso" in nodes
    assert "A pays B" in nodes["section-19/illustration"].exact_text
    assert not any("State rule" in node.exact_text for node in nodes.values())


def test_limitation_schedule_articles_are_cited_as_articles_of_the_schedule():
    nodes, _ = parse("limitation-act-1963", LIMITATION)

    class Provenance:
        document = INITIAL_DOCUMENTS["limitation-act-1963"]

    def cite(path):
        Provenance.node = nodes[path]
        return _citation_label(Provenance, nodes[path].exact_text)

    assert "Three years" in nodes["schedule/article-1"].exact_text
    assert cite("schedule/article-1") == "Limitation Act, 1963, Article 1 of the Schedule"
    assert cite("section-19") == "Limitation Act, 1963, Section 19"  # though its text mentions three years
    assert cite("section-18/subsection-2") == "Limitation Act, 1963, Section 18(2)"
    assert cite("section-18/subsection-2/explanation/clause-a") == "Limitation Act, 1963, Section 18(2)(a)"
    assert cite("section-18/subsection-2/proviso") == "Limitation Act, 1963, Section 18(2), proviso"


def test_hindi_pages_and_superseded_article_370_are_left_out():
    contents = "".join(f"{n}. {heading}.\n" for n, heading in ((1, "Name and territory of the Union"), (21, "Protection of life and personal liberty"))).replace("21.", "2. Admission of new States.\n10. Continuance of rights.\n21.")
    text = f"""CONTENTS
PART I
{contents}25. Freedom of conscience.
{PAGE}
PART I
THE UNION AND ITS TERRITORY
1. Name and territory of the Union. — (1) India, that is Bharat, shall be a Union of States.
2. Admission of new States.— Parliament may by law admit new States into the Union.
______________________________________________
1. Subs. by the Constitution (Seventh Amendment) Act, 1956.
{PAGE}
1. संघ का नाम और राज्यक्षेत्र–(1) भारत राज्यों का संघ होगा।
{PAGE}
THE CONSTITUTION OF  INDIA
10. Continuance of rights.— Every person who is a citizen shall continue to be a citizen.
1[21. Protection of life and personal liberty. — No person shall be deprived of his life or personal liberty.]
25. Freedom of conscience.— All persons are equally entitled to freedom of conscience.
1[FIRST SCHEDULE
1. Andhra Pradesh
21. जगतबेर 27.09
"""
    nodes, missing = parse("constitution-of-india", text)
    assert missing == [] and "Union of States" in nodes["article-1"].exact_text
    assert "deprived of his life" in nodes["article-21"].exact_text
    assert not any("Subs. by" in node.exact_text or "CONSTITUTION OF" in node.exact_text or "Andhra" in node.exact_text for node in nodes.values())


def test_a_section_that_cannot_be_found_is_reported():
    _, missing = parse("limitation-act-1963", LIMITATION.replace("30. Savings.—Nothing", "Savings. Nothing"))
    assert missing == ["30. Savings."]


def test_a_section_and_a_schedule_article_with_the_same_number_are_told_apart():
    import asyncio

    from app.legal.chunking import build_chunks
    from app.legal.registry import INDIA_CODE
    from app.legal.repositories import InMemoryLegalCorpusRepository
    from app.legal.retrieval import LegalRetrievalService, LegalSearchQuery

    document = INITIAL_DOCUMENTS["limitation-act-1963"]
    version = LegalDocumentVersion(document_id=document.document_id, version_label="test", source_url="https://official.test", source_hash="a", content_hash="b")
    nodes = OfficialActParser().parse(document, version, LIMITATION).nodes
    repository = InMemoryLegalCorpusRepository()
    repository.save_source(INDIA_CODE)
    for item in INITIAL_DOCUMENTS.values():
        repository.save_document(item)
    repository.save_version(version)
    repository.save_nodes(nodes)
    repository.save_chunks(build_chunks(document, version, INDIA_CODE, nodes))

    def first(question):
        return asyncio.run(LegalRetrievalService(repository).search(LegalSearchQuery(query_text=question))).results[0].legal_path

    assert first("Section 1 of the Limitation Act") == "limitation-act-1963/section-1"
    assert first("Article 1 of the Limitation Act") == "limitation-act-1963/schedule/article-1"
