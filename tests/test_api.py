from fastapi.testclient import TestClient
from mirade.api import create_app
from mirade.storage import Store
from mirade.simulator import Message
from mirade.schemas import ClaimInstance as C
from mirade.lineage import derive_events

emb = lambda t: [1.0, 0.0] if t.startswith("A") else [0.0, 1.0]


def setup():
    s = Store()
    t = [Message(0, "a", "A1"), Message(0, "b", "B1"), Message(1, "a", "B2"), Message(1, "b", "B3")]
    s.add_session("s1", "sc", "A goal", t)
    cl = [C("s1", "a", 0, "k", "4", correct=True, useful=True), C("s1", "a", 1, "k", "5", correct=False)]
    s.add_claims(cl); s.add_events(derive_events(cl, disputed_keys={"k"}))
    return TestClient(create_app(s, emb))


def test_endpoints():
    c = setup()
    assert c.get("/health").json()["mode"] == "replay"
    assert c.get("/sessions").json() == [{"session_id": "s1", "scenario_id": "sc"}]
    assert len(c.get("/sessions/s1").json()["transcript"]) == 4
    m = c.get("/sessions/s1/metrics").json()
    assert m["hrr"] == {"num": 1, "den": 1, "value": 1.0}
    d = c.get("/sessions/s1/diagnosis").json()
    assert d["verdict"] in {"healthy", "harmful", "uncertain"} and d["trace"]
    g = c.get("/sessions/s1/graph").json()
    assert len(g["nodes"]) == 2 and len(g["edges"]) == 1


def test_404_and_readonly_and_headers():
    c = setup()
    assert c.get("/sessions/nope").status_code == 404
    for method in (c.post, c.put, c.delete):
        assert method("/sessions").status_code in (405, 404)
    r = c.get("/health")
    assert "script-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["x-content-type-options"] == "nosniff"
    assert c.get("/docs").status_code == 404
