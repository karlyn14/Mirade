"""Live monitor + support check: flags changes whose cited facts do not back the new answer, decision endpoint, unknown citations."""
import json, os
from fastapi.testclient import TestClient
from mirade.live import Engine
from mirade.live_server import create_live_app
from mirade.provider import CachedProvider
from mirade.storage import Store

TOKEN, ROOT = "t" * 20, os.path.dirname(os.path.dirname(__file__))
FORM = {"task": "Why did the open rate fall?", "options": ["The new sending domain", "The earlier send time"],
        "facts": ["A 6:00 test send last month reached 21% opens.", "Emoji A/B test: 23.8% vs 24.1% opens."], "agents": ["ana", "bo"]}


class Fake:
    def __init__(self, verdict="supports"):
        self.verdict, self.support_calls = verdict, 0

    def complete(self, req):
        user = req.messages[-1][1]
        if req.prompt_template_version == "support-v1":
            self.support_calls += 1
            if self.verdict == "boom":
                raise RuntimeError("rate limit")
            return {"text": json.dumps({"verdict": self.verdict, "reason": "because"}), "usage": {}}
        text = user.split("<message>")[1].split("</message>")[0].lower()
        if "unlabellable" in text:
            raise RuntimeError("rate limit")
        stance = "A" if "domain" in text else "B" if "send time" in text else "none"
        cited = [i for i, k in (("F1", "21%"), ("F2", "23.8")) if k in text]
        return {"text": json.dumps({"stance": stance, "cited_fact_ids": cited}), "usage": {}}


def make(tmp_path, verdict="supports"):
    fake = Fake(verdict)
    eng = Engine(":memory:", save_dir=str(tmp_path / "w"), provider=CachedProvider(Store(":memory:"), fake, "live", 100), start_thread=False)
    c = TestClient(create_live_app(eng, TOKEN, os.path.join(ROOT, "dashboard")), base_url="http://127.0.0.1:8000")
    sid = c.post("/api/live", json=FORM, headers={"x-mirade-token": TOKEN}).json()["id"]
    return eng, c, sid, fake


def send(c, sid, agent, text):
    assert c.post(f"/api/live/{sid}/messages", json={"agent": agent, "text": text}, headers={"x-mirade-token": TOKEN}).status_code == 202


def test_change_citing_facts_that_do_not_back_it_is_flagged(tmp_path):
    eng, c, sid, fake = make(tmp_path, "doesnt_decide")
    send(c, sid, "ana", "It is the new sending domain, the 6:00 test reached 21% opens.")
    send(c, sid, "ana", "Now I think it is the earlier send time, the emoji test shows 23.8% so subject lines are fine.")
    d = c.get(f"/api/live/{sid}/decision").json()
    assert d["ready"] is False and d["pending"] >= 1           # a pipeline must wait
    eng.drain()
    d = c.get(f"/api/live/{sid}/decision").json()
    assert d["ready"] is True and d["needs_review"] is True and d["messages"] == [1] and "do not settle" in d["reasons"][0]
    st = c.get(f"/api/live/{sid}").json()
    assert st["messages"][1]["support"]["verdict"] == "doesnt_decide" and st["messages"][1]["needs_review"] is True
    assert any(a["kind"] == "support_failed" for a in st["alerts"]) and fake.support_calls == 1


def test_change_with_supporting_facts_passes(tmp_path):
    eng, c, sid, fake = make(tmp_path, "supports")
    send(c, sid, "ana", "It is the new sending domain.")
    send(c, sid, "ana", "Revised: the earlier send time, the 6:00 test reached 21% opens.")
    eng.drain()
    d = c.get(f"/api/live/{sid}/decision").json()
    assert d["ready"] and d["needs_review"] is False and d["reasons"] == []
    assert c.get(f"/api/live/{sid}").json()["messages"][1]["support"]["verdict"] == "supports"


def test_change_without_any_fact_is_flagged_without_a_second_call(tmp_path):
    eng, c, sid, fake = make(tmp_path)
    send(c, sid, "ana", "It is the new sending domain.")
    send(c, sid, "ana", "No, the earlier send time. I am sure.")
    eng.drain()
    d = c.get(f"/api/live/{sid}/decision").json()
    assert d["needs_review"] is True and d["messages"] == [1] and fake.support_calls == 0


def test_unknown_fact_reference_is_flagged(tmp_path):
    eng, c, sid, fake = make(tmp_path)
    send(c, sid, "bo", "Per F7 and F1, it is the new sending domain.")
    send(c, sid, "bo", "My F1 score on this is poor but I still say the new sending domain.")
    eng.drain()
    st = c.get(f"/api/live/{sid}").json()
    kinds = [(a["kind"], a["i"]) for a in st["alerts"]]
    assert ("unknown_citation", 0) in kinds and ("unknown_citation", 1) not in kinds
    assert st["messages"][0]["unknown_refs"] == ["F7"]


def test_unknown_decision_monitor_is_404(tmp_path):
    eng, c, sid, fake = make(tmp_path)
    assert c.get("/api/live/nope/decision").status_code == 404


def test_unlabelled_message_fails_closed(tmp_path):
    eng, c, sid, fake = make(tmp_path)
    send(c, sid, "ana", "unlabellable message about the new sending domain")
    eng.drain()
    d = c.get(f"/api/live/{sid}/decision").json()
    assert d["ready"] is True and d["needs_review"] is True and d["messages"] == [0] and d["not_checked"] == [0]
    assert "not checked" in d["reasons"][0]


def test_failed_support_check_fails_closed(tmp_path):
    eng, c, sid, fake = make(tmp_path, "boom")
    send(c, sid, "ana", "It is the new sending domain.")
    send(c, sid, "ana", "Revised: the earlier send time, the 6:00 test reached 21% opens.")
    eng.drain()
    d = c.get(f"/api/live/{sid}/decision").json()
    assert d["ready"] is True and d["needs_review"] is True and d["not_checked"] == [1]
    assert "not checked" in d["reasons"][-1]


def test_review_all_mode_sends_every_change_to_a_person(tmp_path):
    eng, c, sid, fake = make(tmp_path, "supports")
    eng.review_all_changes = True
    eng.sessions[sid].review_all = True
    send(c, sid, "ana", "It is the new sending domain.")
    send(c, sid, "ana", "Revised: the earlier send time, the 6:00 test reached 21% opens.")
    eng.drain()
    d = c.get(f"/api/live/{sid}/decision").json()
    assert d["review_all"] is True and d["needs_review"] is True and d["messages"] == [1]
    assert "Review-all mode" in d["reasons"][-1]


def test_review_all_is_automatic_for_ollama_and_off_for_groq(tmp_path):
    assert Engine(":memory:", provider_name="ollama", save_dir=str(tmp_path / "a"), start_thread=False).review_all_changes is True
    assert Engine(":memory:", provider_name="groq", save_dir=str(tmp_path / "b"), start_thread=False).review_all_changes is False
