"""Read-only, evidence-led integration with the Grand Comics Database API v2.

The public API is queried only in response to a human search or exhibit action.
No bulk harvesting, image mirroring, personal data, or collection ownership data.
"""
from collections import OrderedDict, deque
from threading import RLock
from time import monotonic
import re

import requests
from flask import jsonify, request

API_BASE = "https://www.comics.org/api/v2"
PAGE_SIZE = 20
CACHE_TTL = 6 * 60 * 60
CACHE_MAX = 256
# GCD documents a 30 requests/hour anonymous limit per IP. Keep a margin.
MAX_REQUESTS_PER_HOUR = 24
CACHE = OrderedDict()
REQUEST_TIMES = deque()
LOCK = RLock()

COUNTRIES = {
    "ar", "au", "be", "br", "ca", "cn", "cy", "de", "es", "fr", "gb",
    "gr", "in", "it", "jp", "kr", "mx", "nl", "pt", "us", "za",
}
LANGUAGES = {"de", "el", "en", "es", "fr", "it", "ja", "ko", "nl", "pt", "zh"}

RESOURCES = {
    "series": {
        "path": "series", "search_field": "name",
        "filters": {"country", "language", "year_began"},
        "fields": [
            ("year_began", "First published"), ("year_ended", "Last published"),
            ("publisher", "Publisher"), ("country", "Country"),
            ("language", "Language"), ("publication_type", "Publication type"),
            ("issue_count", "Issues"), ("number_of_issues", "Issues"),
            ("color", "Color"), ("dimensions", "Dimensions"), ("binding", "Binding"),
        ],
    },
    "issues": {
        "path": "issues", "search_field": "isbn",
        "filters": set(),
        "fields": [
            ("number", "Issue number"), ("series", "Series"), ("key_date", "Key date"),
            ("on_sale_date", "On sale"), ("publisher", "Publisher"),
            ("indicia_publisher", "Indicia publisher"), ("printer", "Printer"),
            ("country", "Country"), ("language", "Language"),
            ("number_of_pages", "Pages"), ("page_count", "Pages"), ("format", "Format"),
            ("price", "Price"), ("isbn", "ISBN"), ("barcode", "Barcode"),
            ("variant_of", "Variant of"), ("notes", "Notes"),
        ],
    },
    "creators": {
        "path": "creators", "search_field": "name",
        "filters": {"birth_country"},
        "fields": [
            ("birth_country", "Birth country"), ("birth_date", "Born"),
            ("death_date", "Died"), ("notes", "Notes"),
        ],
    },
    "characters": {
        "path": "characters", "search_field": "name",
        "filters": {"language", "universe"},
        "fields": [
            ("universe", "Universe"), ("language", "Language"),
            ("year_first_published", "First published"), ("first_issue", "First issue"),
        ],
    },
    "publishers": {
        "path": "publishers", "search_field": "name",
        "filters": {"country", "year_began"},
        "fields": [
            ("country", "Country"), ("year_began", "Founded"),
            ("year_ended", "Ended"),
        ],
    },
    "universes": {
        "path": "universes", "search_field": "name",
        "filters": {"language"},
        "fields": [
            ("designation", "Designation"), ("multiverse", "Multiverse"),
            ("language", "Language"), ("year_first_published", "First published"),
        ],
    },
    "story-arcs": {
        "path": "story-arcs", "search_field": "name",
        "filters": set(),
        "fields": [
            ("year_first_published", "First published"), ("description", "Description"),
        ],
    },
    "features": {
        "path": "features", "search_field": "name",
        "filters": {"language"},
        "fields": [
            ("feature_type", "Feature type"), ("language", "Language"),
            ("genre", "Genre"), ("year_first_published", "First published"),
        ],
    },
    "groups": {
        "path": "groups", "search_field": "name",
        "filters": {"language", "universe"},
        "fields": [
            ("universe", "Universe"), ("language", "Language"),
            ("year_first_published", "First published"),
        ],
    },
    "stories": {
        "path": "stories", "search_field": "title",
        "filters": {"genre", "type"},
        "fields": [
            ("type", "Story type"), ("genre", "Genre"),
            ("sequence_number", "Sequence"), ("characters", "Characters"),
            ("credits", "Credits"),
        ],
    },
}

WEB_SLUGS = {
    "series": "series", "issues": "issue", "creators": "creator",
    "characters": "character", "publishers": "publisher",
    "universes": "universe", "story-arcs": "story_arc",
    "features": "feature", "groups": "group", "stories": "story",
}


class GCDRateLimited(Exception):
    pass


class GCDUnavailable(Exception):
    pass


def clear_cache_for_tests():
    with LOCK:
        CACHE.clear()
        REQUEST_TIMES.clear()


def _clean_query(value):
    value = str(value or "").strip()
    value = "".join(ch for ch in value if ch >= " " and ch != "\x7f")
    return value[:120]


def _page(value):
    try:
        page = int(value)
    except (TypeError, ValueError):
        return 0
    return page if 1 <= page <= 100 else 0


def _display(value):
    if value is None:
        return ""
    if isinstance(value, dict):
        for key in ("name", "title", "label", "display_name"):
            if key in value:
                return _display(value[key])
        if "creator" in value:
            person = _display(value["creator"])
            role = _display(value.get("credit_type") or value.get("role"))
            return f"{person} — {role}" if person and role else person
        for key in ("character", "publisher", "series", "universe", "language", "country", "type", "role", "credit_type"):
            if key in value:
                return _display(value[key])
        return ""
    if isinstance(value, (list, tuple)):
        parts = [_display(item) for item in value[:12]]
        return ", ".join(part for part in parts if part)[:500]
    if isinstance(value, bool):
        return "Yes" if value else "No"
    return str(value).strip()[:500]


def _canonical_urls(resource, record_id):
    slug = WEB_SLUGS.get(resource, resource.rstrip("s"))
    return (
        f"https://www.comics.org/{slug}/{record_id}/",
        f"{API_BASE}/{resource}/{record_id}/",
    )


def _normalise(resource, row):
    if not isinstance(row, dict):
        return None
    record_id = row.get("id")
    if type(record_id) is not int or record_id <= 0:
        return None
    title = _display(row.get("name") or row.get("title") or row.get("full_name"))
    if not title and resource == "issues":
        title = "Issue " + _display(row.get("number"))
    if not title:
        return None
    config = RESOURCES.get(resource, {
        "fields": [
            ("number", "Issue number"), ("key_date", "Key date"),
            ("on_sale_date", "On sale"), ("publisher", "Publisher"),
            ("country", "Country"), ("language", "Language"),
            ("number_of_pages", "Pages"), ("page_count", "Pages"),
            ("isbn", "ISBN"), ("barcode", "Barcode"),
            ("variant_of", "Variant of"), ("price", "Price"),
        ]
    })
    facts = []
    seen = set()
    for key, label in config["fields"]:
        if key in seen:
            continue
        seen.add(key)
        value = _display(row.get(key))
        if value:
            facts.append({"label": label, "value": value})
    for key, label in (
        ("number", "Issue number"), ("key_date", "Key date"),
        ("on_sale_date", "On sale"), ("publisher", "Publisher"),
        ("country", "Country"), ("language", "Language"),
        ("number_of_pages", "Pages"), ("page_count", "Pages"),
        ("isbn", "ISBN"), ("barcode", "Barcode"),
        ("variant_of", "Variant of"),
    ):
        if key in seen:
            continue
        value = _display(row.get(key))
        if value:
            facts.append({"label": label, "value": value})
            seen.add(key)
    source, api_source = _canonical_urls(resource, record_id)
    year = _display(
        row.get("year_began") or row.get("year_first_published")
        or row.get("key_date") or row.get("on_sale_date")
    )
    cover_url = row.get("cover_url")
    return {
        "id": record_id,
        "resource": resource,
        "title": title,
        "year": year,
        "facts": facts,
        "source": source,
        "api_source": api_source,
        # Never embed or mirror GCD cover art: rights remain with the respective owners.
        "cover_available": isinstance(cover_url, str) and cover_url.startswith("https://"),
    }


def _fetch_json(path, params=None):
    params = dict(params or {})
    url = API_BASE + "/" + path.strip("/") + "/"
    cache_key = (url, tuple(sorted((str(k), str(v)) for k, v in params.items())))
    now = monotonic()
    with LOCK:
        cached = CACHE.get(cache_key)
        if cached and now - cached[0] < CACHE_TTL:
            CACHE.move_to_end(cache_key)
            return cached[1], False
        stale_payload = cached[1] if cached else None
        while REQUEST_TIMES and now - REQUEST_TIMES[0] >= 3600:
            REQUEST_TIMES.popleft()
        if len(REQUEST_TIMES) >= MAX_REQUESTS_PER_HOUR:
            if stale_payload is not None:
                return stale_payload, True
            raise GCDRateLimited()
        REQUEST_TIMES.append(now)

    try:
        response = requests.get(
            url,
            params=params or None,
            headers={
                "Accept": "application/json",
                "User-Agent": "ComicVerse/1.0 (human-initiated public bibliography lookup)",
            },
            timeout=(4, 9),
        )
        if response.status_code == 429:
            if stale_payload is not None:
                return stale_payload, True
            raise GCDRateLimited()
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            raise GCDUnavailable()
        with LOCK:
            CACHE[cache_key] = (monotonic(), payload)
            CACHE.move_to_end(cache_key)
            while len(CACHE) > CACHE_MAX:
                CACHE.popitem(last=False)
        return payload, False
    except GCDRateLimited:
        raise
    except (requests.RequestException, ValueError, TypeError):
        if stale_payload is not None:
            return stale_payload, True
        raise GCDUnavailable()


def _error_response(error):
    if isinstance(error, GCDRateLimited):
        return jsonify({
            "error": "rate_limited",
            "message": "The public GCD request allowance is temporarily exhausted. Try later.",
        }), 429
    return jsonify({
        "error": "source_unavailable",
        "message": "The Grand Comics Database is temporarily unavailable.",
    }), 503


def install_gcd_archive(app):
    @app.get("/api/gcd-archive")
    def gcd_archive_search():
        resource = request.args.get("resource", "series")
        config = RESOURCES.get(resource)
        query = _clean_query(request.args.get("q", ""))
        page = _page(request.args.get("page", "1"))
        if not config or len(query) < 2 or not page:
            return jsonify({"error": "invalid_query"}), 400

        params = {"page": page, "page_size": PAGE_SIZE}
        if resource == "issues":
            identifier = re.sub(r"[\s-]", "", query).upper()
            if re.fullmatch(r"\d{13}|\d{9}[\dX]", identifier):
                params["isbn"] = identifier
            elif re.fullmatch(r"\d{8,14}", identifier):
                params["barcode"] = identifier
            else:
                return jsonify({"error": "invalid_identifier"}), 400
        else:
            params[config["search_field"]] = query
        country = request.args.get("country", "").lower()
        language = request.args.get("language", "").lower()
        if "country" in config["filters"] and country in COUNTRIES:
            params["country"] = country
        if "language" in config["filters"] and language in LANGUAGES:
            params["language"] = language
        if "birth_country" in config["filters"] and country in COUNTRIES:
            params["birth_country"] = country
        if "year_began" in config["filters"]:
            year = request.args.get("year", "")
            if year:
                try:
                    year = int(year)
                except ValueError:
                    return jsonify({"error": "invalid_year"}), 400
                if not 1800 <= year <= 2100:
                    return jsonify({"error": "invalid_year"}), 400
                params["year_began"] = year

        try:
            payload, stale = _fetch_json(config["path"], params)
        except (GCDRateLimited, GCDUnavailable) as error:
            return _error_response(error)
        rows = payload.get("results", [])
        results = [
            record for item in rows
            if (record := _normalise(resource, item)) is not None
        ] if isinstance(rows, list) else []
        count = payload.get("count")
        return jsonify({
            "resource": resource,
            "total": count if type(count) is int else None,
            "page": page,
            "page_size": PAGE_SIZE,
            "has_next": bool(payload.get("next")),
            "results": results,
            "source": "Grand Comics Database",
            "license": "CC BY-SA 4.0",
            "stale": stale,
        })

    @app.get("/api/gcd-archive/series/<int:series_id>")
    def gcd_series_detail(series_id):
        if series_id <= 0:
            return jsonify({"error": "invalid_id"}), 400
        try:
            payload, stale = _fetch_json(f"series/{series_id}")
        except (GCDRateLimited, GCDUnavailable) as error:
            return _error_response(error)
        result = _normalise("series", payload)
        if result is None:
            return jsonify({"error": "not_found"}), 404
        return jsonify({"result": result, "source": "Grand Comics Database", "license": "CC BY-SA 4.0", "stale": stale})

    @app.get("/api/gcd-archive/series/<int:series_id>/issues")
    def gcd_series_issues(series_id):
        page = _page(request.args.get("page", "1"))
        if series_id <= 0 or not page:
            return jsonify({"error": "invalid_query"}), 400
        params = {"series": series_id, "page": page, "page_size": PAGE_SIZE}
        try:
            payload, stale = _fetch_json("issues", params)
        except (GCDRateLimited, GCDUnavailable) as error:
            return _error_response(error)
        rows = payload.get("results", [])
        results = [
            record for item in rows
            if (record := _normalise("issues", item)) is not None
        ] if isinstance(rows, list) else []
        count = payload.get("count")
        return jsonify({
            "series_id": series_id,
            "total": count if type(count) is int else None,
            "page": page,
            "page_size": PAGE_SIZE,
            "has_next": bool(payload.get("next")),
            "results": results,
            "source": "Grand Comics Database",
            "license": "CC BY-SA 4.0",
            "stale": stale,
        })

    @app.get("/api/gcd-archive/issues/<int:issue_id>")
    def gcd_issue_detail(issue_id):
        if issue_id <= 0:
            return jsonify({"error": "invalid_id"}), 400
        try:
            payload, stale = _fetch_json(f"issues/{issue_id}")
        except (GCDRateLimited, GCDUnavailable) as error:
            return _error_response(error)
        result = _normalise("issues", payload)
        if result is None:
            return jsonify({"error": "not_found"}), 404
        stories = payload.get("stories", [])
        story_rows = [
            record for item in stories
            if (record := _normalise("stories", item)) is not None
        ] if isinstance(stories, list) else []
        return jsonify({
            "result": result,
            "stories": story_rows,
            "source": "Grand Comics Database",
            "license": "CC BY-SA 4.0",
            "stale": stale,
        })
