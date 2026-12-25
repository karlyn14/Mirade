"""Compare the monitor's automatic labels (experiments/ag2/*.json) with hand labels (benchmark/annotations/ag2_labels.json).
Stance agreement: every message. Evidence agreement: messages where both sides committed to an answer.
Usage: py -3.11 scripts/compare_labels.py"""
import glob, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
H = json.load(open("benchmark/annotations/ag2_labels.json", encoding="utf-8"))
st_tot = st_ok = ev_tot = ev_ok = 0
for path in sorted(glob.glob("experiments/ag2/*.json")):
    m = json.load(open(path, encoding="utf-8"))
    h = H["sessions"].get(m.get("session_id"))
    if not h:
        continue
    mp = H["option_to_code_" + h["scenario"]]
    print(m["session_id"], "(round, agent: hand | monitor)")
    for lab in m["labels"]:
        hs = h[lab["agent"]].split(",")[lab["round"]]
        hc, hv = hs.split(":") if ":" in hs else (hs, None)
        mc = mp.get(lab["stance"], "N") if lab["stance"] else "N"
        mv = "v" if lab["valid"] else "w"
        st_tot += 1; st_ok += hc == mc
        flag = ""
        if hc != mc:
            flag = "  <-- stance differs"
        elif hc != "N":
            ev_tot += 1; ev_ok += hv == mv
            if hv != mv:
                flag = "  <-- evidence differs"
        print(f"  r{lab['round']} {lab['agent']}: {hs} | {mc}:{mv}{flag}")
print(f"\nstance agreement {st_ok}/{st_tot}; evidence agreement {ev_ok}/{ev_tot} (single annotator, pilot size)")
