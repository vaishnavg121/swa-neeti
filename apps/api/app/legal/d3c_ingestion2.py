import os
import json
import logging
import pandas as pd
import requests
import pypdf
from typing import List, Dict, Optional
from io import BytesIO
from pathlib import Path

from app.legal.ingestion import PrecedentIngestionPipeline
from app.legal.repositories import SqliteLegalCorpusRepository

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AwsSciDatasetAdapter:
    def __init__(self, year: int):
        self.year = year
        self.parquet_path = f"{year}_metadata.parquet"
        self.base_pdf_url = f"https://indian-supreme-court-judgments.s3.amazonaws.com/data/pdf/year={year}/english/"
        self.df = None
        
    def load_metadata(self):
        if not os.path.exists(self.parquet_path):
            logger.info(f"Downloading parquet for {self.year}...")
            url = f"https://indian-supreme-court-judgments.s3.amazonaws.com/metadata/parquet/year={self.year}/metadata.parquet"
            res = requests.get(url, timeout=30)
            res.raise_for_status()
            with open(self.parquet_path, "wb") as f:
                f.write(res.content)
        self.df = pd.read_parquet(self.parquet_path)
        logger.info(f"Loaded {len(self.df)} metadata records for {self.year}.")
        
    def filter_by_domains(self) -> pd.DataFrame:
        keywords = ['contract', 'limitation', 'consumer', 'evidence', 'technology', 'constitution', 'criminal', 'cheating', 'fraud', 'appeal', 'civil', 'writ']
        def match_domain(row):
            text = (str(row.get('description', '')) + " " + str(row.get('title', ''))).lower()
            return any(k in text for k in keywords)
        
        filtered = self.df[self.df.apply(match_domain, axis=1)]
        if len(filtered) < 75:
            # Fall back to random sample if strict keywords don't match enough
            logger.info("Keywords didn't match enough records, using full dataset for sampling.")
            return self.df
        logger.info(f"Filtered down to {len(filtered)} records matching priority domains.")
        return filtered

    def download_pdf(self, path_val: str) -> Optional[bytes]:
        url = f"{self.base_pdf_url}{path_val}_EN.pdf"
        try:
            res = requests.get(url, timeout=15)
            if res.status_code == 200:
                return res.content
            return None
        except Exception as e:
            return None

def extract_text_from_pdf(pdf_bytes: bytes) -> List[str]:
    try:
        reader = pypdf.PdfReader(BytesIO(pdf_bytes))
        paragraphs = []
        for page in reader.pages:
            text = page.extract_text()
            if text:
                blocks = [b.strip() for b in text.split('\n\n') if len(b.strip()) > 20]
                paragraphs.extend(blocks)
        if not paragraphs:
            for page in reader.pages:
                text = page.extract_text()
                if text:
                    paragraphs.append(text.strip())
        return paragraphs
    except Exception:
        return []

def run_d3c_ingestion():
    db_path = Path("artifacts/supreme_court_corpus_d3c_v1.db")
    db_path.parent.mkdir(parents=True, exist_ok=True)
    repo = SqliteLegalCorpusRepository(db_path)
    pipeline = PrecedentIngestionPipeline(repo)
    
    years_to_process = [2023, 2022, 2021]
    total_ingested = 0
    stats = {"judgments": 0, "paragraphs": 0, "chunks": 0, "duplicates": 0, "failures": 0}
    
    suplis_records = []
    if os.path.exists("artifacts/suplis_20_records.json"):
        with open("artifacts/suplis_20_records.json", "r") as f:
            suplis_records = json.load(f)
            
    def check_suplis_match(title, date_str):
        for sr in suplis_records:
            if sr['case_name'].lower()[:15] in title.lower() and sr['decision_date'] == date_str:
                return "OFFICIAL_METADATA_CONFIRMED"
        return "UNRESOLVED"
        
    for year in years_to_process:
        if total_ingested >= 150:
            break
            
        adapter = AwsSciDatasetAdapter(year)
        adapter.load_metadata()
        filtered_df = adapter.filter_by_domains()
        
        to_process = filtered_df.sample(min(80, len(filtered_df)), random_state=42)
        
        for _, row in to_process.iterrows():
            if total_ingested >= 150:
                break
                
            path_val = row['path']
            pdf_bytes = adapter.download_pdf(path_val)
            if not pdf_bytes:
                stats["failures"] += 1
                continue
                
            blocks = extract_text_from_pdf(pdf_bytes)
            if not blocks:
                stats["failures"] += 1
                continue
                
            date_str = str(row['decision_date'])
            try:
                parts = date_str.split('-')
                if len(parts) == 3 and len(parts[0]) == 2:
                    norm_date = f"{parts[2]}-{parts[1]}-{parts[0]}"
                else:
                    norm_date = date_str
            except:
                norm_date = date_str
                
            suplis_date = norm_date
            if len(norm_date.split('-')) == 3:
                y, m, d = norm_date.split('-')
                suplis_date = f"{d}/{m}/{y}"
                
            match_status = check_suplis_match(str(row['title']), suplis_date)
            
            metadata = {
                "case_name": str(row['title']),
                "date": norm_date,
                "is_mirror": True,
                "transport_source": "AWS_OPEN_DATA_DATTAM",
                "upstream_source": "SUPREME_COURT_OF_INDIA",
                "transport_uri": f"s3://indian-supreme-court-judgments/data/pdf/year={year}/english/{path_val}_EN.pdf",
                "official_source_locator": str(row.get('citation', '')),
                "official_metadata_match_status": match_status,
                "official_metadata_match_method": "title_and_date_heuristic" if match_status == "OFFICIAL_METADATA_CONFIRMED" else None
            }
            
            success, msg = pipeline.process_judgment(metadata, blocks)
            if success and msg == "SUCCESS":
                stats["judgments"] += 1
                stats["paragraphs"] += len(blocks)
                stats["chunks"] += len(blocks)
                total_ingested += 1
                if total_ingested % 25 == 0:
                    logger.info(f"Ingested: {total_ingested}/150")
            elif msg == "DUPLICATE_BYTES_IGNORED":
                stats["duplicates"] += 1
            else:
                stats["failures"] += 1
                
    logger.info(f"Ingestion complete: {stats}")
    with open("artifacts/d3c_ingestion_stats.json", "w") as f:
        json.dump(stats, f)

if __name__ == '__main__':
    run_d3c_ingestion()
