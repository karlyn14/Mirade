"""MAST/MMLU real-trace check: parsing, matching, letter reading, outcome classes. No network, no data files."""
import json, httpx, os, runpy, sys
import mirade.adapters as adapters
from mirade.mast_mmlu import classify_ps, summarise_ps, split_msgs, build_index, gold_for, pattern_letter, final_letter, parse_letter, classify, summarise, extract_request


def traj(*msgs):
    return " ".join(repr({"content": [t], "role": "user", "name": n}) for n, t in msgs)


Q = "Which gas do plants take in? Options: (A) oxygen (B) carbon dioxide (C) helium (D) argon"
MMLU = [{"question": "Which gas do plants take in?", "subject": "biology", "choices": ["oxygen", "carbon dioxide", "helium", "argon"], "answer": 1}]


def trace(solver_a, solver_b, fin):
    return traj(("Agent_Verifier", Q), ("chat_manager", "Hello everyone."), ("Agent_Code_Executor", solver_a),
                ("Agent_Problem_Solver", solver_b), ("Agent_Verifier", f"SOLUTION_FOUND \\boxed{{{fin}}}"))


def test_split_and_match():
    ms = split_msgs(trace("The answer is B.", "I think A.", "B"))
    assert len(ms) == 5 and ms[2]["name"] == "Agent_Code_Executor"
    assert gold_for(ms, build_index(MMLU)) == (1, "biology")
    assert final_letter(ms) == "B"


def test_pattern_and_parse():
    assert pattern_letter("So the answer is **C**.") == "C" and pattern_letter("no letter here") is None
    assert parse_letter('{"letter": "b"}') == "B" and parse_letter('{"letter": "none"}') == "none" and parse_letter("x") is None


def test_outcome_classes_and_summary():
    base = {"gold": 1, "solvers": {}}
    def row(e, s, fin):
        return dict(base, final=fin, solvers={"Agent_Code_Executor": {"pattern": None, "model": e}, "Agent_Problem_Solver": {"pattern": None, "model": s}})
    assert classify(row("B", "A", "B")) == "split_verifier_kept_right"
    assert classify(row("B", "A", "A")) == "split_verifier_dropped_right"
    assert classify(row("C", "A", "A")) == "split_both_wrong"
    assert classify(row("B", "B", "B")) == "agree_right_kept"
    assert classify(row("B", "none", "B")) is None
    s = summarise([row("B", "A", "A"), row("B", "A", "B"), row("A", "A", "A")])
    assert s["split_with_one_right"] == 2 and s["verifier_dropped_right"] == 1 and s["outcomes"]["agree_wrong"] == 1


def test_runner_end_to_end(tmp_path, monkeypatch):
    mast = [{"trace": {"key": "AG2_MMLU_GPT4o_Mini", "trajectory": trace("The answer is B.", "I conclude A.", "A")}, "trace_id": 0}]
    (tmp_path / "m.json").write_text(json.dumps(mast)); (tmp_path / "q.jsonl").write_text(json.dumps(MMLU[0]) + "\n")
    def fake(request):
        body = json.loads(request.content); u = body["messages"][-1]["content"]
        out = {"letter": "B"} if "answer is B" in u else {"letter": "A"}
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(out)}}], "usage": {}})
    monkeypatch.setenv("OLLAMA_API_KEY", "x")
    real = httpx.Client
    monkeypatch.setattr(adapters.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(fake), timeout=5))
    monkeypatch.chdir(tmp_path)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    monkeypatch.setattr(sys, "argv", ["run_mast_mmlu.py", "--mast", str(tmp_path / "m.json"), "--mmlu", str(tmp_path / "q.jsonl"),
                                      "--model", "fake", "--db", str(tmp_path / "t.db"), "--max-calls", "10"])
    runpy.run_path(os.path.join(root, "scripts", "run_mast_mmlu.py"), run_name="__main__")
    out = json.load(open(next((tmp_path / "experiments" / "mast").glob("mmlu-*.json"))))["summary"]
    assert out["verifier_dropped_right"] == 1 and out["split_with_one_right"] == 1 and out["complete"] is True


def test_problem_solver_only_outcomes():
    def row(ps, fin, pat=None):
        return {"gold": 1, "final": fin, "solvers": {"Agent_Problem_Solver": {"pattern": pat, "model": ps}, "Agent_Code_Executor": {"pattern": None, "model": "A"}}}
    assert classify_ps(row("B", "B")) == "ps_right_kept" and classify_ps(row("B", "A")) == "ps_right_dropped"
    assert classify_ps(row("A", "B")) == "ps_wrong_fixed" and classify_ps(row("A", "C")) == "ps_wrong_stayed_wrong"
    assert classify_ps(row("none", "B")) is None and classify_ps(dict(row("B", "B"), gold=None)) is None
    s = summarise_ps([row("B", "B"), row("B", "A"), row("A", "B", "A"), row("A", "A")])
    assert s["solver_right"] == 2 and s["verifier_dropped_right"] == 1 and s["solver_wrong"] == 2 and s["verifier_fixed_wrong"] == 1
    assert s["solver_model_vs_pattern_agreement"][:2] == [1, 1]
