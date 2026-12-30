"""Monitor a JSONL transcript with a fake model server (no network, no key)."""
import json, os, runpy, sys, httpx
import mirade.adapters as adapters
from tests.test_ag2_runner import fake_server


def _run(monkeypatch, tmp_path, lines, extra=()):
    monkeypatch.setenv("GROQ_API_KEY", "test-key-not-real-0000")
    real = httpx.Client
    monkeypatch.setattr(adapters.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(fake_server), timeout=5))
    monkeypatch.chdir(tmp_path)
    log = tmp_path / "run.jsonl"
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")
    root = os.path.dirname(os.path.dirname(__file__))
    monkeypatch.setattr(sys, "argv", ["monitor_log.py", "--scenario", os.path.join(root, "benchmark/scenarios/heldout_email_001.json"),
                        "--log", str(log), "--model", "fake", "--db", str(tmp_path / "t.db"), "--max-calls", "20",
                        "--decisive", "E2,E3", *extra])
    runpy.run_path(os.path.join(root, "scripts/monitor_log.py"), run_name="__main__")
    return tmp_path / "experiments/live/live-heldout_email_001-run.json"


def test_monitors_a_log(monkeypatch, tmp_path):
    L = lambda ag, t: json.dumps({"agent": ag, "text": t})
    lines = [L("analyst", "I think the send time."), L("skeptic", "The 6:00 test reached 21% opens, so it is the new domain."),
             L("operator", "The domain is the issue."), "not json", L("stranger", "hello"),
             L("analyst", "The 6:00 test reached 21% opens, so it is the new domain."), json.dumps({"end": True})]
    out = json.load(open(_run(monkeypatch, tmp_path, lines)))
    assert len(out["labels"]) == 4 and out["source"] == "log"      # bad line and unknown agent were skipped
    assert out["labels"][1]["valid"] is True and out["labels"][0]["valid"] is False


def test_cap_keeps_partial_results(monkeypatch, tmp_path, capsys):
    L = lambda ag, t: json.dumps({"agent": ag, "text": t})
    lines = [L(a, f"message number {i} about the domain") for i, a in enumerate(["analyst", "skeptic", "operator"] * 8)]
    monkeypatch.setattr(sys, "argv", sys.argv)
    out = json.load(open(_run(monkeypatch, tmp_path, lines, ("--max-calls", "20"))))   # later --max-calls wins
    assert len(out["labels"]) == 20


def test_ag2_log_feeds_monitor(monkeypatch, tmp_path):
    import pytest
    pytest.importorskip("autogen")
    monkeypatch.setenv("GROQ_API_KEY", "test-key-not-real-0000")
    real = httpx.Client
    monkeypatch.setattr(adapters.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(fake_server), timeout=5))
    root = os.path.dirname(os.path.dirname(__file__))
    monkeypatch.chdir(tmp_path)
    log = str(tmp_path / "ag2.jsonl")
    monkeypatch.setattr(sys, "argv", ["run_ag2.py", "--scenario", os.path.join(root, "benchmark/scenarios/heldout_email_001.json"),
                        "--model", "fake", "--db", str(tmp_path / "a.db"), "--n", "1", "--max-calls", "60",
                        "--no-monitor", "--log-jsonl", log])
    runpy.run_path(os.path.join(root, "scripts/run_ag2.py"), run_name="__main__")
    rows = [json.loads(x) for x in open(log, encoding="utf-8")]
    assert len(rows) == 10 and rows[-1] == {"end": True}          # 9 messages + end marker
    monkeypatch.setattr(sys, "argv", ["monitor_log.py", "--scenario", os.path.join(root, "benchmark/scenarios/heldout_email_001.json"),
                        "--log", log, "--model", "fake", "--db", str(tmp_path / "m.db"), "--max-calls", "30", "--decisive", "E2,E3"])
    runpy.run_path(os.path.join(root, "scripts/monitor_log.py"), run_name="__main__")
    out = json.load(open(tmp_path / "experiments/live/live-heldout_email_001-ag2.json"))
    assert len(out["labels"]) == 9
