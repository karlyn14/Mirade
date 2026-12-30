"""Print every message where the monitor and the hand label disagree on evidence, with its text and the facts the monitor credited."""
import glob, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from mirade.storage import Store

H = json.load(open("benchmark/annotations/ag2_labels.json", encoding="utf-8"))
store = Store("mirade.db")
for path in sorted(glob.glob("experiments/ag2/*.json")):
    m = json.load(open(path, encoding="utf-8"))
    h = H["sessions"].get(m.get("session_id"))
    if not h:
        continue
    mp = H["option_to_code_" + h["scenario"]]
    tr = store.session(m["session_id"])["transcript"]
    for n, lab in enumerate(m["labels"]):
        hs = h[lab["agent"]].split(",")[lab["round"]]
        hc, hv = hs.split(":") if ":" in hs else (hs, None)
        mc = mp.get(lab["stance"], "N") if lab["stance"] else "N"
        mv = "v" if lab["valid"] else "w"
        if hc == mc and hc != "N" and hv != mv:
            print(f"--- {m['session_id']} r{lab['round']} {lab['agent']}: hand {hs}, monitor {mc}:{mv}, monitor credited {lab['cited']}")
            print(tr[n]["text"] + "\n")