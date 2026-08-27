# Indian legal corpus (M1)

M1 is deliberately limited to India - Central Law. The source registry contains the Constitution of India and seven central Acts: Indian Contract Act, BNS, BNSS, BSA, IT Act, Limitation Act, and Consumer Protection Act. All eight have been exercised against real official source artifacts.

## Source policy

The M1 bootstrap uses `india-code`, the Ministry of Law and Justice's official India Code portal, classified as `PRIMARY_OFFICIAL`, `PRIMARY_LEGISLATION`, and authority rank 100. The registry stores canonical URLs, publisher, authority type, jurisdiction, and whether the source is official. It does not silently fall back to blogs or mirrors.

The current verified inputs are:
- [Bharatiya Nyaya Sanhita, 2023 official PDF](https://www.indiacode.nic.in/bitstream/123456789/20062/1/a202345.pdf)
- [Indian Contract Act, 1872 official PDF](https://www.indiacode.nic.in/bitstream/123456789/2187/2/A187209.pdf)
- [Constitution of India official PDF](https://www.legislative.gov.in/static/uploads/2025/08/cb1b190ea633a1746368ed1fac35fb30.pdf)
- [Information Technology Act, 2000 official PDF](https://www.indiacode.nic.in/bitstream/123456789/13116/1/it_act_2000_updated.pdf)
- [Bharatiya Sakshya Adhiniyam, 2023 official PDF](https://www.indiacode.nic.in/indiacode/bitstream/123456789/20063/1/aa202347.pdf)
- [Bharatiya Nagarik Suraksha Sanhita, 2023 official PDF](https://www.indiacode.nic.in/indiacode/bitstream/123456789/20099/1/A202346.pdf)
- [Limitation Act, 1963 official PDF](https://www.indiacode.nic.in/indiacode/bitstream/123456789/1565/5/A1963-36.pdf)
- [Consumer Protection Act, 2019 official PDF](https://www.indiacode.nic.in/indiacode/bitstream/123456789/15256/1/eng201935.pdf)

India Code identifies the Contract Act as Central Act No. 9 of 1872 and lists its enforcement date as 1 September 1872. [India Code record](https://www.indiacode.nic.in/handle/123456789/2187?col=123456789%2F1362)

## Bootstrap

Download an official artifact into `data/legal/raw_sources/` (ignored by Git), then run from `apps/api`:

```powershell
..\..\.venv\Scripts\python.exe -m app.cli legal ingest --document bns-2023 --file ..\..\data\legal\raw_sources\bns-2023-india-code.pdf --effective-from 2024-07-01 --version-label "India Code official PDF" --database ..\..\data\legal\corpus.sqlite3
```

The pipeline keeps a content hash and copies an acquisition artifact into the raw-source store. Re-running the exact artifact is `UNCHANGED`; a changed artifact creates a separate document version. Raw source artifacts and local SQLite data are excluded from Git.

# M5 corpus status

All eight target central-law documents are successfully ingested from official India Code / Legislative Department PDFs. The durable corpus has 8 documents, 8 versions, 7,578 nodes, and 7,417 chunks with 100% deterministic embedding coverage.

Per-document counts:
- Constitution of India: 1 version, 1,888 nodes, 1,851 chunks
- Bharatiya Nyaya Sanhita, 2023: 1 version, 1,219 nodes, 1,199 chunks
- Bharatiya Nagarik Suraksha Sanhita, 2023: 1 version, 2,071 nodes, 2,027 chunks
- Bharatiya Sakshya Adhiniyam, 2023: 1 version, 537 nodes, 521 chunks
- Indian Contract Act, 1872: 1 version, 546 nodes, 536 chunks
- Information Technology Act, 2000: 1 version, 485 nodes, 469 chunks
- Limitation Act, 1963: 1 version, 264 nodes, 254 chunks
- Consumer Protection Act, 2019: 1 version, 568 nodes, 560 chunks

Official artifact safeguards implemented:
- Official-host provenance validation (hostname allowlist: indiacode.nic.in, legislative.gov.in, lddashboard.legislative.gov.in)
- PDF signature validation (%PDF- header check)
- Non-empty content validation
- Title/year identity validation (fuzzy match against expected short title and year)
- Minimum provision-structure validation (≥5 sections/articles required)