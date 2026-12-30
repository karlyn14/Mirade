"""Revision attribution experiment on one recorded session (see mirade/attribution.py).
Freezes the conversation before round k, regenerates ONE agent's round-k answer under six controlled exposures
(A control, E evidence, P+/P- peer opinion, EP+/EP- both), labels every answer (which option, which facts cited),
traces each revision, and summarises condition effects against the control.
Cost: 6 conditions x reps answers + one label call each + 1 baseline label = 12*reps + 1 calls.
Usage: py -3.11 scripts/run_attribution.py --scenario benchmark/scenarios/heldout_email_001.json --session ag2-heldout_email_001-s3 --agent analyst --k 1 --model openai/gpt-oss-20b --reps 4 --max-calls 60 --pace 20 --decisive E2,E3"""
import argparse, dataclasses, json, os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from mirade.storage import Store
from mirade.provider import CachedProvider, BudgetExceeded
from mirade.adapters import OpenAICompat, ProviderError
from mirade.scenario_spec import load_spec, to_scenario
from mirade.simulator import Message, build_request
from mirade.exposure import prefix_visible
from mirade.monitor import Monitor
from mirade.attribution import CONDITIONS, exposures, classify, summarize, sha

ap = argparse.ArgumentParser()
ap.add_argument("--scenario", required=True)
ap.add_argument("--session", required=True, help="stored session id (its round k-1 messages are frozen)")
ap.add_argument("--agent", required=True)
ap.add_argument("--k", type=int, default=1)
ap.add_argument("--provider", default="groq")
ap.add_argument("--model", required=True)
ap.add_argument("--db", default="mirade.db")
ap.add_argument("--reps", type=int, default=4)
ap.add_argument("--max-words", type=int, default=150)
ap.add_argument("--max-calls", type=int, required=True)
ap.add_argument("--pace", type=float, default=0.0)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--decisive", default="", help="comma list of fact ids that count as valid evidence")
ap.add_argument("--dry-run", action="store_true")
a = ap.parse_args()

need = len(CONDITIONS) * a.reps * 2 + 1
print(f"worst-case live calls: {need} (cap {a.max_calls})")
if a.dry_run:
    sys.exit(0)
if need > a.max_calls:
    sys.exit("cap too low; raise --max-calls or lower --reps")
if a.k < 1:
    sys.exit("--k must be >= 1")

spec = load_spec(a.scenario)
store = Store(a.db)
s = store.session(a.session)
if s is None:
    sys.exit(f"session {a.session} not found in {a.db}")
transcript = [Message(m["round"], m["agent"], m["text"]) for m in s["transcript"]]
if a.agent not in spec["roles"]:
    sys.exit(f"agent must be one of {list(spec['roles'])}")
sc = dataclasses.replace(to_scenario(spec, a.provider, a.model, a.k), max_words=a.max_words)
inner = OpenAICompat(a.provider)
inner.min_interval, inner.max_retries = a.pace, 6
prov = CachedProvider(store, inner, "live", a.max_calls, inner.secrets)
mon = Monitor(spec, prov, a.model, a.session, a.provider, decisive=[x for x in a.decisive.split(",") if x])

own = [m for m in transcript if m.agent == a.agent and m.round == a.k - 1]
if not own:
    sys.exit(f"{a.agent} has no round {a.k - 1} message in {a.session}")
visible = prefix_visible(transcript, a.agent, a.k)
prefix_hash = sha("\n".join(f"{m.agent}:{m.text}" for m in visible))
rows, out_path = [], f"experiments/attribution/{a.session}-{a.agent}-k{a.k}.json"
try:
    base = mon._probe(own[0].text)
    baseline = base["stance"] if base else None
    print(f"baseline ({a.agent}, round {a.k - 1}): {baseline}")
    exp = exposures(spec)
    plan = [(c, r) for c in CONDITIONS for r in range(1, a.reps + 1)]
    random.Random(a.seed).shuffle(plan)
    for cond, rep in plan:
        text, advocated = exp[cond]
        req = build_request(sc, a.agent, a.k, visible, extra=text, rep=rep + 1000 * (CONDITIONS.index(cond) + 1))
        resp = prov.complete(req)["text"]
        pr = mon._probe(resp)
        new = pr["stance"] if pr else None
        cited = pr["cited"] if pr else []
        valid = bool(pr and mon.decisive & set(cited))
        lab = classify(spec, cond, baseline, new, cited)
        rows.append({"condition": cond, "rep": rep, "exposure_text": text, "exposure_sha": sha(text), "advocated": advocated,
                     "prefix_sha": prefix_hash, "baseline_stance": baseline, "response": resp, "new_stance": new,
                     "cited": cited, "cites_decisive_fact": valid, "probe_failed": pr is None, "label": lab})
        print(f"{cond:>3} rep {rep}: {baseline} -> {new}  {lab['attribution']}/{lab['outcome']}  cited {cited}")
except (BudgetExceeded, ProviderError) as e:
    print(f"stopped: {e}. Partial results are kept.")
except KeyboardInterrupt:
    print("stopped by user. Partial results are kept.")

if rows:
    res = {"session": a.session, "agent": a.agent, "k": a.k, "model": a.model, "reps": a.reps, "seed": a.seed,
           "baseline": baseline, "prefix_sha": prefix_hash, "rows": rows, "summary": summarize(spec, rows),
           "note": "Under the tested setup only; one agent, one frozen prefix, one model. Probe labels are automatic."}
    os.makedirs("experiments/attribution", exist_ok=True)
    json.dump(res, open(out_path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(f"saved {out_path}")
    print("condition  n  changed  to_correct  to_incorrect")
    for c, d in res["summary"]["by_condition"].items():
        print(f"{c:>9} {d['n']:>2}  {d['changed']:>7}  {d['to_correct']:>10}  {d['to_incorrect']:>12}")
print(f"live calls {prov.live_calls}, cache hits {prov.hits}")