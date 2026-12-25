"""Optional password protection for the private vault. Public museum never requires login."""
import os,hmac,time
from flask import request,session,redirect,url_for,render_template,abort
from functools import wraps
from translations import t
def install_vault_access(app):
    password=os.getenv("COMIC_VAULT_PASSWORD","")
    secret=os.getenv("COMIC_VAULT_SESSION_SECRET","")
    configured=bool(password and secret)
    if configured:
        app.secret_key=secret
        app.config.update(SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SECURE=True,SESSION_COOKIE_SAMESITE="Lax")
    @app.before_request
    def guard_vault():
        if not configured:return None
        if request.endpoint in {"dashboard","missing","rare","category","cover_quality"} and session.get("comic_vault_authenticated") is not True:
            return redirect(url_for("vault_login"))
    @app.route("/vault-login",methods=["GET","POST"])
    def vault_login():
        if not configured:return redirect("/vault")
        error=None
        if request.method=="POST":
            # Never log submitted credentials.
            if not hmac.compare_digest(request.form.get("password","").encode(),password.encode()):
                time.sleep(1)
                error=t("Λανθασμένος κωδικός.")
            else:
                session.clear()
                session["comic_vault_authenticated"]=True
                return redirect("/vault")
        return render_template("vault_login.html",error=error)
    @app.post("/vault-logout")
    def vault_logout():
        if configured:session.clear()
        return redirect("/")
