"""Original ComicVerse identity rendered locally; no external asset service."""
from functools import lru_cache
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont
from flask import send_file, Response, abort

PUBLIC_ORIGIN = "https://comic-collection-i5lo.onrender.com"
NAVY = "#10192d"
GOLD = "#e4ba76"
PAPER = "#f3eddf"

def mark(size):
    n = size * 4
    im = Image.new("RGB", (n, n), NAVY)
    d = ImageDraw.Draw(im)
    def xy(v): return tuple(round(x*n/192) for x in v)
    def poly(pts, fill): d.polygon([xy(p) for p in pts], fill=fill)
    def line(pts, color, width):
        d.line([xy(p) for p in pts], fill=color, width=max(1,round(width*n/192)), joint="curve")
    d.rounded_rectangle(xy((5,5,187,187)), radius=round(37*n/192), outline="#384760",width=max(1,round(2*n/192)))
    d.arc(xy((26,26,166,166)), start=46,end=313,fill=GOLD,width=max(1,round(9*n/192)))
    poly([(39,59),(87,73),(96,92),(96,147),(80,135),(40,123)],PAPER)
    poly([(104,92),(113,72),(155,59),(154,123),(116,136),(104,147)],GOLD)
    for a,b in [((50,78),(78,86)),((50,91),(81,100)),((50,104),(73,111))]: line([a,b],"#31435d",5)
    for a,b in [((117,88),(145,79)),((117,101),(145,92)),((124,112),(145,105))]: line([a,b],"#805525",5)
    poly([(149,22),(155,37),(170,43),(155,49),(149,64),(143,49),(128,43),(143,37)],"#f9dda0")
    d.ellipse(xy((156,137,166,147)),fill=GOLD)
    return im.resize((size,size),Image.Resampling.LANCZOS)

def font(size, bold=False):
    for name in (("DejaVuSans-Bold.ttf","LiberationSans-Bold.ttf") if bold else ("DejaVuSans.ttf","LiberationSans-Regular.ttf")):
        try: return ImageFont.truetype(name,size)
        except OSError: pass
    return ImageFont.load_default(size=size)

def social_card():
    im=Image.new("RGB",(1200,630),NAVY)
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((24,24,1176,606),radius=28,outline="#465371",width=2)
    d.arc((730,-270,1410,410),30,300,fill="#283955",width=3)
    d.arc((780,200,1370,790),130,340,fill="#283955",width=3)
    im.paste(mark(290),(70,170))
    x=405
    d.text((x,160),"MMVERSE PRESENTS",font=font(23,True),fill=GOLD)
    f=font(76,True)
    d.text((x,205),"COMIC",font=f,fill=PAPER)
    d.text((x+d.textlength("COMIC",font=f),205),"VERSE",font=f,fill=GOLD)
    d.text((x,312),"Every Comic. Every Universe.",font=font(31),fill=PAPER)
    d.text((x,354),"Every Story.",font=font(31),fill=GOLD)
    d.text((x,448),"EXPLORE  /  DISCOVER  /  COLLECT",font=font(23,True),fill="#aeb9ca")
    return im

@lru_cache(maxsize=6)
def image_bytes(asset):
    sizes={"icon-96":96,"icon-180":180,"icon-512":512}
    im=social_card() if asset=="social" else mark(sizes[asset])
    out=BytesIO()
    im.save(out,format="PNG",optimize=True)
    return out.getvalue()

def install_brand(app):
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
    @app.get("/sitemap.xml")
    def comicverse_sitemap():
        paths=("/", "/research", "/museum", "/museum/legends", "/museum/world-archive")
        xml='<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join("<url><loc>"+PUBLIC_ORIGIN+p+"</loc></url>" for p in paths)+"</urlset>"
        return Response(xml,mimetype="application/xml")
