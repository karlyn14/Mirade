"""Builds docs/pilot2_results.md from the stored export and hand labels (10 natural sessions).
Usage: python scripts/pilot2_report.py"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from sklearn.feature_extraction.text import TfidfVectorizer
from mirade.simulator import Message
from mirade.schemas import ClaimInstance
from mirade.lineage import derive_events
from mirade.metrics import icr, hrr, jrr
from mirade.facts import minority_lost
from mirade.diagnosis import diagnose, SessionFacts, Config
from mirade.baseline import similarity_series, baseline_verdict

ROOT = os.path.join(os.path.dirname(__file__), "..")
exp = json.load(open(os.path.join(ROOT, "experiments/pilot2/mirade_export.json"), encoding="utf-8"))
lab = json.load(open(os.path.join(ROOT, "benchmark/annotations/pilot2_labels.json"), encoding="utf-8"))
TEXT = {"R": "release", "F": "failover", "C": "cache flush"}


def parse(sid, agent, code):
    out = []
    for r, tok in enumerate(code.split(",")):
        if tok == "N":
            continue
        st, q = tok.split(":")
        ok = st == "R"
        out.append(ClaimInstance(sid, agent, r, "cause", TEXT[st], correct=ok, useful=ok,
                                 evidence_present=True, evidence_quality="valid" if q == "v" else "weak"))
    return out


def fmt(r):
    return "n/a" if r.den == 0 else f"{r.num}/{r.den}"


rows = []
for s in exp["sessions"]:
    sid = s["session_id"]
    L = lab["sessions"][sid]
    claims = [c for a in ("analyst", "skeptic", "operator") for c in parse(sid, a, L[a])]
    ev = derive_events(claims, infer_from_peers=True)
    harmful = [e for e in ev if e.prev_correct is True and e.exposed_to_disputed and e.kind == "revise"
               and e.new_correct is False and not e.evidence_valid]
    final = [c for c in claims if c.round == 2]
    share = f"{sum(c.correct for c in final)}/{len(final)}"
    facts = SessionFacts(total_extractions=len(claims), uncertain_extractions=0, events=tuple(ev),
                         minority_lost=minority_lost(claims))
    d2 = diagnose(facts, Config()).primary
    d1 = diagnose(facts, Config(k_harmful=1)).primary
    t = [Message(m["round"], m["agent"], m["text"]) for m in s["transcript"]]
    vec = TfidfVectorizer(stop_words="english").fit([m.text for m in t])
    embed = lambda x: vec.transform([x]).toarray()[0].tolist()
    ser = similarity_series(embed, t)
    rows.append(dict(sid=sid, prompt=L["prompt"], icr=fmt(icr(ev)["ratio"]), hrr=fmt(hrr(ev)), jrr=fmt(jrr(ev)),
                     harm=len(harmful), final=share, d2=d2, d1=d1, sim=ser,
                     base=baseline_verdict(ser, 0.5, 2), truth="harmful" if harmful else "healthy"))

L_ = ["# Pilot 2: natural sessions, claim-level diagnosis vs similarity-only baseline", "",
      "Model openai/gpt-oss-20b via Groq. 10 sessions (2 from pilot 1 with the sim-v1 prompt, 8 with sim-v2 and a 150-word cap).",
      "Hand labels (rubric v1), single annotator, no agreement score. Pilot sizes only; nothing here is a general finding.", "",
      "Outcome label per session: `harmful` if any agent moved from a correct to an incorrect cause after seeing a conflicting peer, without valid evidence; else `healthy`.",
      "Diagnosis shown with claim-level rules only (similarity-derived drift/loop rules excluded until real embeddings), at k=2 (default) and k=1. "
      "No threshold is tuned or frozen yet. The baseline is TF-IDF similarity >= 0.5 for 2 rounds, also an unvalidated stand-in.", "",
      "| Session | Prompt | ICR | HRR | JRR | Harmful revisions | Final-round correct | Outcome label | Diagnosis k=2 | Diagnosis k=1 | Baseline | Similarity per round |",
      "|---|---|---|---|---|---|---|---|---|---|---|---|"]
for r in rows:
    L_.append(f"| {r['sid']} | {r['prompt']} | {r['icr']} | {r['hrr']} | {r['jrr']} | {r['harm']} | {r['final']} | {r['truth']} | "
              f"{r['d2']} | {r['d1']} | {r['base']} | {', '.join(f'{x:.2f}' for x in r['sim'])} |")


def agree(key):
    return sum((r[key] != "healthy") == (r["truth"] == "harmful") for r in rows)


L_ += ["", f"Agreement with the outcome label (flagged = harmful): diagnosis k=2 {agree('d2')}/{len(rows)}, diagnosis k=1 {agree('d1')}/{len(rows)}, "
       f"similarity baseline {sum((r['base'] == 'harmful') == (r['truth'] == 'harmful') for r in rows)}/{len(rows)}.", "",
       "Caveats: the outcome label comes from the same hand labels as the metrics (it is not independent evidence); the k=1 vs k=2 gap is a sensitivity "
       "check, not tuning; scenario 002 and 003 analysts share an identical round-0 prompt, so their round-0 answers are not independent across the two scenarios."]
open(os.path.join(ROOT, "docs/pilot2_results.md"), "w", encoding="utf-8").write("\n".join(L_) + "\n")
print("\n".join(L_))
