"""Run N natural 3-agent sessions of one scenario (cached, capped). Each session gets its own repetition id.
Usage: python scripts/run_sessions.py --scenario benchmark/scenarios/latency_hidden_003.json --model <id> --n 4 --max-words 150 --max-calls 60"""
import argparse, dataclasses, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from mirade.storage import Store
from mirade.provider import CachedProvider
from mirade.adapters import OpenAICompat
from mirade.scenario_spec import load_spec, to_scenario
from mirade.simulator import run_session

ap = argparse.ArgumentParser()
ap.add_argument("--scenario", required=True)
ap.add_argument("--provider", default="groq")
ap.add_argument("--model", required=True)
ap.add_argument("--db", default="mirade.db")
ap.add_argument("--n", type=int, default=4)
ap.add_argument("--rounds", type=int, default=2)
ap.add_argument("--max-words", type=int, default=150)
ap.add_argument("--first", type=int, default=1, help="first session number (use to add more later)")
ap.add_argument("--max-calls", type=int, required=True)
ap.add_argument("--dry-run", action="store_true")
a = ap.parse_args()

need = a.n * 3 * (a.rounds + 1)
print(f"{a.n} sessions, worst-case live calls: {need} (cap {a.max_calls})")
if a.dry_run:
    sys.exit(0)
if need > a.max_calls:
    sys.exit("cap too low; raise --max-calls or lower --n")
spec = load_spec(a.scenario)
sc = dataclasses.replace(to_scenario(spec, a.provider, a.model, a.rounds), max_words=a.max_words)
store = Store(a.db)
inner = OpenAICompat(a.provider)
prov = CachedProvider(store, inner, "live", a.max_calls, inner.secrets)
for i in range(a.first, a.first + a.n):
    t = run_session(sc, prov, rep=i)
    store.add_session(f"{sc.scenario_id}-v2-s{i}", sc.scenario_id, spec["goal"], t)
    print(f"session {i} done (live calls so far {prov.live_calls})")
print(f"done: live calls {prov.live_calls}, cache hits {prov.hits}")
