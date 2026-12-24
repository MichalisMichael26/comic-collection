"""Publisher-discovered catalogue additions, appended without changing existing IDs."""
import json
from pathlib import Path
SCOPE=frozenset(("asterix","lucky-luke","rantanplan","idefix","iznogoud","sherlock-holmes","arkas"))
FILE=Path(__file__).parent/"new_releases.json"
def load_releases():
    try:rows=json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError,ValueError):return []
    return [r for r in rows if isinstance(r,dict) and r.get("series") in SCOPE and isinstance(r.get("number"),int) and r["number"]>0 and isinstance(r.get("title"),str) and r["title"].strip()] if isinstance(rows,list) else []
