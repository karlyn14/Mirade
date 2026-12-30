"""Recompute the revised (Problem Solver vs Verifier) summary from the saved MAST run. No model calls, no data files needed.
  py -3.11 scripts/mast_ps_only.py [experiments/mast/mmlu-ollama-llama3.2_3b.json]"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from mirade.mast_mmlu import summarise_ps
path = sys.argv[1] if len(sys.argv) > 1 else "experiments/mast/mmlu-ollama-llama3.2_3b.json"
data = json.load(open(path, encoding="utf-8"))
res = summarise_ps(data["rows"])
print(json.dumps(res, indent=1))
out = path.replace(".json", "-ps-only.json")
json.dump(res, open(out, "w", encoding="utf-8"), indent=1)
print("wrote", out)
