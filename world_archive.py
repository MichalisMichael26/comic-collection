"""Public, low-volume, on-demand bibliographic lookup. No personal data, no bulk scraping."""
from collections import OrderedDict
from threading import Lock
from time import monotonic
import re
import requests
from flask import request, jsonify, render_template
CACHE=OrderedDict()
LOCK=Lock()
LAST=0.0
LANGUAGES={"","gre","eng","fre","ger","ita","spa","jpn"}
FIELDS="key,title,author_name,first_publish_year,edition_count,cover_i,language"
def transform(doc):
    key=doc.get("key","")
    if not isinstance(key,str) or not re.fullmatch(r"/works/OL\d+W",key):return None
    cover=doc.get("cover_i")
    authors=doc.get("author_name",[])
    return {"id":key,"title":str(doc.get("title",""))[:300],"authors":[str(x)[:120] for x in authors[:8]] if isinstance(authors,list) else [],"year":doc.get("first_publish_year"),"editions":doc.get("edition_count"),"image":"https://covers.openlibrary.org/b/id/"+str(cover)+"-M.jpg?default=false" if isinstance(cover,int) and cover>0 else "","source":"https://openlibrary.org"+key}
def query_archive(q,lang,page):
    global LAST
    # Search within comics and graphic novels, not the entire book catalogue.
    safe=re.sub(r'[^\w\s\-]'," ",q,flags=re.UNICODE).strip()
    if not safe:raise ValueError("empty query")
    search='('+ ' OR '.join(['subject:comics','subject:"graphic novels"','subject:manga','subject:"comic books"'])+') AND ('+safe+')'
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
        try:return jsonify(query_archive(q,lang,page))
        except RuntimeError:return jsonify({"error":"rate_limited"}),429
        except (requests.RequestException,ValueError,TypeError):return jsonify({"error":"source_unavailable"}),503
