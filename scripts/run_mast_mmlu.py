"""Real-trace check: public MAST AG2 MMLU traces + the public MMLU test set. A model reads each solver's answer letter; the
script then counts how often the Verifier dropped the right answer when the two solvers disagreed.
  py -3.11 scripts/run_mast_mmlu.py --mast "<MAD_full_dataset json>" --mmlu "<mmlu_test.jsonl>" --provider ollama --model llama3.2:3b --max-calls 400
Local model: set OLLAMA_API_KEY to any text first. Calls: at most 2 per trace (about 336). Finished calls are cached, so a stopped run resumes.
Use --limit 20 first for a quick trial. The data files stay OUTSIDE the project folder (they are large and not ours)."""
import argparse, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from mirade.storage import Store
from mirade.provider import CachedProvider, BudgetExceeded
from mirade.adapters import OpenAICompat, ProviderError
from mirade.mast_mmlu import (split_msgs, build_index, question_of, gold_for, pattern_letter, final_letter, msg_text,
                           extract_request, parse_letter, summarise, SOLVERS, L)

ap = argparse.ArgumentParser()
ap.add_argument("--mast", required=True)
ap.add_argument("--mmlu", required=True)
ap.add_argument("--key", default="AG2_MMLU_GPT4o_Mini")
ap.add_argument("--provider", default="ollama")
ap.add_argument("--model", required=True)
ap.add_argument("--db", default="mirade.db")
ap.add_argument("--max-calls", type=int, required=True)
ap.add_argument("--pace", type=float, default=0.0)
ap.add_argument("--timeout", type=float, default=60.0, help="seconds to wait for one model reply (raise it for a slow local model)")
ap.add_argument("--limit", type=int, default=0, help="only the first N traces (trial run)")
ap.add_argument("--out", default="")
a = ap.parse_args()

mast = json.load(open(a.mast, encoding="utf-8"))
mmlu = [json.loads(x) for x in open(a.mmlu, encoding="utf-8")]
traces = [x for x in mast if x["trace"]["key"] == a.key]
traces = traces[:a.limit] if a.limit else traces
idx = build_index(mmlu)
need = 2 * len(traces)
print(f"{len(traces)} traces, worst-case model calls {need} (cap {a.max_calls}), extraction prompt {os.path.basename('mmlu-extract-v1')}")
if need > a.max_calls:
    sys.exit("cap too low; raise --max-calls or use --limit")
inner = OpenAICompat(a.provider, timeout=a.timeout)
inner.min_interval, inner.max_retries = a.pace, 6
prov = CachedProvider(Store(a.db), inner, "live", a.max_calls, inner.secrets)
rows, stopped = [], False
try:
    for i, x in enumerate(traces):
        ms = split_msgs(x["trace"]["trajectory"])
        g, subj = gold_for(ms, idx)
        q, opts = question_of(ms)
        row = {"i": i, "trace_id": x["trace_id"], "subject": subj, "gold": g, "final": final_letter(ms), "solvers": {}}
        for m in ms[1:]:
            n = m.get("name")
            if n in SOLVERS and n not in row["solvers"]:
                t = msg_text(m)
                got = parse_letter(prov.complete(extract_request(a.provider, a.model, q, opts, t))["text"])
                row["solvers"][n] = {"pattern": pattern_letter(t), "model": got}
        rows.append(row)
        if (i + 1) % 20 == 0:
            print(f"  {i + 1} / {len(traces)} traces", flush=True)
except (BudgetExceeded, ProviderError) as e:
    stopped = True
    print(f"STOPPED: {str(e)[:200]} ({len(rows)} of {len(traces)} traces done; rerun the same command to finish, finished calls are cached)")
if not rows:
    sys.exit()
s = summarise(rows)
s.update({"model": a.model, "provider": a.provider, "complete": not stopped, "source": "public MAST-Data AG2 MMLU traces + public MMLU test set"})
print(json.dumps(s, indent=1))
os.makedirs("experiments/mast", exist_ok=True)
base = a.out or f"experiments/mast/mmlu-{a.provider}-{a.model.replace('/', '_').replace(':', '_')}"
json.dump({"summary": s, "rows": rows}, open(base + ".json", "w", encoding="utf-8"), indent=1)
print("wrote", base + ".json")
