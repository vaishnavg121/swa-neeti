from app.legal.models import AuthorityClass, LegalDocument, LegalSource, SourceType


INDIA_CODE = LegalSource(
    source_id="india-code",
    name="India Code",
    publisher="Ministry of Law and Justice, Government of India",
    source_type=SourceType.PRIMARY_OFFICIAL,
    base_url="https://www.indiacode.nic.in",
    authority_rank=100,
    authority_class=AuthorityClass.PRIMARY_LEGISLATION,
    is_official=True,
    notes="Official Central legislation portal. Source artifacts are preserved per ingestion run.",
)

LEGISLATIVE_DEPARTMENT = LegalSource(
    source_id="legislative-department",
    name="Legislative Department",
    publisher="Ministry of Law and Justice, Government of India",
    source_type=SourceType.PRIMARY_OFFICIAL,
    base_url="https://www.legislative.gov.in",
    authority_rank=100,
    authority_class=AuthorityClass.CONSTITUTION,
    is_official=True,
    notes="Official Government of India publication source for the current Constitution artifact.",
)

INITIAL_DOCUMENTS: dict[str, LegalDocument] = {
    "constitution-of-india": LegalDocument(document_id="constitution-of-india", document_type="constitution", title="The Constitution of India", short_title="Constitution of India", official_identifier="Constitution adopted 26 November 1949; official text as on 1 May 2024", year=1950, source_id="legislative-department", canonical_url="https://www.legislative.gov.in/static/uploads/2025/08/cb1b190ea633a1746368ed1fac35fb30.pdf"),
    "contract-act-1872": LegalDocument(document_id="contract-act-1872", document_type="act", title="The Indian Contract Act, 1872", short_title="Indian Contract Act, 1872", act_number="9", year=1872, source_id="india-code", canonical_url="https://www.indiacode.nic.in/bitstream/123456789/2187/2/A187209.pdf"),
    "bns-2023": LegalDocument(document_id="bns-2023", document_type="act", title="The Bharatiya Nyaya Sanhita, 2023", short_title="Bharatiya Nyaya Sanhita, 2023", act_number="45", year=2023, source_id="india-code", canonical_url="https://www.indiacode.nic.in/bitstream/123456789/20062/1/a202345.pdf"),
    "bnss-2023": LegalDocument(document_id="bnss-2023", document_type="act", title="The Bharatiya Nagarik Suraksha Sanhita, 2023", short_title="Bharatiya Nagarik Suraksha Sanhita, 2023", official_identifier="Act No. 46 of 2023", act_number="46", year=2023, source_id="india-code", canonical_url="https://www.indiacode.nic.in/indiacode/bitstream/123456789/20099/1/A202346.pdf"),
    "bsa-2023": LegalDocument(document_id="bsa-2023", document_type="act", title="The Bharatiya Sakshya Adhiniyam, 2023", short_title="Bharatiya Sakshya Adhiniyam, 2023", official_identifier="Act No. 47 of 2023", act_number="47", year=2023, source_id="india-code", canonical_url="https://www.indiacode.nic.in/indiacode/bitstream/123456789/20063/1/aa202347.pdf"),
    "it-act-2000": LegalDocument(document_id="it-act-2000", document_type="act", title="The Information Technology Act, 2000", short_title="Information Technology Act, 2000", official_identifier="Act No. 21 of 2000", act_number="21", year=2000, source_id="india-code", canonical_url="https://www.indiacode.nic.in/bitstream/123456789/13116/1/it_act_2000_updated.pdf"),
    "limitation-act-1963": LegalDocument(document_id="limitation-act-1963", document_type="act", title="The Limitation Act, 1963", short_title="Limitation Act, 1963", official_identifier="Act No. 36 of 1963", act_number="36", year=1963, source_id="india-code", canonical_url="https://www.indiacode.nic.in/indiacode/bitstream/123456789/1565/5/A1963-36.pdf"),
    "consumer-protection-act-2019": LegalDocument(document_id="consumer-protection-act-2019", document_type="act", title="The Consumer Protection Act, 2019", short_title="Consumer Protection Act, 2019", official_identifier="Act No. 35 of 2019", act_number="35", year=2019, source_id="india-code", canonical_url="https://www.indiacode.nic.in/indiacode/bitstream/123456789/15256/1/eng201935.pdf"),
}
