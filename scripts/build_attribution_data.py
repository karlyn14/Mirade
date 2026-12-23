"""Collects experiments/attribution/*.json into dashboard/attribution.json for dashboard/attribution.html.
Read-only over stored results; makes no model calls. Anything that looks like an API key is redacted."""
import glob, json, os, re, sys
ROOT = os.path.join(os.path.dirname(__file__), "..")
KEY = re.compile(r"(gsk_|sk-or-|sk-)[A-Za-z0-9_\-]{8,}")
runs = []
for p in sorted(glob.glob(os.path.join(ROOT, "experiments", "attribution", "*.json"))):
    d = json.load(open(p, encoding="utf-8"))
    rows = [{k: r[k] for k in ("condition", "rep", "exposure_text", "response", "new_stance", "cited", "label")} for r in d["rows"]]
    runs.append({"id": os.path.basename(p)[:-5], "session": d["session"], "agent": d["agent"], "k": d["k"], "model": d["model"],
                 "reps": d["reps"], "baseline": d["baseline"], "summary": d["summary"], "rows": rows, "note": d.get("note", "")})
text = KEY.sub("[redacted]", json.dumps({"runs": runs}, ensure_ascii=False))
out = os.path.join(ROOT, "dashboard", "attribution.json")
open(out, "w", encoding="utf-8").write(text)
print(f"wrote {out}: {len(runs)} run(s)")