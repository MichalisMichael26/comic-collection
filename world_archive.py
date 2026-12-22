"""Public, low-volume, on-demand bibliographic lookup. No personal data, no bulk scraping."""
from collections import OrderedDict
from threading import Lock
from time import monotonic
import re
import unicodedata
import requests
import global_database
import logging
from flask import request, jsonify, render_template
CACHE=OrderedDict()
LOCK=Lock()
LAST=0.0
LANGUAGES={"","gre","eng","fre","ger","ita","spa","jpn","kor","chi","por","dut"}
FIELDS="key,title,author_name,first_publish_year,edition_count,cover_i,language"
def transform(doc):
    key=doc.get("key","")
    if not isinstance(key,str) or not re.fullmatch(r"/works/OL\d+W",key):return None
    cover=doc.get("cover_i")
    authors=doc.get("author_name",[])
    return {"id":key,"title":str(doc.get("title",""))[:300],"authors":[str(x)[:120] for x in authors[:8]] if isinstance(authors,list) else [],"year":doc.get("first_publish_year"),"editions":doc.get("edition_count"),"image":"https://covers.openlibrary.org/b/id/"+str(cover)+"-M.jpg?default=false" if isinstance(cover,int) and cover>0 else "","source":"https://openlibrary.org"+key}
# Open Library files most Greek editions under Latin titles.
ALIASES={"αστεριξ":"Asterix","μικυ μαους":"Mickey Mouse","ντοναλντ ντακ":"Donald Duck","ντοναλντ":"Donald Duck","λουκυ λουκ":"Lucky Luke","ιντεφιξ":"Idefix","ιζνογκουντ":"Iznogoud","ραντανπλαν":"Rantanplan","σερλοκ χολμς":"Sherlock Holmes","αρκας":"Arkas","μικρος ηρως":"O mikros ēros","mikros iros":"O mikros ēros","τεντεν":"Tintin","στρουμφακια":"Smurfs"}
ANY_COMIC={"κομικς","κομικ","comics","ελληνικα κομικς","greek comics"}
def search_text(text,lang):
    """Search terms for a query; empty when the language filter alone is enough."""
    plain="".join(c for c in unicodedata.normalize("NFD",text.casefold()) if not unicodedata.combining(c)).replace("ς","σ")
    plain=" ".join(plain.split())
    names={k.replace("ς","σ"):v for k,v in ALIASES.items()}
    if plain in {k.replace("ς","σ") for k in ANY_COMIC}:
        return "" if lang else "comics"
    return f"({text}) OR ({names[plain]})" if plain in names else text
def query_archive(q,lang,page):
    global LAST
    # Search within comics and graphic novels, not the entire book catalogue.
    safe=re.sub(r'[^\w\s\-]'," ",q,flags=re.UNICODE).strip()
    if not safe:raise ValueError("empty query")
    search='('+ ' OR '.join(['subject:comics','subject:"graphic novels"','subject:manga','subject:manhwa','subject:manhua','subject:"comic books"'])+')'
    terms=search_text(safe,lang)
    if terms:search+=' AND ('+terms+')'
    if lang:search+=" AND language:"+lang
    k=(search,page)
    with LOCK:
        now=monotonic()
        if k in CACHE and now-CACHE[k][0]<900:
            CACHE.move_to_end(k);return CACHE[k][1]
        if now-LAST<1.1:raise RuntimeError("rate")
        LAST=now
    response=requests.get("https://openlibrary.org/search.json",params={"q":search,"fields":FIELDS,"page":page,"limit":24},headers={"User-Agent":"ComicVaultMuseum/1.0 (public bibliography; low-volume lookup)"},timeout=(4,9))
    response.raise_for_status()
    payload=response.json()
    rows=[r for doc in payload.get("docs",[]) if (r:=transform(doc)) and r["title"]]
    result={"total":int(payload.get("numFound",0)),"page":page,"limit":24,"results":rows,"source":"Open Library","record_type":"work"}
    with LOCK:
        CACHE[k]=(monotonic(),result)
        while len(CACHE)>128:CACHE.popitem(last=False)
    return result
ASIA_TYPES={"manga","manhwa","manhua"}
ASIA_LAST=0.0
def asia_transform(doc):
    mid=doc.get("mal_id")
    if type(mid) is not int or mid<=0 or str(doc.get("type","")).lower() not in ASIA_TYPES:return None
    if doc.get("explicit_genres"):return None
    img=((doc.get("images") or {}).get("jpg") or {}).get("image_url","")
    if not isinstance(img,str) or not img.startswith("https://cdn.myanimelist.net/"):img=""
    authors=doc.get("authors") or []
    return {"id":mid,"title":str(doc.get("title",""))[:300],"original_title":str(doc.get("title_japanese") or "")[:300],"authors":[str(a.get("name",""))[:120] for a in authors[:8] if isinstance(a,dict)],"type":doc.get("type"),"volumes":doc.get("volumes"),"chapters":doc.get("chapters"),"status":doc.get("status"),"year":(((doc.get("published") or {}).get("prop") or {}).get("from") or {}).get("year"),"image":img,"source":"https://myanimelist.net/manga/"+str(mid)}
def query_asia(q,kind,page):
    global ASIA_LAST
    k=("jikan",q,kind,page)
    with LOCK:
        now=monotonic()
        if k in CACHE and now-CACHE[k][0]<900:
            CACHE.move_to_end(k);return CACHE[k][1]
        if now-ASIA_LAST<1.1:raise RuntimeError("rate")
        ASIA_LAST=now
    params={"type":kind,"page":page,"limit":24,"sfw":"true"}
    if q:params["q"]=q
    else:params.update(order_by="members",sort="desc")
    r=requests.get("https://api.jikan.moe/v4/manga",params=params,timeout=(4,9))
    if r.status_code==429:raise RuntimeError("rate")
    r.raise_for_status()
    payload=r.json()
    rows=[row for doc in payload.get("data",[]) if (row:=asia_transform(doc)) and row["title"]]
    pagination=payload.get("pagination",{})
    result={"total":int((pagination.get("items") or {}).get("total",0)),"page":page,"limit":24,"results":rows,"source":"MyAnimeList via Jikan","record_type":"series","has_next":bool(pagination.get("has_next_page"))}
    with LOCK:
        CACHE[k]=(monotonic(),result)
        while len(CACHE)>128:CACHE.popitem(last=False)
    return result
# A bounded last-known-good cache keeps previously visited searches usable
# during upstream outages. Never misrepresent cached data as live results.
LAST_GOOD = OrderedDict()
LAST_GOOD_TTL = 86400

def resilient_lookup(provider, args, lookup):
    cache_key = (provider, *args)
    try:
        result = lookup(*args)
    except (RuntimeError, requests.RequestException, ValueError, TypeError, AttributeError):
        with LOCK:
            cached = LAST_GOOD.get(cache_key)
            if cached and monotonic() - cached[0] <= LAST_GOOD_TTL:
                LAST_GOOD.move_to_end(cache_key)
                return {**cached[1], "stale": True, "cache_age_seconds": int(monotonic() - cached[0])}
        try:
            stored=global_database.load_search(provider,args)
            if stored is not None:
                return stored
        except Exception:
            logging.getLogger(__name__).warning("Persistent public archive cache unavailable")
        raise
    with LOCK:
        LAST_GOOD[cache_key] = (monotonic(), result)
        LAST_GOOD.move_to_end(cache_key)
        while len(LAST_GOOD) > 256:
            LAST_GOOD.popitem(last=False)
    try:
        global_database.store_search(provider,args,result)
    except Exception:
        logging.getLogger(__name__).warning("Persistent public archive cache write unavailable")
    return {**result, "stale": False}

def edition_transform(doc):
    if not isinstance(doc,dict):return None
    key=doc.get("key","")
    if not isinstance(key,str) or not re.fullmatch(r"/books/OL\d+M",key):return None
    def strings(name):
        values=doc.get(name,[])
        return [v[:200] for v in values[:20] if isinstance(v,str)] if isinstance(values,list) else []
    covers=doc.get("covers") or []
    cover_ids=list(dict.fromkeys(v for v in covers if type(v) is int and v>0))[:12] if isinstance(covers,list) else []
    cover=cover_ids[0] if cover_ids else None
    langs=doc.get("languages") or []
    return {"id":key,"title":str(doc.get("title") or "")[:300],"publish_date":str(doc.get("publish_date") or "")[:120],
            "publishers":strings("publishers"),"places":strings("publish_places"),"isbn":strings("isbn_13")+strings("isbn_10"),
            "languages":[v["key"].split("/")[-1] for v in langs[:12] if isinstance(v,dict) and isinstance(v.get("key"),str)] if isinstance(langs,list) else [],
            "format":str(doc.get("physical_format") or "")[:120],"edition_name":str(doc.get("edition_name") or "")[:200],
            "pages":doc.get("number_of_pages") if type(doc.get("number_of_pages")) is int else None,
            "image":f"https://covers.openlibrary.org/b/id/{cover}-M.jpg?default=false" if cover else "",
            "cover_images":[f"https://covers.openlibrary.org/b/id/{v}-M.jpg?default=false" for v in cover_ids],
            "source":"https://openlibrary.org"+key}

def query_editions(work,page):
    global LAST
    if not re.fullmatch(r"OL\d{1,15}W",work) or not 1<=page<=100:raise ValueError("invalid work")
    k=("editions-v2",work,page)
    with LOCK:
        now=monotonic()
        if k in CACHE and now-CACHE[k][0]<900:
            CACHE.move_to_end(k);return CACHE[k][1]
        if now-LAST<1.1:raise RuntimeError("rate")
        LAST=now
    response=requests.get("https://openlibrary.org/works/"+work+"/editions.json",params={"limit":24,"offset":(page-1)*24},
        headers={"User-Agent":"ComicVaultMuseum/1.0 (public bibliography; low-volume lookup)"},timeout=(4,9))
    response.raise_for_status()
    payload=response.json()
    rows=[row for doc in payload.get("entries",[]) if (row:=edition_transform(doc)) and row["title"]]
    result={"results":rows,"page":page,"limit":24,"total":int(payload.get("size",len(rows))),"source":"Open Library","record_type":"edition"}
    with LOCK:
        CACHE[k]=(monotonic(),result)
        while len(CACHE)>128:CACHE.popitem(last=False)
    return result

def install_world_archive(app):
    @app.get("/museum/world-archive")
    def world_archive():return render_template("world_archive.html")
    @app.get("/api/world-archive")
    def world_archive_api():
        q=request.args.get("q","").strip();lang=request.args.get("lang","")
        try:page=int(request.args.get("page","1"))
        except ValueError:page=0
        if not 2<=len(q)<=120 or lang not in LANGUAGES or not 1<=page<=100:
            return jsonify({"error":"invalid_query"}),400
        try:return jsonify(resilient_lookup('books',(q,lang,page),query_archive))
        except RuntimeError:return jsonify({"error":"rate_limited"}),429
        except (requests.RequestException,ValueError,TypeError):return jsonify({"error":"source_unavailable"}),503

    @app.get("/api/world-archive/editions/<work>")
    def world_editions_api(work):
        try:page=int(request.args.get("page","1"))
        except ValueError:page=0
        if not re.fullmatch(r"OL\d{1,15}W",work) or not 1<=page<=100:
            return jsonify({"error":"invalid_query"}),400
        try:return jsonify(resilient_lookup("editions",(work,page),query_editions))
        except RuntimeError:return jsonify({"error":"rate_limited"}),429
        except (requests.RequestException,ValueError,TypeError,AttributeError):return jsonify({"error":"source_unavailable"}),503

    @app.get("/api/asia-archive")
    def asia_archive_api():
        q=request.args.get("q","").strip();kind=request.args.get("type","manga")
        try:page=int(request.args.get("page","1"))
        except ValueError:page=0
        if len(q)>120 or (q and len(q)<2) or kind not in ASIA_TYPES or not 1<=page<=100:
            return jsonify({"error":"invalid_query"}),400
        try:return jsonify(resilient_lookup('asia',(q,kind,page),query_asia))
        except RuntimeError:return jsonify({"error":"rate_limited"}),429
        except (requests.RequestException,ValueError,TypeError,AttributeError):return jsonify({"error":"source_unavailable"}),503
