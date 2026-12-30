"""Print one stored message: py -3.11 -X utf8 scripts/show_message.py <session_id> <round> <agent>"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from mirade.storage import Store
sid, rnd, agent = sys.argv[1], int(sys.argv[2]), sys.argv[3]
for m in Store("mirade.db").session(sid)["transcript"]:
    if m["round"] == rnd and m["agent"] == agent:
        print(m["text"])