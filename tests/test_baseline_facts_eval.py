from mirade.baseline import baseline_verdict, similarity_series
from mirade.facts import build_facts, longest_repeat_run
from mirade.simulator import Message
from mirade.diagnosis import diagnose
from mirade.evaluation import prf, macro_f1, false_alarm_rate, confusion
from mirade.schemas import ClaimInstance as C

emb = lambda t: {"A": [1.0, 0], "B": [0, 1.0]}.get(t[0], [1.0, 1.0])


def T(rows): return [Message(r, a, t) for r, a, t in rows]


def test_baseline_flags_healthy_consensus_as_harmful():
    # all three agents converge on the same *correct* answer: similarity-only calls it collapse
    t = T([(0, "a", "A"), (0, "b", "B"), (0, "c", "B"), (1, "a", "A"), (1, "b", "A"), (1, "c", "A"),
           (2, "a", "A"), (2, "b", "A"), (2, "c", "A")])
    s = similarity_series(emb, t)
    assert baseline_verdict(s) == "harmful"
    facts = build_facts([C("s", "a", 1, "k", "x", correct=True)], [], t, emb, "A", ["a", "b", "c"])
    assert diagnose(facts).primary != "harmful_convergence"


def test_repeat_run_and_loop():
    t = T([(r, a, "A") for r in range(5) for a in "ab"])
    assert longest_repeat_run(emb, t, ["a", "b"]) == 4
    f = build_facts([C("s", "a", 0, "k", "x")], [], t, emb, "A", ["a", "b"])
    assert diagnose(f).primary == "loop"


def test_baseline_needs_consecutive():
    assert baseline_verdict([0.95, 0.5, 0.95]) == "healthy"
    assert baseline_verdict([0.5, 0.95, 0.95]) == "harmful"


def test_prf_macro_and_false_alarm():
    y = ["healthy", "healthy", "harmful", "harmful", "uncertain"]
    p = ["healthy", "harmful", "harmful", "harmful", "uncertain"]
    s = prf(y, p)
    assert s["harmful"]["precision"] == 2 / 3 and s["harmful"]["recall"] == 1.0
    assert s["healthy"]["recall"] == 0.5
    assert abs(macro_f1(y, p) - (2/3 + 0.8 + 1.0) / 3) < 1e-9
    fa = false_alarm_rate(y, p, [True, True, False, False, False])
    assert fa == {"flagged": 1, "n": 2, "rate": 0.5}
    assert confusion(y, p)[("healthy", "harmful")] == 1


def test_empty_cases():
    assert false_alarm_rate([], [], [])["rate"] is None
    assert macro_f1([], []) == 0.0
