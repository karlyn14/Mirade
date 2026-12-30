"""Dump the session cache to a plain-text JSON file you can open, copy and paste.
Usage: python scripts/export_text.py [--db mirade.db] [--out mirade_export.json]
Content is already scrubbed of keys; the script scrubs again before writing."""
import argparse, json, os, sqlite3, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from mirade.provider import scrub

ap = argparse.ArgumentParser()
ap.add_argument("--db", default="mirade.db")
ap.add_argument("--out", default="mirade_export.json")
a = ap.parse_args()
db = sqlite3.connect(a.db)
rows = []
for key, req, resp, created in db.execute("SELECT key, request_json, response_json, created FROM cache ORDER BY created"):
    r, p = json.loads(req), json.loads(resp)
    rows.append(scrub({"key": key[:12], "model": r["model"], "params": r["params"],
                       "messages": r["messages"], "response": p.get("text"), "usage": p.get("usage")}))
sessions = [dict(zip(("session_id", "scenario_id", "goal", "transcript"), s)) for s in
            db.execute("SELECT session_id, scenario_id, goal, transcript FROM sessions")]
for s in sessions:
    s["transcript"] = json.loads(s["transcript"])
json.dump({"calls": rows, "sessions": sessions}, open(a.out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(f"wrote {a.out}: {len(rows)} calls, {len(sessions)} sessions")
