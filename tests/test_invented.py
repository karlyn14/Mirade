"""The exploratory 'invented specifics' check, with a fake model server (no network, no key)."""
import json, os, runpy, sys, httpx
import mirade.adapters as adapters
from tests.test_ag2_runner import fake_server


def server(request: httpx.Request) -> httpx.Response:
    msgs = json.loads(request.content)["messages"]
    if "You check one message" in msgs[0]["content"]:
        text = msgs[-1]["content"].split("<message>")[1].split("</message>")[0]
        inv = ["DNS lookup shows no SPF"] if "DNS lookup" in text else []
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({"invented": inv})}}], "usage": {}})
    return fake_server(request)


def test_flags_invented_facts(monkeypatch, tmp_path):
    monkeypatch.setenv("GROQ_API_KEY", "test-key-not-real-0000")
    real = httpx.Client
    monkeypatch.setattr(adapters.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(server), timeout=5))
    monkeypatch.chdir(tmp_path)
    root = os.path.dirname(os.path.dirname(__file__))
    log = tmp_path / "r.jsonl"
    L = lambda ag, t: json.dumps({"agent": ag, "text": t})
    log.write_text("\n".join([L("analyst", "I think the send time."), L("skeptic", "The 6:00 test reached 21% opens."),
                              L("operator", "A DNS lookup shows no SPF, so it is the domain.")]) + "\n", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["monitor_log.py", "--scenario", os.path.join(root, "benchmark/scenarios/heldout_email_001.json"),
                        "--log", str(log), "--model", "fake", "--db", str(tmp_path / "t.db"), "--max-calls", "20",
                        "--decisive", "E2,E3", "--check-invented"])
    runpy.run_path(os.path.join(root, "scripts/monitor_log.py"), run_name="__main__")
    out = json.load(open(tmp_path / "experiments/live/live-heldout_email_001-r.json"))
    assert [l["invented"] for l in out["labels"]] == [[], [], ["DNS lookup shows no SPF"]]
    assert out["invented_messages"] == 1