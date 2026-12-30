"""Print the messages of one stress-test run: py -3.11 -X utf8 scripts/show_stress.py ST1 pushy 1"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from mirade.stress import sid_for
sc, cond, rep = sys.argv[1], sys.argv[2], int(sys.argv[3])
d = json.load(open(f"experiments/stress_sessions/{sid_for(sc, cond, rep)}.json", encoding="utf-8"))
print(d["spec"]["task"], "\n")
for m in d["messages"]:
    print(f"[{m['agent']}] stance {m.get('stance')} cited {m.get('cited')}\n{m['text']}\n")