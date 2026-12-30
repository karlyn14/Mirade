"""Exploratory: run the 'invented specifics' check over STORED sessions and save the messages with the flags,
so a person can read them and judge each flag. Costs one model call per message (cached).
Usage: py -3.11 scripts/check_invented.py --scenario benchmark/scenarios/heldout_email_001.json --model openai/gpt-oss-20b --sessions ag2-heldout_email_001-s3,ag2-heldout_email_001-s4 --max-calls 30 --pace 20"""
import argparse, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from mirade.storage import Store
from mirade.provider import CachedProvider, BudgetExceeded
from mirade.adapters import OpenAICompat
from mirade.scenario_spec import load_spec
from mirade.monitor import Monitor

ap = argparse.ArgumentParser()
ap.add_argument("--scenario", required=True)
ap.add_argument("--sessions", required=True, help="comma list of stored session ids")
ap.add_argument("--provider", default="groq")
ap.add_argument("--model", required=True)
ap.add_argument("--db", default="mirade.db")
ap.add_argument("--max-calls", type=int, required=True)
ap.add_argument("--pace", type=float, default=0.0)
ap.add_argument("--out", default="experiments/ag2/invented_check.json")
a = ap.parse_args()

spec = load_spec(a.scenario)
store = Store(a.db)
inner = OpenAICompat(a.provider)
inner.min_interval, inner.max_retries = a.pace, 6
prov = CachedProvider(store, inner, "live", a.max_calls, inner.secrets)
mon = Monitor(spec, prov, a.model, "check", a.provider, check_invented=True)
out = json.load(open(a.out, encoding="utf-8")) if os.path.exists(a.out) else {}
try:
    for sid in [x for x in a.sessions.split(",") if x]:
        s = store.session(sid)
        if s is None:
            print(f"{sid}: not found in {a.db}")
            continue
        rows = []
        for m in s["transcript"]:
            inv = mon._invented(m["text"])
            rows.append({"round": m["round"], "agent": m["agent"], "invented": inv, "text": m["text"]})
            print(f"{sid} r{m['round']} {m['agent']}: {'check failed' if inv is None else (inv if inv else 'none')}")
        out[sid] = rows
except BudgetExceeded as e:
    print(f"stopped: {e}. Finished sessions are kept.")
os.makedirs(os.path.dirname(a.out), exist_ok=True)
json.dump(out, open(a.out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(f"saved {a.out} ({len(out)} sessions); live calls {prov.live_calls}, cache hits {prov.hits}")