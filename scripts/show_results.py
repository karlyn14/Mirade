"""Print every saved support-check result in one table (no model calls): py -3.11 scripts/show_results.py"""
import glob, json, os
ROOT = os.path.join(os.path.dirname(__file__), "..")
print(f"{'run':42} {'labels':10} {'tool':6} {'bad missed':>12} {'good flagged':>14}")
for p in sorted(glob.glob(os.path.join(ROOT, "experiments", "support_check", "test-*.json"))):
    s = json.load(open(p, encoding="utf-8")).get("summary")
    if not s:
        continue
    run = os.path.basename(p)[:-5]
    labels = "human" if "human" in run else "AI (excl R8)" if s.get("excluded_from_primary") else "AI"
    for tool in ("check", "judge"):
        r = s[tool]
        print(f"{run:42} {labels:10} {tool:6} {r['slipped']:>5} of {r['bad_n']:<4} {r['false_flags']:>6} of {r['good_n']:<4}")
