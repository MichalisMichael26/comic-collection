"""Conservative Greek release discovery. Existing issue IDs and ownership never change."""
import html,json,re,time,unicodedata
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urljoin,urlsplit
from hashlib import sha256
from functools import lru_cache
import requests
from app import app,get_all_comics
from repair_covers import page,norm,product_image,save,ROOT,SESSION
from release_catalog import SCOPE,FILE,load_releases
import release_listing

BASES={
"asterix":"https://mamouthcomix.gr/product-category/albums/asterix/",
"lucky-luke":"https://mamouthcomix.gr/product-category/albums/λλ/",
"rantanplan":"https://mamouthcomix.gr/product-tag/ραντανπλάν/",
"idefix":"https://mamouthcomix.gr/product-category/ο-ιντεφίξ-και-οι-ανυπότακτοι/",
"iznogoud":"https://mamouthcomix.gr/product-category/albums/iz/",
"sherlock-holmes":"https://mamouthcomix.gr/product-category/albums/σχ/",
"arkas":"https://www.patakis.gr/person/person-16239/"}
# The publisher's own shop (mamouthcomix-eshop.gr) answers every request with an "I am human"
# check, so it is not read. This bookshop publishes an open product feed with the same albums.
SHOP="https://comicon-shop.gr/wp-json/wc/store/v1/products"
SHOP_HOST="comicon-shop.gr"
PUBLISHER_HOST="mamouthcomix.gr"
PATAKIS_HOST="patakis.gr"
SHOP_CATEGORY={"albums":"μαμούθ-κόμιξ","arkas":"αρκάς","marvel-dc":"super-heroes"}
MAX_PAGES=60
PREFIX={"asterix":"αστεριξ","lucky-luke":"λουκυ λουκ","rantanplan":"ραντανπλαν","idefix":"ο ιντεφιξ και οι ανυποτακτοι","iznogoud":"ιζνογκουντ","sherlock-holmes":"σερλοκ χολμσ"}
# As the shop writes them: "Άγιος Λούκυ Λουκ – Λούκυ Λουκ 91", "Επί Ποδός Πολέμου, Ραν Ταν Πλαν 17".
SHOP_NAME={"asterix":"αστεριξ","lucky-luke":"λουκυ λουκ","rantanplan":"ραν ?ταν ?πλαν","idefix":"ο ιντεφιξ και οι ανυποτακτοι","iznogoud":"ιζνογκουντ","sherlock-holmes":"σερλοκ χολμσ"}
SHOP_NUMBER=r"\s*[-–—,:]*\s*(?:[νn][οo]\.?|#)?\s*(\d{1,3})"
NOT_ALBUM=re.compile(r"παιχνιδι|παζλ|ημερολογιο|τετραδιο|αγαλμα|φιγουρα|σκληροδετ|συλλεκτικ|προπαραγγελι")
REPORT=Path(__file__).parent/"release_report.json"
def title_key(s):
    return norm(re.sub(r"\(επίτομο\)","",s,flags=re.I))
def numbered(series,title):
    """(number, title) for an exact series name and issue number; title is "" if not shown."""
    found=re.match(r"^(.+?)\s*[-–—#:]?\s*(\d{1,3})(?:\s*[-–—:]\s*(.*))?$",title.strip())
    if not found or norm(found[1])!=PREFIX[series]:return None
    return int(found[2]),(found[3] or "").strip()
def fold(s):
    """Lower case without accents, one character for each original one."""
    return "".join(unicodedata.normalize("NFD",c.lower())[0] for c in s).replace("ς","σ")
def shop_numbered(series,label):
    """Like numbered(), for the shop's labels, where the series may follow the title."""
    label=" ".join(label.split());text=fold(label);name=SHOP_NAME[series]
    if NOT_ALBUM.search(text):return None
    found=re.match("^"+name+SHOP_NUMBER+r"(?:\s*[-–—:,]\s*(.*))?$",text)
    if found:return int(found[1]),label[found.start(2):].strip() if found[2] else ""
    found=re.match(r"^(.*?)\s*[-–—,:]\s*\W?"+name+SHOP_NUMBER+"$",text)
    return (int(found[2]),label[:found.end(1)].strip()) if found else None
def allowed(url,series):
    host=urlsplit(url).hostname
    return urlsplit(url).scheme=="https" and host in ({"www.patakis.gr","patakis.gr"} if series=="arkas" else {"mamouthcomix.gr","www.mamouthcomix.gr",SHOP_HOST})
def crawl(base,series):
    """Every product label in a paginated listing, as {url: [labels]}.

    Listings show the oldest albums first, so stopping early hides new releases.
    Pages are followed until the site has no more, not until a "next" link is missing.
    """
    result={}
    for i in range(1,MAX_PAGES+1):
        try:soup,url=page(base if i==1 else base+f"page/{i}/")
        except requests.HTTPError as e:
            if i>1 and e.response is not None and e.response.status_code==404:return result
            raise
        if not allowed(url,series):raise ValueError("unexpected source host")
        new=False
        for tag in soup.select("a[href]"):
            href=urljoin(url,tag["href"]).split("#")[0].split("?")[0];path=urlsplit(href).path
            if not allowed(href,series) or ("/books/" if series=="arkas" else "/product/") not in path:continue
            if series=="arkas" and not re.search(r"/books/97[89]\d{10}-",path):continue
            heading=tag.select_one("h2,h3,h4");img=tag.find("img")
            title=(heading.get_text(" ",strip=True) if heading else (img.get("alt","") if img else tag.get_text(" ",strip=True))).strip()
            if not title:continue
            if href not in result:result[href]=[];new=True
            if title not in result[href]:result[href].append(title)
        # A site that wants a human answers 200 with a check page; its title says so.
        if not result:raise ValueError(f'no products extracted, page says "{soup.title.get_text(" ",strip=True)[:80] if soup.title else ""}"')
        # The author page lists the whole catalogue; do not guess pagination.
        if series=="arkas" or not new:return result
    raise ValueError("listing did not end")
def feed(category,number):
    """One page of the shop's product feed: (products, total products)."""
    r=SESSION.get(SHOP,params={"category":category,"per_page":100,"page":number,"orderby":"id","order":"asc","_fields":"id,name,permalink"},timeout=30)
    r.raise_for_status()
    if urlsplit(r.url).hostname!=SHOP_HOST:raise ValueError("unexpected source host")
    return r.json(),int(r.headers["X-WP-Total"])
@lru_cache(maxsize=None)
def shop_read(category):
    """One read per run, also when it fails: every album series shares it."""
    try:return read_shop(category),None
    except Exception as e:return None,e
def shop_products(category):
    products,error=shop_read(category)
    if error:raise error
    return products
def read_shop(category):
    """{url: label} for a whole shop category; an incomplete read is an error."""
    result={};read=0
    for i in range(1,MAX_PAGES+1):
        rows,total=feed(category,i)
        for row in rows:
            url=row["permalink"]
            if urlsplit(url).scheme!="https" or urlsplit(url).hostname!=SHOP_HOST:raise ValueError("unexpected product host")
            result[url]=html.unescape(row["name"]).strip()
        read+=len(rows)
        if not read:raise ValueError("no products extracted")
        if read>=total:return result
        if not rows:raise ValueError(f"listing ended at {read} of {total} products")
        time.sleep(1)
    raise ValueError("listing did not end")
def publisher_albums(series):
    found=[]
    for url,labels in crawl(BASES[series],series).items():
        # One product has several links (image, title, "read more"); use the fullest match.
        parsed=[p for p in (numbered(series,label) for label in labels) if p]
        if parsed:
            n,title=max(parsed,key=lambda p:len(p[1]))
            found.append((n,url,title))
    return found
def shop_albums(series):
    return [(p[0],url,p[1]) for url,label in shop_products(SHOP_CATEGORY["albums"]).items() if (p:=shop_numbered(series,label))]
def failure(name,error,listing,source,series):
    """Say that a source failed, and what its last good read had shown."""
    text=f"{name}: {str(error)[:200]}";known=release_listing.remembered(listing,source,series)
    return text+(f" (last read {known['last_read'][:10]}: {known['products']} products, highest {known['highest']})" if known else "")
def series_products(series,listing,when):
    """[(number, url, title)] for a numbered series, publisher first, plus notes on sources that failed."""
    found=[];errors=[];read=0
    for name,source,load in (("catalogue",PUBLISHER_HOST,publisher_albums),("shop",SHOP_HOST,shop_albums)):
        try:
            albums=load(series)
            if not albums:raise ValueError("no numbered albums found")
        except Exception as e:errors.append(failure(name,e,listing,source,series));continue
        read+=1;found+=albums;release_listing.record(listing,source,series,albums,when)
    if not read:raise ValueError("; ".join(errors))
    return found,errors
def arkas_shop_review(listing,when,titles):
    """Titles the shop started listing after our first read. Reported, never added: the publisher must confirm."""
    products=[(None,url,label) for url,label in shop_products(SHOP_CATEGORY["arkas"]).items()]
    release_listing.record(listing,SHOP_HOST,"arkas",products,when)
    new=[i for i in release_listing.arrivals(listing,SHOP_HOST,"arkas") if not NOT_ALBUM.search(fold(i["title"])) and title_key(i["title"]) not in titles]
    return len(products),[{"series":"arkas","number":None,"title":i["title"],"source":i["url"],"reason":"seen in shop, not confirmed by publisher"} for i in new]
def superhero_shop_review(listing,when):
    """Superhero books the shop started listing after our first read. Reported for review, never added."""
    products=[(None,url,label) for url,label in shop_products(SHOP_CATEGORY["marvel-dc"]).items()]
    release_listing.record(listing,SHOP_HOST,"marvel-dc",products,when)
    new=[i for i in release_listing.arrivals(listing,SHOP_HOST,"marvel-dc") if not NOT_ALBUM.search(fold(i["title"]))]
    return len(products),[{"series":"marvel-dc","number":None,"title":i["title"],"source":i["url"],"reason":"new superhero book in shop, needs review"} for i in new]
def main():
    old=load_releases();rows=list(old)
    try:previous=json.loads(REPORT.read_text())
    except (OSError,ValueError):previous={}
    baseline=set(previous.get("arkas_seen",[]));arkas_initialized=bool(previous.get("arkas_initialized"));arkas_seen=set(baseline)
    report={"checked_at":datetime.now(timezone.utc).isoformat(),"sources":{},"added":[],"review":[],"arkas_seen":[],"arkas_initialized":arkas_initialized}
    listing=release_listing.load();when=report["checked_at"]
    with app.test_request_context():existing=get_all_comics()
    known={(c["series"],str(c["number"])) for c in existing}
    titles={s:{title_key(c["title"]) for c in existing if c["series"]==s} for s in SCOPE}
    seen_hash={sha256(p.read_bytes()).hexdigest():(p.parent.parent.name,str(p.stem)) for p in ROOT.glob("*/verified/*.jpg")}
    for series in BASES:
        try:
            current_max=max((int(n) for s,n in known if s==series and n.isdigit()),default=0)
            candidates=[]
            if series=="arkas":
                shop_note=""
                try:
                    count,review=arkas_shop_review(listing,when,titles[series]);report["review"]+=review
                    shop_note=f"; shop read instead: {count} products, new ones need confirmation"
                except Exception as e:shop_note="; "+failure("shop",e,listing,SHOP_HOST,series)
                try:products=crawl(BASES[series],series)
                except Exception as e:
                    # The shop can point at new titles but cannot replace the publisher's check.
                    report["sources"][series]={"status":"error","reason":(failure("publisher",e,listing,PATAKIS_HOST,series)+shop_note)[:600]}
                    continue
                release_listing.record(listing,PATAKIS_HOST,series,[(None,url,labels[0]) for url,labels in products.items()],when)
                report["sources"][series]={"status":"ok","products":len(products)}
                for url,labels in products.items():
                    label=labels[0]
                    isbn=re.search(r"/books/(97[89]\d{10})-",urlsplit(url).path)[1]
                    if isbn in baseline:continue
                    arkas_seen.add(isbn)
                    if not arkas_initialized:continue
                    if re.search(r"ημερολογιο|τετραδιο|σελιδοδεικτ|παζλ|επιτομο|συλλογη",norm(label)):continue
                    candidates.append((None,url,label,isbn))
            else:
                products,errors=series_products(series,listing,when)
                highest=max((n for n,_,_ in products),default=0)
                status={"status":"ok","products":len(products),"highest":highest}
                # Not reaching an album we already have means new ones could be missed too.
                if highest<current_max:errors.append(f"highest issue seen is {highest}, catalogue already has {current_max}")
                if errors:status.update(status="incomplete",reason="; ".join(errors)[:600])
                report["sources"][series]=status
                candidates=[(n,url,title,None) for n,url,title in products if n>current_max]
            for n,url,label,isbn in sorted(candidates,key=lambda x:(x[0] or 0,not x[2],urlsplit(x[1]).hostname==SHOP_HOST,x[1])):
                if n is not None and (series,str(n)) in known:continue # already added from the other listing
                try:
                    soup,canonical=page(url)
                    if not allowed(canonical,series):raise ValueError("unexpected product host")
                    h=soup.select_one("h1.product_title,h1")
                    if not h:raise ValueError("missing product title")
                    title=h.get_text(" ",strip=True)
                    if series!="arkas":
                        verified=(shop_numbered if urlsplit(canonical).hostname==SHOP_HOST else numbered)(series,title)
                        if not verified or verified[0]!=n or (label and verified[1] and title_key(verified[1])!=title_key(label)):raise ValueError("issue number/title mismatch")
                        title=verified[1] or label
                        if not title:raise ValueError("title not shown by publisher")
                        if (series,str(n)) in known:continue
                    else:
                        # Only future, newly listed titles with a publisher publication year.
                        # Editions and uncertain matches are reported instead of guessing.
                        text=norm(soup.get_text(" ",strip=True))
                        year=datetime.now(timezone.utc).year
                        if not re.search(r"ημερομηνια\s+1ησ\s+παρουσασ\s+εκδοσησ.{0,80}\b"+str(year)+r"\b",text):raise ValueError("publication year not confirmed")
                        if not re.search(r"\bαρκασ\b",text):raise ValueError("author not confirmed")
                        if re.search(r"ημερολογιο|τετραδιο|σελιδοδεικτ|παζλ|επιτομο|συλλογη",norm(title)):continue
                        if title_key(title) in titles[series]:continue
                        n=current_max+1
                    if title_key(title) in titles[series]:continue
                    if not title or len(title)>250:raise ValueError("invalid title")
                    if re.search(r"προπαραγγελια|αναμενεται",norm(soup.get_text(" ",strip=True))):raise ValueError("preorder / forthcoming")
                    row={"series":series,"number":n,"title":title,"owned":False,"source":canonical,"discovered_at":report["checked_at"]}
                    if isbn:row["isbn"]=isbn
                    src=product_image(soup,canonical)
                    if src:
                        try:save(row,src,canonical,seen_hash)
                        except Exception as e:row["cover_note"]=str(e)[:200]
                    rows.append(row);known.add((series,str(n)));titles[series].add(title_key(title));current_max=max(current_max,n)
                    report["added"].append(row)
                except Exception as e:
                    report["review"].append({"series":series,"number":n,"title":label,"source":url,"reason":str(e)[:200]})
                    if isbn:arkas_seen.discard(isbn) # retry ambiguous new items on next run
            if series=="arkas":report["arkas_initialized"]=True
        except Exception as e:report["sources"][series]={"status":"error","reason":str(e)[:600]}
    try:
        count,review=superhero_shop_review(listing,when);report["review"]+=review
        report["sources"]["marvel-dc"]={"status":"ok","products":count}
    except Exception as e:report["sources"]["marvel-dc"]={"status":"error","reason":failure("shop",e,listing,SHOP_HOST,"marvel-dc")[:600]}
    report["arkas_seen"]=sorted(arkas_seen)
    release_listing.save(listing)
    FILE.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    REPORT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False))
if __name__=="__main__":main()
