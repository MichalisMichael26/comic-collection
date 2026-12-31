"""Original ComicVerse identity rendered locally; no external asset service."""
from functools import lru_cache
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont, ImageOps
from pathlib import Path
from flask import send_file, Response, abort

PUBLIC_ORIGIN = "https://comic.mmverse.app"
NAVY = "#10192d"
GOLD = "#e4ba76"
PAPER = "#f3eddf"

# The exact owner-selected PNG, retained in the repository.
LOGO_PATH = Path(__file__).parent / "static" / "comicverse-logo-approved.png"
NAVY = "#031139"

@lru_cache(maxsize=1)
def approved_logo():
    with Image.open(LOGO_PATH) as im:
        return im.convert("RGB")

def mark(size):
    # Square icon retains the complete artwork, without stretching or redrawing it.
    return ImageOps.pad(approved_logo(), (size,size), method=Image.Resampling.LANCZOS, color=NAVY)

def social_card():
    return ImageOps.pad(approved_logo(), (1200,630), method=Image.Resampling.LANCZOS, color=NAVY)

@lru_cache(maxsize=1)
def web_logo():
    im=approved_logo().copy()
    im.thumbnail((600,400),Image.Resampling.LANCZOS)
    out=BytesIO()
    im.save(out,format="WEBP",quality=92,method=6)
    return out.getvalue()

@lru_cache(maxsize=6)
def image_bytes(asset):
    sizes={"icon-96":96,"icon-180":180,"icon-512":512}
    im=social_card() if asset=="social" else mark(sizes[asset])
    out=BytesIO()
    im.save(out,format="PNG",optimize=True)
    return out.getvalue()

def install_brand(app):
    @app.get("/brand/logo.webp")
    def comicverse_logo():
        return send_file(BytesIO(web_logo()),mimetype="image/webp",download_name="comicverse-logo.webp",max_age=86400)
    @app.get("/brand/<asset>.png")
    def comicverse_brand_image(asset):
        if asset not in ("icon-96","icon-180","icon-512","social"): abort(404)
        return send_file(BytesIO(image_bytes(asset)),mimetype="image/png",download_name=asset+".png",max_age=86400)
    @app.get("/favicon.ico")
    def comicverse_favicon():
        out=BytesIO()
        mark(96).save(out,format="ICO",sizes=[(16,16),(32,32),(48,48),(96,96)])
        return send_file(BytesIO(out.getvalue()),mimetype="image/x-icon",max_age=86400)
    @app.get("/robots.txt")
    def comicverse_robots():
        return Response("User-agent: *\nDisallow: /api/\nDisallow: /vault\nDisallow: /category/\nDisallow: /missing\nDisallow: /cover-quality\nSitemap: "+PUBLIC_ORIGIN+"/sitemap.xml\n",mimetype="text/plain")
    @app.get("/llms.txt")
    def comicverse_llms():
        return Response("# ComicVerse\n\n> Κόσμοι κόμικς, εκδόσεις, δημιουργοί και συλλεκτικά τεύχη.\n\n## Σύνδεσμοι\n\n- [Αρχική]("+PUBLIC_ORIGIN+"/)\n- [Sitemap]("+PUBLIC_ORIGIN+"/sitemap.xml)\n- [MMVerse](https://mmverse.app/)\n",mimetype="text/plain")
    @app.get("/sitemap.xml")
    def comicverse_sitemap():
        paths=("/", "/?lang=el", "/research", "/museum", "/museum/legends", "/museum/world-archive")
        xml='<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join("<url><loc>"+PUBLIC_ORIGIN+p+"</loc></url>" for p in paths)+"</urlset>"
        return Response(xml,mimetype="application/xml")
