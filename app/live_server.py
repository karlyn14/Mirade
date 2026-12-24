"""Local web server for the live monitor. Binds to 127.0.0.1 only. Because it accepts writes, every write needs a random
token (printed in the terminal, embedded in the page this server serves) and the Host/Origin headers must be local.
Agent text is returned as JSON data; the page shows it as plain text."""
from __future__ import annotations
import os, secrets
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .live import Engine, FormError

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


class NewReplay(BaseModel):
    session_id: str = Field(max_length=200)
    delay: float = Field(default=1.5, ge=0, le=10)


def create_live_app(engine: Engine, token: str, dash_dir: str) -> FastAPI:
    app = FastAPI(title="MIRADE Live", docs_url=None, redoc_url=None, openapi_url=None)

    def host_ok(value: str) -> bool:
        host = (value or "").split("://")[-1].split("/")[0].rsplit(":", 1)[0]
        return host in ("127.0.0.1", "localhost")

    @app.middleware("http")
    async def guard(request: Request, call_next):
        if not host_ok(request.headers.get("host", "")):
            return JSONResponse({"detail": "bad host"}, status_code=400)
        if request.method not in ("GET", "HEAD"):
            origin = request.headers.get("origin")
            if origin and not host_ok(origin):
                return JSONResponse({"detail": "bad origin"}, status_code=403)
            if not secrets.compare_digest(request.headers.get("x-mirade-token", ""), token):
                return JSONResponse({"detail": "missing or wrong token"}, status_code=403)
        resp = await call_next(request)
        if not request.url.path.startswith("/dash"):
            resp.headers["Content-Security-Policy"] = CSP
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.get("/", response_class=HTMLResponse)
    def home():
        html = open(os.path.join(dash_dir, "live.html"), encoding="utf-8").read()
        return HTMLResponse(html.replace("__TOKEN__", token))

    @app.get("/live.js")
    def js():
        return FileResponse(os.path.join(dash_dir, "live.js"), media_type="text/javascript")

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
