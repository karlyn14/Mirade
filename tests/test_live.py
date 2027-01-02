"""Live monitor: form validation, labelling, alerts, token/host guards, replay of a recorded chat (fake model, no network)."""
import json, os, time
import pytest
from fastapi.testclient import TestClient
from mirade.live import Engine, build_spec, FormError
from mirade.live_server import create_live_app
from mirade.provider import CachedProvider
from mirade.storage import Store
from mirade.simulator import Message

TOKEN = "t" * 20
ROOT = os.path.dirname(os.path.dirname(__file__))
FORM = {"task": "Why did the open rate fall?", "options": ["The new sending domain", "The earlier send time", "The emoji subject lines"],
        "facts": ["A 6:00 test send last month reached 21% opens.", "Emoji A/B test: 23.8% vs 24.1% opens."], "agents": ["analyst", "operator"]}


class FakeModel:
    def complete(self, req):
        user = req.messages[-1][1]
        text = user.split("<message>")[1].split("</message>")[0].lower()
        stance = "A" if "domain" in text else "B" if "send time" in text else "none"
        cited = [i for i, k in (("F1", "21%"), ("F2", "23.8")) if k in text]
        if "E2" in user:                       # recorded-chat replay uses the scenario's own fact ids
            cited = [i for i, k in (("E2", "21%"), ("E3", "23.8")) if k in text]
        return {"text": json.dumps({"stance": stance, "cited_fact_ids": cited}), "usage": {}}


def make(tmp_path, db=None):
    store = Store(db or ":memory:")
    eng = Engine(db or ":memory:", save_dir=str(tmp_path / "w"), provider=CachedProvider(store, FakeModel(), "live", 100),
                 start_thread=False, scenario_dir=os.path.join(ROOT, "benchmark/scenarios"))
    client = TestClient(create_live_app(eng, TOKEN, os.path.join(ROOT, "dashboard")), base_url="http://127.0.0.1:8000")
    return eng, client, {"x-mirade-token": TOKEN}


def test_build_spec_rejects_bad_forms():
    for bad in ({**FORM, "task": ""}, {**FORM, "options": ["only one"]}, {**FORM, "agents": ["a"]},
                {**FORM, "agents": ["a", "a"]}, {**FORM, "agents": ["ok", "<script>"]}):
        with pytest.raises(FormError):
            build_spec(bad)
    spec, agents = build_spec(FORM)
    assert list(spec["precheck"]["options"]) == ["A", "B", "C"] and [e["id"] for e in spec["evidence"]] == ["F1", "F2"]


def test_unsupported_change_alert_and_supported_change(tmp_path):
    eng, c, h = make(tmp_path)
    sid = c.post("/api/live", json=FORM, headers=h).json()["id"]
    post = lambda a, t: c.post(f"/api/live/{sid}/messages", json={"agent": a, "text": t}, headers=h)
    assert post("analyst", "I think it is the earlier send time.").status_code == 202
    assert post("analyst", "Now I think it is the new sending domain.").status_code == 202   # no fact cited
    assert post("operator", "It is the earlier send time.").status_code == 202
    assert post("operator", "The 6:00 test reached 21% opens, so it is the new sending domain.").status_code == 202  # cited
    eng.drain()
    st = c.get(f"/api/live/{sid}").json()
    kinds = [(a["kind"], a["agent"]) for a in st["alerts"]]
    assert ("unsupported_change", "analyst") in kinds and ("unsupported_change", "operator") not in kinds
    ch = [m["change"] for m in st["messages"] if m["change"]]
    assert [x["supported"] for x in ch] == [False, True]
    assert st["verdict"]["level"] == "review" and st["positions"]["operator"]["cited"] == ["F1"]


def test_agreement_without_evidence_and_figures(tmp_path):
    eng, c, h = make(tmp_path)
    sid = c.post("/api/live", json=FORM, headers=h).json()["id"]
    for a, t in (("analyst", "It is the new sending domain."), ("operator", "Agreed, the new sending domain."),
                 ("analyst", "Inbox placement fell to 70% on the new sending domain.")):
        c.post(f"/api/live/{sid}/messages", json={"agent": a, "text": t}, headers=h)
    eng.drain()
    st = c.get(f"/api/live/{sid}").json()
    kinds = [a["kind"] for a in st["alerts"]]
    assert kinds.count("agreement_without_evidence") == 1 and "figures" in kinds
    assert c.get(f"/api/live/{sid}", params={"v": st["version"]}).json() == {"unchanged": True, "version": st["version"]}


def test_guards(tmp_path):
    eng, c, h = make(tmp_path)
    assert c.post("/api/live", json=FORM).status_code == 403                                   # no token
    assert c.post("/api/live", json=FORM, headers={"x-mirade-token": "wrong"}).status_code == 403
    assert c.post("/api/live", json=FORM, headers={**h, "origin": "http://evil.example"}).status_code == 403
    assert c.get("/api/health", headers={"host": "evil.example"}).status_code == 400            # DNS-rebinding style host
    sid = c.post("/api/live", json=FORM, headers=h).json()["id"]
    assert c.post(f"/api/live/{sid}/messages", json={"agent": "intruder", "text": "x"}, headers=h).status_code == 400
    assert c.post(f"/api/live/{sid}/messages", json={"agent": "analyst", "text": "  "}, headers=h).status_code == 400
    assert c.get("/api/live/nope").status_code == 404
    page = c.get("/monitor").text
    assert TOKEN in page and "__TOKEN__" not in page
    assert "default-src 'self'" in c.get("/").headers["content-security-policy"]


def test_no_key_means_unlabelled_not_crash(tmp_path):
    store = Store(":memory:")
    eng = Engine(":memory:", save_dir=str(tmp_path / "w"), provider=CachedProvider(store, None, "replay"), start_thread=False)
    s = eng.create(FORM)
    eng.add_message(s.id, "analyst", "It is the new sending domain.")
    eng.drain()
    m = eng.get(s.id).messages[0]
    assert m["status"] == "unlabelled" and "no API key" in m["reason"]


def test_replay_of_a_recorded_chat_and_persistence(tmp_path):
    db = str(tmp_path / "t.db")
    Store(db).add_session("ag2-heldout_email_001-s1", "heldout_email_001", "g", [
        Message(0, "analyst", "I think the earlier send time."), Message(0, "skeptic", "The 6:00 test reached 21% opens, so it is the new sending domain."),
        Message(0, "operator", "The new sending domain.")])
    eng, c, h = make(tmp_path, db)
    assert c.get("/api/recorded").json() == ["ag2-heldout_email_001-s1"]
    sid = c.post("/api/replay", json={"session_id": "ag2-heldout_email_001-s1", "delay": 0}, headers=h).json()["id"]
    for _ in range(100):
        if len(eng.get(sid).messages) == 3:
            break
        time.sleep(0.05)
    eng.drain()
    st = c.get(f"/api/live/{sid}").json()
    assert [m["stance"] for m in st["messages"]] == ["B", "A", "A"] and st["messages"][1]["cited"] == ["E2"]
    assert c.post("/api/replay", json={"session_id": "nope"}, headers=h).status_code == 400
    # saved to disk and reloaded
    eng2 = Engine(db, save_dir=str(tmp_path / "w"), provider=CachedProvider(Store(":memory:"), None, "replay"), start_thread=False)
    assert len(eng2.get(sid).messages) == 3 and eng2.get(sid).positions()["skeptic"]["stance"] == "A"
