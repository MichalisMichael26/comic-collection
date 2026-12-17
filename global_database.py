"""Optional PostgreSQL archive for ComicVerse; never accesses private collections."""
import os
import json
import hashlib
from datetime import datetime, timezone

def configured():
    return bool(os.getenv("COMIC_DATABASE_URL"))

def connect():
    import psycopg
    return psycopg.connect(os.environ["COMIC_DATABASE_URL"],connect_timeout=3,
                           options="-c statement_timeout=3000 -c lock_timeout=1500")

def init_schema(cur):
    cur.execute("""CREATE TABLE IF NOT EXISTS comic_public_catalog (
        record_id text PRIMARY KEY, series text NOT NULL, title text NOT NULL,
        record jsonb NOT NULL, updated_at timestamptz NOT NULL DEFAULT now())""")
    cur.execute("""CREATE TABLE IF NOT EXISTS comic_archive_cache (
        cache_id text PRIMARY KEY, provider text NOT NULL, payload jsonb NOT NULL,
        fetched_at timestamptz NOT NULL DEFAULT now())""")

def public_rows(rows):
    allowed=("series","series_name","number","title","image","cover_status","isbn","source","new")
    return [{k:r[k] for k in allowed if k in r} for r in rows]

def sync_catalog(rows):
    """Snapshot public metadata only; bundled catalogue remains the source of truth."""
    if not configured():
        return False
    from psycopg.types.json import Jsonb
    records=[(r["series"]+"/"+str(r["number"]),r["series"],r["title"],Jsonb(r))
             for r in public_rows(rows)]
    with connect() as conn:
        with conn.cursor() as cur:
            init_schema(cur)
            cur.executemany("""INSERT INTO comic_public_catalog(record_id,series,title,record)
                VALUES (%s,%s,%s,%s) ON CONFLICT(record_id) DO UPDATE SET
                series=excluded.series,title=excluded.title,record=excluded.record,updated_at=now()
                WHERE comic_public_catalog.record IS DISTINCT FROM excluded.record""",records)
    return True

def cache_key(provider,args):
    return hashlib.sha256(json.dumps([provider,*args],ensure_ascii=False,separators=(",",":")).encode()).hexdigest()

def store_search(provider,args,result):
    """Store bibliographic search snapshots, not downloaded images or personal data."""
    if not configured() or provider not in {"books","editions"}:
        return False
    from psycopg.types.json import Jsonb
    with connect() as conn:
        with conn.cursor() as cur:
            init_schema(cur)
            cur.execute("DELETE FROM comic_archive_cache WHERE fetched_at < now() - interval '24 hours'")
            cur.execute("""INSERT INTO comic_archive_cache(cache_id,provider,payload)
                VALUES (%s,%s,%s) ON CONFLICT(cache_id) DO UPDATE SET
                payload=excluded.payload,fetched_at=now()""",(cache_key(provider,args),provider,Jsonb(result)))
            cur.execute("""DELETE FROM comic_archive_cache WHERE cache_id IN
                (SELECT cache_id FROM comic_archive_cache ORDER BY fetched_at DESC OFFSET 1024)""")
    return True

def load_search(provider,args):
    if not configured() or provider not in {"books","editions"}:
        return None
    with connect() as conn:
        with conn.cursor() as cur:
            init_schema(cur)
            cur.execute("""SELECT payload,EXTRACT(EPOCH FROM (now()-fetched_at))
                FROM comic_archive_cache WHERE cache_id=%s AND provider=%s
                AND fetched_at >= now() - interval '24 hours'""",(cache_key(provider,args),provider))
            row=cur.fetchone()
    if not row:
        return None
    return {**row[0],"stale":True,"cache_age_seconds":max(0,int(row[1]))}

def database_status():
    if not configured():
        return {"configured":False,"connected":False}
    with connect() as conn:
        with conn.cursor() as cur:
            init_schema(cur)
            cur.execute("SELECT count(*) FROM comic_public_catalog")
            records=cur.fetchone()[0]
            cur.execute("SELECT count(*) FROM comic_archive_cache WHERE fetched_at >= now()-interval '24 hours'")
            searches=cur.fetchone()[0]
    return {"configured":True,"connected":True,"public_records":records,"cached_searches":searches}

if __name__=="__main__":
    from app import app,museum_catalog
    if not configured():
        raise SystemExit("COMIC_DATABASE_URL is not configured; no database was modified.")
    with app.test_request_context():
        sync_catalog(museum_catalog())
    print(json.dumps(database_status()))
