"""Greek newsstand issues of Marvel and DC comics, grouped by run (one title of one publisher).

An ownership key is run id * 1000 + issue number, for example Flash 3 (run 10) is 10003. A new
issue or a new run therefore never moves another one. Never reuse or change a run id.
Only issues that a source lists one by one are included; an empty title is not recorded there.
"""
from functools import lru_cache
from pathlib import Path
import json

SLUG = "greek-newsstand"
FILE = Path(__file__).with_name("newsstand_issues.json")

@lru_cache(maxsize=1)
def load():
    rows = []
    for run in json.loads(FILE.read_text(encoding="utf-8")):
        label = f'{run["name"]} ({", ".join(str(run[k]) for k in ("publisher", "year") if k in run)})'
        for issue, title in run["issues"].items():
            rows.append({
                "number": run["id"] * 1000 + int(issue), "issue": int(issue), "run": label,
                "title": f'{run["name"]} #{issue}' + (f": {title}" if title else ""),
                "language": "Ελληνικά", "publisher": run["publisher"], "source": run["source"], "owned": False,
            })
    return rows
