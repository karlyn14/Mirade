"""Run the support check and the plain-judge baseline on the support-check cases and score them against a labeller's labels.
  dev run (6 cases, my labels):   py -3.11 scripts/run_support_check.py --dev --model openai/gpt-oss-20b --max-calls 20 --pace 8
  test run (30 cases):            py -3.11 scripts/run_support_check.py --labels benchmark/support_check/labels_ai3_new_chat.csv --exclude R8 --model openai/gpt-oss-20b --max-calls 70 --pace 8
Local model: set OLLAMA_API_KEY to any text, then --provider ollama --model <name you pulled>. Calls: 2 per case.
Pass mark (agreed in advance): at most 2 of the 20 bad cases (C or N) slip through, at most 2 of the 10 good cases (S) flagged.
Every miss and false flag is written to the failures file with the message, the cited fact and the verdict."""
import argparse, csv, json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from mirade.storage import Store
from mirade.provider import CachedProvider, BudgetExceeded
from mirade.adapters import OpenAICompat, ProviderError
from mirade.attribution import wilson
from mirade.support_check import (check_request, judge_request, parse_verdict, flagged_by_check, flagged_by_judge,
                               prompt_hash, CHECK_VERSION, JUDGE_VERSION)

D = os.path.join(os.path.dirname(__file__), "..", "benchmark", "support_check")
LABELS = {"S": "supports", "C": "contradicts", "N": "doesnt_decide"}


def read_labels(path):
    order = json.load(open(os.path.join(D, "sheet_order.json"), encoding="utf-8"))
    out, bad = {}, []
    with open(path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            q = (r.get("case") or "").strip()
            lab = (r.get("LABEL (S / C / N)") or r.get("LABEL") or "").strip().upper()[:1]
            if q in order and lab in LABELS:
                out[order[q]] = lab
            elif q in order:
                bad.append(q)
    return out, bad


def score(rows, label_of, flag_key):
    bad = [r for r in rows if label_of[r["id"]] in "CN" and r[flag_key] is not None]
    good = [r for r in rows if label_of[r["id"]] == "S" and r[flag_key] is not None]
    slips = [r for r in bad if not r[flag_key]]
    falses = [r for r in good if r[flag_key]]
    return {"bad_n": len(bad), "slipped": len(slips), "catch_rate": [len(bad) - len(slips), len(bad), wilson(len(bad) - len(slips), len(bad))],
            "good_n": len(good), "false_flags": len(falses), "false_flag_rate": [len(falses), len(good), wilson(len(falses), len(good))],
            "slip_ids": [r["id"] for r in slips], "false_ids": [r["id"] for r in falses]}


def predict_only(a, cases):
    """Run the check and the plain judge on every case and save the verdicts only. Labels are never read, and no author label or case text is written."""
    if not a.out:
        sys.exit("--predict-only needs --out (a path without extension)")
    store = Store(a.db)
    inner = OpenAICompat(a.provider, timeout=a.timeout)
    inner.min_interval, inner.max_retries = a.pace, 6
    prov = CachedProvider(store, inner, "live", a.max_calls, inner.secrets)   # max-calls caps NEW live calls today; cached ones are free
    print(f"cases {len(cases)}, at most {2 * len(cases)} calls in total (cap today {a.max_calls}), prompt hash {prompt_hash()}")
    rows, stopped = [], ""
    try:
        for c in cases:
            v, why = parse_verdict(prov.complete(check_request(a.provider, a.model, c))["text"])
            j, jwhy = parse_verdict(prov.complete(judge_request(a.provider, a.model, c))["text"], ("supported", "unsupported"))
            rows.append({"id": c["id"], "kind": c.get("kind"), "family": c.get("family"), "check": v, "check_reason": why, "judge": j, "judge_reason": jwhy})
            print(f"{c['id']:>5}  check {v}  judge {j}", flush=True)
    except (BudgetExceeded, ProviderError) as e:
        stopped = str(e)[:200]
        print(f"STOPPED: {stopped} ({len(rows)} of {len(cases)} cases done; rerun the same command later to finish, finished calls are cached)")
    res = {"provider": a.provider, "model": a.model, "prompt_hash": prompt_hash(), "versions": [CHECK_VERSION, JUDGE_VERSION],
           "n_cases": len(cases), "cases_done": len(rows), "complete": len(rows) == len(cases), "stopped": stopped, "rows": rows}
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    json.dump(res, open(a.out + ".json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(f"wrote {a.out}.json ({len(rows)} of {len(cases)} cases, complete: {res['complete']})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dev", action="store_true", help="run the 6 dev cases with my labels (prompt sanity check only)")
    ap.add_argument("--labels", help="the labeller's filled-in CSV (required for the test run)")
    ap.add_argument("--cases", help="path to a different cases file (for example the 100-ticket set kept outside the repo)")
    ap.add_argument("--predict-only", action="store_true", help="run both tools and save only their verdicts (no labels needed, no author labels written); "
                    "score later with scripts/score_tickets.py. Stops cleanly at the daily limit; rerun the same command to resume from the cache")
    ap.add_argument("--provider", default="groq")
    ap.add_argument("--model", required=True)
    ap.add_argument("--db", default="mirade.db")
    ap.add_argument("--max-calls", type=int, required=True)
    ap.add_argument("--timeout", type=float, default=60.0, help="seconds to wait for one model reply (raise it for a slow local model)")
    ap.add_argument("--pace", type=float, default=0.0)
    ap.add_argument("--out", default="")
    ap.add_argument("--exclude", default="", help="comma list of case ids dropped from the primary score (disputed cases); they are still run and reported")
    a = ap.parse_args()
    cases = json.load(open(a.cases or os.path.join(D, "dev_cases.json" if a.dev else "cases.json"), encoding="utf-8"))
    if a.predict_only:
        return predict_only(a, cases)
    if a.dev:
        label_of = {c["id"]: c["label"] for c in cases}
    else:
        if not a.labels:
            sys.exit("the test run needs --labels (the independent labeller's CSV)")
        label_of, missing = read_labels(a.labels)
        if missing or len(label_of) != len(cases):
            sys.exit(f"labels missing or not S/C/N for: {missing or 'some cases'} ({len(label_of)} of {len(cases)} read)")
    need = 2 * len(cases)
    print(f"cases {len(cases)}, worst-case live calls {need} (cap {a.max_calls}), prompt hash {prompt_hash()}")
    if need > a.max_calls:
        sys.exit("cap too low; raise --max-calls")
    store = Store(a.db)
    inner = OpenAICompat(a.provider, timeout=a.timeout)
    inner.min_interval, inner.max_retries = a.pace, 6
    prov = CachedProvider(store, inner, "live", a.max_calls, inner.secrets)
    rows = []
    try:
        for c in cases:
            r = {"id": c["id"], "kind": c["kind"], "tags": c["tags"], "label": label_of[c["id"]], "author_label": c["label"]}
            v, why = parse_verdict(prov.complete(check_request(a.provider, a.model, c))["text"])
            r["check"], r["check_reason"], r["check_flag"] = v, why, (None if v is None else flagged_by_check(v))
            j, jwhy = parse_verdict(prov.complete(judge_request(a.provider, a.model, c))["text"], ("supported", "unsupported"))
            r["judge"], r["judge_reason"], r["judge_flag"] = j, jwhy, (None if j is None else flagged_by_judge(j))
            rows.append(r)
            print(f"{c['id']:>4}  label {r['label']}  check {v}  judge {j}", flush=True)
    except (BudgetExceeded, ProviderError) as e:
        print(f"STOPPED: {str(e)[:200]} ({len(rows)} of {len(cases)} cases done; rerun the same command to finish, finished calls are cached)")
    if not rows:
        return
    cmap = {c["id"]: c for c in cases}
    excl = {x.strip() for x in a.exclude.split(",") if x.strip()}
    primary = [r for r in rows if r["id"] not in excl]
    res = {"model": a.model, "provider": a.provider, "dev": a.dev, "prompt_hash": prompt_hash(), "versions": [CHECK_VERSION, JUDGE_VERSION],
           "cases_done": len(rows), "unreadable": [r["id"] for r in rows if r["check"] is None or r["judge"] is None],
           "excluded_from_primary": sorted(excl),
           "check": score(primary, label_of, "check_flag"), "judge": score(primary, label_of, "judge_flag"),
           "all_cases": {"check": score(rows, label_of, "check_flag"), "judge": score(rows, label_of, "judge_flag")},
           "excluded_rows": {r["id"]: {"label": r["label"], "check": r["check"], "judge": r["judge"]} for r in rows if r["id"] in excl},
           "pass_mark": "at most 2 of 20 bad cases slip through and at most 2 of 10 good cases flagged"}
    ch = res["check"]
    res["pass"] = None if a.dev else (len(rows) == len(cases) and ch["slipped"] <= 2 and ch["false_flags"] <= 2)   # the pass mark belongs to the 30-case test only
    res["three_way"] = {}
    for r in rows:
        res["three_way"].setdefault(r["label"], {}).setdefault(r["check"] or "unreadable", 0)
        res["three_way"][r["label"]][r["check"] or "unreadable"] += 1
    res["by_kind"] = {k: score([r for r in rows if r["kind"] == k], label_of, "check_flag") for k in sorted({r["kind"] for r in rows})}
    if not a.dev:
        res["author_vs_labeller_disagreements"] = [r["id"] for r in rows if r["label"] != r["author_label"]]
    os.makedirs("experiments/support_check", exist_ok=True)
    base = a.out or f"experiments/support_check/{'dev' if a.dev else 'test'}-{a.provider}-{a.model.replace('/', '_').replace(':', '_')}"
    json.dump({"summary": res, "rows": rows}, open(base + ".json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    with open(base + "-failures.md", "w", encoding="utf-8") as f:
        f.write(f"# Failures: {a.provider} / {a.model} (prompt hash {prompt_hash()})\n\nLabel S = supports, C = contradicts, N = doesn't decide. "
                "A miss is a C or N case the tool passed. A false flag is an S case the tool flagged.\n")
        for name, key, flag in (("Support check", "check", "check_flag"), ("Plain judge", "judge", "judge_flag")):
            f.write(f"\n## {name}\n")
            n = 0
            for r in rows:
                c = cmap[r["id"]]
                kind = "MISS" if r["label"] in "CN" and r[flag] is False else "FALSE FLAG" if r["label"] == "S" and r[flag] else None
                if kind:
                    n += 1
                    cited = "; ".join(f"{x['id']}: {x['text']}" for x in c["facts"] if x["id"] in c["cited"])
                    f.write(f"\n### {r['id']} ({c['kind']}) {kind}\n- Situation: {c['task']}\n- New answer: {c['new']}: {c['options'][c['new']]}\n"
                            f"- Message: {c['message']}\n- Cited: {cited}\n- Labeller's label: {r['label']}\n- Tool verdict: {r[key]} ({r[key + '_reason']})\n")
            if n == 0:
                f.write("\nNo misses or false flags.\n")
    print(json.dumps({k: res[k] for k in ("check", "judge", "pass", "three_way", "unreadable")}, indent=1))
    print(f"wrote {base}.json and {base}-failures.md")


if __name__ == "__main__":
    main()
