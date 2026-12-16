"""Non-destructive catalogue integrity report for international ComicVerse."""
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlparse
import json
from app import app, get_all_comics
from cover_quality import ROOT, inspect_cover, key

def audit():
    try:
        sources = json.loads((ROOT / "repair_sources.json").read_text(encoding="utf-8"))
        if not isinstance(sources, dict):
            sources = {}
    except (OSError, ValueError):
        sources = {}
    with app.test_request_context():
        comics = get_all_comics()
    counts = Counter()
    series_counts = defaultdict(Counter)
    groups = defaultdict(list)
    issues = []
    ids = set()
    for c in comics:
        series, number = c["series"], key(c["number"])
        ident = series + "/" + number
        if ident in ids:
            issues.append({"id": ident, "issue": "duplicate_catalog_id"})
        ids.add(ident)
        info = inspect_cover(series, number)
        counts[info["status"]] += 1
        series_counts[series][info["status"]] += 1
        path = info["path"]
        if not path:
            issues.append({"id": ident, "issue": info["status"], "title": c["title"]})
            continue
        try:
            groups[sha256(path.read_bytes()).hexdigest()].append(ident)
        except OSError:
            issues.append({"id": ident, "issue": "unreadable_file"})
        if info["status"] in ("available", "review"):
            issues.append({"id": ident, "issue": "edition_visual_review", "title": c["title"], "path": path.relative_to(ROOT).as_posix()})
        if path.parent.name == "verified":
            record = sources.get(ident, {})
            if not isinstance(record, dict):
                record = {}
            source = urlparse(str(record.get("source") or ""))
            if source.scheme not in ("https", "http") or not source.netloc:
                issues.append({"id": ident, "issue": "missing_recorded_source"})
            if record.get("path") != path.relative_to(ROOT).as_posix():
                issues.append({"id": ident, "issue": "missing_or_mismatched_source_path"})
    shared = [sorted(set(values)) for values in groups.values() if len(set(values)) > 1]
    return {"catalog_entries": len(comics), "cover_status_counts": dict(sorted(counts.items())),
            "series_cover_status_counts": {k:dict(sorted(v.items())) for k,v in sorted(series_counts.items())},
            "shared_image_candidates": sorted(shared), "review_items": issues,
            "note": "Shared images may be legitimate editions. Review manually; no files or ownership records are changed."}

if __name__ == "__main__":
    print(json.dumps(audit(), ensure_ascii=False, indent=2))
