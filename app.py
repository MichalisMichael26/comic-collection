from flask import Flask, render_template, url_for, jsonify, abort, request
from pathlib import Path
import json
from release_catalog import load_releases
from cloud_sync import install_sync
from vault_access import install_vault_access
from world_archive import install_world_archive
from gcd_archive import install_gcd_archive
from cover_quality import inspect_cover, representative_cover, recorded_source_for_cover
from catalog_feedback import install_catalog_feedback
from brand_assets import install_brand
from translations import install_translations, language, localize, t
from cover_delivery import install_cover_delivery
from daily_discovery import daily_discovery
from edition_dossiers import dossier


# ============================================================
# DATA - ΠΑΛΙΕΣ ΚΑΤΗΓΟΡΙΕΣ
# ============================================================

from lucky_luke_data import (
    get_lucky_luke_comics
    as load_lucky_luke_comics
)

from idefix_data import (
    get_idefix_comics
    as load_idefix_comics
)

from arkas_data import (
    get_arkas_comics
    as load_arkas_comics
)

from iznogoud_data import (
    get_iznogoud_comics
    as load_iznogoud_comics
)

from rantanplan_data import (
    get_rantanplan_comics
    as load_rantanplan_comics
)

from sherlock_holmes_data import (
    get_sherlock_holmes_comics
    as load_sherlock_holmes_comics
)


# ============================================================
# DATA - ΝΕΕΣ ΚΑΤΗΓΟΡΙΕΣ
# ============================================================

from zelda_data import (
    get_zelda_comics
    as load_zelda_comics
)

from dc_comics_data import (
    get_dc_comics
    as load_dc_comics
)

import newsstand
from collected_editions import FIELDS as EDITION_FIELDS, with_collected_editions
from marvel_data import (
    get_marvel_comics
    as load_marvel_comics
)

from marvel_graphic_novel_data import (
    get_marvel_graphic_novels
    as load_marvel_graphic_novels
)


# ============================================================
# APP
# ============================================================

app = Flask(__name__)
install_brand(app)
install_cover_delivery(app)


install_translations(app)

@app.after_request
def remember_cv_language(response):
    if request.args.get("lang") in ("en", "el"):
        response.set_cookie("cv_language", request.args["lang"], max_age=31536000, samesite="Lax", secure=request.is_secure, httponly=True)
    return response
install_sync(app)
install_vault_access(app)
install_catalog_feedback(app)
install_world_archive(app)
install_gcd_archive(app)


# ============================================================
# ΚΑΤΗΓΟΡΙΕΣ
# ============================================================

categories = [

    {
        "name": "Αρκάς",
        "slug": "arkas",
    },

    {
        "name": "Λούκυ Λουκ",
        "slug": "lucky-luke",
    },

    {
        "name": "Αστερίξ",
        "slug": "asterix",
    },

    {
        "name": "Ιντεφίξ",
        "slug": "idefix",
    },

    {
        "name": "Ιζνογκούντ",
        "slug": "iznogoud",
    },

    {
        "name": "Ραντανπλάν",
        "slug": "rantanplan",
    },

    {
        "name": "Σέρλοκ Χολμς",
        "slug": "sherlock-holmes",
    },

    # ========================================================
    # ΝΕΕΣ ΚΑΤΗΓΟΡΙΕΣ
    # ========================================================

    {
        "name": "Zelda",
        "slug": "zelda",
    },

    {
        "name": "DC Comics",
        "slug": "dc-comics",
    },

    {
        "name": "Marvel",
        "slug": "marvel",
    },

    {
        "name": "Marvel Graphic Novel",
        "slug": "marvel-graphic-novel",
    },

    {
        "name": "Τεύχη περιπτέρου Marvel & DC",
        "slug": newsstand.SLUG,
    },

]


# ============================================================
# ΑΣΤΕΡΙΞ
# ============================================================

ASTERIX_TITLES = [

    "Ο Αγώνας των Αρχηγών",
    "Οβελίξ & Σια",
    "Ο Αστερίξ στην Ισπανία",
    "Ο Αστερίξ και οι Γότθοι",
    "Αστερίξ και Κλεοπάτρα",
    "Η Διχόνοια",
    "Η Κατοικία των Θεών",
    "Ο Μάντης",
    "Ο Γύρος της Γαλατίας",
    "Αστερίξ ο Γαλάτης",

    "Ο Αστερίξ στους Βέλγους",
    "Ο Αστερίξ στην Κορσική",
    "Ο Αστερίξ Μονομάχος",
    "Ο Αστερίξ και οι Νορμανδοί",
    "Οι Δάφνες του Καίσαρα",
    "Το Χρυσό Δρεπάνι",
    "Ο Αστερίξ στους Βρετανούς",
    "Ο Αστερίξ και η Χύτρα",
    "Η Ασπίδα της Αρβέρνης",
    "Ο Αστερίξ στους Ελβετούς",

    "Το Δώρο του Καίσαρα",
    "Ρόδο και Ξίφος",
    "Το Μεγάλο Ταξίδι",
    "Ο Αστερίξ Λεγεωνάριος",
    "Ο Αστερίξ στους Ολυμπιακούς Αγώνες",
    "Η Μεγάλη Τάφρος",
    "Η Οδύσσεια του Αστερίξ",
    "Ο Γιος του Αστερίξ",
    "Ο Αστερίξ και η Χαλαλίμα",
    "Η Γαλέρα του Οβελίξ",

    "Ο Αστερίξ και η Λατραβιάτα",
    "Ο Αστερίξ και η Επιστροφή των Γαλατών",
    "Και ο Ουρανός έπεσε στο κεφάλι τους",
    "Τα Γενέθλια των Αστερίξ και Οβελίξ",
    "Ο Αστερίξ στους Πίκτους",
    "Ο Πάπυρος του Καίσαρα",
    "Ο Αστερίξ και ο Υπεριταλικός",
    "Η Κόρη του Βερσινζεντορίξ",
    "Ο Αστερίξ και ο Γρύπας",
    "Η Λευκή Ίριδα",
    "Ο Αστερίξ στην Λουζιτανία",

]


# ============================================================
# ΤΟΠΙΚΟ COVER
# ============================================================

def get_local_cover(series, number):
    result = inspect_cover(series, number)
    if result["path"]:
        return url_for("static", filename="covers/" + result["path"].relative_to(Path(app.static_folder) / "covers").as_posix())
    if result["status"] == "representative":
        representative = representative_cover(series, number)
        return representative["image_url"] if representative else ""
    return ""


# ============================================================
# HELPER - ΜΕΤΑΤΡΟΠΗ DATA ΣΕ COMICS
# ============================================================

def build_comics(
    original,
    series_slug,
):

    comics = []

    for comic in original:

        number = (
            comic.get(
                "number"
            )
        )

        comics.append(
            {
                "number":
                    number,

                "title":
                    comic.get(
                        "title",
                        "",
                    ),

                "image":
                    get_local_cover(
                        series_slug,
                        number,
                    ),

                "owned":
                    comic.get(
                        "owned",
                        False,
                    ),

                "search_title":
                    comic.get(
                        "search_title",
                        "",
                    ),

                **{field: comic[field] for field in EDITION_FIELDS if comic.get(field)},
            }
        )

    return comics


# ============================================================
# ΑΣΤΕΡΙΞ
# ============================================================

def get_asterix_comics():

    comics = []

    for number, title in enumerate(
        ASTERIX_TITLES,
        start=1,
    ):

        comics.append(
            {
                "number":
                    number,

                "title":
                    title,

                "image":
                    get_local_cover(
                        "asterix",
                        number,
                    ),

                "owned":
                    False,
            }
        )

    return comics


# ============================================================
# ΛΟΥΚΥ ΛΟΥΚ
# ============================================================

def get_lucky_luke_comics():

    return build_comics(
        load_lucky_luke_comics(),
        "lucky-luke",
    )


# ============================================================
# ΙΝΤΕΦΙΞ
# ============================================================

def get_idefix_comics():

    return build_comics(
        load_idefix_comics(),
        "idefix",
    )


# ============================================================
# ΙΖΝΟΓΚΟΥΝΤ
# ============================================================

def get_iznogoud_comics():

    return build_comics(
        load_iznogoud_comics(),
        "iznogoud",
    )


# ============================================================
# ΡΑΝΤΑΝΠΛΑΝ
# ============================================================

def get_rantanplan_comics():

    return build_comics(
        load_rantanplan_comics(),
        "rantanplan",
    )


# ============================================================
# ΣΕΡΛΟΚ ΧΟΛΜΣ
# ============================================================

def get_sherlock_holmes_comics():

    return build_comics(
        load_sherlock_holmes_comics(),
        "sherlock-holmes",
    )


# ============================================================
# ΑΡΚΑΣ
# ============================================================

def get_arkas_comics():

    return build_comics(
        load_arkas_comics(),
        "arkas",
    )


# ============================================================
# ZELDA
# ============================================================

def get_zelda_comics():

    return build_comics(
        load_zelda_comics(),
        "zelda",
    )


# ============================================================
# DC COMICS
# ============================================================

def get_dc_comics():

    return build_comics(
        with_collected_editions("dc-comics", load_dc_comics()),
        "dc-comics",
    )


# ============================================================
# MARVEL
# ============================================================

def get_marvel_comics():

    return build_comics(
        with_collected_editions("marvel", load_marvel_comics()),
        "marvel",
    )


# ============================================================
# MARVEL GRAPHIC NOVEL
# ============================================================

def get_marvel_graphic_novels():

    return build_comics(
        load_marvel_graphic_novels(),
        "marvel-graphic-novel",
    )


# ============================================================
# GET COMICS
# ============================================================

def get_base_comics(
    slug
):

    if slug == "arkas":

        return (
            get_arkas_comics()
        )

    if slug == "lucky-luke":

        return (
            get_lucky_luke_comics()
        )

    if slug == "asterix":

        return (
            get_asterix_comics()
        )

    if slug == "idefix":

        return (
            get_idefix_comics()
        )

    if slug == "iznogoud":

        return (
            get_iznogoud_comics()
        )

    if slug == "rantanplan":

        return (
            get_rantanplan_comics()
        )

    if slug == "sherlock-holmes":

        return (
            get_sherlock_holmes_comics()
        )

    # ========================================================
    # ΝΕΕΣ ΚΑΤΗΓΟΡΙΕΣ
    # ========================================================

    if slug == "zelda":

        return (
            get_zelda_comics()
        )

    if slug == "dc-comics":

        return (
            get_dc_comics()
        )

    if slug == "marvel":

        return (
            get_marvel_comics()
        )

    if slug == "marvel-graphic-novel":

        return (
            get_marvel_graphic_novels()
        )

    if slug == newsstand.SLUG:

        return build_comics(newsstand.load(), slug)

    return []


# ============================================================
# ALL COMICS
# ============================================================

def get_comics(slug):
    comics=get_base_comics(slug)
    ids={str(c["number"]) for c in comics}
    for release in load_releases():
        if release["series"]==slug and str(release["number"]) not in ids:
            comics.extend(build_comics([dict(release,owned=False)],slug))
            ids.add(str(release["number"]))
    return comics

@app.route("/api/releases")
def release_status():
    try:
        report=json.loads((Path(__file__).parent/"release_report.json").read_text(encoding="utf-8"))
    except (OSError,ValueError):
        report={"checked_at":None,"sources":{},"added":[],"review":[]}
    return jsonify({"report":report,"releases":load_releases()})

def get_all_comics():

    all_comics = []

    for category in categories:

        comics = get_comics(
            category["slug"]
        )

        for comic in comics:

            item = (
                comic.copy()
            )

            item["series"] = (
                category["slug"]
            )

            item["series_name"] = (
                category["name"]
            )

            all_comics.append(
                item
            )

    return all_comics


# ============================================================
# GROUPS
# ============================================================

def comic_runs(comics):
    """Newsstand issues by magazine title; empty for every other series."""
    runs = {}
    for c in comics:
        if c.get("run"):
            runs.setdefault(c["run"], []).append(c)
    return [{"name": name, "comics": items, "numbers": [c["number"] for c in items]} for name, items in runs.items()]


def get_comic_groups():

    groups = []

    for category in categories:

        groups.append(
            {
                "category":
                    category,

                "comics":
                    get_comics(
                        category[
                            "slug"
                        ]
                    ),
            }
        )

    return groups


# ============================================================
# DASHBOARD
# ============================================================

@app.route("/vault")
def dashboard():

    all_comics = (
        get_all_comics()
    )

    total = len(
        all_comics
    )

    owned = sum(
        1
        for comic in all_comics
        if comic.get(
            "owned",
            False,
        )
    )

    stats = {
        "total":
            total,

        "owned":
            owned,

        "missing":
            total - owned,

        "duplicates":
            0,
    }

    return render_template(
        "dashboard.html",

        categories=
            categories,

        stats=
            stats,

        all_comics=
            all_comics,
    )


# ============================================================
# MISSING
# ============================================================

@app.route(
    "/missing"
)
def missing():

    # Same endpoint as the page, so the optional vault password covers it too.
    if request.args.get("cards") == newsstand.SLUG:
        return render_template("missing_runs.html", slug=newsstand.SLUG, runs=comic_runs(get_comics(newsstand.SLUG)))

    groups = [dict(g, runs=comic_runs(g["comics"])) for g in get_comic_groups()]

    return render_template(
        "missing.html",

        categories=
            categories,

        groups=
            groups,

        all_comics=
            get_all_comics(),
    )


@app.route("/rare")
def rare():
    # The marks live in the browser, so rare.js fills the list.
    return render_template("rare.html", categories=categories)


# ============================================================
# CATEGORY
# ============================================================

@app.route(
    "/category/<slug>"
)
def category(
    slug
):

    selected_category = next(
        (
            item
            for item in categories
            if item["slug"] == slug
        ),
        None,
    )

    if selected_category is None:

        return (
            t("Η κατηγορία δεν βρέθηκε."),
            404,
        )

    comics = get_comics(slug)

    return render_template(
        "category.html",

        languages=
            sorted({c["language"] for c in comics if c.get("language")}, key="Ελληνικά Αγγλικά".index),

        publishers=
            sorted({c["publisher"] for c in comics if c.get("publisher")}, key=str.casefold),

        runs=
            list(dict.fromkeys(c["run"] for c in comics if c.get("run"))),

        category=
            selected_category,

        comics=
            comics,

        categories=
            categories,
    )


# ============================================================
# COVER QUALITY CENTER
# ============================================================

# Public museum: explicit allowlist; never pass collection ownership or browser records.
MUSEUM_META = json.loads((Path(__file__).parent / "museum_worlds.json").read_text(encoding="utf-8"))

def museum_catalog():
    try:
        subseries=json.loads((Path(__file__).parent/"arkas_subseries.json").read_text(encoding="utf-8"))
    except (OSError,ValueError):
        subseries={}
    try:
        provenance=json.loads((Path(app.static_folder)/"covers"/"repair_sources.json").read_text(encoding="utf-8"))
    except (OSError,ValueError):
        provenance={}
    release_ids={(r["series"],str(r["number"])):r for r in load_releases()}
    result=[]
    for c in get_all_comics():
        row={k:c[k] for k in ("series","series_name","number","title","image")}
        row.update({k:c[k] for k in ("language","publisher","year","issue") if c.get(k)})
        cover_result=inspect_cover(c["series"],c["number"])
        row["cover_status"]=cover_result["status"]
        release=release_ids.get((c["series"],str(c["number"])),{})
        row["isbn"]=release.get("isbn","") or c.get("isbn","")
        row["source"]=recorded_source_for_cover(c["series"],c["number"],cover_result["path"]) if row["cover_status"] in ("publisher","representative") else ""
        row["source"]=row["source"] or release.get("source","") or c.get("source","")
        row["new"]=bool(release)
        group=subseries.get(c["series"]+"/"+str(c["number"]))
        if group:
            row["subseries"]=group
            row["entry_kind"]="series"
            if row["cover_status"] == "representative":
                representative=representative_cover(c["series"],c["number"])
                if representative:
                    row["source"]=representative["source"]
                    row["subseries"]=dict(group,
                        representative_title=representative["title"],
                        representative_source=representative["source"],
                        representative_image_source=representative["image_source"])
                else:
                    record=provenance.get(c["series"]+"/"+str(c["number"]),{})
                    if row["image"] and record.get("representative_title"):
                        row["subseries"]=dict(group,representative_title=record["representative_title"],representative_source=record.get("source",""),representative_image_source=record.get("image_url",""))
                        row["source"]=row["source"] or record.get("source","")
            else:
                record=provenance.get(c["series"]+"/"+str(c["number"]),{})
                if row["image"] and record.get("representative_title"):
                    row["subseries"]=dict(group,representative_title=record["representative_title"],representative_source=record.get("source",""),representative_image_source=record.get("image_url",""))
                    row["source"]=row["source"] or record.get("source","")
        result.append(row)
    return result

def collection_registry(comics):
    config=json.loads((Path(__file__).parent/"collection_registry.json").read_text(encoding="utf-8"))
    rows=[]
    for category in categories:
        slug=category["slug"]
        items=[c for c in comics if c["series"]==slug]
        covers=[c for c in items if c["image"]]
        rows.append({"id":slug,"name":category["name"],"group":config["local_groups"].get(slug,"Other Comics"),"mode":"local","count":len(items),"covers":len(covers),"missing":len(items)-len(covers),"verified":sum(c["cover_status"]=="publisher" for c in items),"sample":next(iter(covers),None)})
    rows.extend(dict(r,mode="external") for r in config["external"])
    return rows

@app.get("/api/collections")
def collections_api():
    return jsonify(collection_registry(museum_catalog()))

@app.get("/")
@app.get("/research")
def home():
    if request.path == "/" and "room" in request.args:
        return museum(immersive=True)
    comics=museum_catalog()
    with_covers=[c for c in comics if c["image"]]
    # One representative per series, alternating American, Japanese and European comics.
    spotlight_order=("marvel-graphic-novel","dc-comics","zelda","lucky-luke","marvel","arkas","asterix","sherlock-holmes","idefix","iznogoud","rantanplan")
    spotlight=[]
    for slug in dict.fromkeys((*spotlight_order,*(c["slug"] for c in categories))):
        candidates=[c for c in with_covers if c["series"]==slug]
        if candidates:
            spotlight.append(next((c for c in candidates if c["cover_status"]=="publisher"),candidates[0]))
    featured=next((c for c in spotlight if c["series"]=="dc-comics"),spotlight[0] if spotlight else None)
    if request.path == "/" and request.args.get("research") != "1":
        daily=daily_discovery(comics)
        featured=daily["featured"] or featured
        if featured:
            spotlight=[featured]+[c for c in spotlight if (c["series"],c["number"])!=(featured["series"],featured["number"])]
        return render_template("comic_editorial_home.html",featured=localize(featured),spotlight=localize(spotlight),lang=language(),daily=localize(daily))
    worlds=[]
    for category in categories:
        items=[c for c in comics if c["series"]==category["slug"]]
        worlds.append({"slug":category["slug"],"name":category["name"],"count":len(items),"sample":next((c for c in items if c["image"]),None)})
    source_linked=sum(c["cover_status"]=="publisher" for c in comics)
    representative=sum(c["cover_status"]=="representative" for c in comics)
    unlinked=sum(bool(c["image"]) and c["cover_status"] not in ("publisher","representative") for c in comics)
    return render_template("comic_home.html",comics=localize(comics),worlds=localize(worlds),featured=localize(featured),spotlight=localize(spotlight),total=len(comics),available=len(with_covers),registry=localize(collection_registry(comics)),source_linked=source_linked,representative=representative,unlinked=unlinked)

@app.get("/museum/legends")
def legends():
    rows=json.loads((Path(__file__).parent/"legendary_issues.json").read_text(encoding="utf-8"))
    return render_template("legends.html",legends=localize(rows))

@app.get("/api/legends")
def legends_api():
    return jsonify(json.loads((Path(__file__).parent/"legendary_issues.json").read_text(encoding="utf-8")))

@app.get("/museum")
@app.get("/museum/<slug>")
def museum(slug=None, immersive=None):
    if immersive is None:
        immersive = ("classic" not in request.args or request.args.get("immersive") == "1") and slug is None
    if slug is not None and slug not in MUSEUM_META:
        abort(404)
    comics=museum_catalog()
    worlds=[]
    for c in categories:
        items=[x for x in comics if x["series"]==c["slug"]]
        worlds.append(dict(c, **MUSEUM_META[c["slug"]], total=len(items), covers=sum(bool(x["image"]) for x in items), samples=[x for x in items if x["image"]][:3]))
    legends=json.loads((Path(__file__).parent/"legendary_issues.json").read_text(encoding="utf-8"))
    return render_template("museum.html", worlds=localize(worlds), comics=localize(comics), selected=slug, total=len(comics), available=sum(bool(c["image"]) for c in comics), legends=localize(legends), immersive=immersive)

@app.get("/api/edition-dossier/<series>/<number>")
def edition_dossier_api(series,number):
    if len(series)>80 or len(number)>40:
        abort(404)
    row=next((c for c in museum_catalog() if c["series"]==series and str(c["number"])==number),None)
    if row is None:
        abort(404)
    return jsonify(localize(dossier(row)))

@app.get("/api/catalog-quality")
def catalog_quality_api():
    comics = museum_catalog()
    groups = {}
    seen = set()
    duplicates = []
    for c in comics:
        slug = c["series"]
        g = groups.setdefault(slug, {"series": slug, "name": c["series_name"], "records": 0, "with_cover": 0, "recorded_cover_source": 0, "documented_editions": 0, "documented_edition_records": 0, "bibliographic_reference_dossiers": 0, "bibliographic_reference_records": 0, "representative_covers": 0, "status": {}})
        g["records"] += 1
        g["with_cover"] += int(bool(c["image"]))
        g["recorded_cover_source"] += int(c["cover_status"] == "publisher")
        record_dossier = dossier(c)
        g["documented_editions"] += int(bool(record_dossier["editions"]))
        g["documented_edition_records"] += len(record_dossier["editions"])
        g["bibliographic_reference_dossiers"] += int(bool(record_dossier["candidates"]))
        g["bibliographic_reference_records"] += len(record_dossier["candidates"])
        g["representative_covers"] += int(c["cover_status"] == "representative")
        status = c["cover_status"]
        g["status"][status] = g["status"].get(status, 0) + 1
        key = (slug, str(c["number"]))
        if key in seen:
            duplicates.append({"series": slug, "number": str(c["number"])})
        seen.add(key)
    fields = ("records", "with_cover", "recorded_cover_source", "documented_editions", "documented_edition_records", "bibliographic_reference_dossiers", "bibliographic_reference_records", "representative_covers")
    return jsonify({"totals": {field: sum(g[field] for g in groups.values()) for field in fields}, "series": list(groups.values()), "duplicate_catalogue_keys": duplicates, "notes": {"exact_cover_match": "Not established by technical audit", "series_completeness": "Not established without a reference bibliography", "edition_count": "Records with at least one documented related edition", "edition_copy_identity": "Related editions do not identify the exact physical copy", "image_count": "Includes series-level representative images", "recorded_source": "A URL is associated with the selected image path; this does not prove exact-edition matching"}})


@app.get("/api/museum")
def museum_api():
    return jsonify(museum_catalog())

@app.route("/api/catalog")
def catalog_api():
    fields=("series","series_name","number","title","image")
    extra=("language","publisher","isbn","year","issue")
    return jsonify(localize([{k:c[k] for k in (*fields,*(e for e in extra if c.get(e)))} for c in get_all_comics()]))


@app.route("/cover-quality")
def cover_quality():
    rows = []
    counts = {}
    try:
        cover_manifest=json.loads((Path(app.static_folder)/"covers"/"manifest.json").read_text(encoding="utf-8")).get("covers",{})
    except (OSError,ValueError,AttributeError):
        cover_manifest={}
    for comic in museum_catalog():
        result = inspect_cover(comic["series"], comic["number"])
        selected_path=result["path"].relative_to(Path(app.static_folder)/"covers").as_posix() if result["path"] else ""
        cover_source=recorded_source_for_cover(comic["series"],comic["number"],result["path"]) if result["status"] in ("publisher","representative") else ""
        row = dict(comic, status=result["status"], reason=result["reason"], cover_path=selected_path,
                   cover_source=cover_source)
        legacy=cover_manifest.get(comic["series"],{}).get(str(comic["number"]),{})
        if selected_path and not cover_source and legacy.get("source") and legacy.get("path")!="/static/covers/"+selected_path:
            row["legacy_source"]=legacy["source"]
            row["legacy_path"]=legacy.get("path","")
        row["dossier"] = dossier(dict(comic,source=cover_source,cover_source=cover_source,cover_status=result["status"]))
        rows.append(row)
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    edition_records=sum(len(row["dossier"]["editions"]) for row in rows)
    edition_records_with_sources=sum(bool(row["dossier"]["editions"]) for row in rows)
    candidate_reference_records=sum(len(row["dossier"]["candidates"]) for row in rows)
    candidate_reference_dossiers=sum(bool(row["dossier"]["candidates"]) for row in rows)
    legacy_source_count=sum(bool(row.get("legacy_source")) for row in rows)
    return render_template("cover_quality.html", rows=localize(rows), counts=counts, categories=categories,
                           edition_records=edition_records, edition_records_with_sources=edition_records_with_sources,
                           candidate_reference_records=candidate_reference_records,
                           candidate_reference_dossiers=candidate_reference_dossiers,
                           legacy_source_count=legacy_source_count)


# ============================================================
# START
# ============================================================

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=5000,
    )
