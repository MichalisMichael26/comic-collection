"""Non-destructive catalogue integrity and visual-similarity report."""
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlparse
import json

from PIL import Image, ImageOps

from app import app, get_all_comics
from cover_quality import ROOT, inspect_cover, key, representative_cover


def difference_hash(image):
    """64-bit dHash: catches visually identical images with different file encodings."""
    sample = ImageOps.fit(image.convert("L"), (9, 8), method=Image.Resampling.LANCZOS)
    pixels = list(sample.getdata())
    value = 0
    for y in range(8):
        for x in range(8):
            value = (value << 1) | int(pixels[y * 9 + x] > pixels[y * 9 + x + 1])
    return value


def audit():
    try:
        sources = json.loads((ROOT / "repair_sources.json").read_text(encoding="utf-8"))
        if not isinstance(sources, dict):
            sources = {}
    except (OSError, ValueError):
        sources = {}
    try:
        manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8")).get("covers", {})
    except (OSError, ValueError, AttributeError):
        manifest = {}
    try:
        candidates = json.loads((ROOT.parent.parent / "catalog_edition_candidates.json").read_text(encoding="utf-8")).get("candidates", {})
    except (OSError, ValueError, AttributeError):
        candidates = {}
    try:
        curated = json.loads((ROOT.parent.parent / "edition_dossiers.json").read_text(encoding="utf-8"))
    except (OSError, ValueError, AttributeError):
        curated = {}
    documented_edition_records=sum(len(v.get("editions",[])) for v in curated.values())
    documented_edition_dossiers=sum(bool(v.get("editions")) for v in curated.values())

    provenance_counts = Counter()
    edition_rows = []
    with app.test_request_context():
        comics = get_all_comics()
    counts = Counter()
    series_counts = defaultdict(Counter)
    groups = defaultdict(list)
    perceptual = []
    source_usage = defaultdict(list)
    legacy_source_usage = defaultdict(list)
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
        row = {"id": ident, "title": c["title"], "status": info["status"],
               "edition_candidates": candidates.get(ident, [])}
        edition_rows.append(row)

        if not path:
            if info["status"] == "representative":
                rep = representative_cover(series, number)
                provenance_counts["representative_image"] += 1
                row["representative_title"] = rep["title"] if rep else ""
                row["representative_image_url"] = rep["image_url"] if rep else ""
                row["representative_source"] = rep["source"] if rep else ""
                row["representative_image_source"] = rep["image_source"] if rep else ""
                issues.append({"id": ident, "issue": "representative_cover_visual_review",
                               "title": c["title"], "representative_title": row["representative_title"]})
            else:
                provenance_counts["no_image"] += 1
                issues.append({"id": ident, "issue": info["status"], "title": c["title"]})
            continue

        relative = path.relative_to(ROOT).as_posix()
        row["path"] = relative
        recorded = sources.get(ident, {})
        legacy = manifest.get(series, {}).get(number, {})
        matched = None
        image_url = None
        if isinstance(recorded, dict) and recorded.get("path") == relative:
            matched = recorded.get("source")
            image_url = recorded.get("image_url") or matched
        elif isinstance(legacy, dict) and legacy.get("path") == "/static/covers/" + relative:
            matched = legacy.get("source")
            image_url = legacy.get("image_url") or matched
        elif isinstance(legacy, dict) and legacy.get("source"):
            row["legacy_manifest_source"] = legacy.get("source")
            row["legacy_manifest_path"] = legacy.get("path", "")
            legacy_source_usage[str(legacy.get("source"))].append({"id": ident, "title": c["title"],
                                                                    "legacy_path": legacy.get("path", ""),
                                                                    "selected_path": relative})
            provenance_counts["legacy_source_path_mismatch"] += 1
            issues.append({"id": ident, "issue": "legacy_manifest_source_path_mismatch",
                           "legacy_path": legacy.get("path", ""), "selected_path": relative})

        parsed = urlparse(str(matched or ""))
        if parsed.scheme in ("https", "http") and parsed.netloc:
            row["recorded_source"] = matched
            provenance_counts["matching_file_source"] += 1
        else:
            provenance_counts["no_matching_file_source"] += 1

        if image_url:
            source_usage[str(image_url)].append({"id": ident, "title": c["title"], "path": relative})

        try:
            raw = path.read_bytes()
            digest = sha256(raw).hexdigest()
            with Image.open(path) as im:
                width, height = im.size
                visual_hash = difference_hash(im)
            groups[digest].append(ident)
            perceptual.append({"id": ident, "title": c["title"], "path": relative,
                               "hash": visual_hash, "ratio": width / height})
        except (OSError, ValueError):
            issues.append({"id": ident, "issue": "unreadable_file"})

        if info["status"] in ("available", "review"):
            issues.append({"id": ident, "issue": "edition_visual_review",
                           "title": c["title"], "path": relative})
        if info["status"] == "representative":
            rep = recorded if isinstance(recorded, dict) else {}
            issues.append({"id": ident, "issue": "representative_cover_visual_review",
                           "title": c["title"], "representative_title": rep.get("representative_title", ""),
                           "path": relative})

        if path.parent.name == "verified":
            record = recorded if isinstance(recorded, dict) else {}
            source = urlparse(str(record.get("source") or ""))
            if source.scheme not in ("https", "http") or not source.netloc:
                issues.append({"id": ident, "issue": "missing_recorded_source"})
            if record.get("path") != relative:
                issues.append({"id": ident, "issue": "missing_or_mismatched_source_path"})

    shared = [sorted(set(values)) for values in groups.values() if len(set(values)) > 1]

    visual_duplicates = []
    for i, left in enumerate(perceptual):
        for right in perceptual[i + 1:]:
            distance = (left["hash"] ^ right["hash"]).bit_count()
            ratio_gap = abs(left["ratio"] - right["ratio"])
            if distance <= 2 and ratio_gap <= 0.05:
                visual_duplicates.append({"ids": [left["id"], right["id"]],
                                          "titles": [left["title"], right["title"]],
                                          "paths": [left["path"], right["path"]],
                                          "dhash_distance": distance})
                issues.append({"id": left["id"], "related_id": right["id"],
                               "issue": "possible_visual_duplicate", "dhash_distance": distance})

    reused_sources = []
    for source, records in source_usage.items():
        unique_ids = {r["id"] for r in records}
        if len(unique_ids) > 1:
            reused_sources.append({"image_url": source, "records": records})
            issues.append({"id": records[0]["id"], "related_ids": sorted(unique_ids),
                           "issue": "reused_image_source_url"})
    reused_legacy_sources = []
    for source, records in legacy_source_usage.items():
        unique_ids = {r["id"] for r in records}
        if len(unique_ids) > 1:
            reused_legacy_sources.append({"legacy_image_url": source, "records": records})
            issues.append({"id": records[0]["id"], "related_ids": sorted(unique_ids),
                           "issue": "reused_legacy_manifest_source_url"})

    return {"catalog_entries": len(comics), "repair_source_records": len(sources),
            "documented_edition_dossiers": documented_edition_dossiers,
            "documented_edition_records": documented_edition_records,
            "cover_status_counts": dict(sorted(counts.items())),
            "series_cover_status_counts": {k: dict(sorted(v.items())) for k, v in sorted(series_counts.items())},
            "provenance_counts": dict(sorted(provenance_counts.items())),
            "edition_review_rows": edition_rows, "shared_image_candidates": sorted(shared),
            "visual_duplicate_candidates": visual_duplicates,
            "reused_image_sources": reused_sources, "reused_legacy_image_sources": reused_legacy_sources, "review_items": issues,
            "note": "Visual similarity and reused source URLs are review leads, not automatic proof of a wrong cover. Legacy manifest sources are not treated as sources for the currently selected image when their paths differ. No files or ownership records are changed."}


if __name__ == "__main__":
    print(json.dumps(audit(), ensure_ascii=False, indent=2))
