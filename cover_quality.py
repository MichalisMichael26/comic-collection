"""Read-only cover audit. Never modifies collection ownership or source images."""
from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlparse, parse_qs
import json
import re
from PIL import Image

ROOT = Path(__file__).resolve().parent / "static" / "covers"
EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".gif")
BAD_SOURCE = re.compile(r"(?:^|[/_.-])(logo|placeholders?|blank[-_]?page[-_]?cover|blank[-_]?cover|no[-_]?image|no[-_]?cover|favicon|banner)(?:[/_.?-]|$)", re.I)

def key(number):
    try:
        return str(int(number))
    except (ValueError, TypeError):
        return str(number).upper()

@lru_cache(maxsize=4096)
def candidates(series, number):
    n = key(number)
    names = [f"{int(n):03d}", f"{int(n):02d}", n] if n.isdigit() else [n.lower(), n]
    return list(dict.fromkeys(p for name in names for ext in EXTENSIONS
                              if (p := ROOT / series / (name + ext)).is_file()))

@lru_cache(maxsize=1)
def inventory():
    try:
        manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8")).get("covers", {})
    except (OSError, ValueError):
        manifest = {}
    files = {}
    groups = defaultdict(list)
    for folder in ROOT.iterdir() if ROOT.is_dir() else ():
        if not folder.is_dir():
            continue
        for p in folder.iterdir():
            if p.suffix.lower() not in EXTENSIONS or not p.is_file():
                continue
            n = key(p.stem)
            try:
                raw = p.read_bytes()
                digest = sha256(raw).hexdigest()
                with Image.open(p) as im:
                    w, h = im.size
                    im.verify()
                # verify() checks the encoded file structure without decoding every pixel.
                # Full pixel decoding for the entire archive caused slow cold starts.
                valid = w >= 100 and h >= 120
            except Exception:
                digest, valid = "", False
            files[p] = (digest, valid)
            if valid:
                groups[(folder.name, digest)].append(n)
    return manifest, files, {k: set(v) for k, v in groups.items()}

@lru_cache(maxsize=1)
def repair_sources():
    try:
        data=json.loads((ROOT / "repair_sources.json").read_text(encoding="utf-8"))
        return data if isinstance(data,dict) else {}
    except (OSError,ValueError):
        return {}

def has_recorded_source(series,n,path):
    relative=path.relative_to(ROOT).as_posix()
    record=repair_sources().get(series+"/"+n,{})
    if isinstance(record,dict) and record.get("path")==relative:
        source=urlparse(str(record.get("source") or ""))
        image=urlparse(str(record.get("image_url") or ""))
        if source.scheme in ("http","https") and source.netloc and not BAD_SOURCE.search(str(record.get("image_url") or "")):
            # PRH pages may contain thumbnails of related editions. Compare ISBN explicitly.
            if source.hostname=="prhcomics.com":
                isbn=parse_qs(source.query).get("isbn",[""])[0]
                if not re.fullmatch(r"\d{13}",isbn) or image.hostname!="images.penguinrandomhouse.com" or image.path!="/cover/"+isbn:
                    return False
            return True
    manifest=inventory()[0]
    entry=manifest.get(series,{}).get(n,{})
    source_url=str(entry.get("source") or "")
    source=urlparse(source_url)
    if entry.get("path")=="/static/covers/"+relative and source.scheme in ("http","https") and source.netloc:
        if BAD_SOURCE.search(source_url):
            return False
        if source.hostname=="prhcomics.com":
            isbn=parse_qs(source.query).get("isbn",[""])[0]
            if not re.fullmatch(r"\d{13}",isbn):
                return False
        return True
    return False


def recorded_source_for_cover(series,n,path):
    if not path or not has_recorded_source(series,key(n),path):
        return ""
    record=repair_sources().get(series+"/"+key(n),{})
    if isinstance(record,dict) and record.get("path")==path.relative_to(ROOT).as_posix():
        return str(record.get("source") or "")
    entry=inventory()[0].get(series,{}).get(key(n),{})
    return str(entry.get("source") or "")


@lru_cache(maxsize=512)
def representative_cover(series, number):
    """Return a transparently labelled series representative, never an exact issue-cover claim."""
    try:
        data=json.loads((ROOT.parent.parent / "arkas_subseries.json").read_text(encoding="utf-8"))
        record=data.get(series+"/"+key(number),{})
    except (OSError,ValueError,AttributeError):
        return None
    image_url=str(record.get("representative_image_url") or "")
    source_url=str(record.get("representative_source") or "")
    image_source=str(record.get("representative_image_source") or "")
    image=urlparse(image_url)
    source=urlparse(source_url)
    image_source_parsed=urlparse(image_source)
    allowed_images={"b.scdn.gr","www.hartorama.gr"}
    allowed_image_sources={"www.skroutz.gr","www.hartorama.gr"}
    if (image.scheme!="https" or image.hostname not in allowed_images
            or source.scheme!="https" or source.hostname!="www.patakis.gr"
            or image_source_parsed.scheme!="https" or image_source_parsed.hostname not in allowed_image_sources):
        return None
    if not record.get("representative_title"):
        return None
    return {"title":record["representative_title"],"image_url":image_url,
            "source":source_url,"image_source":image_source}


@lru_cache(maxsize=4096)
def inspect_cover(series, number):
    manifest, files, hashes = inventory()
    n = key(number)
    entry = manifest.get(series, {}).get(n, {})
    # A source-linked repaired image is stored separately so existing files remain untouched.
    repair = ROOT / series / "verified" / (n.lower() + ".jpg")
    if repair.is_file():
        try:
            with Image.open(repair) as im:
                w,h = im.size
                im.verify()
            if w >= 100 and h >= 120:
                if has_recorded_source(series,n,repair):
                    record=repair_sources().get(series+"/"+n,{})
                    if record.get("representative_title"):
                        return {"status": "representative", "reason": "Αντιπροσωπευτικός τόμος της σειράς: "+record["representative_title"]+" — δεν πιστοποιεί το εξώφυλλο όλων των τόμων.", "path": repair}
                    return {"status": "publisher", "reason": "Καταγεγραμμένη πηγή εικόνας — εκκρεμεί οπτική ταυτοποίηση", "path": repair}
                return {"status": "available", "reason": "Υπάρχει αρχείο — δεν έχει καταγραφεί η πηγή της συγκεκριμένης εικόνας", "path": repair}
        except Exception:
            pass
    paths = candidates(series, number)
    if not paths:
        representative=representative_cover(series,n)
        if representative:
            return {"status":"representative",
                    "reason":"Αντιπροσωπευτικό εξώφυλλο σειράς: "+representative["title"]+" — δεν είναι το ακριβές εξώφυλλο κάθε επιμέρους τόμου.",
                    "path":None}
        return {"status": "missing", "reason": "Δεν υπάρχει αρχείο", "path": None}
    chosen = paths[0]
    digest, valid = files.get(chosen, ("", False))
    if not valid:
        return {"status": "invalid", "reason": "Μη έγκυρο ή πολύ μικρό αρχείο", "path": None}
    if BAD_SOURCE.search(entry.get("source") or ""):
        return {"status": "invalid", "reason": "Λογότυπο ή άσχετη εικόνα πηγής", "path": None}
    if len(hashes.get((series, digest), set())) > 1:
        return {"status": "duplicate", "reason": "Ίδια εικόνα σε διαφορετικά τεύχη", "path": None}
    conflict = len({files.get(p, ("", False))[0] for p in paths}) > 1
    if conflict:
        return {"status":"review","reason":"Διαφορετικά αρχεία για το ίδιο τεύχος","path":chosen}
    if has_recorded_source(series,n,chosen):
        return {"status":"publisher","reason":"Καταγεγραμμένη πηγή εικόνας — εκκρεμεί οπτική ταυτοποίηση","path":chosen}
    return {"status":"available","reason":"Υπάρχει αρχείο — εκκρεμεί οπτική ταυτοποίηση","path":chosen}
