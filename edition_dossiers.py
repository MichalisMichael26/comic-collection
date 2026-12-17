"""Evidence-led edition records. A related ISBN is not proof of the local cover or copy."""
from pathlib import Path
import json
from urllib.parse import urlparse
from functools import lru_cache

ROOT=Path(__file__).parent

@lru_cache(maxsize=4)
def read_json(name):
    try:
        return json.loads((ROOT/name).read_text(encoding="utf-8"))
    except (OSError,ValueError):
        return {}

def valid_isbn13(value):
    s=str(value).replace("-","").replace(" ","")
    return len(s)==13 and s.isascii() and s.isdigit() and sum(int(c)*(1 if i%2==0 else 3) for i,c in enumerate(s))%10==0

def safe_url(s):
    if not isinstance(s,str): return ""
    p=urlparse(s)
    return s if p.scheme=="https" and p.netloc else ""

def dossier(row):
    key=row["series"]+"/"+str(row["number"])
    curated=read_json("edition_dossiers.json").get(key,{})
    editions=[e for e in curated.get("editions",[]) if valid_isbn13(e.get("isbn","")) and safe_url(e.get("source",""))]
    known={e["isbn"] for e in editions}
    raw=read_json("catalog_edition_candidates.json").get("candidates",{}).get(key,[])
    candidates=[]
    for e in raw:
        isbn=e.get("isbn","")
        if isbn and (not valid_isbn13(isbn) or isbn in known): continue
        if not safe_url(e.get("source","")): continue
        candidates.append({k:e[k] for k in ("title","isbn","publisher","source","note","source_name","language","writer","artist","original_title","original_year","release_date","collected_issues","series_issue_number","format","pages","dimensions","collection_title","series_issn","creators") if k in e})
    return {"series":row["series"],"series_name":row["series_name"],"number":row["number"],"title":row["title"],"entry_kind":row.get("entry_kind","catalogue_entry"),"cover_status":row.get("cover_status"),"cover_source":safe_url(row.get("cover_source") or (row.get("source","") if row.get("cover_status") in ("publisher","representative") else "")),"summary_en":curated.get("summary_en",""),"summary_el":curated.get("summary_el",""),"editions":editions,"candidates":candidates,"exact_copy_confirmed":False}
