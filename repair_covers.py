"""Conservative cover repair: exact publisher pages / ISBNs, no generic search."""
from io import BytesIO
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from hashlib import sha256
import json
import re
import unicodedata
from functools import lru_cache
from urllib.parse import quote
import requests
from bs4 import BeautifulSoup
from PIL import Image
from app import app, get_all_comics
from cover_quality import ROOT, inspect_cover, key, BAD_SOURCE

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "Mozilla/5.0 (compatible; ComicVaultCoverAudit/1.0)", "Accept-Language": "el,en;q=0.8"})
PUBLISHER = "https://mamouthcomix.gr/product/"
SERIES = {"lucky-luke": "λούκυ-λουκ", "rantanplan": "ραντανπλάν", "iznogoud": "ιζνογκούντ", "asterix": "αστερίξ", "idefix": "ιντεφίξ"}
ZELDA = {1:"9781421589596", 2:"9781421589602", 3:"9781421589619", 4:"9781421589626", 5:"9781421589633"}
PAT = "https://www.patakis.gr/person/person-16239/"
REPORT = ROOT / "repair_report.json"
SOURCES = ROOT / "repair_sources.json"

def duplicate_image_source_ids(records):
    # Repeated image URLs are high-priority repair candidates even if old metadata says "publisher".
    """Return IDs sharing one image URL; generic catalogue-page URLs are not used here."""
    by_url={}
    for ident,image_url in records:
        if image_url:
            by_url.setdefault(image_url,set()).add(ident)
    return {ident for ids in by_url.values() if len(ids)>1 for ident in ids}


def norm(s):
    s = ''.join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")
    s = s.replace("ς", "σ")
    return re.sub(r"[^a-zα-ω0-9]+", " ", s).strip()

def title_tokens(s):
    return set(norm(s).split()) - {"ο","η","το","οι","τα","του","τησ","των","και","για","στο","στη","στον","στην","σε","τον","την","επιτομο","αρκα","αρκασ","the","a","h","o","to"}

def title_match(expected, actual):
    e, a = title_tokens(expected), title_tokens(actual)
    return bool(e) and e <= a and len(a - e) <= 5

def page(url):
    r = SESSION.get(url, timeout=18)
    r.raise_for_status()
    return BeautifulSoup(r.text, "html.parser"), r.url

def product_image(soup, url):
    for selector, attr in [('.woocommerce-product-gallery__image a','href'),('.images img','data-large_image'),('.images img','src'),('img.wp-post-image','data-large_image'),('img.wp-post-image','src'),('.woocommerce-product-gallery__image a','href'),('meta[property="og:image"]','content')]:
        tag = soup.select_one(selector)
        src = tag.get(attr) if tag else None
        if src:
            src = urljoin(url, src)
            if not BAD_SOURCE.search(src):
                return src
    return None

@lru_cache(maxsize=10)
def publisher_catalog(series):
    results = {}
    bases = {"asterix":"https://mamouthcomix.gr/product-category/albums/asterix/",
             "idefix":"https://mamouthcomix.gr/product-tag/ιντεφίξ/"}
    base = bases.get(series)
    if not base:
        return results
    for i in range(1,8):
        try:
            soup, url = page(base if i == 1 else base + f"page/{i}/")
        except requests.RequestException:
            break
        for tag in soup.select("a[href*='/product/']"):
            label = tag.get_text(" ",strip=True)
            if label:
                results[label] = urljoin(url,tag["href"])
    return results

def mamouth(comic):
    n = int(comic["number"])
    prefix = SERIES[comic["series"]]
    try:
        soup, url = page(PUBLISHER + quote(prefix, safe="") + f"-{n:02d}/")
    except requests.RequestException:
        matches = {url for label,url in publisher_catalog(comic["series"]).items()
                   if title_match(comic["title"],label)}
        if len(matches) != 1:
            return None
        soup,url = page(next(iter(matches)))
    host = urlsplit(url).hostname or ""
    h1 = soup.select_one("h1.product_title, h1")
    if host in {"www.malliaris.gr","malliaris.gr"}:
        # This catalogue uses an h2 product title. Accept only the matching heading.
        matching = [h for h in soup.select("h2") if title_tokens(canonical_title(h.get_text(" ",strip=True))) == title_tokens(canonical_title(comic["title"]))]
        if matching:
            h1 = matching[0]
    if not h1:
        return None
    label = h1.get_text(" ", strip=True)
    pattern = r"^" + re.escape(norm(prefix)) + r"\s+0*" + str(n) + r"\b"
    if not re.search(pattern, norm(label)) and not (comic["series"] == "idefix" and "ιντεφιξ" in norm(label) and re.search(r"\b0*"+str(n)+r"\b",norm(label))):
        return None
    # The publisher series and edition number must match; verify title as well,
    # allowing Latin lookalikes and typographical variants.
    label = label.translate(str.maketrans({'A':'Α','H':'Η','O':'Ο','T':'Τ','I':'Ι','B':'Β'}))
    suffix = re.split(r'[-–—]', label, maxsplit=1)[-1]
    if not title_match(comic['title'], suffix) and not (comic["series"] == "lucky-luke" and n == 68 and re.search(r"[kκ]οραλ", norm(suffix))):
        return None
    # WooCommerce product pages often expose square cover canvases.
    # Prefer the exact product image rather than a general page image.
    src = product_image(soup, url)
    return (src, url) if src else None

def patakis_catalog():
    soup, base = page(PAT)
    result = []
    for a in soup.select('a[href*="/books/"]'):
        img = a.find("img")
        label = a.get_text(" ", strip=True) or (img.get("alt", "") if img else "")
        if label:
            result.append((label, urljoin(base, a["href"])))
    return result

# Image links explicitly listed by the publisher's Arkas author catalogue.
PAT_IMAGES = {
 2:"2026/03/13776-265x375.jpg", 3:"2026/03/06323-268x375.jpg",
 4:"2026/03/14451-263x375.jpg", 9:"2026/03/14563-265x375.jpg",
 10:"2026/09/15016-268x375.jpg", 11:"2026/10/15557-273x375.jpg",
 18:"2026/03/13998-265x375.jpg", 20:"2026/10/15787-261x375.jpg",
 27:"2026/05/15304-262x375.jpg"
}
PAT_DIRECT = {
    2: "9789601697765-o-isovitis-epitomo",
    3: "9789601623238-chamiles-ptiseis-epitomo",
    4: "9786180704518-kastrato-epitomo",
    9: "9786180705638-oi-synomilikoi-epitomo",
    10: "9786180710168-epikindyna-nera-epitomo",
    11: "9786180715576-malli-me-malli-epitomo",
    17: "9789601685250-o-profitis",
}
@lru_cache(maxsize=1)
def alternate_arkas_catalog():
    # Greek bookshop's author listing; only use unambiguous exact series/volume titles.
    found = {}
    for url in ("https://epohishop.gr/syggrafeas/arkas/","https://epohishop.gr/syggrafeas/arkas/page/2/","https://epohishop.gr/syggrafeas/arkas/page/3/"):
        try:
            soup, base = page(url)
            for product in soup.select("li.product"):
                label = product.select_one("h2, h3, .woocommerce-loop-product__title")
                link = product.select_one("a[href]")
                if label and link:
                    found[label.get_text(" ",strip=True)] = urljoin(base,link["href"])
        except requests.RequestException:
            continue
    return found

def exact_product(comic, url):
    soup, url = page(url)
    label = soup.select_one("h1.product_title, h1")
    if not label or not title_match(comic["title"],label.get_text(" ",strip=True)):
        return None
    img = product_image(soup,url)
    return (img,url) if img else None

def arkas_alternate(comic):
    expected=title_tokens(comic["title"])
    matches={url for label,url in alternate_arkas_catalog().items() if title_tokens(label)==expected}
    if len(matches)==1:
        return exact_product(comic,next(iter(matches)))
    return None

def patakis(comic, catalog):
    expected = title_tokens(comic["title"])
    image = PAT_IMAGES.get(int(comic["number"]))
    if image:
        return ("https://www.patakis.gr/wp-content/uploads/" + image, PAT)
    direct = PAT_DIRECT.get(int(comic["number"]))
    if direct:
        try:
            soup, url = page("https://www.patakis.gr/books/" + direct + "/")
        except requests.RequestException:
            isbn = direct.split("-")[0]
            return ("https://covers.openlibrary.org/b/isbn/" + isbn + "-L.jpg?default=false", "ISBN " + isbn)
        h1 = soup.select_one("h1")
        if not h1 or title_tokens(h1.get_text(" ", strip=True)) != expected:
            return None
        isbn = direct.split("-")[0]
        for tag in soup.select("img"):
            alt = tag.get("alt", "")
            src = tag.get("data-src") or tag.get("src") or ""
            if src and (isbn in src or title_tokens(alt) == expected) and not BAD_SOURCE.search(src):
                return urljoin(url, src), url
        src = product_image(soup, url)
        if src:
            return src, url
        return ("https://covers.openlibrary.org/b/isbn/" + isbn + "-L.jpg?default=false", "ISBN " + isbn)
    urls = {url for label, url in catalog if title_tokens(label) == expected}
    if len(urls) != 1:
        return None
    soup, url = page(next(iter(urls)))
    h1 = soup.select_one("h1")
    if not h1 or title_tokens(h1.get_text(" ", strip=True)) != expected:
        return None
    src = product_image(soup, url)
    return (src, url) if src else None

# Release order documented by GreekComics, series 5394. Keep application IDs unchanged.
HACHETTE_TOPIC = "https://www.greekcomics.gr/forums/index.php?/topic/41701-%CE%B7-%CE%B5%CF%80%CE%B9%CF%83%CE%B7%CE%BC%CE%B7-%CF%83%CF%85%CE%BB%CE%BB%CE%BF%CE%B3%CE%B7-graphic-novels-%CF%84%CE%B7%CF%82-marvel/"
HACHETTE_NUMBERS = {49: 60, 59: 49, 60: 59}
def hachette(comic):
    n = HACHETTE_NUMBERS.get(int(comic["number"]), int(comic["number"]))
    image = f"5300/5394/MARVELGRAPHICNOVELS_{n:04d}.jpg"
    return ("https://www.greekcomics.gr/forums/chimage.php?image=" + quote(image, safe=""), HACHETTE_TOPIC + f" (release {n})")

def zelda(comic):
    isbn = ZELDA[int(comic["number"])]
    # Open Library ISBN endpoint matches the requested edition, not a title search.
    return ("https://covers.openlibrary.org/b/isbn/" + isbn + "-L.jpg?default=false", "ISBN " + isbn)

def save(comic, src, source, seen):
    if urlsplit(src).scheme != "https" or BAD_SOURCE.search(src):
        raise ValueError("unsuitable source")
    r = SESSION.get(src, timeout=25, headers={"Referer": "https://www.greekcomics.gr/forums/" if "greekcomics.gr" in src else source if source.startswith("https://") else "https://openlibrary.org/"})
    r.raise_for_status()
    if len(r.content) > 15_000_000:
        raise ValueError("image too large")
    with Image.open(BytesIO(r.content)) as im:
        w, h = im.size
        if w < 150 or h < 200 or w / h > (1.55 if comic["series"] == "arkas" else 1.35):
            raise ValueError("not a portrait book cover")
        im.load()
        im = im.convert("RGB")
        im.thumbnail((1000, 1400))
        out = BytesIO()
        im.save(out, format="JPEG", quality=92)
    data = out.getvalue()
    digest = sha256(data).hexdigest()
    series, n = comic["series"], key(comic["number"])
    if digest in seen and seen[digest] != (series,n):
        raise ValueError("duplicate image for another issue")
    folder = ROOT / series / "verified"
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / (n.lower() + ".jpg")
    tmp = dest.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(dest)
    seen[digest] = (series,n)
    return {"series":series,"number":n,"title":comic["title"],"source":source,"image_url":src,"path":str(dest.relative_to(ROOT))}

# Exact title pages independently matched to catalog entries.
# The same title may exist in several editions; do not infer an ISBN from a generic title.
EXACT_PAGES = {
    ("arkas",9): ["https://www.comixadiko.gr/oi-synomilikoi-epitomo","https://www.patakis.gr/books/9786180705638-oi-synomilikoi-epitomo/","https://www.public.gr/product/comics/greek-comics/arkas/oi-sunomilikoi-epitomo/1836714"],
    ("arkas",11): ["https://arkas.gr/product/αρκασ-μαλλί-με-μαλλί/","https://bookpoint.gr/book/1340116","https://www.patakis.gr/books/9786180715576-malli-me-malli-epitomo/","https://www.public.gr/product/comics/greek-comics/arkas/malli-me-malli-epitomo/2089213"],
    ("arkas",13): ["https://bibliography.gr/books/o-pantelhs-kai-to-liontari","https://bookpoint.gr/book/1054736/Ο-Παντελής-και-το-λιοντάρι.html","https://www.public.gr/product/comics/greek-comics/arkas/o-pantelis-kai-to-liontari/0726866","https://www.bookworld.gr/gr/book/bkid/124732/o-pantelis-kai-to-liontari"],
    ("arkas",18): ["https://www.booksite.gr/books/logotexnia/napoleon-kai-asimina-epitomo.html"],
    ("arkas",20): ["https://www.biblionet.gr/τα-μαύρα-επίτομο-305039","https://bookpoint.gr/book/1346182"],
    ("arkas",22): ["https://www.public.gr/product/comics/greek-comics/arkas/zoa-politika/1130771"],
    ("arkas",23): ["https://v2.bibliography.gr/books/thhria-enhmera"],
    ("arkas",27): ["https://www.patakis.gr/books/9786180713046-o-theos-agapaei-ta-chrysopsara/","https://bookpoint.gr/book/1335733","https://www.public.gr/product/comics/greek-comics/arkas/o-theos-agapaei-ta-xrusopsara/2036345"],
    ("dc-comics",5): ["https://anubis.gr/product/batman-apostoli-aytoktonias/","https://www.public.gr/product/comics/greek-comics/super-hero/batman-apostoli-autoktonias/1301481"],
    ("dc-comics",11): ["https://anubis.gr/product/wonder-woman-iketia/","https://bookpoint.gr/book/1235297/Wonder-Woman-Ικετεία.html","https://www.public.gr/product/comics/greek-comics/super-hero/wonder-woman-iketeia/1241193"],

    ("arkas",2): ["https://biblionet.gr/lifer-173732"],
    ("arkas",3): ["https://biblionet.gr/chamiles-ptiseis-221676"],
    ("arkas",4): ["https://www.biblionet.gr/kastrato-epitomo-540794"],
    ("arkas",6): ["https://www.biblionet.gr/peiramatozoa-265778"],
    ("arkas",10): ["https://biblionet.gr/επικίνδυνα-νερά-επίτομο-295958"],
    ("asterix",40): ["https://mamouthcomix.gr/product/αστερίξ-40-η-λευκή-ίιρδα/"],
    ("asterix",41): ["https://mamouthcomix-eshop.gr/product/αστερίξ-41-ο-αστερίξ-στην-λουζιτανία/","https://www.comixadiko.gr/asterix-41-o-asterix-sti-loyzitania"],
    ("iznogoud",2): ["https://www.biblionet.gr/οι-συνωμοσιες-του-μεγαλου-βεζιρη-ιζνογκουντ-199459","https://bibliography.gr/books/oi-synwmosies-tou-megalou-bezirh-iznogkount"],
}
def canonical_title(s):
    # A publisher spelling variant in Asterix 40 is documented on the product page.
    return norm(s).replace("ιιρδα","ιριδα").replace("λουσιτανια","λουζιτανια").replace("spider man","spiderman").replace("συνομωσιεσ","συνωμοσιεσ").replace("συνομοσιεσ","συνωμοσιεσ")
def exact_catalog_page(comic, address):
    soup,url = page(address)
    h1 = soup.select_one("h1.product_title, h1")
    if urlsplit(url).hostname in {"www.malliaris.gr","malliaris.gr","lemoni.gr"}:
        matches = [h for h in soup.select("h2,h3") if title_tokens(canonical_title(h.get_text(" ",strip=True))) == title_tokens(canonical_title(comic["title"]))]
        if matches:
            h1=matches[0]
    if not h1:
        return None
    expected = canonical_title(comic["title"])
    actual = canonical_title(h1.get_text(" ",strip=True))
    # The Greek Anubis publication uses the translated subtitle.
    if (comic["series"], comic["number"]) == ("dc-comics",11):
        expected = "wonder woman ικετεια"
    # Explicitly documented Greek title of the collected Show Business edition.
    if (comic["series"], comic["number"]) == ("arkas",7) and address.endswith("/1025599"):
        expected = "σοου μπιζνεσ"
        actual = actual.replace("μικρο σχημα","").strip()
    if comic["series"] == "arkas" and title_tokens(expected) != title_tokens(actual):
        return None
    if not title_match(expected,actual):
        return None
    host = urlsplit(url).hostname or ""
    if host.endswith("biblionet.gr"):
        for tag in soup.select("img"):
            alt=norm(tag.get("alt",""))
            src=tag.get("src") or tag.get("data-src")
            if src and "/assets/images/books/" in src and title_match(expected,alt):
                return urljoin(url,src),url
        return None
    # Prefer explicitly labelled cover images from bibliographic records.
    for tag in soup.select("img"):
        alt=tag.get("alt","")
        src=tag.get("data-src") or tag.get("src")
        if src and title_match(expected,alt) and not BAD_SOURCE.search(src):
            return urljoin(url,src),url
    return (src,url) if (src:=product_image(soup,url)) else None

# Additional bibliographic pages with matching titles and known ISBNs.
# Candidates still pass title and image validation before import.
ADDITIONAL_PAGES = {
    ("arkas",16): ["https://metabook.gr/books/to-mikro-kai-to-meghalo-arkas-261359","https://oldbookskaramouzas.com/arkas-to-mikro-kai-to-megalo-ethnos-mg-000-649"],
    ("marvel",7): ["https://prhcomics.com/book/?isbn=9780785131724","https://www.penguinrandomhouse.com/books/692801/wolverine-old-man-logan-by-mark-millar/9780785131724/"],
    ("dc-comics",12): ["https://prhcomics.com/book/?isbn=9781779512031","https://www.dc.com/graphic-novels/strange-adventures"],
    ("arkas",7): ["https://www.public.gr/product/comics/greek-comics/arkas/soou-mpiznes-epitomo-mikro-sxima/1025599"],
    ("idefix",2): ["https://comicstrip.gr/el-gr/comics/katallhla-gia-paidia/o-intefi3-kai-oi-anypotaktoi-2%3A-o-intefi3-kai-o-droyidhs","https://zaxos.gr/item/o-intefix-kai-oi-anypotaktoi-02-o-intefix-kai-o-droyidis--9789603215967","https://mamouthcomix-eshop.gr/en/product/ο-ιντεφίξ-και-οι-ανυπότακτοι-02-ο-ιντεφί/","https://www.public.gr/product/comics/greek-comics/european-classics/o-intefiks-kai-oi-anupotaktoi-02-o-intefiks-kai-o-drouidis/2033099"],
    ("dc-comics",11): ["https://comicstrip.gr/el-gr/comics/yperhrwika/wonder-woman%3A-iketeia"],
    ("arkas",13): ["https://metabook.gr/books/o-pantelis-kai-to-liontari-arkas-257609","https://www.politeianet.gr/el/products/9789603295136-arkas-grammata-o-padelhs-kai-to-liodari","https://www.malliaris.gr/Ο-ΠΑΝΤΕΛΗΣ-ΚΑΙ-ΤΟ-ΛΙΟΝΤΑΡΙ-978-960-329-513-6"],
    ("marvel",12): ["https://biblionet.gr/the-amazing-spider-man:-red-goblin-501465","https://comicstrip.gr/el-gr/comics/yperhrwika/amazing-spider-man%3A-red-goblin","https://www.efantasy.gr/el/προϊόντα/comics/182520-εικονογραφημένος-τόμος-the-amazing-spider-man-red-goblin-ελληνική-έκδοση"],
    ("arkas",14): ["https://metabook.gr/books/xilies-kiriakes-arkas-34530","https://lemoni.gr/bookshop/157427_χίλιες-κυριακές.htm","https://readers.gr/book/emdpm-chilies-kyriakes"],
    ("arkas",15): ["https://metabook.gr/books/meta-tin-katastrofi-arkas-67870","https://bibliography.gr/books/meta-thn-katastrofh","https://www.politeianet.gr/el/products/9789602362501-arkas-libanhs-meta-thn-katastrofh","https://bookpoint.gr/book/1037021","https://www.public.gr/product/comics/greek-comics/arkas/meta-tin-katastrofi/0147225"],
    ("arkas",22): ["https://metabook.gr/books/zwa-politika-arkas-72167","https://www.politeianet.gr/el/products/9789603295709-arkas-grammata-zoa-politika","https://www.malliaris.gr/ΖΩΑ-ΠΟΛΙΤΙΚΑ-978-960-329-570-9"],
    ("dc-comics",5): ["https://comicstrip.gr/el-gr/comics/yperhrwika/batman%3A-apostolh-aytoktonias","https://www.efantasy.gr/en/products/comics/366597-batman-αποστολή-αυτοκτονίας","https://shopflix.gr/p/SF-00519112/batman-apostoli-aytoktonias"],

    ("arkas",11): ["https://www.politeianet.gr/el/products/9786180715576-malli-me-malli","https://zafeiriou.gr/el/Comics/187102-arkas--malli-me-malli--epitomo-.html"],
    ("arkas",17): ["https://www.comixadiko.gr/o-profitis"],
    ("arkas",27): ["https://www.booksite.gr/books/logotexnia/o-theos-agapaei-ta-xrusopsara.html","https://zafeiriou.gr/el/Comics/182204-o-theos-agapaei-ta-chrusopsara.html"],
    ("iznogoud",2): ["https://mamouthcomix.gr/product/ιζνογκούντ-02/","https://www.bibliohora.gr/41/1/Είδος/Βιβλίο-Κόμικς/99880/Οι-συνωμοσίες-του-μεγάλου-βεζίρη-Ιζνογκούντ/","https://www.comixadiko.gr/iznogkoynt-02-oi-synomosies-toy-megaloy-veziri-iznogkoynt"],
    ("marvel",3): ["https://biblionet.gr/thor:-η-εποχη-του-κεραυνου-324275"],
}

# Explicitly selected bibliographic editions, not related-product thumbnails.
PRH_EDITION_ISBNS = {("marvel",7):"9780785131724",("dc-comics",12):"9781779512031"}

# Images explicitly adjacent to exact titles in the publisher's catalogue, or
# linked from an exact ISBN record. Never select unrelated thumbnails.
DIRECT_CATALOG_COVERS = {
    ("arkas",24): [("https://arkas.gr/wp-content/uploads/2021/04/BOO001-1-scaled.jpg","https://arkas.gr/product/η-ροζα-του-αρκα-συλλογή-1/")],
    ("arkas",25): [("https://www.parga.com.cy/assets/image/imagePotraitBig/b286593.jpg","https://www.parga.com.cy/el/katigories-vivliwn/9786180707960-arkas-arkas-ekdoseis-pataki-mi-eisenegkis-imas-118624")],
    ("arkas",7): [("https://static.wixstatic.com/media/cb7b53_87dc568cbc9f48d59dc3ea1e47da0f2a~mv2.jpg","https://www.polytroponbooks.com/arkas")],
    ("arkas",13): [("https://www.greekcomics.gr/forums/chimage.php?image=1100/1186/PantelhsKaiLiontari_0001.jpg","https://www.greekcomics.gr/forums/index.php?/topic/5561-ο-παντελησ-και-το-λιονταρι/"),("https://static.wixstatic.com/media/cb7b53_92396cdc92d842aeb1a3826b0e79188a~mv2.jpg","https://www.polytroponbooks.com/arkas"),("https://production-metabook-covers-7.ams3.digitaloceanspaces.com/files/aa/11/3838c820-7d7a-4a8a-9d24-9e761a4013dd.jpg","https://metabook.gr/books/o-pantelis-kai-to-liontari-arkas-257609")],
    ("arkas",14): [("https://production-metabook-covers-6.ams3.digitaloceanspaces.com/files/d8/fd/a995e04a-db79-44aa-9e67-ed2256d1a3aa.jpg","https://metabook.gr/books/xilies-kiriakes-arkas-34530")],
    ("arkas",15): [("https://www.greekcomics.gr/forums/chimage.php?image=1000/1072/MetaThnKatastrofh_0001.jpg","https://www.greekcomics.gr/forums/index.php?/topic/3574-μετα-την-καταστροφη/"),("https://production-metabook-covers-5.ams3.digitaloceanspaces.com/files/ff/cd/25265db9-a1d0-4945-bf46-b44d2d729436.jpg","https://metabook.gr/books/meta-tin-katastrofi-arkas-67870")],
    ("arkas",16): [("https://production-metabook-covers-3.ams3.digitaloceanspaces.com/files/a1/ce/f029a995-cce7-46bf-96e3-60aac5852416.jpg","https://metabook.gr/books/to-mikro-kai-to-meghalo-arkas-261359")],
    ("arkas",22): [("https://static.wixstatic.com/media/cb7b53_ba8eed1260314de3834e3f3563e54118~mv2.jpg","https://www.polytroponbooks.com/arkas")],
}

# A series tile may use only an explicitly named representative edition,
# never present its image as the cover of the entire series.
SERIES_REPRESENTATIVES = {
    ("arkas",24): ("Η Ρόζα του Αρκά – Τοξικό Αρσενικό!", []),
    ("arkas",25): ("Ο Ιεροεξεταστής του Αρκά 1 Μη εισενέγκης ημάς", [
        "https://www.politeianet.gr/el/products/9786180707960-arkas-patakhs-mh-eiseneghs-hmas-o-ieroexetasths-tou-arka-1",
        "https://www.patakis.gr/books/9786180707960-o-ieroexetastis-tou-arka-1-mi-eisenegkis-imas/",
        "https://www.parga.com.cy/el/katigories-vivliwn/9786180707960-arkas-arkas-ekdoseis-pataki-mi-eisenegkis-imas-118624"]),
    ("arkas",26): ("Θανασάκης του Αρκά 1 Ο φίλος στην ανάγκη φαίνεται", [
        "https://www.booksite.gr/books/graphic-novels-komiks/o-filos-stin-anagki-fainetai-thanasakis-tou-arka-1.html",
        "https://www.patakis.gr/books/9786180713039-thanasakis-tou-arka-1-o-filos-stin-anagki-fainetai/"])
}

def exact_candidates(comic):
    representative=SERIES_REPRESENTATIVES.get((comic["series"],comic["number"]))
    if representative:
        yield from DIRECT_CATALOG_COVERS.get((comic["series"],comic["number"]),[])
        title,urls=representative
        for url in urls:
            try:
                candidate=exact_catalog_page(dict(comic,title=title),url)
                if candidate:
                    yield candidate
            except (requests.RequestException,ValueError) as e:
                print("Series representative unavailable",url,str(e))
        return
    yield from DIRECT_CATALOG_COVERS.get((comic["series"],comic["number"]),[])
    isbn=PRH_EDITION_ISBNS.get((comic["series"],comic["number"]))
    if isbn:
        yield ("https://images.penguinrandomhouse.com/cover/"+isbn+"?width=600",
               "https://prhcomics.com/book/?isbn="+isbn)
        return
    for url in ADDITIONAL_PAGES.get((comic["series"],comic["number"]),[])+EXACT_PAGES.get((comic["series"],comic["number"]),[]):
        try:
            candidate=exact_catalog_page(comic,url)
            if candidate:
                yield candidate
        except (requests.RequestException,ValueError) as e:
            print("Exact source unavailable",url,str(e))

def main():
    report = {"saved": [], "unresolved": []}
    try:
        sources=json.loads(SOURCES.read_text(encoding="utf-8"))
    except (OSError,ValueError):
        sources={}
    # Preserve previously recorded provenance between scheduled runs.
    try:
        previous=json.loads(REPORT.read_text(encoding="utf-8"))
        for rec in previous.get("saved",[]):
            sources.setdefault(rec["series"]+"/"+str(rec["number"]),rec)
    except (OSError,ValueError,KeyError,TypeError):
        pass
    seen = {}
    image_files=[p for p in ROOT.glob("*/*") if p.is_file() and p.suffix.lower() in (".jpg",".jpeg",".png",".webp",".gif")]
    image_files.extend(p for p in ROOT.glob("*/verified/*") if p.is_file() and p.suffix.lower() in (".jpg",".jpeg",".png",".webp",".gif"))
    for p in image_files:
        seen[sha256(p.read_bytes()).hexdigest()] = (p.parent.parent.name if p.parent.name=="verified" else p.parent.name, key(p.stem))
    try:
        catalog = patakis_catalog()
    except Exception as e:
        print("Patakis:",e)
        catalog = []
    with app.test_request_context():
        comics = get_all_comics()
    try:
        manifest=json.loads((ROOT/"manifest.json").read_text(encoding="utf-8")).get("covers",{})
    except (OSError,ValueError,AttributeError):
        manifest={}
    source_records=[]
    for comic in comics:
        ident=comic["series"]+"/"+key(comic["number"])
        info=inspect_cover(comic["series"],comic["number"])
        selected=info["path"]
        record=sources.get(ident,{})
        image_url=""
        if selected and isinstance(record,dict) and record.get("path")==selected.relative_to(ROOT).as_posix():
            image_url=record.get("image_url") or record.get("source","")
        elif selected:
            legacy=manifest.get(comic["series"],{}).get(key(comic["number"]),{})
            if legacy.get("path")=="/static/covers/"+selected.relative_to(ROOT).as_posix():
                image_url=legacy.get("source","")
        source_records.append((ident,image_url))
    reused_source_ids=duplicate_image_source_ids(source_records)
    print("Rechecking reused image sources:",len(reused_source_ids),"catalogue entries")
    for c in comics:
        s,n = c["series"],c["number"]
        info = inspect_cover(s,n)
        status = info["status"]
        # Preserve repaired files lacking provenance for manual review; do not overwrite them automatically.
        if status == "available" and info["path"] and info["path"].parent.name == "verified" and (s,n) not in PRH_EDITION_ISBNS and (s+"/"+key(n)) not in reused_source_ids and s not in {"asterix","rantanplan","iznogoud","idefix"}:
            continue
        if (s,n) in PRH_EDITION_ISBNS:
            isbn=PRH_EDITION_ISBNS[(s,n)]
            record=sources.get(s+"/"+key(n),{})
            if status=="publisher" and "/cover/"+isbn+"?" in record.get("image_url",""):
                continue
        elif (status == "publisher" or (status == "available" and s not in {"marvel-graphic-novel","asterix","rantanplan","iznogoud","idefix"})) and (s+"/"+key(n)) not in reused_source_ids:
            continue
        try:
            # Try independent bibliographic or exact publisher pages before the legacy sources.
            repaired = False
            for candidate in exact_candidates(c):
                try:
                    record = save(c,*candidate,seen)
                    if (s,n) in SERIES_REPRESENTATIVES:
                        record["representative_title"]=SERIES_REPRESENTATIVES[(s,n)][0]
                    report["saved"].append(record)
                    print("SAVED",s,n,c["title"])
                    repaired = True
                    break
                except (requests.RequestException,ValueError,OSError) as e:
                    print("Cover download failed",str(e))
            if repaired:
                continue
            if (s,n) in SERIES_REPRESENTATIVES:
                report["unresolved"].append({"series":s,"number":n,"title":c["title"],"reason":"Series representative image unavailable; see individual editions"})
                continue
            if s in SERIES and str(n).isdigit():
                candidate = mamouth(c)
            elif s == "marvel-graphic-novel":
                candidate = hachette(c)
            elif s == "zelda":
                candidate = zelda(c)
            elif s == "arkas":
                candidate = arkas_alternate(c) or patakis(c,catalog)
            elif (s,n) == ("dc-comics",5):
                candidate = exact_product(c,"https://www.stefosartncomics.gr/product/batman-apostoli-autoktonias/")
            elif (s,n) == ("marvel",3):
                candidate = exact_product(c,"https://comicstrip.gr/el-gr/comics/yperhrwika/thor%3A-h-epoxh-toy-keraynoy")
            else:
                candidate = None
            if not candidate:
                raise ValueError("No exact edition source verified")
            record = save(c,*candidate,seen)
            report["saved"].append(record)
            print("SAVED",s,n,c["title"])
            if s == "marvel-graphic-novel":
                import time
                time.sleep(0.35)
        except Exception as e:
            report["unresolved"].append({"series":s,"number":n,"title":c["title"],"reason":str(e)})
            print("UNRESOLVED",s,n,str(e))
    for rec in report["saved"]:
        sources[rec["series"]+"/"+str(rec["number"])]=rec
    SOURCES.write_text(json.dumps(sources,ensure_ascii=False,indent=2),encoding="utf-8")
    REPORT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print("New covers:",len(report["saved"]),"Unresolved:",len(report["unresolved"]))

if __name__ == "__main__":
    main()
