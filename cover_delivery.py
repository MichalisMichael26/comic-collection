"""Sends smaller WebP copies of local covers to browsers. Originals never change."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import gettempdir
import logging
import os

from flask import request, send_file
from PIL import Image

COVERS = Path(__file__).resolve().parent / "static" / "covers"
CACHE = Path(gettempdir()) / "comicverse-covers"
PREFIX = "/static/covers/"
MAX_SIZE = (800, 1200)  # Sharp enough for the 2.5x zoom of the detail view.
QUALITY = 82
MAX_AGE = 86400
log = logging.getLogger(__name__)

def smaller_copy(source):
    """Path of the WebP copy, or None when the original is already smaller."""
    stat = source.stat()
    name = sha256(f"{source}|{stat.st_size}|{stat.st_mtime_ns}|{MAX_SIZE}|{QUALITY}".encode()).hexdigest()
    target = CACHE / (name + ".webp")
    if not target.is_file():
        with Image.open(source) as im:
            alpha = "A" in im.mode or "transparency" in im.info
            im = im.convert("RGBA" if alpha else "RGB")
        im.thumbnail(MAX_SIZE, Image.Resampling.LANCZOS)
        out = BytesIO()
        im.save(out, format="WEBP", quality=QUALITY, method=4)
        data = out.getvalue()
        CACHE.mkdir(parents=True, exist_ok=True)
        # An empty file remembers that the original is the better choice.
        part = target.with_suffix(f".{os.getpid()}.part")
        part.write_bytes(data if len(data) < stat.st_size else b"")
        part.replace(target)
    return target if target.stat().st_size else None

def install_cover_delivery(app):
    @app.before_request
    def send_smaller_cover():
        if request.method not in ("GET", "HEAD") or not request.path.startswith(PREFIX):
            return None
        if "image/webp" not in request.headers.get("Accept", ""):
            return None
        source = (COVERS / request.path[len(PREFIX):]).resolve()
        if COVERS not in source.parents or source.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp") or not source.is_file():
            return None
        try:
            copy = smaller_copy(source)
        except Exception:
            log.exception("Cover copy failed for %s", source.name)
            return None
        return send_file(copy, mimetype="image/webp", max_age=MAX_AGE) if copy else None

    @app.after_request
    def cache_covers(response):
        if request.path.startswith(PREFIX) and response.status_code in (200, 304):
            response.headers["Cache-Control"] = f"public, max-age={MAX_AGE}"
            response.vary.add("Accept")
        return response
