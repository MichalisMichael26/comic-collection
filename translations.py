"""English interface text. The code keeps the Greek text, which is also the key
in translations_en.json. Text without an entry is shown as it is written."""
from hashlib import sha256
from pathlib import Path
import json

from flask import Response, request

ENGLISH = json.loads((Path(__file__).resolve().parent / "translations_en.json").read_text(encoding="utf-8"))
SCRIPT = "window.cvT=(d=>s=>Object.hasOwn(d,s)?d[s]:s)(" + json.dumps(ENGLISH, ensure_ascii=False, separators=(",", ":")) + ");"
VERSION = sha256(SCRIPT.encode()).hexdigest()[:12]
DATA_FIELDS = {"name", "series_name", "label", "description", "source_label", "source_name", "publisher", "creators", "character", "format", "language", "note", "reason"}
REPRESENTATIVE = [k for k in ENGLISH if k.startswith(("Αντιπροσωπευτικός τόμος της σειράς", "Αντιπροσωπευτικό εξώφυλλο σειράς", " — δεν "))]

def language():
    value = request.args.get("lang") or request.cookies.get("cv_language") or "en"
    return "el" if value == "el" else "en"

def t(text):
    return ENGLISH.get(text, text) if language() == "en" else text

def data_text(text):
    if text.startswith("Αντιπροσωπευτικ"):  # Sentence built around a volume title.
        for part in REPRESENTATIVE:
            text = text.replace(part, ENGLISH[part])
    return ENGLISH.get(text, text)

def localize(value):
    """Copy of catalogue data with series names and descriptions in the page language."""
    if language() != "en":
        return value
    if isinstance(value, list):
        return [localize(item) for item in value]
    if not isinstance(value, dict):
        return value
    result = {k: data_text(v) if k in DATA_FIELDS and isinstance(v, str) else localize(v) for k, v in value.items()}
    if result.get("description_en"):
        result["description"] = result["description_en"]
    if result.get("series_name") != value.get("series_name"):
        result["series_name_local"] = value["series_name"]  # Keeps Greek searches working.
    return result

def install_translations(app):
    @app.context_processor
    def translation_helpers():
        return {"cv_language": language(), "t": t, "i18n_version": VERSION}

    # Not /static, so that its version always follows translations_en.json.
    @app.get("/i18n/en.js")
    def english_script():
        response = Response(SCRIPT, mimetype="text/javascript")
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response
