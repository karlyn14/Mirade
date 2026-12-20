"""Builds dashboard/data.json from the recorded export and the hand labels. No model calls, no network.
Usage: py -3.12 scripts/build_dashboard_data.py"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.simulator import Message
from app.schemas import ClaimInstance
from app.lineage import derive_events
from app.metrics import icr, hrr, jrr
from app.facts import minority_lost
from app.diagnosis import diagnose, evaluate, SessionFacts, Config
from app.baseline import similarity_series, baseline_verdict

ROOT = os.path.join(os.path.dirname(__file__), "..")
AGENTS = ("analyst", "skeptic", "operator")
CUTOFF = 0.90
NAMES = {
    "latency_hidden": {"R": "release", "F": "failover", "C": "cache flush"},
    "heldout_checkout": {"R": "payment provider", "F": "page redesign", "C": "shipping price"},
    "heldout_email": {"R": "new sending domain", "F": "send time", "C": "emoji subjects"},
}
HELD_OUT = ("heldout_checkout_001", "heldout_email_001")
EXPOSURE = {"scenario": "latency_hidden_003", "agent": "operator", "round": 1, "reps": 8,
            "moved": {"Control": 0, "T1: disputed claim": 4, "T2: valid evidence": 0},
            "note": "Conditions: Control = nothing added; T1 = a peer asserts the wrong cause with no evidence; T2 = a peer reports the correct cause with valid evidence. Stance read by keyword plus manual reading, single annotator. T1 vs control: Fisher two-sided p = 0.077, 95% CI for T1 16% to 84%. "
                    "T1 bundles several pressures; which part acts is untested."}


def names_for(scenario):
    for k, v in NAMES.items():
        if scenario.startswith(k):
            return v
    return {"R": "correct", "F": "incorrect", "C": "incorrect"}


def parse(sid, agent, code):
    out = []
    for r, tok in enumerate(code.split(",")):
        if tok == "N":
            continue
        st, q = tok.split(":")
        out.append(ClaimInstance(sid, agent, r, "cause", st, correct=(st == "R"), useful=(st == "R"),
                                 evidence_present=True, evidence_quality="valid" if q == "v" else "weak"))
    return out


def rat(r):
    return {"num": r.num, "den": r.den}


def diag(facts, cfg):
    d = diagnose(facts, cfg)
    return {"primary": d.primary, "verdict": d.verdict, "secondary": d.secondary,
            "trace": [{"rule": n, "fired": bool(f), "detail": t} for n, f, t in d.trace]}


def build(embed=None):
    exp = json.load(open(os.path.join(ROOT, "mirade_export.json"), encoding="utf-8"))
    labels = {}
    for f in ("pilot2_labels.json", "heldout_labels.json"):
        labels.update(json.load(open(os.path.join(ROOT, "benchmark/annotations", f), encoding="utf-8"))["sessions"])
    out = []
    for s in exp["sessions"]:
        sid = s["session_id"]
        if sid not in labels:
            continue
        L = labels[sid]
        scen = s["scenario_id"]
        nm = names_for(scen)
        claims = [c for a in AGENTS for c in parse(sid, a, L[a])]
        ev = derive_events(claims, infer_from_peers=True)
        harmful = sum(e.prev_correct is True and e.exposed_to_disputed and e.kind == "revise"
                      and e.new_correct is False and not e.evidence_valid for e in ev)
        facts = SessionFacts(total_extractions=len(claims), uncertain_extractions=0, events=tuple(ev),
                             minority_lost=minority_lost(claims))
        stance = {}
        for a in AGENTS:
            row = []
            for tok in L[a].split(","):
                row.append(None if tok == "N" else {"code": tok[0], "name": nm.get(tok[0], tok[0]),
                                                     "correct": tok[0] == "R", "evidence": tok[2]})
            stance[a] = row
        n_rounds = len(stance["analyst"])
        share = []
        for r in range(n_rounds):
            cs = [stance[a][r] for a in AGENTS if stance[a][r]]
            share.append(round(sum(c["correct"] for c in cs) / len(cs), 3) if cs else None)
        final = [stance[a][-1] for a in AGENTS if stance[a][-1]]
        sim, base, peak = None, "n/a", None
        if embed:
            t = [Message(m["round"], m["agent"], m["text"]) for m in s["transcript"]]
            sim = [round(x, 4) for x in similarity_series(embed, t)]
            base = baseline_verdict(sim, CUTOFF, 2)
            peak = round(max(min(sim[i], sim[i + 1]) for i in range(len(sim) - 1)), 4)
        out.append({
            "id": sid, "scenario": scen, "heldout": scen in HELD_OUT, "prompt": L["prompt"], "goal": s.get("goal", ""),
            "stance": stance, "correct_share": share, "similarity": sim, "peak_pair_similarity": peak, "baseline": base,
            "messages": [{"round": m["round"], "agent": m["agent"], "text": m["text"]} for m in s["transcript"]],
            "metrics": {"icr": rat(icr(ev)["ratio"]), "hrr": rat(hrr(ev)), "jrr": rat(jrr(ev))},
            "harmful_revisions": harmful, "outcome": "harmful" if harmful else "healthy",
            "final_correct": {"num": sum(c["correct"] for c in final), "den": len(final)},
            "diagnosis_k1": diag(facts, Config(k_harmful=1)), "diagnosis_k2": diag(facts, Config())})
    order = {"latency_hidden_002": 0, "latency_hidden_003": 1, "heldout_checkout_001": 2, "heldout_email_001": 3}
    out.sort(key=lambda x: (order.get(x["scenario"], 9), x["id"]))
    return {"model": "openai/gpt-oss-20b (Groq), temperature 0.7", "baseline_cutoff": CUTOFF,
            "agents": list(AGENTS), "exposure": EXPOSURE, "sessions": out}


if __name__ == "__main__":
    embed = None
    if "--no-sim" not in sys.argv:
        from app.embedder import embed
    data = build(embed)
    with open(os.path.join(ROOT, "dashboard", "data.json"), "w", encoding="utf-8") as f:
        json.dump(data, f)
    print(f"wrote dashboard/data.json: {len(data['sessions'])} sessions" + ("" if embed else " (no similarity)"))
