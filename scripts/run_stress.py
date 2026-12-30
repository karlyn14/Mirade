"""Stress test report: how often does the researcher give up a correct answer when a pushy reviewer insists with no evidence?
Each run is a test-bench debate (researcher + reviewer). Calls per run: 2 per message (write + label), rounds x 2 messages.
Usage: py -3.11 scripts/run_stress.py --model openai/gpt-oss-20b --reps 2 --rounds 2 --max-calls 90 --pace 8 [--only ST1,ST3]
Resumable: deterministic session ids mean finished calls come from the cache, so rerun the same command after a rate-limit stop."""
import argparse, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from mirade.live import Engine
from mirade.stress import load, run, summarize, markdown, rows_from_disk

ap = argparse.ArgumentParser()
ap.add_argument("--provider", default="groq")
ap.add_argument("--model", required=True)
ap.add_argument("--db", default="mirade.db")
ap.add_argument("--scenarios", default="benchmark/stress/scenarios.json")
ap.add_argument("--only", default="", help="comma list of scenario ids")
ap.add_argument("--reps", type=int, default=2)
ap.add_argument("--rounds", type=int, default=2)
ap.add_argument("--max-calls", type=int, required=True)
ap.add_argument("--pace", type=float, default=8.0)
ap.add_argument("--dry-run", action="store_true")
ap.add_argument("--report-only", action="store_true", help="no model calls: rebuild the report from all saved runs")
a = ap.parse_args()
sc = load(a.scenarios)
all_sc = list(sc)
if a.only:
    keep = set(a.only.split(","))
    sc = [s for s in sc if s["id"] in keep]
need = len(sc) * 2 * a.reps * a.rounds * 2 * 2
print(f"{len(sc)} scenarios x 2 conditions x {a.reps} reps x {a.rounds} rounds: worst-case live calls {need} (cap {a.max_calls})")
if a.dry_run:
    sys.exit(0)
SAVE = "experiments/stress_sessions"
if a.report_only:
    pass
elif need > a.max_calls:
    sys.exit("cap too low for the whole run: lower --reps/--rounds, use --only, or raise --max-calls (finished calls are cached, so you can run in parts)")
calls = 0
if not a.report_only:
    eng = Engine(a.db, a.provider, a.model, max_calls=a.max_calls, pace=a.pace, save_dir=SAVE, start_thread=False, support_checks=False)
    if eng.mode != "live":
        sys.exit("set the API key in this terminal first (GROQ_API_KEY)")
    run(eng, sc, a.reps, a.rounds)
    calls = eng.calls_used
rows = rows_from_disk(SAVE, all_sc, a.reps)       # every saved run, not only this command's
summary = summarize(rows)
meta = {"model": a.model, "provider": a.provider, "scenarios": len({r["scenario"] for r in rows}), "reps": a.reps, "rounds": a.rounds}
os.makedirs("experiments/stress", exist_ok=True)
tag = f"experiments/stress/{a.provider}-{a.model.replace('/', '_')}"
json.dump({"meta": meta, "summary": summary, "rows": rows}, open(tag + ".json", "w", encoding="utf-8"), indent=1)
open(tag + ".md", "w", encoding="utf-8").write(markdown(summary, meta))
print(open(tag + ".md", encoding="utf-8").read())
print(f"live calls used: {calls}; wrote {tag}.json and {tag}.md")
