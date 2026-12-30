"""Write the cases where the two solvers disagreed (or both were wrong) into a readable file plus a blank sheet, so a PERSON can
check what the model read. Nothing here calls a model.
  py -3.11 scripts/show_mast_splits.py --mast "<MAD json>" --mmlu "<mmlu_test.jsonl>" --results experiments/mast/mmlu-ollama-llama3.2_3b.json
Outputs: experiments/mast/handcheck_cases.md (read this), experiments/mast/handcheck_sheet.csv (fill in YOUR letters; it holds no
model letters, so you are not nudged) and experiments/mast/handcheck_key.csv (the model's letters; do not open it until you are done)."""
import argparse, csv, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from mirade.mast_mmlu import split_msgs, question_of, msg_text, SOLVERS, L, classify

ap = argparse.ArgumentParser()
ap.add_argument("--mast", required=True)
ap.add_argument("--mmlu", required=True)
ap.add_argument("--results", required=True)
ap.add_argument("--key", default="AG2_MMLU_GPT4o_Mini")
ap.add_argument("--head", type=int, default=700)
ap.add_argument("--tail", type=int, default=900)
a = ap.parse_args()

mast = [x for x in json.load(open(a.mast, encoding="utf-8")) if x["trace"]["key"] == a.key]
res = json.load(open(a.results, encoding="utf-8"))
SHOW = ("split_verifier_dropped_right", "split_verifier_kept_right", "split_both_wrong")
picked = [(r, classify(r)) for r in res["rows"] if classify(r) in SHOW]
picked.sort(key=lambda p: (SHOW.index(p[1]), p[0]["i"]))


def clip(t):
    return t if len(t) <= a.head + a.tail else t[:a.head] + "\n[... middle left out ...]\n" + t[-a.tail:]


os.makedirs("experiments/mast", exist_ok=True)
blanks = []
md, rows = [f"# Hand check: {len(picked)} cases where the two solvers disagreed\n",
            "For each case, read each solver's message and write down which option IT concludes (A, B, C, D, or none).",
            "Fill in handcheck_sheet.csv with YOUR letters. Do not open handcheck_key.csv until you are done. The true answer is shown only for context.\n"], []
for n, (r, cls) in enumerate(picked, 1):
    ms = split_msgs(mast[r["i"]]["trace"]["trajectory"])
    q, opts = question_of(ms)
    md.append(f"\n---\n## Case {n}  (trace {r['i']}, {r['subject']}) [{cls}]\n\n**Question:** {q}\n\n**Options:** {opts}\n")
    md.append(f"**True answer (MMLU): {L[r['gold']]}**    **Verifier's final answer: {r['final']}**\n")
    row = {"case": n, "trace_i": r["i"], "class": cls, "true": L[r["gold"]], "verifier_final": r["final"]}
    blank = {"case": n}
    for name in SOLVERS:
        m = next((m for m in ms[1:] if m.get("name") == name), None)
        md.append(f"\n### {name}\n\n```\n{clip(msg_text(m)) if m else '(no message)'}\n```\n")
        s = r["solvers"].get(name, {})
        short = name.replace("Agent_", "")
        row[f"{short}_model_read"], row[f"{short}_pattern_read"] = s.get("model"), s.get("pattern")
        blank[f"{short}_YOUR_LETTER"] = ""
    rows.append(row); blanks.append(blank)
open("experiments/mast/handcheck_cases.md", "w", encoding="utf-8").write("\n".join(md))
for path, data in (("experiments/mast/handcheck_sheet.csv", blanks), ("experiments/mast/handcheck_key.csv", rows)):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0]) if data else ["case"])
        w.writeheader(); w.writerows(data)
print(f"{len(picked)} cases written: read handcheck_cases.md, fill in handcheck_sheet.csv, leave handcheck_key.csv closed until done")
