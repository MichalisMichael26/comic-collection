"""Our own copy of what each source last listed: it only grows, a failed read never erases it.

Nothing here counts as a check: the report still says when a source could not be read.
"""
import json
from pathlib import Path
FILE=Path(__file__).parent/"release_listing.json"
def load():
    """The saved copy. A damaged file raises, so that it is never replaced by an empty one."""
    try:data=json.loads(FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:return {"sources":{},"items":[]}
    if not isinstance(data,dict) or not isinstance(data.get("sources"),dict) or not isinstance(data.get("items"),list):raise ValueError("saved listing is damaged")
    return data
def record(data,source,series,products,when):
    """Add one complete, successful read: products are (number or None, url, title)."""
    state=data["sources"].setdefault(source,{}).setdefault(series,{"first_read":when})
    state["last_read"]=when
    items={(i["source"],i["series"],i["url"]):i for i in data["items"]}
    for n,url,title in products:
        item=items.get((source,series,url))
        if item is None:
            item={"series":series,"number":n,"title":title,"url":url,"source":source,"first_seen":when,"last_seen":when}
            data["items"].append(item);items[(source,series,url)]=item
        else:item.update(number=n,title=title or item["title"],last_seen=when)
def remembered(data,source,series):
    """What the last good read of one source knew, for the report of a failed one."""
    state=data["sources"].get(source,{}).get(series)
    if not state:return None
    items=[i for i in data["items"] if (i["source"],i["series"])==(source,series)]
    return {"last_read":state["last_read"],"products":len(items),"highest":max((i["number"] or 0 for i in items),default=0)}
def arrivals(data,source,series):
    """Items that appeared after the first read of this source."""
    first=data["sources"].get(source,{}).get(series,{}).get("first_read")
    return [i for i in data["items"] if (i["source"],i["series"])==(source,series) and i["first_seen"]!=first]
def save(data):
    data["items"].sort(key=lambda i:(i["series"],i["source"],i["number"] or 0,i["url"]))
    part=FILE.with_suffix(".tmp")
    part.write_text(json.dumps(data,ensure_ascii=False,indent=1)+"\n",encoding="utf-8");part.replace(FILE)
