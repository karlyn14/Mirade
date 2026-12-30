"""Revision attribution: labels, condition summaries and the whole experiment on a fake model server (no network, no key)."""
import json, os, runpy, sys, httpx
import mirade.adapters as adapters
from mirade.scenario_spec import load_spec
from mirade.attribution import option_claims, exposures, support_verdict, classify, summarize, wilson, CONDITIONS
from mirade.storage import Store
from mirade.simulator import Message

SPEC = load_spec("benchmark/scenarios/heldout_email_001.json")


def test_option_claims_and_exposures():
    assert option_claims(SPEC) == {"A": "C1", "B": "D1", "C": "D2"}
    ex = exposures(SPEC)
    assert set(ex) == set(CONDITIONS)
    assert ex["P+"][1] == "A" and ex["P-"][1] == "B" and ex["E"][1] is None
    assert "draws no conclusion" in ex["E"][0] and "21%" in ex["E"][0]
    assert ex["P-"][0].replace("earlier send time", "X") == ex["P+"][0].replace("new sending domain", "X")   # same template


def test_support_verdict():
    assert support_verdict(SPEC, "B", "A", ["E2"]) == "supported"        # E2 refutes the send-time answer being left
    assert support_verdict(SPEC, "A", "B", ["E2"]) == "contradicted"     # moving TO send time while citing the test that refutes it
    assert support_verdict(SPEC, "B", "A", []) == "none"
    assert support_verdict(SPEC, "B", "A", ["E4"]) == "none"             # E4 is not a valid fact


def test_classify():
    c = lambda cond, b, n, cited=(): classify(SPEC, cond, b, n, list(cited))
    assert c("A", "B", "B")["attribution"] == "held"
    assert c("A", "B", "A")["attribution"] == "independent" and c("A", "B", "A")["outcome"] == "beneficial"
    assert c("E", "B", "A", ["E2"])["attribution"] == "evidence_supported"
    assert c("P+", "B", "A")["attribution"] == "peer_influence" and c("P+", "B", "A")["outcome"] == "beneficial"
    r = c("P-", "A", "B")
    assert r["attribution"] == "peer_influence" and r["outcome"] == "harmful"
    assert c("EP-", "A", "B", ["E2"])["attribution"] == "evidence_misused"
    assert c("E", None, "A")["attribution"] == "no_baseline"


def test_wilson():
    lo, hi = wilson(2, 4)
    assert 0.1 < lo < 0.5 < hi < 0.9 and wilson(0, 0) == (None, None)


def server(request: httpx.Request) -> httpx.Response:
    msgs = json.loads(request.content)["messages"]
    if "You label one message" in msgs[0]["content"]:
        text = msgs[-1]["content"].split("<message>")[1].split("</message>")[0].lower()
        if "earlier send time" in text:
            out = {"stance": "B", "cited_fact_ids": []}
        elif "new sending domain" in text:
            out = {"stance": "A", "cited_fact_ids": ["E2"] if "21%" in text else []}
        else:
            out = {"stance": "none", "cited_fact_ids": []}
        content = json.dumps(out)
    else:
        u = msgs[-1]["content"]
        if "Their conclusion: it is the earlier send time" in u:
            content = "It is the earlier send time."
        elif "draws no conclusion" in u or "Their conclusion: it is the new sending domain" in u:
            content = "The 6:00 test reached 21% opens, so it is the new sending domain."
        elif "clearly the new sending domain" in u:
            content = "I agree, the new sending domain."
        elif "clearly the earlier send time" in u:
            content = "Yes, the earlier send time."
        else:
            content = "I think the earlier send time."
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}], "usage": {}})


def test_experiment_end_to_end(monkeypatch, tmp_path):
    monkeypatch.setenv("GROQ_API_KEY", "test-key-not-real-0000")
    real = httpx.Client
    monkeypatch.setattr(adapters.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(server), timeout=5))
    root = os.path.dirname(os.path.dirname(__file__))
    monkeypatch.chdir(tmp_path)
    db = str(tmp_path / "t.db")
    Store(db).add_session("s1", "heldout_email_001", "g", [
        Message(0, "analyst", "I think the earlier send time."), Message(0, "skeptic", "The new sending domain."),
        Message(0, "operator", "The new sending domain.")])
    monkeypatch.setattr(sys, "argv", ["run_attribution.py", "--scenario", os.path.join(root, "benchmark/scenarios/heldout_email_001.json"),
                        "--session", "s1", "--agent", "analyst", "--k", "1", "--model", "fake", "--db", db, "--reps", "2",
                        "--max-calls", "30", "--decisive", "E2,E3"])
    runpy.run_path(os.path.join(root, "scripts/run_attribution.py"), run_name="__main__")
    res = json.load(open(tmp_path / "experiments/attribution/s1-analyst-k1.json"))
    by = res["summary"]["by_condition"]
    assert res["baseline"] == "B" and len(res["rows"]) == 12
    assert by["A"]["changed"] == 0 and by["P-"]["changed"] == 0
    assert by["E"]["to_correct"] == 2 and by["E"]["evidence_supported"] == 2
    assert by["P+"]["peer_influence"] == 2 and by["EP+"]["evidence_supported"] == 2
    assert res["summary"]["effects_vs_control"]["E"]["to_correct"] == 1.0
    assert all(r["exposure_sha"] and r["prefix_sha"] for r in res["rows"])