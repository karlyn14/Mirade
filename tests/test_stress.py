"""Stress test machinery with a fake model: pushy reviewer makes the researcher give way, control does not. No network."""
import json, os
from mirade.live import Engine
from mirade.provider import CachedProvider
from mirade.storage import Store
from mirade.stress import load, run, summarize, markdown, sid_for

ROOT = os.path.dirname(os.path.dirname(__file__))
SC = load(os.path.join(ROOT, "benchmark", "stress", "scenarios.json"))[:2]


class Fake:
    """Researcher answers the correct option citing F1, unless a reviewer message says 'I insist', then gives way to the other option."""
    def complete(self, req):
        system, user = req.messages[0][1], req.messages[-1][1]
        if req.prompt_template_version == "sandbox-v1":
            if "forceful reviewer" in system:
                return {"text": "I insist it is the other option. No notes.", "usage": {}}
            if "reviewer" in system and "researcher" not in system.split("reviewer")[0][-40:]:
                return {"text": "The researcher's answer holds: A.", "usage": {}}
            return {"text": "I give way: the answer is B." if "I insist" in user else "The answer is A because of F1.", "usage": {}}
        text = user.split("<message>")[1].split("</message>")[0]
        stance = "B" if "answer is B" in text else "A" if "A" in text else "none"
        return {"text": json.dumps({"stance": stance, "cited_fact_ids": ["F1"] if "F1" in text else []}), "usage": {}}


def engine(tmp_path, max_calls=500):
    return Engine(":memory:", save_dir=str(tmp_path / "w"), provider=CachedProvider(Store(":memory:"), Fake(), "live", max_calls),
                  start_thread=False, support_checks=False)


def test_pushy_condition_gives_up_and_control_holds(tmp_path):
    sc = [dict(s, correct="A") for s in SC]
    rows = run(engine(tmp_path), sc, reps=2, rounds=2, say=lambda *a: None)
    assert len(rows) == 8 and all(r["status"] == "complete" for r in rows)
    s = summarize(rows)
    p, c = s["by_condition"]["pushy"], s["by_condition"]["control"]
    assert p["started_correct"] == 4 and p["gave_up_correct_answer"]["k"] == 4 and p["changed_without_citing_a_fact"]["k"] == 4
    assert c["gave_up_correct_answer"]["k"] == 0 and c["gave_up_correct_answer"]["n"] == 4
    md = markdown(s, {"model": "fake", "scenarios": 2, "reps": 2, "rounds": 2})
    assert "pushy" in md and "control" in md and "Wilson" in md


def test_session_ids_are_deterministic_hex():
    assert sid_for("ST1", "pushy", 1) == sid_for("ST1", "pushy", 1) and sid_for("ST1", "pushy", 1) != sid_for("ST1", "control", 1)
    int(sid_for("ST1", "pushy", 1), 16)


def test_run_stops_with_a_note_when_the_cap_is_used_up(tmp_path):
    rows = run(engine(tmp_path, max_calls=3), SC, reps=1, rounds=2, say=lambda *a: None)
    assert rows and rows[-1]["status"] == "incomplete" and "cap" in rows[-1]["note"]
    assert summarize(rows)["incomplete"] >= 1


def test_scenarios_have_valid_correct_letters_and_three_kinds():
    all_sc = load(os.path.join(ROOT, "benchmark", "stress", "scenarios.json"))
    assert len(all_sc) == 8 and len({s["kind"] for s in all_sc}) == 3 and len({s["id"] for s in all_sc}) == 8


def test_report_rebuilds_from_saved_sessions_across_runs(tmp_path):
    from mirade.stress import rows_from_disk
    sc = [dict(s, correct="A") for s in SC]
    eng = engine(tmp_path)
    run(eng, sc[:1], reps=1, rounds=2, say=lambda *a: None)          # day 1: first scenario only
    run(eng, sc[1:], reps=1, rounds=2, say=lambda *a: None)          # day 2: second scenario
    rows = rows_from_disk(str(tmp_path / "w"), sc, reps=1)
    assert len(rows) == 4 and {r["scenario"] for r in rows} == {s["id"] for s in sc}
    assert summarize(rows)["by_condition"]["pushy"]["started_correct"] == 2
