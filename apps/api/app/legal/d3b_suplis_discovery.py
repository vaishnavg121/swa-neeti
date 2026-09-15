import requests
import re
import urllib3
from typing import List, Dict

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class SuplisDiscoveryAdapter:
    """Official SUPLIS discovery adapter. Extracts metadata from the SC Judges Library."""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Origin': 'https://registry.sci.gov.in'
        })
        self.base_url = "https://registry.sci.gov.in/library-portal/suplis"

    def discover_by_date(self, start_date: str, end_date: str) -> List[Dict]:
        """
        Expects DD/MM/YYYY format.
        Note: SUPLIS pagination limits to ~10 items per POST request. 
        Iterating over smaller date windows is required for deep crawling.
        """
        d1, m1, y1 = start_date.split('/')
        d2, m2, y2 = end_date.split('/')
        
        self.session.headers.update({'Referer': f'{self.base_url}/time.asp'})
        try:
            self.session.get(f'{self.base_url}/time.asp', verify=False, timeout=10)
            payload = {'d1': d1, 'm1': m1, 'y1': y1, 'd2': d2, 'm2': m2, 'y2': y2, 'submit1': 'Submit'}
            res_post = self.session.post(f'{self.base_url}/time1.asp', data=payload, verify=False, timeout=15)
        except Exception as e:
            return []

        links = re.findall(r'href=[\"\']famous2\.asp\?case1=(\d+)[\"\']>(.*?)</a>', res_post.text)
        
        results = []
        for case_id, title in links:
            detail_url = f"{self.base_url}/famous2.asp?case1={case_id}"
            record = {
                "source_system": "SUPLIS",
                "case_name": re.sub(r'<[^>]+>', '', title).strip(),
                "detail_url": detail_url,
                "status": "DISCOVERED_UNRESOLVED"
            }
            
            try:
                self.session.headers.update({'Referer': f'{self.base_url}/time1.asp'})
                res_detail = self.session.get(detail_url, verify=False, timeout=5)
                text = re.sub(r'<[^>]+>', ' ', res_detail.text)
                text = re.sub(r'\s+', ' ', text)
                
                c = re.search(r'Case No\.:\s*(.*?)\s*Date Of Judgement:', text)
                d = re.search(r'Date Of Judgement:\s*(\d{2}/\d{2}/\d{4})', text)
                ci = re.search(r'Citation\(s\)\s*(.*?)(No Record|HOME)', text)
                
                record["decision_date"] = d.group(1).strip() if d else None
                record["case_number"] = re.sub(r'&nbsp;', ' ', c.group(1)).strip() if c else None
                record["citation"] = re.sub(r'&nbsp;', ' ', ci.group(1)).strip() if ci else None
            except Exception:
                pass
            results.append(record)
            
        return results

# Implementation note: 
# Resolution to actual pi.sci.gov.in PDFs requires a Diary Number or SCR token.
# SUPLIS only provides Case Number / Citation.
# SCR Search (https://scr.sci.gov.in/scrsearch/) maps Citations to PDFs but enforces CAPTCHA per query.
# Thus, automated resolution is blocked until a CAPTCHA strategy or secondary index is permitted.
