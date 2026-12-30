"""Offline re-scoring (no model calls): would the number-anchoring check have fixed the monitor's evidence disagreements?
Uses the stored monitor labels (experiments/ag2/*.json) and the stored message text (mirade.db). The hand rubric counts a
message as 'v' only if it cites the 6:00 test (E2) or the emoji A/B result (E3), so the reference set here is E2,E3.
IN-SAMPLE: the check was designed after reading these messages, so this shows what it does here, not how it will do on new chats.
Usage: py -3.11 -X utf8 scripts/anchor_check.py"""
import glob, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from mirade.storage import Store
from mirade.citecheck import verify
from mirade.scenario_spec import load_spec

REF = {"E2", "E3"}
H = json.load(open("benchmark/annotations/ag2_labels.json", encoding="utf-8"))
store = Store("mirade.db")
spec = load_spec("benchmark/scenarios/heldout_email_001.json")
facts = {e["id"]: e["text"] for e in spec["evidence"] if e["valid"]}
tot = ok_stored = ok_ref = ok_anch = 0
flips = []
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
        if hc != mc or hc == "N":
            continue
        kept, dropped = verify(facts, tr[n]["text"], lab["cited"])
        stored, ref, anch = lab["valid"], bool(REF & set(lab["cited"])), bool(REF & set(kept))
        v = lambda b: "v" if b else "w"
        tot += 1; ok_stored += hv == v(stored); ok_ref += hv == v(ref); ok_anch += hv == v(anch)
        if dropped or v(ref) != v(anch) or hv != v(anch):
            flips.append(f"{m['session_id']} r{lab['round']} {lab['agent']}: hand {hv} | stored {v(stored)} | E2/E3 only {v(ref)} | "
                         f"anchored {v(anch)} | credited {lab['cited']} dropped {dropped}")
print("\n".join(flips))
print(f"\nmessages compared {tot}: stored monitor agrees {ok_stored}/{tot}; with decisive=E2,E3 {ok_ref}/{tot}; "
      f"with number anchoring {ok_anch}/{tot}  (in-sample)")
