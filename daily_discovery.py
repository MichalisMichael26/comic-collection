"""Deterministic daily discovery from existing catalogue; never invent release dates."""
from datetime import date
import re
from pathlib import Path
import json

def daily_discovery(comics, today=None, legends=None):
    today = today or date.today()
    if legends is None:
        try:
            legends = json.loads((Path(__file__).parent / "legendary_issues.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            legends = []
    eligible = [c for c in comics if c.get("image") and c.get("cover_status") not in ("review","missing") and c.get("entry_kind") != "series"]
    eligible.sort(key=lambda c:(c["series"],str(c["number"])))
    verified = [c for c in eligible if c.get("cover_status") == "publisher"]
    # Prefer traceable cover sources without silently representing them as visually verified.
    pool = verified or eligible
    featured = pool[today.toordinal() % len(pool)] if pool else None
    month_names = "January February March April May June July August September October November December".split()
    matches=[]
    for row in legends:
        # Match only an explicitly stated leading day and month, not inferred dates.
        m=re.match(r"^(\d{1,2})\s+([A-Za-z]+)\s+\d{4}\b",row.get("date",""))
        if m and m.group(2)==month_names[today.month-1] and int(m.group(1))==today.day:
            matches.append(row)
    historical = matches[0] if matches else (legends[today.toordinal()%len(legends)] if legends else None)
    recent = [c for c in eligible if c.get("new")]
    return {"date": today.isoformat(),"featured":featured,"historical":historical,"anniversary":bool(matches),"recent":recent[:12],"eligible":len(eligible)}
