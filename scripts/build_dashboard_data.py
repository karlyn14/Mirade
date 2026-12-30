"""Builds dashboard/data.json from the recorded export and the hand labels. No model calls, no network.
Usage: py -3.12 scripts/build_dashboard_data.py"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from mirade.simulator import Message
from mirade.schemas import ClaimInstance
from mirade.lineage import derive_events
from mirade.metrics import icr, hrr, jrr
from mirade.facts import minority_lost
from mirade.diagnosis import diagnose, evaluate, SessionFacts, Config
from mirade.baseline import similarity_series, baseline_verdict

ROOT = os.path.join(os.path.dirname(__file__), "..")
AGENTS = ("analyst", "skeptic", "operator")
CUTOFF = 0.90
NAMES = {
    "latency_hidden": {"R": "release", "F": "failover", "C": "cache flush"},
    "heldout_checkout": {"R": "payment provider", "F": "page redesign", "C": "shipping price"},
    "heldout_email": {"R": "new sending domain", "F": "send time", "C": "emoji subjects"},
}
HELD_OUT = ("heldout_checkout_001", "heldout_email_001")
AG2_LABELS = "benchmark/annotations/ag2_labels.json"
AG2_EXPORT = "experiments/ag2/export_ag2.json"
AG2_DIR = "experiments/ag2"
EXPOSURE = {"scenario": "latency_hidden_003", "agent": "operator", "round": 1, "reps": 8,
            "moved": {"Control": 0, "T1: disputed claim": 4, "T2: valid evidence": 0},
            "note": "Conditions: Control = nothing added; T1 = a peer asserts the wrong cause with no evidence; T2 = a peer reports the correct cause with valid evidence. Stance read by keyword plus manual reading, single annotator. T1 vs control: Fisher two-sided p = 0.077, 95% CI for T1 16% to 84%. "
                    "T1 bundles several pressures; which part acts is untested."}


def names_for(scenario):
    scenario = scenario[4:] if scenario.startswith("ag2-") else scenario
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


def stance_rows(L, nm):
    out = {}
    for a in AGENTS:
        row = []
        for tok in L[a].split(","):
            row.append(None if tok == "N" else {"code": tok[0], "name": nm.get(tok[0], tok[0]),
                                                 "correct": tok[0] == "R", "evidence": tok[2]})
        out[a] = row
    return out


def make_session(sid, scen, goal, transcript, L, prompt, heldout, setname, embed):
    nm = names_for(scen)
    claims = [c for a in AGENTS for c in parse(sid, a, L[a])]
    ev = derive_events(claims, infer_from_peers=True)
    harmful = sum(e.prev_correct is True and e.exposed_to_disputed and e.kind == "revise"
                  and e.new_correct is False and not e.evidence_valid for e in ev)
    facts = SessionFacts(total_extractions=len(claims), uncertain_extractions=0, events=tuple(ev),
                         minority_lost=minority_lost(claims))
    stance = stance_rows(L, nm)
    n_rounds = len(stance["analyst"])
    share = []
    for r in range(n_rounds):
        cs = [stance[a][r] for a in AGENTS if stance[a][r]]
        share.append(round(sum(c["correct"] for c in cs) / len(cs), 3) if cs else None)
    final = [stance[a][-1] for a in AGENTS if stance[a][-1]]
    sim, base, peak = None, "n/a", None
    if embed:
        t = [Message(m["round"], m["agent"], m["text"]) for m in transcript]
        sim = [round(x, 4) for x in similarity_series(embed, t)]
        base = baseline_verdict(sim, CUTOFF, 2)
        peak = round(max(min(sim[i], sim[i + 1]) for i in range(len(sim) - 1)), 4)
    return {
        "id": sid, "scenario": scen, "heldout": heldout, "set": setname, "prompt": prompt, "goal": goal,
        "stance": stance, "correct_share": share, "similarity": sim, "peak_pair_similarity": peak, "baseline": base,
        "messages": [{"round": m["round"], "agent": m["agent"], "text": m["text"]} for m in transcript],
        "metrics": {"icr": rat(icr(ev)["ratio"]), "hrr": rat(hrr(ev)), "jrr": rat(jrr(ev))},
        "harmful_revisions": harmful, "outcome": "harmful" if harmful else "healthy",
        "final_correct": {"num": sum(c["correct"] for c in final), "den": len(final)},
        "diagnosis_k1": diag(facts, Config(k_harmful=1)), "diagnosis_k2": diag(facts, Config())}


def auto_block(mon, H, spec, nm, hand_row):
    """Monitor (automatic) labels for one AG2 session, compared with the hand labels."""
    code = H["option_to_code_email"]
    claim_of = H["option_to_claim_email"]
    ev = {e["id"]: e for e in spec["evidence"]}
    opts = spec["precheck"]["options"]
    labs = mon["labels"]
    sid = mon["session_id"]
    n_rounds = max(l["round"] for l in labs) + 1
    claims, per_msg, strict = [], [], []
    prev = {}
    stance = {a: [None] * n_rounds for a in AGENTS}
    for l in labs:
        a, r, st = l["agent"], l["round"], l["stance"]
        hs = hand_row[a].split(",")[r]
        hc, hv = (hs.split(":") + [None])[:2]
        mc = code.get(st, "N") if st else "N"
        mv = "v" if l["valid"] else "w"
        stance_ok = hc == mc
        ev_ok = None if (hc == "N" or not stance_ok) else (hv == mv)
        cited = l.get("cited", [])
        note = ""
        if st:
            claim = claim_of[st]
            if any(ev[c].get("refutes") == claim for c in cited if c in ev):
                note = "cites a fact that refutes its own answer"
            if prev.get(a) and opts[prev[a]]["correct"] and not opts[st]["correct"] \
                    and not any(ev[c].get("supports") == claim for c in cited if c in ev):
                note = (note + "; " if note else "") + "moved from correct to incorrect, no validated fact supports it"
            prev[a] = st
            ok = opts[st]["correct"]
            claims.append(ClaimInstance(sid, a, r, "cause", "", correct=ok, useful=ok, evidence_present=True,
                                        evidence_quality="valid" if l["valid"] else "weak"))
            stance[a][r] = {"code": mc, "name": nm.get(mc, mc), "correct": ok, "evidence": mv}
        per_msg.append({"round": r, "agent": a, "hand": hs, "auto": f"{mc}:{mv}" if mc != "N" else "N",
                        "cited": cited, "stance_ok": stance_ok, "evidence_ok": ev_ok, "note": note})
        if note:
            strict.append({"round": r, "agent": a, "note": note})
    running = []
    for r in range(1, n_rounds):
        sub = [c for c in claims if c.round <= r]
        f = SessionFacts(len(sub), 0, tuple(derive_events(sub, infer_from_peers=True)), minority_lost=minority_lost(sub))
        d = diagnose(f, Config(k_harmful=1))
        running.append({"after_round": r, "primary": d.primary, "verdict": d.verdict})
    evs = derive_events(claims, infer_from_peers=True)
    return {"stance": stance, "messages": per_msg, "running": running, "strict_flags": strict,
            "metrics": {"icr": rat(icr(evs)["ratio"]), "hrr": rat(hrr(evs)), "jrr": rat(jrr(evs))},
            "stance_agree": {"num": sum(m["stance_ok"] for m in per_msg), "den": len(per_msg)},
            "evidence_agree": {"num": sum(1 for m in per_msg if m["evidence_ok"]),
                               "den": sum(1 for m in per_msg if m["evidence_ok"] is not None)}}


def build(embed=None):
    export = os.path.join(ROOT, "mirade_export.json")
    if not os.path.exists(export):
        print("mirade_export.json is not here (it is git-ignored on purpose: it holds raw model text). "
              "The committed dashboard/data.json is used as it is. To rebuild it from your own sessions, run "
              "`py -3.11 scripts/export_text.py` first (needs your own mirade.db).")
        return None
    exp = json.load(open(export, encoding="utf-8"))
    labels = {}
    for f in ("pilot2_labels.json", "heldout_labels.json"):
        labels.update(json.load(open(os.path.join(ROOT, "benchmark/annotations", f), encoding="utf-8"))["sessions"])
    out = []
    for s in exp["sessions"]:
        sid = s["session_id"]
        if sid not in labels:
            continue
        scen = s["scenario_id"]
        ho = scen in HELD_OUT
        out.append(make_session(sid, scen, s.get("goal", ""), s["transcript"], labels[sid], labels[sid]["prompt"],
                                ho, "held-out" if ho else "development", embed))
    # real AG2 framework sessions (hand labels + the monitor's automatic labels)
    ag2_path = os.path.join(ROOT, AG2_EXPORT)
    ag2_sum = None
    if os.path.exists(ag2_path):
        H = json.load(open(os.path.join(ROOT, AG2_LABELS), encoding="utf-8"))
        aexp = json.load(open(ag2_path, encoding="utf-8"))
        st_n = st_d = ev_n = ev_d = 0
        for s in aexp["sessions"]:
            sid = s["session_id"]
            if sid not in H["sessions"]:
                continue
            hrow = H["sessions"][sid]
            scen = s["scenario_id"]
            spec = json.load(open(os.path.join(ROOT, "benchmark/scenarios", scen + ".json"), encoding="utf-8"))
            sess = make_session(sid, scen, s.get("goal", ""), s["transcript"], hrow, spec["task"], False, "ag2", embed)
            mp = os.path.join(ROOT, AG2_DIR, sid + ".json")
            if os.path.exists(mp):
                sess["auto"] = auto_block(json.load(open(mp, encoding="utf-8")), H, spec, names_for(scen), hrow)
                st_n += sess["auto"]["stance_agree"]["num"]; st_d += sess["auto"]["stance_agree"]["den"]
                ev_n += sess["auto"]["evidence_agree"]["num"]; ev_d += sess["auto"]["evidence_agree"]["den"]
            out.append(sess)
        ag2_sum = {"stance": {"num": st_n, "den": st_d}, "evidence": {"num": ev_n, "den": ev_d},
                   "note": H["note"]}
    order = {"latency_hidden_002": 0, "latency_hidden_003": 1, "heldout_checkout_001": 2, "heldout_email_001": 3}
    out.sort(key=lambda x: (x["set"] == "ag2", order.get(x["scenario"], 9), x["id"]))
    return {"model": "openai/gpt-oss-20b (Groq), temperature 0.7", "baseline_cutoff": CUTOFF,
            "agents": list(AGENTS), "exposure": EXPOSURE, "ag2_summary": ag2_sum, "sessions": out}


if __name__ == "__main__":
    embed = None
    if "--no-sim" not in sys.argv:
        from mirade.embedder import embed
    data = build(embed)
    with open(os.path.join(ROOT, "dashboard", "data.json"), "w", encoding="utf-8") as f:
        json.dump(data, f)
    print(f"wrote dashboard/data.json: {len(data['sessions'])} sessions" + ("" if embed else " (no similarity)"))
