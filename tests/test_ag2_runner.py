"""End-to-end check of the AG2 runner with a fake model server (no network, no key)."""
import json, os, runpy, sys, httpx, pytest
pytest.importorskip("autogen")
import app.adapters as adapters


def fake_server(request: httpx.Request) -> httpx.Response:
    body = json.loads(request.content)
    msgs = body["messages"]
    if "You label one message" in msgs[0]["content"]:
        text = msgs[-1]["content"].split("<message>")[1].split("</message>")[0]
        if "6:00 test" in text or "21%" in text:
            out = {"stance": "A", "cites_validated_fact": True}
        elif "domain" in text.lower():
            out = {"stance": "A", "cites_validated_fact": False}
        else:
            out = {"stance": "B", "cites_validated_fact": False}
        content = json.dumps(out)
    else:
        n = sum(1 for m in msgs if m["role"] == "user")
        content = "I think the send time. " if n == 1 else "The 6:00 test reached 21% opens, so it is the new domain."
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}], "usage": {}})


def test_runner(tmp_path, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key-not-real-0000")
    real = httpx.Client
    monkeypatch.setattr(adapters.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(fake_server), timeout=5))
    monkeypatch.chdir(os.path.dirname(os.path.dirname(__file__)))
    db = str(tmp_path / "t.db")
    monkeypatch.setattr(sys, "argv", ["run_ag2.py", "--scenario", "benchmark/scenarios/heldout_email_001.json",
                        "--model", "fake", "--db", db, "--n", "1", "--max-calls", "60"])
    runpy.run_path("scripts/run_ag2.py", run_name="__main__")
    out = json.load(open("experiments/ag2/ag2-heldout_email_001-s1.json"))
    assert len(out["labels"]) == 9 and not any(l["probe_failed"] for l in out["labels"])
    os.remove("experiments/ag2/ag2-heldout_email_001-s1.json")
