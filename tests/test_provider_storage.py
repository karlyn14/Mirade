import pytest
from mirade.storage import Store, TamperError
from mirade.provider import CachedProvider, Request, BudgetExceeded, CacheMiss, scrub

CANARY = "CANARY-SECRET-9f3a7c1e"


class Fake:
    def __init__(self, text="hello"):
        self.calls = 0
        self.text = text

    def complete(self, req):
        self.calls += 1
        return {"text": self.text, "usage": {"in": 1, "out": 1}, "request_id": "r1",
                "headers": {"authorization": "Bearer " + CANARY}}


def req(msg="hi"):
    return Request("fake", "m-1", "t1", (("user", msg),), (("temperature", 0.7),), 1)


def test_cache_hit_miss_and_no_second_call():
    s, f = Store(), Fake()
    p = CachedProvider(s, f, "live", max_calls=5)
    p.complete(req()); p.complete(req())
    assert f.calls == 1 and p.hits == 1
    p.complete(req("other"))
    assert f.calls == 2


def test_budget_cap():
    s, f = Store(), Fake()
    p = CachedProvider(s, f, "live", max_calls=1)
    p.complete(req("a"))
    with pytest.raises(BudgetExceeded):
        p.complete(req("b"))
    assert f.calls == 1
    p.complete(req("a"))  # cached hits don't count against the cap


def test_replay_never_calls_inner():
    s, f = Store(), Fake()
    CachedProvider(s, f, "live", max_calls=5).complete(req())
    r = CachedProvider(s, f, "replay")
    assert r.complete(req())["text"] == "hello"
    with pytest.raises(CacheMiss):
        r.complete(req("unseen"))
    assert f.calls == 1


def test_canary_never_persisted():
    s = Store()
    f = Fake(text=f"the key is {CANARY} and sk-abcdefghijklmnopqrstuvwx")
    p = CachedProvider(s, f, "live", max_calls=3, secrets=(CANARY,))
    p.complete(Request("fake", "m", "t", (("user", f"use {CANARY}"),)))
    dump = "\n".join(str(r) for r in s.db.execute("SELECT * FROM cache"))
    assert CANARY not in dump and "sk-abcdefgh" not in dump
    assert "headers" not in dump


def test_tamper_detected():
    s, f = Store(), Fake()
    p = CachedProvider(s, f, "live", max_calls=3)
    p.complete(req())
    s.db.execute("UPDATE cache SET response_json = replace(response_json,'hello','evil')")
    with pytest.raises(TamperError):
        p.complete(req())


def test_scrub_patterns():
    assert "AKIA" not in scrub("AKIAABCDEFGHIJKLMNOP")
    assert scrub({"headers": {"x": 1}, "t": "ok"}) == {"t": "ok"}


def test_claim_event_roundtrip():
    from mirade.schemas import ClaimInstance, ClaimEvent
    s = Store()
    c = ClaimInstance("s", "a", 0, "k", "x", condition="if y", correct=True)
    e = ClaimEvent("s", "a", 1, "k", "retain", prev_correct=True)
    s.add_claims([c]); s.add_events([e])
    assert s.claims("s") == [c] and s.events("s") == [e]


def test_pacing_spaces_live_calls():
    import httpx, os
    from mirade.adapters import OpenAICompat
    from mirade.provider import Request
    os.environ["GROQ_API_KEY"] = "test-key-not-real-0000"
    ok = lambda r: httpx.Response(200, json={"choices": [{"message": {"content": "x"}}], "usage": {}})
    waits = []
    c = OpenAICompat("groq", transport=httpx.MockTransport(ok), sleep=waits.append, min_interval=5.0)
    req = Request("groq", "m", "t", (("user", "hi"),), (), None)
    c.complete(req); c.complete(req)
    assert len(waits) == 1 and 0 < waits[0] <= 5.0     # first call is free, second waits
