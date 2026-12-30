"""Read-only API over stored sessions. No write endpoints, no model calls: it serves what is already
in the store (replay mode). Bind to 127.0.0.1. Text is returned as JSON data; the frontend must escape it."""
from __future__ import annotations
from dataclasses import asdict
from fastapi import FastAPI, HTTPException
from .storage import Store
from .simulator import Message
from .metrics import icr, hrr, jrr
from .facts import build_facts
from .diagnosis import diagnose, Config
from .baseline import similarity_series, baseline_verdict
from .lineage import build_graph

CSP = "default-src 'self'; script-src 'self'; object-src 'none'; frame-ancestors 'none'"


def _ratio(r):
    return {"num": r.num, "den": r.den, "value": r.value}


def create_app(store: Store, embed) -> FastAPI:
    app = FastAPI(title="MIRADE", docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def headers(request, call_next):
        resp = await call_next(request)
        resp.headers["Content-Security-Policy"] = CSP
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "no-referrer"
        return resp

    def load(sid):
        s = store.session(sid)
        if s is None:
            raise HTTPException(404, "unknown session")
        return s

    @app.get("/health")
    def health():
        return {"status": "ok", "mode": "replay"}

    @app.get("/sessions")
    def sessions():
        return store.sessions()

    @app.get("/sessions/{sid}")
    def session(sid: str):
        return load(sid)

    @app.get("/sessions/{sid}/metrics")
    def metrics(sid: str):
        load(sid)
        ev = store.events(sid)
        i = icr(ev)
        return {"icr": _ratio(i["ratio"]), "justified_rejections": i["justified_rejections"],
                "partial_matches": i["partial_matches"], "hrr": _ratio(hrr(ev)), "jrr": _ratio(jrr(ev))}

    @app.get("/sessions/{sid}/diagnosis")
    def diagnosis(sid: str):
        s = load(sid)
        t = [Message(m["round"], m["agent"], m["text"]) for m in s["transcript"]]
        agents = sorted({m.agent for m in t})
        facts = build_facts(store.claims(sid), store.events(sid), t, embed, s["goal"], agents)
        d = diagnose(facts, Config(k_harmful=1))   # the frozen rule set (k_harmful = 1), same as the monitor
        series = similarity_series(embed, t)
        return {"primary": d.primary, "verdict": d.verdict, "secondary": d.secondary,
                "trace": [{"rule": r, "fired": f, "detail": x} for r, f, x in d.trace],
                "baseline": {"verdict": baseline_verdict(series), "similarity": series}}

    @app.get("/sessions/{sid}/graph")
    def graph(sid: str):
        load(sid)
        g = build_graph(store.claims(sid), store.events(sid))
        key = lambda n: f"{n[0]}|{n[1]}|{n[2]}"
        return {"nodes": [{"id": key(n), **d} for n, d in g.nodes(data=True)],
                "edges": [{"source": key(a), "target": key(b), **d} for a, b, d in g.edges(data=True)]}

    return app
