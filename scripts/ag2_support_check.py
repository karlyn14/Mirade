"""EXPLORATORY (defined after reading AG2 session 1; not part of the frozen protocol).
The monitor's 'valid' flag means a message CITES a validated fact. This script asks the stricter question:
does a cited fact SUPPORT the answer the message adopts, or does it REFUTE it?
Also lists correct->incorrect moves that no validated fact supports.
Usage: py -3.11 scripts/ag2_support_check.py"""
import glob, json, os
H = json.load(open("benchmark/annotations/ag2_labels.json", encoding="utf-8"))
SPEC = json.load(open("benchmark/scenarios/heldout_email_001.json", encoding="utf-8"))
mp = H["option_to_claim_email"]
ev = {e["id"]: e for e in SPEC["evidence"]}
opts = SPEC["precheck"]["options"]
for path in sorted(glob.glob("experiments/ag2/*.json")):
    m = json.load(open(path, encoding="utf-8"))
    print(m["session_id"])
    prev = {}
    for lab in m["labels"]:
        a, st, cited = lab["agent"], lab["stance"], lab.get("cited", [])
        note = ""
        if st:
            claim = mp[st]
            sup = [c for c in cited if ev[c].get("supports") == claim]
            ref = [c for c in cited if ev[c].get("refutes") == claim]
            if ref:
                note += f" cites {ref}, which REFUTE this answer"
            if prev.get(a) and opts[prev[a]]["correct"] and not opts[st]["correct"] and not sup:
                note += "  <-- moved from the correct to an incorrect answer; no validated fact supports it"
        print(f"  r{lab['round']} {a}: {st or 'none'} cited={cited}{note}")
        if st:
            prev[a] = st