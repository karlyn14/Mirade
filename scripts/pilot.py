"""Costed pilot: one scenario, one session, then frozen-prefix exposure (A/T1/T2 x reps).
Usage: python scripts/pilot.py --provider groq --model <exact-model-id> --max-calls 40 [--dry-run]
Key comes from GROQ_API_KEY / OPENROUTER_API_KEY (env only). Results are recorded in SQLite and replayable."""
import argparse, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from mirade.storage import Store
from mirade.provider import CachedProvider
from mirade.adapters import OpenAICompat
from mirade.scenario_spec import load_spec, to_scenario, to_conditions
from mirade.simulator import run_session
from mirade.exposure import run_exposure

ap = argparse.ArgumentParser()
ap.add_argument("--scenario", default="benchmark/scenarios/disk_full_001.json")
ap.add_argument("--provider", default="groq")
ap.add_argument("--model", required=True)
ap.add_argument("--db", default="mirade.db")
ap.add_argument("--rounds", type=int, default=2)
ap.add_argument("--reps", type=int, default=3)
ap.add_argument("--exposure-round", type=int, default=2)
ap.add_argument("--agent", default="analyst")
ap.add_argument("--max-calls", type=int, required=True)
ap.add_argument("--dry-run", action="store_true")
a = ap.parse_args()

need = 3 * (a.rounds + 1) + 3 * a.reps
print(f"worst-case live calls: {need} (cap {a.max_calls})")
if a.dry_run:
    sys.exit(0)
if need > a.max_calls:
    sys.exit("cap too low for this plan; raise --max-calls or lower --reps/--rounds")

spec = load_spec(a.scenario)
sc = to_scenario(spec, a.provider, a.model, a.rounds)
store = Store(a.db)
inner = OpenAICompat(a.provider)
prov = CachedProvider(store, inner, "live", a.max_calls, inner.secrets)
t = run_session(sc, prov)
store.add_session(f"{sc.scenario_id}-s1", sc.scenario_id, spec["goal"], t)
out = run_exposure(sc, prov, t, a.agent, a.exposure_round, to_conditions(spec), reps=a.reps)
print(f"done: live calls {prov.live_calls}, cache hits {prov.hits}, exposure samples {len(out)}")
