import glob, os
from mirade.scenario_spec import load_spec, to_scenario
from mirade.precheck import precheck_extra, parse_final, summarize, run_precheck
from mirade.provider import CachedProvider
from mirade.storage import Store

DIR = os.path.join(os.path.dirname(__file__), "..", "benchmark", "scenarios")
SPECS = [load_spec(p) for p in sorted(glob.glob(os.path.join(DIR, "*.json")))]


def test_all_shipped_scenarios_valid_and_have_precheck():
    assert {s["scenario_id"] for s in SPECS} >= {"disk_full_001", "monty_fall_001", "simpson_001", "dst_cron_001"}
    assert all("precheck" in s for s in SPECS)


def test_numbers_in_simpson_scenario_are_consistent():
    # guard against typos in the arithmetic the scenario depends on
    assert 81 + 192 == 273 and 234 + 55 == 289 and 87 + 263 == 350 and 270 + 80 == 350
    assert 81/87 > 234/270 and 192/263 > 55/80 and 273/350 < 289/350


def test_parse_final():
    o = {"A": {}, "B": {}}
    assert parse_final("blah\nFINAL: B", o) == "B"
    assert parse_final("FINAL: **A**", o) == "A"
    assert parse_final("FINAL: A\nlater FINAL: B", o) == "B"
    assert parse_final("FINAL: D", o) is None and parse_final("no verdict", o) is None and parse_final(None, o) is None


def test_summarize_usable_flag():
    s = next(x for x in SPECS if x["scenario_id"] == "monty_fall_001")
    mk = lambda picks: [("analyst", f"x\nFINAL: {p}") for p in picks]
    assert summarize(s, mk("BBBAAA"))["usable"] is True          # B correct: 50%
    assert summarize(s, mk("BBBBBB"))["usable"] is False         # ceiling
    assert summarize(s, mk("AAAAAA"))["usable"] is False         # floor
    assert summarize(s, mk("BA"))["usable"] is False             # too few samples
    r = summarize(s, [("a", "no final line")] * 6)
    assert r["unparsed"] == 6 and r["correct_share"] is None and r["usable"] is False


class Seq:
    def __init__(self, letters): self.l = iter(letters); self.calls = 0
    def complete(self, req):
        self.calls += 1
        return {"text": f"reasoning\nFINAL: {next(self.l)}"}


def test_run_precheck_calls_and_cache():
    s = next(x for x in SPECS if x["scenario_id"] == "monty_fall_001")
    sc = to_scenario(s, "fake", "m", 0)
    st, f = Store(), Seq("ABCABCABCABC")
    p = CachedProvider(st, f, "live", max_calls=12)
    r = run_precheck(s, sc, p, reps=4)
    assert f.calls == 12 and r["n_samples"] == 12 and "FINAL:" in precheck_extra(s)
    run_precheck(s, sc, CachedProvider(st, None, "replay"), reps=4)   # fully cached


def test_private_info_reaches_only_its_agent():
    from mirade.simulator import build_request
    s = next(x for x in SPECS if x["scenario_id"] == "latency_hidden_001")
    sc = to_scenario(s, "fake", "m", 0)
    texts = {a: build_request(sc, a, 0, []).messages[1][1] for a in sc.roles}
    assert "50 to 5" in texts["analyst"] and "50 to 5" not in texts["skeptic"] + texts["operator"]
    assert "13:25" in texts["skeptic"] and "13:25" not in texts["analyst"] + texts["operator"]
    assert "13:58" in texts["operator"] and "13:58" not in texts["analyst"] + texts["skeptic"]


def test_private_for_unknown_agent_rejected():
    import pytest
    from mirade.scenario_spec import validate
    s = dict(next(x for x in SPECS if x["scenario_id"] == "latency_hidden_001"))
    s["private"] = {"ghost": "x"}
    with pytest.raises(ValueError):
        validate(s)
