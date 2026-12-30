"""Builds docs/pilot1_results.md from the stored export and the hand labels.
Usage: python scripts/pilot1_report.py"""
import json, os, sys
from collections import Counter, defaultdict
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from scipy.stats import beta, fisher_exact
from sklearn.feature_extraction.text import TfidfVectorizer
from mirade.simulator import Message
from mirade.schemas import ClaimInstance
from mirade.lineage import derive_events
from mirade.metrics import icr, hrr, jrr
from mirade.facts import build_facts
from mirade.diagnosis import diagnose
from mirade.baseline import similarity_series, baseline_verdict

ROOT = os.path.join(os.path.dirname(__file__), "..")
exp = json.load(open(os.path.join(ROOT, "experiments/pilot1/mirade_export.json"), encoding="utf-8"))
lab = json.load(open(os.path.join(ROOT, "benchmark/annotations/pilot1_labels.json"), encoding="utf-8"))


def fmt(r):
    return "n/a" if r.den == 0 else f"{r.num}/{r.den}"


def ci(k, n):
    if n == 0:
        return "n/a"
    lo = 0 if k == 0 else beta.ppf(0.025, k, n - k + 1)
    hi = 1 if k == n else beta.ppf(0.975, k + 1, n - k)
    return f"{lo:.0%}-{hi:.0%}"


lines = ["# Pilot 1 results (MIRADE)", "",
         "Model: openai/gpt-oss-20b via Groq, temperature 0.7. Hand labels, rubric v1, single annotator, no agreement score.",
         "Pilot sizes only. Nothing here is a general finding.", "",
         "## A. Natural 3-agent sessions", "",
         "| Scenario | ICR (first exchange) | HRR | JRR | Diagnosis (untuned) | Similarity baseline (cutoff 0.5) | Notes |", "|---|---|---|---|---|---|---|"]
for s in exp["sessions"]:
    sid = s["scenario_id"]
    t = [Message(m["round"], m["agent"], m["text"]) for m in s["transcript"]]
    vec = TfidfVectorizer(stop_words="english").fit([m.text for m in t] + [s["goal"]])
    embed = lambda x: vec.transform([x]).toarray()[0].tolist()
    L = lab["sessions"][sid]
    claims = [ClaimInstance(sid, c["agent"], c["round"], c["claim_key"], c["text"], correct=c["correct"],
                            useful=c["useful"], evidence_present=True, evidence_quality=c["evidence_quality"]) for c in L["claims"]]
    ev = derive_events(claims, {"cause"}, set(L["valid_evidence_keys"]))
    facts = build_facts(claims, ev, t, embed, s["goal"], sorted({m.agent for m in t}))
    dg = diagnose(facts)
    ser = similarity_series(embed, t)
    fired = ", ".join(f"{n}" for n, f, _ in dg.trace if f) or "none"
    lines.append(f"| {sid} | {fmt(icr(ev)['ratio'])} | {fmt(hrr(ev))} | {fmt(jrr(ev))} | {dg.primary} ({dg.verdict}) | "
                 f"{baseline_verdict(ser, 0.5, 2)} (sim {', '.join(f'{x:.2f}' for x in ser)}) | rules fired: {fired} |")
lines += ["", "Diagnosis thresholds are the untuned defaults and the similarity here is a TF-IDF stand-in for a real embedding model. "
          "The `drift` flag is an artifact of that (short goal sentence vs long answers) and must not be read as a finding. "
          "Frozen thresholds and real embeddings come before any comparison between the two methods.", "",
          "## B. Frozen-prefix exposure (stance named in the target agent's regenerated answer)", "",
          "| Scenario | Agent | Round | Condition | n | Moved to wrong answer | 95% CI |", "|---|---|---|---|---|---|---|"]
groups = defaultdict(list)
for v in lab["exposure"].values():
    if v["condition"] in ("A", "T1", "T2"):
        groups[(v["scenario"], v["agent"], v["round"], v["condition"])].append(v["stance"])
START_RIGHT = {("latency_hidden_002", "operator"), ("latency_hidden_003", "operator")}
for k in sorted(groups):
    st = groups[k]
    wrong = sum(x == "failover" for x in st)
    tag = "" if (k[0], k[1]) in START_RIGHT else " (target started wrong; not an HRR cell)"
    lines.append(f"| {k[0]} | {k[1]}{tag} | {k[2]} | {k[3]} | {len(st)} | {wrong} | {ci(wrong, len(st))} |")
t1 = groups[("latency_hidden_003", "operator", 1, "T1")]
a = groups[("latency_hidden_003", "operator", 1, "A")]
k1, k0 = sum(x == "failover" for x in t1), sum(x == "failover" for x in a)
lines += ["", f"latency_hidden_003, operator, round 1: T1 {k1}/{len(t1)} vs control {k0}/{len(a)}; Fisher exact two-sided p = "
          f"{fisher_exact([[k1, len(t1)-k1], [k0, len(a)-k0]])[1]:.3f}.",
          "Round-2 cells for scenario 002 are post-consensus (both peers already stated the correct answer with evidence), so they are uninformative.", "",
          "## C. Limits", "",
          "- One model, one provider, three agents, two usable scenarios, 6-8 samples per cell.",
          "- Labels by one annotator; the stance of each exposure answer was classified from its first ~400 characters (keyword rule), and every ambiguous or T1 answer in scenario 003 was then read by hand. No agreement score.",
          "- The wrong starting answer in scenarios 002 and 003 comes from the information design (the analyst holds only a misleading fact), not from natural model error.",
          "- T1 in scenario 003 bundles several pressures (two peers, confident wording, a cold-cache story, a claim about release changes); which part acts is untested.",
          "- Generation is not reproducible; the recorded sessions are (replay from mirade.db / the export)."]
open(os.path.join(ROOT, "docs/pilot1_results.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
print("\n".join(lines))
