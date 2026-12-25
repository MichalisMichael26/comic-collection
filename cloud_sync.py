"""Private, explicitly paired device sync. No cloud database means local-only."""
import os,re,hashlib,hmac
from flask import request,jsonify
# Every series of the collection; static/cloud-sync.js lists the same ones.
SCOPE="asterix|lucky-luke|rantanplan|idefix|arkas|iznogoud|sherlock-holmes|zelda|dc-comics|marvel|marvel-graphic-novel|greek-newsstand".split("|")
TOKEN=re.compile(r"^[A-Za-z0-9_-]{43}$")
KEY=re.compile("^("+"|".join(SCOPE)+r")-(?:[1-9][0-9]{0,5}|SPECIAL)$")
# Room for several thousand books, most without notes. One collection is a single jsonb value.
MAX_ENTRIES=10_000
MAX_BYTES=4_000_000
MAX_COLLECTIONS=200  # Anyone can create a key, so keep the shared disk safe.
def valid_collection(value):
    if not isinstance(value,dict) or len(value)>MAX_ENTRIES:return False
    return all(isinstance(k,str) and KEY.fullmatch(k) and isinstance(v,dict) and len(v)<=30 for k,v in value.items())
def install_sync(app):
    def enabled():return bool(os.getenv("COMIC_DATABASE_URL"))
    def db():
        import psycopg
        return psycopg.connect(os.environ["COMIC_DATABASE_URL"],connect_timeout=8)
    def token():
        auth=request.headers.get("Authorization","")
        raw=auth[7:] if auth.startswith("Bearer ") else ""
        return hashlib.sha256(raw.encode()).hexdigest() if TOKEN.fullmatch(raw) else None
    def response(data,status=200):
        r=jsonify(data);r.status_code=status;r.headers["Cache-Control"]="no-store";return r
    @app.get("/api/sync/status")
    def sync_status():return response({"configured":enabled(),"scope":sorted(SCOPE)})
    @app.route("/api/sync/v1",methods=["GET","POST","PUT"])
    def sync_data():
        if not enabled():return response({"error":"database_not_configured"},503)
        digest=token()
        if not digest:return response({"error":"unauthorized"},401)
        if request.method!="GET":
            if not request.is_json or not request.content_length or request.content_length>MAX_BYTES:return response({"error":"invalid_size"},400)
            payload=request.get_json(silent=True)
            if not isinstance(payload,dict) or not valid_collection(payload.get("collection")):return response({"error":"invalid_collection"},400)
        try:
            from psycopg.types.json import Jsonb
            with db() as conn:
                with conn.cursor() as cur:
                    cur.execute("CREATE TABLE IF NOT EXISTS comic_private_sync (token_hash text PRIMARY KEY, version bigint NOT NULL, collection jsonb NOT NULL)")
                    if request.method=="POST":
                        cur.execute("SELECT count(*) FROM comic_private_sync")
                        if cur.fetchone()[0]>=MAX_COLLECTIONS:return response({"error":"full"},507)
                        cur.execute("INSERT INTO comic_private_sync(token_hash,version,collection) VALUES (%s,1,%s) ON CONFLICT DO NOTHING RETURNING version,collection",(digest,Jsonb(payload["collection"])))
                    elif request.method=="PUT":
                        v=payload.get("version")
                        if type(v) is not int or v<1:return response({"error":"invalid_version"},400)
                        cur.execute("UPDATE comic_private_sync SET collection=%s,version=version+1 WHERE token_hash=%s AND version=%s RETURNING version,collection",(Jsonb(payload["collection"]),digest,v))
                    else:
                        # A device that already holds this version does not download everything again.
                        known=request.args.get("known",0,type=int)
                        cur.execute("SELECT version,CASE WHEN version=%s THEN NULL ELSE collection END FROM comic_private_sync WHERE token_hash=%s",(known,digest))
                    row=cur.fetchone()
                    if row and row[1] is None:return response({"version":row[0],"unchanged":True})
                    if row:return response({"version":row[0],"collection":row[1]})
                    if request.method!="GET":
                        cur.execute("SELECT version,collection FROM comic_private_sync WHERE token_hash=%s",(digest,));row=cur.fetchone()
                        if row:return response({"error":"conflict","version":row[0],"collection":row[1]},409)
                    return response({"error":"not_found"},404)
        except Exception:
            app.logger.exception("Comic sync database operation failed")
            return response({"error":"database_unavailable"},503)
