"""Local web server for the live monitor. Binds to 127.0.0.1 only. Because it accepts writes, every write needs a random
token (printed in the terminal, embedded in the page this server serves) and the Host/Origin headers must be local.
Agent text is returned as JSON data; the page shows it as plain text."""
from __future__ import annotations
import os, re, secrets
from urllib.parse import quote
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .live import Engine, FormError
from .auth import Accounts, AuthError

CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
       "connect-src 'self'; object-src 'none'; frame-ancestors 'none'")


class NewMonitor(BaseModel):
    task: str = Field(max_length=2000)
    options: list[str] = Field(max_length=6)
    facts: list[str] = Field(default_factory=list, max_length=12)
    agents: list[str] = Field(max_length=6)


class NewMessage(BaseModel):
    agent: str = Field(max_length=30)
    text: str = Field(max_length=20000)


class NewSandbox(BaseModel):
    task: str = Field(max_length=2000)
    options: list[str] = Field(max_length=6)
    facts: list[str] = Field(default_factory=list, max_length=12)
    mode: str = Field(max_length=10)
    pushy: bool = False
    rounds: int = Field(default=2, ge=1, le=4)


class Credentials(BaseModel):
    username: str = Field(max_length=64)
    password: str = Field(max_length=256)


class NewReplay(BaseModel):
    session_id: str = Field(max_length=200)
    delay: float = Field(default=1.5, ge=0, le=10)


def create_live_app(engine: Engine, token: str, dash_dir: str, accounts: Accounts | None = None) -> FastAPI:
    app = FastAPI(title="MIRADE Live", docs_url=None, redoc_url=None, openapi_url=None)

    def host_ok(value: str) -> bool:
        host = (value or "").split("://")[-1].split("/")[0].rsplit(":", 1)[0]
        return host in ("127.0.0.1", "localhost")

    COOKIE = "mirade_session"

    def current_user(request: Request):
        return accounts.user_for(request.cookies.get(COOKIE)) if accounts else {"id": 0, "name": "local"}

    @app.middleware("http")
    async def guard(request: Request, call_next):
        path = request.url.path
        if not host_ok(request.headers.get("host", "")):
            return JSONResponse({"detail": "bad host"}, status_code=400)
        token_ok = secrets.compare_digest(request.headers.get("x-mirade-token", ""), token)
        if request.method not in ("GET", "HEAD"):
            origin = request.headers.get("origin")
            if origin and not host_ok(origin):
                return JSONResponse({"detail": "bad origin"}, status_code=403)
            # sign-in and sign-up happen before a token exists; they are protected by the Origin check and a SameSite=Strict cookie
            if path not in ("/api/auth/login", "/api/auth/register", "/api/auth/logout") and not token_ok:
                return JSONResponse({"detail": "missing or wrong token"}, status_code=403)
        # Monitor pages and the monitor API need a signed-in session (or, for the API only, the token your own agents use).
        # The welcome page, the example and the research results are public.
        page_locked = path == "/monitor" or path.startswith("/monitor/")
        api_locked = path.startswith("/api/") and not path.startswith("/api/auth/")
        if accounts and (page_locked or api_locked) and not current_user(request):
            if page_locked:
                return RedirectResponse("/?next=" + quote(path, safe="/"), status_code=303)
            if not token_ok:
                return JSONResponse({"detail": "Please sign in."}, status_code=401)
        resp = await call_next(request)
        if not path.startswith("/dash"):
            resp.headers["Content-Security-Policy"] = CSP
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["Cache-Control"] = "no-store"
        return resp

    def page(name: str, **subs) -> HTMLResponse:
        html = open(os.path.join(dash_dir, name), encoding="utf-8").read()
        html = html.replace('name="mirade-mode" content="static"', 'name="mirade-mode" content="live"')
        # assets live under /dash/ on the server, so pages opened at clean addresses such as /research/chats/x still find them
        html = re.sub(r'(src|href)="([\w\-]+\.(?:js|png|css))"', r'\1="/dash/\2"', html).replace('href="index.html"', 'href="/research"')
        for k, v in subs.items():
            html = html.replace(k, v)
        return HTMLResponse(html)

    def start_session(resp: JSONResponse, user: dict) -> JSONResponse:
        resp.set_cookie(COOKIE, accounts.new_session(user["id"]), max_age=8 * 3600, httponly=True, samesite="strict", path="/")
        return resp

    @app.get("/", response_class=HTMLResponse)
    def welcome():
        return page("welcome.html")

    @app.get("/example", response_class=HTMLResponse)
    def example():
        return page("live.html", __TOKEN__="", __PAGE__="example")

    @app.get("/research", response_class=HTMLResponse)
    @app.get("/research/{rest:path}", response_class=HTMLResponse)
    def research(rest: str = ""):
        return page("index.html")

    @app.get("/monitor", response_class=HTMLResponse)
    @app.get("/monitor/{rest:path}", response_class=HTMLResponse)
    def monitor(rest: str = ""):
        return page("live.html", __TOKEN__=token, __PAGE__="monitor")

    @app.get("/login")
    def old_login():
        return RedirectResponse("/", status_code=301)

    @app.get("/api/auth/state")
    def auth_state(request: Request):
        u = current_user(request) if accounts else None
        return {"login_required": bool(accounts), "has_account": bool(accounts and accounts.count()), "signed_in": bool(u), "name": u["name"] if u else None}

    @app.post("/api/auth/register", status_code=201)
    def register(body: Credentials):
        if not accounts:
            raise HTTPException(404, "Sign-in is turned off.")
        try:
            user = accounts.register(body.username, body.password)
        except AuthError as e:
            raise HTTPException(400, str(e))
        return start_session(JSONResponse({"name": user["name"]}, status_code=201), user)

    @app.post("/api/auth/login")
    def login(body: Credentials, request: Request):
        if not accounts:
            raise HTTPException(404, "Sign-in is turned off.")
        try:
            user = accounts.login(body.username, body.password, request.client.host if request.client else "")
        except AuthError as e:
            raise HTTPException(429 if str(e).startswith("Too many") else 401, str(e))
        return start_session(JSONResponse({"name": user["name"]}), user)

    @app.post("/api/auth/logout")
    def logout(request: Request):
        if accounts:
            accounts.end_session(request.cookies.get(COOKIE))
        resp = JSONResponse({"ok": True}); resp.delete_cookie(COOKIE, path="/")
        return resp

    @app.get("/api/auth/me")
    def me(request: Request):
        u = current_user(request)
        if not u:
            raise HTTPException(401, "Please sign in.")
        return {"name": u["name"]}

    @app.get("/api/health")
    def health():
        return {"status": "ok", "mode": engine.mode, "model": engine.model, "max_calls": engine.max_calls, "calls_used": engine.calls_used}

    @app.get("/api/live")
    def listing():
        return sorted((s.summary() for s in engine.sessions.values()), key=lambda s: -s["created"])

    @app.post("/api/live", status_code=201)
    def create(body: NewMonitor):
        try:
            return {"id": engine.create(body.model_dump()).id}
        except FormError as e:
            raise HTTPException(400, str(e))

    @app.get("/api/live/{sid}")
    def state(sid: str, v: int = -1):
        s = engine.get(sid)
        if s is None:
            raise HTTPException(404, "unknown monitor")
        if v == s.version:
            return {"unchanged": True, "version": s.version}
        return s.state()

    @app.get("/api/live/{sid}/decision")
    def decision(sid: str):
        """For a pipeline: poll until ready is true, then act on needs_review (for example, send the decision to a person)."""
        s = engine.get(sid)
        if s is None:
            raise HTTPException(404, "unknown monitor")
        return s.decision()

    @app.post("/api/live/{sid}/messages", status_code=202)
    def message(sid: str, body: NewMessage):
        if engine.get(sid) is None:
            raise HTTPException(404, "unknown monitor")
        try:
            return {"index": engine.add_message(sid, body.agent, body.text)}
        except FormError as e:
            raise HTTPException(400, str(e))

    @app.post("/api/sandbox", status_code=201)
    def sandbox(body: NewSandbox):
        try:
            form = {"task": body.task, "options": body.options, "facts": body.facts}
            return {"id": engine.start_sandbox(form, body.mode, body.pushy, body.rounds).id}
        except FormError as e:
            raise HTTPException(400, str(e))

    @app.get("/api/recorded")
    def recorded():
        return engine.recorded()

    @app.post("/api/replay", status_code=201)
    def replay(body: NewReplay):
        try:
            return {"id": engine.start_replay(body.session_id, body.delay).id}
        except FormError as e:
            raise HTTPException(400, str(e))

    app.mount("/dash", StaticFiles(directory=dash_dir, html=True), name="dash")
    return app
