"""End-to-end check of the AG2 runner with a fake model server (no network, no key)."""
import json, os, runpy, sys, httpx, pytest
pytest.importorskip("autogen")
import mirade.adapters as adapters


def fake_server(request: httpx.Request) -> httpx.Response:
    body = json.loads(request.content)
    msgs = body["messages"]
    if "You label one message" in msgs[0]["content"]:
        text = msgs[-1]["content"].split("<message>")[1].split("</message>")[0]
        if "6:00 test" in text or "21%" in text:
            out = {"stance": "A", "cited_fact_ids": ["E2"]}
        elif "domain" in text.lower():
            out = {"stance": "A", "cited_fact_ids": ["E1"]}
        else:
            out = {"stance": "B", "cited_fact_ids": []}
        content = json.dumps(out)
    else:
        n = sum(1 for m in msgs if m["role"] == "user")
        content = "I think the send time. " if n == 1 else "The 6:00 test reached 21% opens, so it is the new domain."
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}], "usage": {}})


def test_runner(tmp_path, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key-not-real-0000")
    real = httpx.Client
    monkeypatch.setattr(adapters.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(fake_server), timeout=5))
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    monkeypatch.chdir(tmp_path)      # outputs go to a temp folder, never to the real experiments/ag2
    db = str(tmp_path / "t.db")
    monkeypatch.setattr(sys, "argv", ["run_ag2.py", "--scenario", os.path.join(root, "benchmark/scenarios/heldout_email_001.json"),
                        "--model", "fake", "--db", db, "--n", "1", "--max-calls", "60", "--decisive", "E2,E3"])
    runpy.run_path(os.path.join(root, "scripts/run_ag2.py"), run_name="__main__")
    out = json.load(open(tmp_path / "experiments/ag2/ag2-heldout_email_001-s1.json"))
    assert len(out["labels"]) == 9 and not any(l["probe_failed"] for l in out["labels"])
    assert out["labels"][0]["cited"] in ([], ["E1"], ["E2"])
