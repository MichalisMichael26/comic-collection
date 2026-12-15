"""Conservative Greek release discovery. Existing issue IDs and ownership never change."""
import json,re
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urljoin,urlsplit
from hashlib import sha256
from app import app,get_all_comics
from repair_covers import page,norm,product_image,save,ROOT
from release_catalog import SCOPE,FILE,load_releases

BASES={
"asterix":"https://mamouthcomix.gr/product-category/albums/asterix/",
"lucky-luke":"https://mamouthcomix.gr/product-category/albums/λλ/",
"rantanplan":"https://mamouthcomix.gr/product-tag/ραντανπλάν/",
"idefix":"https://mamouthcomix.gr/product-category/ο-ιντεφίξ-και-οι-ανυπότακτοι/",
"arkas":"https://www.patakis.gr/person/person-16239/"}
PREFIX={"asterix":"αστεριξ","lucky-luke":"λουκυ λουκ","rantanplan":"ραντανπλαν","idefix":"ο ιντεφιξ και οι ανυποτακτοι"}
REPORT=Path(__file__).parent/"release_report.json"
def title_key(s):
    return norm(re.sub(r"\(επίτομο\)","",s,flags=re.I))
def numbered(series,title):
    # Parse only exact series names followed by an explicit issue number.
    pattern=r"^"+re.escape(PREFIX[series])+r"\s*[-–—#:]?\s*(\d{1,3})\s*[-–—:]\s*(.+)$"
    found=re.match(pattern,title.strip(),flags=re.I)
    # Greek accents are normalized for the prefix, but retain the publisher's title.
    if not found:
        match=re.match(r"^(.+?)\s*[-–—#:]?\s*(\d{1,3})\s*[-–—:]\s*(.+)$",title.strip())
        if not match or norm(match[1])!=PREFIX[series]:return None
        return int(match[2]),match[3].strip()
    return int(found[1]),found[2].strip()
def allowed(url,series):
    host=urlsplit(url).hostname
    return urlsplit(url).scheme=="https" and host in ({"www.patakis.gr","patakis.gr"} if series=="arkas" else {"mamouthcomix.gr","www.mamouthcomix.gr"})
def links(series):
    result={};base=BASES[series];seen=set()
    for i in range(1,16 if series=="lucky-luke" else 9):
        soup,url=page(base if i==1 else base+f"page/{i}/")
        if not allowed(url,series):raise ValueError("unexpected source host")
        current={}
        for tag in soup.select("a[href]"):
            href=urljoin(url,tag["href"]);path=urlsplit(href).path
            if not allowed(href,series) or ("/books/" if series=="arkas" else "/product/") not in path:continue
            if series=="arkas" and not re.search(r"/books/97[89]\d{10}-",path):continue
            heading=tag.select_one("h2,h3,h4");img=tag.find("img")
            title=(heading.get_text(" ",strip=True) if heading else (img.get("alt","") if img else tag.get_text(" ",strip=True))).strip()
            if title:current[href]=title
        if not current:
            if i==1:raise ValueError("no products extracted")
            break
        if set(current)<=seen:break
        seen.update(current);result.update(current)
        if series=="arkas":break # author page lists the catalogue; do not guess pagination
        if not soup.select_one(".woocommerce-pagination a.next, a.next.page-numbers"):break
    return result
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
            products=links(series);report["sources"][series]={"status":"ok","products":len(products)}
            current_max=max((int(n) for s,n in known if s==series and n.isdigit()),default=0)
            candidates=[]
            for url,label in products.items():
                if series=="arkas":
                    isbn=re.search(r"/books/(97[89]\d{10})-",urlsplit(url).path)[1]
                    if isbn in baseline:continue
                    arkas_seen.add(isbn)
                    if not arkas_initialized:continue
                    if re.search(r"ημερολογιο|τετραδιο|σελιδοδεικτ|παζλ|επιτομο|συλλογη",norm(label)):continue
                    candidates.append((None,url,label,isbn))
                else:
                    parsed=numbered(series,label)
                    if parsed and parsed[0]>current_max and (series,str(parsed[0])) not in known:candidates.append((parsed[0],url,parsed[1],None))
            for n,url,label,isbn in sorted(candidates,key=lambda x:(x[0] or 0,x[1])):
                try:
                    soup,canonical=page(url)
                    if not allowed(canonical,series):raise ValueError("unexpected product host")
                    h=soup.select_one("h1.product_title,h1")
                    if not h:raise ValueError("missing product title")
                    title=h.get_text(" ",strip=True)
                    if series!="arkas":
                        verified=numbered(series,title)
                        if not verified or verified[0]!=n or title_key(verified[1])!=title_key(label):raise ValueError("issue number/title mismatch")
                        title=verified[1]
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
                    report["review"].append({"series":series,"title":label,"source":url,"reason":str(e)[:200]})
                    if isbn:arkas_seen.discard(isbn) # retry ambiguous new items on next run
            if series=="arkas":report["arkas_initialized"]=True
        except Exception as e:report["sources"][series]={"status":"error","reason":str(e)[:200]}
    report["arkas_seen"]=sorted(arkas_seen)
    FILE.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    REPORT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False))
if __name__=="__main__":main()
