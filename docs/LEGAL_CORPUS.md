# Legal corpus

The corpus is limited to central Indian law and a small set of Supreme Court judgments. It contains the Constitution of India and seven central Acts: Indian Contract Act, BNS, BNSS, BSA, IT Act, Limitation Act, and Consumer Protection Act.

## Source policy

The statutes come from `india-code`, the Ministry of Law and Justice's official India Code portal, classified as `PRIMARY_OFFICIAL`, `PRIMARY_LEGISLATION`, and authority rank 100. The registry stores canonical URLs, publisher, authority type, jurisdiction, and whether the source is official. It does not silently fall back to blogs or mirrors.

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

## The released file

The app reads one file, `data/legal/corpus-v1.sqlite3`. It is not in Git. [corpus-manifest.json](../apps/api/corpus-manifest.json) records where it is published, its SHA-256, the counts of every record type, the embedding model with its exact revision, and the address and SHA-256 of every official source document.

Run these from `apps/api`:

```powershell
..\..\.venv\Scripts\python.exe -m app.legal.corpus_release fetch    # download, unpack and check
..\..\.venv\Scripts\python.exe -m app.legal.corpus_release verify   # check the file you have
```

`verify` compares the file with the manifest, then checks that every passage has a vector and can be traced to its provision and source. The file holds public law and published judgments only. Case documents are never part of it.

## How the statutes are read

`app/legal/official_text.py` reads the official PDFs. A line starts a section only if it is the next one in the Act's own table of contents and carries the matching heading. Footnotes, State amendments, repealed text and appendices are left out, so a footnote numbered 18 can no longer replace Section 18.

- The Schedule of the Limitation Act is kept apart from its sections: `limitation-act-1963/schedule/article-18` is not `limitation-act-1963/section-18`.
- Other schedules are not included.
- Article 370 of the Constitution is left out because the printed text is no longer operative. Article 232 has no text of its own.

Files made before version 1 (`data/legal/corpus.sqlite3`) were read by an older parser that stored footnotes and schedule entries under the numbers of real sections. Do not use them for research. Case reports made with them should be run again.

## Making a new release

1. Put the official PDFs in `data/legal/raw_sources/` (ignored by Git).
2. Read the statutes again. Passages whose text did not change keep their vectors, and a run that was stopped continues where it ended. This needs `requirements-retrieval.txt`; a graphics card is much faster.
   ```powershell
   ..\..\.venv\Scripts\python.exe -m app.legal.corpus_release statutes --previous <older file> --sources ..\..\data\legal\raw_sources --output <working file>
   ```
3. Pack it and write the manifest.
   ```powershell
   ..\..\.venv\Scripts\python.exe -m app.legal.corpus_release build --source <working file> --output ..\..\data\legal\corpus-v1.sqlite3 --version 1 --url <address of the .xz file>
   ```
4. Upload the `.xz` file to a GitHub release at that address, then commit the manifest.

A release that changes the content gets a new version number and file name, so a running server never reads a file that does not match its manifest.
