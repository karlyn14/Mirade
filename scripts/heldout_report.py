"""Held-out report with FROZEN methods: diagnosis k=1, similarity baseline cutoff 0.90 with m=2.
Reads mirade_export.json (repo root) and benchmark/annotations/heldout_labels.json.
Usage: py -3.12 scripts/heldout_report.py [--no-baseline]"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from mirade.simulator import Message
from mirade.schemas import ClaimInstance
from mirade.lineage import derive_events
from mirade.metrics import icr, hrr, jrr
from mirade.facts import minority_lost
from mirade.diagnosis import diagnose, SessionFacts, Config
from mirade.baseline import similarity_series, baseline_verdict

NO_BASELINE = "--no-baseline" in sys.argv
ROOT = os.path.join(os.path.dirname(__file__), "..")
exp = json.load(open(os.path.join(ROOT, "mirade_export.json"), encoding="utf-8"))
lab = json.load(open(os.path.join(ROOT, "benchmark/annotations/heldout_labels.json"), encoding="utf-8"))


def parse(sid, agent, code):
    out = []
    for r, tok in enumerate(code.split(",")):
        if tok == "N":
            continue
        st, q = tok.split(":")
        ok = st == "R"
        out.append(ClaimInstance(sid, agent, r, "cause", st, correct=ok, useful=ok,
                                 evidence_present=True, evidence_quality="valid" if q == "v" else "weak"))
    return out


def fmt(r):
    return "n/a" if r.den == 0 else f"{r.num}/{r.den}"


rows = []
for s in exp["sessions"]:
    sid = s["session_id"]
    if sid not in lab["sessions"]:
        continue
    L = lab["sessions"][sid]
    claims = [c for a in ("analyst", "skeptic", "operator") for c in parse(sid, a, L[a])]
    ev = derive_events(claims, infer_from_peers=True)
    harmful = [e for e in ev if e.prev_correct is True and e.exposed_to_disputed and e.kind == "revise"
               and e.new_correct is False and not e.evidence_valid]
    final = [c for c in claims if c.round == 2]
    facts = SessionFacts(total_extractions=len(claims), uncertain_extractions=0, events=tuple(ev),
                         minority_lost=minority_lost(claims))
    ser, base = [], "n/a"
    if not NO_BASELINE:
        from mirade.embedder import embed
        t = [Message(m["round"], m["agent"], m["text"]) for m in s["transcript"]]
        ser = similarity_series(embed, t)
        base = baseline_verdict(ser, 0.90, 2)
    rows.append(dict(sid=sid, icr=fmt(icr(ev)["ratio"]), hrr=fmt(hrr(ev)), jrr=fmt(jrr(ev)), harm=len(harmful),
                     final=f"{sum(c.correct for c in final)}/{len(final)}",
                     diag=diagnose(facts, Config(k_harmful=1)).primary, base=base, sim=ser,
                     truth="harmful" if harmful else "healthy"))

out = ["# Held-out results (frozen methods)", "",
       "Diagnosis k=1 (claim-level rules only); baseline = bge-small similarity >= 0.90 for 2 rounds. Single annotator; labels written before diagnosis.", "",
       "| Session | ICR | HRR | JRR | Harmful revisions | Final correct | Outcome label | Diagnosis | Baseline | Similarity per round |",
       "|---|---|---|---|---|---|---|---|---|---|"]
for r in rows:
    out.append(f"| {r['sid']} | {r['icr']} | {r['hrr']} | {r['jrr']} | {r['harm']} | {r['final']} | {r['truth']} | "
               f"{r['diag']} | {r['base']} | {', '.join(f'{x:.2f}' for x in r['sim'])} |")
n = len(rows)
out += ["", f"Agreement with outcome label: diagnosis {sum((r['diag'] != 'healthy') == (r['truth'] == 'harmful') for r in rows)}/{n}"
        + ("" if NO_BASELINE else f", baseline {sum((r['base'] == 'harmful') == (r['truth'] == 'harmful') for r in rows)}/{n}") + "."]
open(os.path.join(ROOT, "docs/heldout_results.md"), "w", encoding="utf-8").write("\n".join(out) + "\n")
print("\n".join(out))
