"""Conservative Greek release discovery. Existing issue IDs and ownership never change."""
import json,re
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urljoin,urlsplit
from hashlib import sha256
from functools import lru_cache
import requests
from app import app,get_all_comics
from repair_covers import page,norm,product_image,save,ROOT
from release_catalog import SCOPE,FILE,load_releases

BASES={
"asterix":"https://mamouthcomix.gr/product-category/albums/asterix/",
"lucky-luke":"https://mamouthcomix.gr/product-category/albums/λλ/",
"rantanplan":"https://mamouthcomix.gr/product-tag/ραντανπλάν/",
"idefix":"https://mamouthcomix.gr/product-category/ο-ιντεφίξ-και-οι-ανυπότακτοι/",
"iznogoud":"https://mamouthcomix.gr/product-category/albums/iz/",
"sherlock-holmes":"https://mamouthcomix.gr/product-category/albums/σχ/",
"arkas":"https://www.patakis.gr/person/person-16239/"}
# The publisher's shop lists every series together and carries the most recent albums.
SHOP="https://mamouthcomix-eshop.gr/en/product-category/κόμιξ/"
MAX_PAGES=60
PREFIX={"asterix":"αστεριξ","lucky-luke":"λουκυ λουκ","rantanplan":"ραντανπλαν","idefix":"ο ιντεφιξ και οι ανυποτακτοι","iznogoud":"ιζνογκουντ","sherlock-holmes":"σερλοκ χολμσ"}
REPORT=Path(__file__).parent/"release_report.json"
def title_key(s):
    return norm(re.sub(r"\(επίτομο\)","",s,flags=re.I))
def numbered(series,title):
    """(number, title) for an exact series name and issue number; title is "" if not shown."""
    found=re.match(r"^(.+?)\s*[-–—#:]?\s*(\d{1,3})(?:\s*[-–—:]\s*(.*))?$",title.strip())
    if not found or norm(found[1])!=PREFIX[series]:return None
    return int(found[2]),(found[3] or "").strip()
def allowed(url,series):
    host=urlsplit(url).hostname
    return urlsplit(url).scheme=="https" and host in ({"www.patakis.gr","patakis.gr"} if series=="arkas" else {"mamouthcomix.gr","www.mamouthcomix.gr","mamouthcomix-eshop.gr","www.mamouthcomix-eshop.gr"})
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
        if not result:raise ValueError("no products extracted")
        # The author page lists the whole catalogue; do not guess pagination.
        if series=="arkas" or not new:return result
    raise ValueError("listing did not end")
@lru_cache(maxsize=1)
def shop_products():
    return crawl(SHOP,"asterix")
def series_products(series):
    """[(number, url, title)] for a numbered series, plus notes on sources that failed."""
    found=[];errors=[];read=0
    for name,load in (("catalogue",lambda:crawl(BASES[series],series)),("shop",shop_products)):
        try:products=load();read+=1
        except Exception as e:errors.append(f"{name}: {str(e)[:200]}");continue
        for url,labels in products.items():
            # One product has several links (image, title, "read more"); use the fullest match.
            parsed=[p for p in (numbered(series,label) for label in labels) if p]
            if parsed:
                n,title=max(parsed,key=lambda p:len(p[1]))
                found.append((n,url,title))
    if not read:raise ValueError("; ".join(errors)[:400])
    return found,errors
def main():
    old=load_releases();rows=list(old)
    try:previous=json.loads(REPORT.read_text())
    except (OSError,ValueError):previous={}
    baseline=set(previous.get("arkas_seen",[]));arkas_initialized=bool(previous.get("arkas_initialized"));arkas_seen=set(baseline)
    report={"checked_at":datetime.now(timezone.utc).isoformat(),"sources":{},"added":[],"review":[],"arkas_seen":[],"arkas_initialized":arkas_initialized}
    with app.test_request_context():existing=get_all_comics()
    known={(c["series"],str(c["number"])) for c in existing}
    titles={s:{title_key(c["title"]) for c in existing if c["series"]==s} for s in SCOPE}
    seen_hash={sha256(p.read_bytes()).hexdigest():(p.parent.parent.name,str(p.stem)) for p in ROOT.glob("*/verified/*.jpg")}
    for series in BASES:
        try:
            current_max=max((int(n) for s,n in known if s==series and n.isdigit()),default=0)
            candidates=[]
            if series=="arkas":
                products=crawl(BASES[series],series)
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
                products,errors=series_products(series)
                highest=max((n for n,_,_ in products),default=0)
                status={"status":"ok","products":len(products),"highest":highest}
                # Not reaching an album we already have means new ones could be missed too.
                if highest<current_max:errors.append(f"highest issue seen is {highest}, catalogue already has {current_max}")
                if errors:status.update(status="incomplete",reason="; ".join(errors)[:400])
                report["sources"][series]=status
                candidates=[(n,url,title,None) for n,url,title in products if n>current_max]
            for n,url,label,isbn in sorted(candidates,key=lambda x:(x[0] or 0,not x[2],x[1])):
                if n is not None and (series,str(n)) in known:continue # already added from the other listing
                try:
                    soup,canonical=page(url)
                    if not allowed(canonical,series):raise ValueError("unexpected product host")
                    h=soup.select_one("h1.product_title,h1")
                    if not h:raise ValueError("missing product title")
                    title=h.get_text(" ",strip=True)
                    if series!="arkas":
                        verified=numbered(series,title)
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
        except Exception as e:report["sources"][series]={"status":"error","reason":str(e)[:200]}
    report["arkas_seen"]=sorted(arkas_seen)
    FILE.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    REPORT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False))
if __name__=="__main__":main()
