import csv, json, subprocess, sys, os
ROOT = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import score_tickets as st


def _sheet(path, labels):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case", "LABEL (S / C / N)"])
        for k, v in labels.items():
            w.writerow([k, v])


def _rows(spec):
    return [{"id": i, "family": 1, "check": c, "judge": j} for i, (c, j) in spec.items()]


def test_kappa_and_agreement():
    a = {"1": "S", "2": "C", "3": "N", "4": "S"}
    b = {"1": "S", "2": "C", "3": "S", "4": "S"}
    assert st.kappa(a, a, list(a)) == 1.0
    assert 0 < st.kappa(a, b, list(a)) < 1


def test_score_counts_unreadable_against_the_tool():
    labels = {"T1": "C", "T2": "N", "T3": "S", "T4": "S"}
    rows = _rows({"T1": ("contradicts", "unsupported"), "T2": (None, "unsupported"), "T3": ("supports", "supported"), "T4": (None, "unsupported")})
    s = st.score(rows, labels)
    assert s["unsupported_n"] == 2 and s["check"]["caught"] == 1 and s["check"]["missed_ids"] == ["T2"]
    assert s["check"]["false_alarm_ids"] == ["T4"] and s["judge"]["false_alarm_ids"] == ["T4"] and s["judge"]["caught"] == 2
    assert s["discordant"] == {"check_caught_judge_missed": 0, "judge_caught_check_missed": 1}


def test_rule_needs_30_unsupported_and_refuses_incomplete_runs(tmp_path):
    ids = [f"T{i:03d}" for i in range(1, 11)]
    labels = {i: ("C" if n < 5 else "S") for n, i in enumerate(ids)}
    rows = _rows({i: (("contradicts", "supported") if labels[i] == "C" else ("supports", "supported")) for i in ids})
    pred = tmp_path / "p.json"
    json.dump({"prompt_hash": "x", "model": "m", "n_cases": 10, "cases_done": 10, "complete": True, "rows": rows}, open(pred, "w"))
    _sheet(tmp_path / "a.csv", labels), _sheet(tmp_path / "b.csv", labels)
    out = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "score_tickets.py"), "--pred", str(pred), "--a", str(tmp_path / "a.csv"),
                          "--b", str(tmp_path / "b.csv")], capture_output=True, text=True, cwd=ROOT)
    res = json.loads(out.stdout)
    assert res["verdict"].startswith("LEAD ONLY") and res["rule"]["at_least_30_unsupported"] is False
    assert res["rule"]["check_catches_more_than_judge"] is True
    json.dump({"prompt_hash": "x", "model": "m", "n_cases": 10, "cases_done": 3, "complete": False, "rows": rows[:3]}, open(pred, "w"))
    bad = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "score_tickets.py"), "--pred", str(pred), "--a", str(tmp_path / "a.csv"),
                          "--b", str(tmp_path / "b.csv")], capture_output=True, text=True, cwd=ROOT)
    assert bad.returncode != 0 and "incomplete" in (bad.stderr + bad.stdout)
