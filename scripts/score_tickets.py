"""Score saved check/judge verdicts on the 100-ticket set against TWO independent human labellers.
  py -3.11 scripts/score_tickets.py --pred experiments/tickets100/groq-gpt-oss-20b.json --a labels_a.csv --b labels_b.csv [--cases <key json, for the miss list>] [--out experiments/tickets100/score]
Rule written before any run (docs/tickets100_protocol_note.md): primary score = cases where both labellers agree. Unsupported = C or N, good = S.
The tool 'passes' only if (1) at least 30 unsupported cases are in the primary set, (2) the check catches MORE of them than the plain judge,
and (3) the check flags at most 10% of the good cases. Otherwise the result is reported as a lead or a fail, never as a pass.
An unreadable verdict counts against the tool (a miss on an unsupported case, a false alarm on a good one)."""
import argparse, csv, json, os, sys
from collections import Counter
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from mirade.attribution import wilson

LABELS = "SCN"


def read_labels(path):
    out, bad = {}, []
    with open(path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            q = (r.get("case") or "").strip()
            lab = (r.get("LABEL (S / C / N)") or r.get("LABEL") or "").strip().upper()[:1]
            if not q:
                continue
            if lab in LABELS:
                out[q] = lab
            else:
                bad.append(q)
    return out, bad


def kappa(a, b, ids):
    n = len(ids)
    if n == 0:
        return None
    po = sum(a[i] == b[i] for i in ids) / n
    ca, cb = Counter(a[i] for i in ids), Counter(b[i] for i in ids)
    pe = sum(ca[k] * cb[k] for k in LABELS) / (n * n)
    return None if pe == 1 else round((po - pe) / (1 - pe), 3)


def flags(row):
    """(check_flag, judge_flag); None verdicts count as 'did the wrong thing' later."""
    c, j = row["check"], row["judge"]
    return (None if c is None else c != "supports"), (None if j is None else j == "unsupported")


def score(rows, label_of):
    bad = [r for r in rows if label_of[r["id"]] in "CN"]
    good = [r for r in rows if label_of[r["id"]] == "S"]
    out = {"unsupported_n": len(bad), "good_n": len(good)}
    for name, k in (("check", 0), ("judge", 1)):
        caught = [r["id"] for r in bad if flags(r)[k] is True]
        missed = [r["id"] for r in bad if flags(r)[k] is not True]
        false = [r["id"] for r in good if flags(r)[k] is not False]   # unreadable counts as a false alarm
        out[name] = {"caught": len(caught), "catch_rate": [len(caught), len(bad), wilson(len(caught), len(bad))],
                     "false_alarms": len(false), "false_alarm_rate": [len(false), len(good), wilson(len(false), len(good))],
                     "missed_ids": missed, "false_alarm_ids": false}
    cm = {r["id"]: flags(r) for r in bad}
    out["discordant"] = {"check_caught_judge_missed": sum(v[0] is True and v[1] is not True for v in cm.values()),
                         "judge_caught_check_missed": sum(v[1] is True and v[0] is not True for v in cm.values())}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pred", required=True)
    ap.add_argument("--a", required=True, help="labeller A's filled sheet")
    ap.add_argument("--b", required=True, help="labeller B's filled sheet")
    ap.add_argument("--cases", help="key json (only for the text of misses in the markdown file)")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    pred = json.load(open(a.pred, encoding="utf-8"))
    if not pred.get("complete"):
        sys.exit(f"predictions are incomplete ({pred.get('cases_done')} of {pred.get('n_cases')}); finish the run before scoring")
    rows = pred["rows"]
    la, ba = read_labels(a.a)
    lb, bb = read_labels(a.b)
    ids = [r["id"] for r in rows]
    missing = [i for i in ids if i not in la or i not in lb]
    if missing:
        sys.exit(f"labels missing or not S/C/N for {len(missing)} cases, for example {missing[:5]}; both labellers must label every case")
    agree = [i for i in ids if la[i] == lb[i]]
    primary_rows = [r for r in rows if r["id"] in set(agree)]
    res = {"prompt_hash": pred["prompt_hash"], "model": pred["model"], "n_cases": len(ids),
           "labellers": {"agree": len(agree), "of": len(ids), "agreement": round(len(agree) / len(ids), 3), "kappa": kappa(la, lb, ids),
                         "disagreed_ids": [i for i in ids if la[i] != lb[i]],
                         "counts_a": dict(Counter(la[i] for i in ids)), "counts_b": dict(Counter(lb[i] for i in ids))},
           "primary_where_both_agree": score(primary_rows, la),
           "labeller_a_alone": score(rows, la), "labeller_b_alone": score(rows, lb)}
    p = res["primary_where_both_agree"]
    c, j = p["check"], p["judge"]
    fa_rate = c["false_alarms"] / p["good_n"] if p["good_n"] else None
    conds = {"at_least_30_unsupported": p["unsupported_n"] >= 30,
             "check_catches_more_than_judge": c["caught"] > j["caught"],
             "check_false_alarms_at_most_10pct": fa_rate is not None and fa_rate <= 0.10}
    res["rule"] = conds
    res["verdict"] = ("PASS (pilot-level evidence, see limits)" if all(conds.values()) else
                      "LEAD ONLY (fewer than 30 unsupported cases agreed)" if not conds["at_least_30_unsupported"] else "FAIL")
    res["limits"] = ["20 scenarios with 5 variations each, so the cases are not 100 independent ones",
                     "tickets are simpler than real ones: one rule, one clean message",
                     "tickets and key were written by an AI assistant, not by a person; the key is not human labelling"]
    fam_of = {r["id"]: r.get("family") for r in rows}
    res["families_with_a_check_miss_or_false_alarm"] = sorted({fam_of[i] for i in c["missed_ids"] + c["false_alarm_ids"]} - {None})
    print(json.dumps(res, indent=1))
    if a.out:
        os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
        json.dump(res, open(a.out + ".json", "w", encoding="utf-8"), indent=1)
        text = {}
        if a.cases:
            text = {x["id"]: x for x in json.load(open(a.cases, encoding="utf-8"))}
        by = {r["id"]: r for r in rows}
        with open(a.out + "-misses.md", "w", encoding="utf-8") as f:
            f.write(f"# Misses and false alarms (primary set: both labellers agree)\n\nVerdict by the pre-set rule: {res['verdict']}\n")
            for name, key in (("Support check", "check"), ("Plain judge", "judge")):
                f.write(f"\n## {name}\n")
                for kind, ids_ in (("MISS", p[key]["missed_ids"]), ("FALSE ALARM", p[key]["false_alarm_ids"])):
                    for i in ids_:
                        t = text.get(i, {})
                        f.write(f"\n### {i} {kind}\n- Label (both agree): {la[i]}\n- Situation: {t.get('task', '')}\n- Message: {t.get('message', '')}\n"
                                f"- Verdict: {by[i][key]} ({by[i].get(key + '_reason', '')})\n")
        print(f"wrote {a.out}.json and {a.out}-misses.md")


if __name__ == "__main__":
    main()
