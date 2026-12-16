"""Anonymous, moderated catalogue corrections; no personal collection access."""
import os
import re
import hashlib
from flask import request, jsonify, render_template, session, abort
from uuid import uuid4

KINDS={"cover","title","edition","missing","other"}

def validate_report(data):
    if not isinstance(data,dict):
        return None
    fields={}
    for name,limit in (("title",300),("series",120),("number",40),("kind",20),("details",1200),("source",500)):
        value=data.get(name,"")
        if not isinstance(value,str) or len(value)>limit:
            return None
        fields[name]=value.strip()
    if not fields["title"] or fields["kind"] not in KINDS or len(fields["details"])<10:
        return None
    if fields["source"] and not re.fullmatch(r"https?://[^\s]+",fields["source"]):
        return None
    return fields

def install_catalog_feedback(app):
    def configured():
        return bool(os.getenv("COMIC_DATABASE_URL"))
    @app.get("/report")
    def catalog_report():
        return render_template("catalog_report.html", configured=configured(),
                               title=request.args.get("title","")[:300],
                               series=request.args.get("series","")[:120],
                               number=request.args.get("number","")[:40])
    @app.post("/api/catalog-feedback")
    def catalog_feedback_submit():
        if not configured():
            return jsonify(error="not_configured"),503
        if not request.is_json or not request.content_length or request.content_length>10000:
            return jsonify(error="invalid_report"),400
        fields=validate_report(request.get_json(silent=True))
        if fields is None:
            return jsonify(error="invalid_report"),400
        try:
            import psycopg
            from psycopg.types.json import Jsonb
            digest=hashlib.sha256(repr(sorted(fields.items())).encode()).hexdigest()
            with psycopg.connect(os.environ["COMIC_DATABASE_URL"],connect_timeout=8) as conn:
                with conn.cursor() as cur:
                    cur.execute("CREATE TABLE IF NOT EXISTS comic_catalog_feedback (id text PRIMARY KEY, digest text UNIQUE NOT NULL, created_at timestamptz NOT NULL DEFAULT now(), report jsonb NOT NULL)")
                    cur.execute("SELECT pg_advisory_xact_lock(17482131)")
                    cur.execute("SELECT id FROM comic_catalog_feedback WHERE digest=%s",(digest,))
                    existing=cur.fetchone()
                    if existing:
                        return jsonify(id=existing[0],duplicate=True),200
                    cur.execute("SELECT count(*) FROM comic_catalog_feedback WHERE created_at > now() - interval '1 hour'")
                    if cur.fetchone()[0]>=60:
                        return jsonify(error="rate_limited"),429
                    ident=uuid4().hex
                    cur.execute("INSERT INTO comic_catalog_feedback(id,digest,report) VALUES (%s,%s,%s)",(ident,digest,Jsonb(fields)))
            return jsonify(id=ident),201
        except Exception:
            app.logger.exception("Catalogue feedback database error")
            return jsonify(error="database_unavailable"),503
    @app.get("/api/catalog-feedback/review")
    def catalog_feedback_review():
        if not (os.getenv("COMIC_VAULT_PASSWORD") and os.getenv("COMIC_VAULT_SESSION_SECRET") and session.get("comic_vault_authenticated") is True):
            abort(403)
        if not configured():
            return jsonify(error="not_configured"),503
        try:
            import psycopg
            with psycopg.connect(os.environ["COMIC_DATABASE_URL"],connect_timeout=8) as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT to_regclass('comic_catalog_feedback')")
                    if cur.fetchone()[0] is None:
                        return jsonify(reports=[])
                    cur.execute("SELECT id,created_at,report FROM comic_catalog_feedback ORDER BY created_at DESC LIMIT 200")
                    rows=[{"id":r[0],"created_at":r[1].isoformat(),"report":r[2]} for r in cur.fetchall()]
            response=jsonify(reports=rows)
            response.headers["Cache-Control"]="no-store"
            return response
        except Exception:
            app.logger.exception("Catalogue feedback review failed")
            return jsonify(error="database_unavailable"),503
