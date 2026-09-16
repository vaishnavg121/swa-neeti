import requests
import re
from typing import List, Dict, Optional
from datetime import datetime

class SuplisDiscoveryAdapter:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36',
            'Origin': 'https://registry.sci.gov.in'
        })
        # Disable insecure request warnings
        import urllib3
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        
    def discover_by_date(self, d1: str, m1: str, y1: str, d2: str, m2: str, y2: str) -> List[Dict]:
        # initialize session
        self.session.headers.update({'Referer': 'https://registry.sci.gov.in/library-portal/suplis/time.asp'})
        try:
            self.session.get('https://registry.sci.gov.in/library-portal/suplis/time.asp', verify=False, timeout=10)
        except Exception as e:
            return []
            
        url_post = 'https://registry.sci.gov.in/library-portal/suplis/time1.asp'
        payload = {
            'd1': d1, 'm1': m1, 'y1': y1,
            'd2': d2, 'm2': m2, 'y2': y2,
            'submit1': 'Submit'
        }
        
        try:
            res_post = self.session.post(url_post, data=payload, verify=False, timeout=10)
        except Exception as e:
            return []
            
        if 'Nothing found' in res_post.text:
            return []
            
        # Parse links to famous2.asp?case1=XXXX
        case_links = re.findall(r'href=[\"\']famous2\.asp\?case1=(\d+)[\"\']>(.*?)</a>', res_post.text)
        
        results = []
        # update referer to time1.asp
        self.session.headers.update({'Referer': 'https://registry.sci.gov.in/library-portal/suplis/time1.asp'})
        
        for case_id, title in case_links:
            # We don't fetch every detail page aggressively to save time/limits, we just record the basic discovery metadata
            # Wait, the prompt asks to resolve to official metadata. I will fetch the detail page.
            url_detail = f'https://registry.sci.gov.in/library-portal/suplis/famous2.asp?case1={case_id}'
            try:
                res_detail = self.session.get(url_detail, verify=False, timeout=5)
                text = re.sub(r'<[^>]+>', ' ', res_detail.text)
                text = re.sub(r'\s+', ' ', text)
                
                # attempt to parse case no, date, etc.
                case_no_match = re.search(r'Case No\.:\s*(.*?)\s*Date Of Judgement:', text)
                case_no = re.sub(r'&nbsp;', ' ', case_no_match.group(1)).strip() if case_no_match else None
                
                date_match = re.search(r'Date Of Judgement:\s*(\d{2}/\d{2}/\d{4})', text)
                date_val = date_match.group(1).strip() if date_match else None
                
                cit_match = re.search(r'Citation\(s\)\s*(.*?)(No Record|HOME)', text)
                citations = re.sub(r'&nbsp;', ' ', cit_match.group(1)).strip() if cit_match else None
                
                results.append({
                    "source_system": "SUPLIS",
                    "case_name": re.sub(r'<[^>]+>', '', title).strip(),
                    "decision_date": date_val,
                    "case_number": case_no,
                    "citation": citations,
                    "detail_url": url_detail,
                    "official_locator": None,
                    "discovery_query": f"DATE: {d1}/{m1}/{y1}-{d2}/{m2}/{y2}"
                })
            except Exception as e:
                pass
                
            if len(results) >= 20: # Just cap at 20 for this proof of concept
                break
                
        return results

if __name__ == '__main__':
    import json
    adapter = SuplisDiscoveryAdapter()
    
    # Try discovering cases around Aug 18, 2022
    records = adapter.discover_by_date('01', '08', '2022', '31', '08', '2022')
    print(f"Discovered {len(records)} records")
    for r in records[:2]:
        print(r)
        
    with open("artifacts/suplis_discovery_records.json", "w") as f:
        json.dump(records, f, indent=2)
