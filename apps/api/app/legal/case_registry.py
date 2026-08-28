from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from app.legal.case_law import Judgment, JudgmentStatus, SUPREME_COURT_OF_INDIA, stable_judgment_id


@dataclass(frozen=True)
class RegisteredJudgment:
    judgment: Judgment
    artifact_name: str
    domains: tuple[str, ...]


def _entry(case_name: str, decided: str, artifact_name: str, url: str, *, neutral: str | None = None, case_number: str | None = None, domains: tuple[str, ...]) -> RegisteredJudgment:
    decision_date = date.fromisoformat(decided)
    return RegisteredJudgment(
        judgment=Judgment(
            judgment_id=stable_judgment_id(case_name, decision_date, "sci"),
            case_name=case_name, neutral_citation=neutral, case_number=case_number,
            court_id="sci", decision_date=decision_date, source_id="supreme-court-api",
            canonical_url=url, jurisdiction="India", status=JudgmentStatus.FINAL,
        ),
        artifact_name=artifact_name,
        domains=domains,
    )


INITIAL_JUDGMENTS: tuple[RegisteredJudgment, ...] = (
    _entry("Imran Pratapgadhi v. State of Gujarat", "2025-03-28", "bnss_expression_2025.pdf", "https://api.sci.gov.in/supremecourt/2025/3511/3511_2025_4_1501_60508_Judgement_28-Mar-2025.pdf", neutral="2025 INSC 410", case_number="Criminal Appeal No. 1545 of 2025", domains=("constitutional rights", "criminal procedure", "information technology")),
    _entry("State of Karnataka v. T. Naseer", "2023-11-06", "certificate_stage_2023.pdf", "https://api.sci.gov.in/supremecourt/2022/19800/19800_2022_11_1504_48074_Judgement_06-Nov-2023.pdf", neutral="2023 INSC 988", case_number="SLP (Crl.) No. 6548 of 2022", domains=("electronic evidence", "criminal procedure")),
    _entry("Rikhab Birani v. State of Uttar Pradesh", "2025-04-16", "cheating_contract_2025.pdf", "https://api.sci.gov.in/supremecourt/2024/27905/27905_2024_1_15_61045_Judgement_16-Apr-2025.pdf", neutral="2025 INSC 512", case_number="SLP (Crl.) No. 8592 of 2024", domains=("contract law", "cheating")),
    _entry("M. N. G. Bharateesh Reddy v. Ramesh Ranganathan", "2022-08-18", "cheating_elements_2022.pdf", "https://api.sci.gov.in/supremecourt/2019/34821/34821_2019_3_19_37392_Judgement_18-Aug-2022.pdf", case_number="Criminal Appeal No. 1273 of 2022", domains=("contract law", "cheating")),
    _entry("V. Ganesan v. State", "2026-03-19", "cheating_intention_2026.pdf", "https://api.sci.gov.in/supremecourt/2023/26019/26019_2023_14_1503_69460_Judgement_19-Mar-2026.pdf", neutral="2026 INSC 265", case_number="Criminal Appeal No. 1470 of 2026", domains=("contract law", "cheating")),
    _entry("Kunti v. State of Uttar Pradesh", "2023-05-03", "civil_dispute_2023.pdf", "https://api.sci.gov.in/supremecourt/2019/43357/43357_2019_8_1502_44297_Judgement_03-May-2023.pdf", case_number="Criminal Appeal No. 1380 of 2023", domains=("contract law", "cheating", "criminal procedure")),
    _entry("Naresh Kumar v. State of Karnataka", "2024-03-12", "civil_dispute_2024.pdf", "https://api.sci.gov.in/supremecourt/2021/4472/4472_2021_17_1501_51384_Judgement_12-Mar-2024.pdf", neutral="2024 INSC 196", case_number="SLP (Crl.) No. 1570 of 2021", domains=("contract law", "cheating", "criminal procedure")),
    _entry("Manish Kumar v. Union of India", "2021-01-19", "constitution_vagueness.pdf", "https://api.sci.gov.in/supremecourt/2020/583/583_2020_33_1501_25559_Judgement_19-Jan-2021.pdf", case_number="Writ Petition (C) No. 26 of 2020", domains=("constitutional rights", "information technology", "consumer law")),
    _entry("Ganeshkumar Rajeshwarrao Selukar v. Mahendra Bhaskar Limaye", "2025-05-21", "consumer_beneficial_scope.pdf", "https://api.sci.gov.in/supremecourt/2023/45299/45299_2023_7_1501_61892_Judgement_21-May-2025.pdf", neutral="2025 INSC 752", case_number="Civil Appeal No. 9982 of 2024", domains=("consumer law",)),
    _entry("Chief Manager, Central Bank of India v. Ad Bureau Advertising Pvt. Ltd.", "2025-02-28", "consumer_project_loan.pdf", "https://api.sci.gov.in/supremecourt/2023/43618/43618_2023_12_1501_59859_Judgement_28-Feb-2025.pdf", neutral="2025 INSC 288", case_number="Civil Appeal No. 7438 of 2023", domains=("consumer law", "contract law")),
    _entry("Paramjeet Singh v. State of Himachal Pradesh", "2025-09-15", "criminal_process_contract.pdf", "https://api.sci.gov.in/supremecourt/2024/7052/7052_2024_5_1501_64216_Judgement_15-Sep-2025.pdf", neutral="2025 INSC 1118", case_number="SLP (Crl.) No. 3415 of 2024", domains=("contract law", "cheating", "criminal procedure")),
    _entry("Karikho Kri v. Nuney Tayang", "2024-04-09", "election_nomination_2024.pdf", "https://api.sci.gov.in/supremecourt/2023/28692/28692_2023_5_1505_52108_Judgement_09-Apr-2024.pdf", neutral="2024 INSC 289", case_number="Civil Appeal No. 4615 of 2023", domains=("constitutional rights", "electronic evidence")),
    _entry("Association for Democratic Reforms v. Union of India", "2024-02-15", "electoral_bonds.pdf", "https://api.sci.gov.in/supremecourt/2017/27935/27935_2017_1_1501_50573_Judgement_15-Feb-2024.pdf", neutral="2024 INSC 113", case_number="Writ Petition (C) No. 880 of 2017", domains=("constitutional rights", "information technology")),
    _entry("Sundar v. State by Inspector of Police", "2023-03-21", "electronic_evidence_2023.pdf", "https://api.sci.gov.in/supremecourt/2013/5938/5938_2013_1_1501_43113_Judgement_21-Mar-2023.pdf", case_number="Review Petition (Crl.) Nos. 159-160 of 2013", domains=("electronic evidence", "criminal procedure", "constitutional rights")),
    _entry("Rahul v. Kailashchandra", "2025-08-21", "electronic_motor_claim.pdf", "https://api.sci.gov.in/supremecourt/2024/51779/51779_2024_9_8_63610_FinalOrder_21-Aug-2025.pdf", case_number="SLP (Civil) No. 9420 of 2025", domains=("electronic evidence", "limitation")),
    _entry("Chandrabhan Sudam Sanap v. State of Maharashtra", "2025-01-28", "electronic_secondary_2025.pdf", "https://api.sci.gov.in/supremecourt/2019/13316/13316_2019_1_1501_58853_Judgement_28-Jan-2025.pdf", neutral="2025 INSC 116", case_number="Criminal Appeal No. 879 of 2019", domains=("electronic evidence", "criminal procedure")),
    _entry("Central Bureau of Investigation v. Baljeet Singh", "2026-03-10", "electronic_voice.pdf", "https://api.sci.gov.in/supremecourt/2024/48510/48510_2024_12_1501_69150_Judgement_10-Mar-2026.pdf", neutral="2026 INSC 221", case_number="SLP (Crl.) No. 12486 of 2025", domains=("electronic evidence", "criminal procedure")),
    _entry("My Preferred Transformation & Hospitality Pvt. Ltd. v. Faridabad Implements Pvt. Ltd.", "2025-01-10", "limitation_arbitration.pdf", "https://api.sci.gov.in/supremecourt/2024/15925/15925_2024_12_1502_58501_Judgement_10-Jan-2025.pdf", neutral="2025 INSC 56", case_number="Civil Appeal No. 336 of 2025", domains=("limitation", "contract law")),
    _entry("Shivamma v. Karnataka Housing Board", "2025-09-12", "limitation_section5.pdf", "https://api.sci.gov.in/supremecourt/2017/19303/19303_2017_8_1502_64231_Judgement_12-Sep-2025.pdf", neutral="2025 INSC 1104", case_number="Civil Appeal No. 11794 of 2025", domains=("limitation", "consumer law")),
    _entry("Sushil Sethi v. State of Arunachal Pradesh", "2020-01-31", "quashing_cheating_2020.pdf", "https://api.sci.gov.in/supremecourt/2018/44017/44017_2018_8_1502_20105_Judgement_31-Jan-2020.pdf", case_number="Criminal Appeal No. 125 of 2020", domains=("contract law", "cheating", "criminal procedure")),
)


def registry_artifact_path(entry: RegisteredJudgment, directory: Path = Path(__file__).resolve().parents[4] / "data" / "legal" / "raw_judgments") -> Path:
    return directory / entry.artifact_name
