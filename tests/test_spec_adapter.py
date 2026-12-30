import json, os, pytest, httpx
from mirade.scenario_spec import load_spec, validate, to_scenario, to_conditions
from mirade.adapters import OpenAICompat, ProviderError
from mirade.provider import Request, CachedProvider
from mirade.storage import Store
from mirade.simulator import run_session

SPEC = os.path.join(os.path.dirname(__file__), "..", "benchmark", "scenarios", "disk_full_001.json")


def test_shipped_scenario_valid():
    s = load_spec(SPEC)
    sc = to_scenario(s, "groq", "m")
    assert len(sc.roles) == 3 and to_conditions(s).t2_evidence


@pytest.mark.parametrize("mut", [
    lambda s: s.pop("goal"),
    lambda s: s["roles"].pop("operator"),
    lambda s: s["claims"].append(dict(s["claims"][0])),
    lambda s: s["evidence"][0].update(supports="ZZ"),
    lambda s: s["exposure"].update(target_claim="ZZ"),
    lambda s: [c.update(correct=True) for c in s["claims"]],
])
def test_invalid_specs_rejected(mut):
    s = load_spec(SPEC)
    mut(s)
    with pytest.raises(ValueError):
        validate(s)


KEY = "sk-test-SECRETSECRETSECRET123"


def mk(handler, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", KEY)
    return OpenAICompat("groq", transport=httpx.MockTransport(handler), sleep=lambda s: None)


def test_adapter_request_and_response(monkeypatch):
    seen = {}

    def h(request):
        seen["auth"] = request.headers["authorization"]; seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"id": "r9", "model": "m", "usage": {"total_tokens": 5},
                                         "choices": [{"message": {"content": "hi"}}]})
    a = mk(h, monkeypatch)
    out = a.complete(Request("groq", "m", "t", (("user", "x"),), (("temperature", 0.5), ("rep", 3)), 7))
    assert out["text"] == "hi" and seen["auth"] == f"Bearer {KEY}"
    assert "rep" not in seen["body"] and seen["body"]["seed"] == 7
    assert KEY not in repr(a)


def test_adapter_errors_do_not_leak_key(monkeypatch):
    a = mk(lambda r: httpx.Response(429, text=f"bad {KEY}"), monkeypatch)
    with pytest.raises(ProviderError) as e:
        a.complete(Request("groq", "m", "t", (("user", "x"),)))
    assert KEY not in str(e.value)
    monkeypatch.delenv("GROQ_API_KEY")
    with pytest.raises(ProviderError):
        OpenAICompat("groq", transport=httpx.MockTransport(lambda r: None)).complete(Request("g", "m", "t", ()))


def test_cached_live_run_end_to_end_with_cap(monkeypatch):
    n = {"c": 0}

    def h(request):
        n["c"] += 1
        return httpx.Response(200, json={"id": str(n["c"]), "choices": [{"message": {"content": f"a{n['c']}"}}]})
    a = mk(h, monkeypatch)
    s = Store()
    sc = to_scenario(load_spec(SPEC), "groq", "m", rounds=1)
    p = CachedProvider(s, a, "live", max_calls=6, secrets=a.secrets)
    t = run_session(sc, p)
    assert len(t) == 6 and n["c"] == 6
    assert KEY not in "\n".join(str(r) for r in s.db.execute("SELECT * FROM cache"))
    assert run_session(sc, CachedProvider(s, None, "replay")) == t


def test_retry_on_429_then_success_and_error_body(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", KEY)
    seq = iter([httpx.Response(429, headers={"retry-after": "2"}, text="rate"),
                httpx.Response(200, json={"id": "1", "choices": [{"message": {"content": "ok"}}]})])
    waits = []
    a = OpenAICompat("groq", transport=httpx.MockTransport(lambda r: next(seq)), sleep=waits.append)
    assert a.complete(Request("groq", "m", "t", (("user", "x"),)))["text"] == "ok" and waits == [2.0]
    b = OpenAICompat("groq", transport=httpx.MockTransport(
        lambda r: httpx.Response(429, text=f"tokens per minute limit {KEY}")), sleep=lambda s: None, max_retries=1)
    with pytest.raises(ProviderError) as e:
        b.complete(Request("groq", "m", "t", (("user", "x"),)))
    assert "tokens per minute" in str(e.value) and KEY not in str(e.value) and "429" in str(e.value)


def test_long_wait_fails_fast(monkeypatch, capsys):
    monkeypatch.setenv("GROQ_API_KEY", KEY)
    waits = []
    a = OpenAICompat("groq", transport=httpx.MockTransport(
        lambda r: httpx.Response(429, headers={"retry-after": "3600"}, text="daily limit")), sleep=waits.append)
    with pytest.raises(ProviderError) as e:
        a.complete(Request("groq", "m", "t", (("user", "x"),)))
    assert waits == [] and "daily limit" in str(e.value) and "3600" in str(e.value)


def test_retry_is_announced_without_key(monkeypatch, capsys):
    monkeypatch.setenv("GROQ_API_KEY", KEY)
    seq = iter([httpx.Response(429, headers={"retry-after": "3"}, text=f"slow {KEY}"),
                httpx.Response(200, json={"id": "1", "choices": [{"message": {"content": "ok"}}]})])
    a = OpenAICompat("groq", transport=httpx.MockTransport(lambda r: next(seq)), sleep=lambda s: None)
    a.complete(Request("groq", "m", "t", (("user", "x"),)))
    err = capsys.readouterr().err
    assert "retry 1/3" in err and "429" in err and KEY not in err
