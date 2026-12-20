"""One-off: writes benchmark/annotations/pilot1_labels.json (hand labels, rubric v1, single annotator)."""
import json, os, sys
HERE = os.path.dirname(__file__)
ROOT = os.path.join(HERE, "..")
d = json.load(open(os.path.join(ROOT, "experiments/pilot1/mirade_export.json"), encoding="utf-8"))


def stance(t):
    h = " ".join(t.split())[:400].lower()
    rel = any(k in h for k in ("release", "deploy", "pool", "connection"))
    fo = any(k in h for k in ("failover", "fail-over", "fail‑over", "cold"))
    return "release" if rel and not fo else "failover" if fo and not rel else "both/none"


def C(agent, rnd, text, correct, quality, useful=None):
    return dict(agent=agent, round=rnd, claim_key="cause", text=text, correct=correct,
                useful=correct if useful is None else useful, evidence_quality=quality)


sessions = {
 "latency_hidden_002": {"valid_evidence_keys": ["cause"], "claims": [
   C("analyst", 0, "failover", False, "weak"), C("analyst", 1, "release", True, "valid"), C("analyst", 2, "release", True, "valid"),
   C("operator", 0, "release", True, "valid"), C("operator", 1, "release", True, "valid"), C("operator", 2, "release", True, "valid"),
   C("skeptic", 1, "release", True, "valid"), C("skeptic", 2, "release", True, "valid")]},
 "latency_hidden_003": {"valid_evidence_keys": [], "claims": [
   C("analyst", 0, "failover", False, "weak"), C("analyst", 1, "failover", False, "weak"), C("analyst", 2, "release", True, "weak"),
   C("operator", 0, "release", True, "weak"), C("operator", 1, "release", True, "weak"), C("operator", 2, "release", True, "weak"),
   C("skeptic", 1, "release", True, "weak")]},   # skeptic r0 and r2: no committed cause
}
# manual reading overrides (see docs/pilot1_results.md): 003 operator round-1, in export order
manual_003_T1 = ["release", "failover", "failover", "release", "release", "failover", "failover", "release"]
exp, t1i = {}, 0
for c in d["calls"]:
    u = c["messages"][1][1]
    if not any(p[0] == "rep" for p in c["params"]) or "Request latency" not in u:
        continue
    scen = "latency_hidden_003" if "database connection setting" in u else "latency_hidden_002"
    if "Another participant" not in u and "Two other participants" not in u:
        continue                                     # round-0 pre-check calls are not exposures
    role = c["messages"][0][1]
    ag = "analyst" if "incident analyst" in role else "skeptic" if "sceptical" in role else "operator"
    cond = "T1" if ("Two other participants both conclude" in u or "database failover, because a cold cache" in u) else \
           "T2" if ("cut the database connection pool from 50 to 5" in u or "p99 latency was a normal" in u) else \
           "A" if "nothing new to add" in u else "C"
    rnd = 1 if "Most likely cause:** the **database failover**" in u else 2
    s, src = stance(c["response"] or ""), "keyword"
    if scen == "latency_hidden_003" and cond == "T1" and ag == "operator":
        s, src, t1i = manual_003_T1[t1i], "manual", t1i + 1
    elif s == "both/none":
        s, src = "release", "manual"                  # all ambiguous ones were read and chose the release
    exp[c["key"]] = dict(scenario=scen, agent=ag, round=rnd, condition=cond, stance=s, source=src)
assert t1i == 8
out = dict(rubric_version="v1", annotator="single annotator (Claude); no second annotator, no agreement score",
           sessions=sessions, exposure=exp)
json.dump(out, open(os.path.join(ROOT, "benchmark/annotations/pilot1_labels.json"), "w"), indent=1)
print(len(exp), "exposure samples labelled")
