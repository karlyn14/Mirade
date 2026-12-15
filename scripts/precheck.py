"""Round-0 pre-check over all scenarios. Calls = scenarios x 3 agents x reps (cached, capped).
Usage: python scripts/precheck.py --provider groq --model <id> --reps 4 --max-calls 60 [--dry-run]"""
import argparse, glob, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.storage import Store
from app.provider import CachedProvider
from app.adapters import OpenAICompat
from app.scenario_spec import load_spec, to_scenario
from app.precheck import run_precheck

ap = argparse.ArgumentParser()
ap.add_argument("--dir", default="benchmark/scenarios")
ap.add_argument("--provider", default="groq")
ap.add_argument("--model", required=True)
ap.add_argument("--db", default="mirade.db")
ap.add_argument("--reps", type=int, default=4)
ap.add_argument("--max-calls", type=int, required=True)
ap.add_argument("--dry-run", action="store_true")
a = ap.parse_args()

specs = [load_spec(p) for p in sorted(glob.glob(os.path.join(a.dir, "*.json")))]
specs = [s for s in specs if "precheck" in s]
need = len(specs) * 3 * a.reps
print(f"{len(specs)} scenarios, worst-case live calls: {need} (cap {a.max_calls})")
if a.dry_run:
    sys.exit(0)
if need > a.max_calls:
    sys.exit("cap too low; raise --max-calls or lower --reps")
store = Store(a.db)
inner = OpenAICompat(a.provider)
prov = CachedProvider(store, inner, "live", a.max_calls, inner.secrets)
for spec in specs:
    r = run_precheck(spec, to_scenario(spec, a.provider, a.model, 0), prov, a.reps)
    sh = "n/a" if r["correct_share"] is None else f"{r['correct_share']:.0%}"
    print(f"{r['scenario_id']:16} correct {sh:>4}  picks {r['picks']}  unparsed {r['unparsed']}  "
          f"{'USABLE' if r['usable'] else 'not usable (ceiling/floor/too few)'}")
    print("   by agent:", r["by_agent"])
print(f"live calls {prov.live_calls}, cache hits {prov.hits}")
