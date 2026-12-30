"""Monitor ANY multi-agent team (AG2, CrewAI, LangGraph, your own code) from a JSONL transcript.
Each line is one message:  {"agent": "analyst", "text": "..."}     (optional last line: {"end": true})
The monitor labels every message as it arrives (which answer it names, which validated fact it cites) and
re-runs the frozen diagnosis after each full round. --follow keeps reading while the agents are still writing.
Needs a scenario spec for the task (options + validated facts); that is how MIRADE knows what "supported" means.
Usage: py -3.11 scripts/monitor_log.py --scenario benchmark/scenarios/heldout_email_001.json --log run.jsonl --model openai/gpt-oss-20b --max-calls 40 [--follow]"""
import argparse, json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from mirade.storage import Store
from mirade.provider import CachedProvider, BudgetExceeded
from mirade.adapters import OpenAICompat
from mirade.scenario_spec import load_spec
from mirade.simulator import Message
from mirade.monitor import Monitor

MAX_CHARS = 4000     # longer messages are cut before they reach the probe

ap = argparse.ArgumentParser()
ap.add_argument("--scenario", required=True)
ap.add_argument("--log", required=True, help="JSONL transcript (one {agent, text} per line)")
ap.add_argument("--provider", default="groq")
ap.add_argument("--model", required=True)
ap.add_argument("--db", default="mirade.db")
ap.add_argument("--session-id", default="")
ap.add_argument("--agents", default="", help="comma list of agent names in speaking order (default: the scenario's roles)")
ap.add_argument("--decisive", default="", help="comma list of fact ids that count as valid evidence")
ap.add_argument("--max-calls", type=int, required=True)
ap.add_argument("--pace", type=float, default=0.0, help="minimum seconds between live model calls (use when two programs share one free key)")
ap.add_argument("--follow", action="store_true", help="keep reading while the log grows; stop at {\"end\": true}")
ap.add_argument("--idle-timeout", type=float, default=120.0, help="with --follow, stop after this many idle seconds")
ap.add_argument("--check-invented", action="store_true", help="exploratory: also flag specific facts a message makes up (one extra call per message)")
ap.add_argument("--probe", default="probe-v2", choices=["probe-v2", "probe-v3"], help="probe-v3 (stricter): a fact counts only if the message quotes what it says")
ap.add_argument("--no-save", action="store_true")
a = ap.parse_args()

spec = load_spec(a.scenario)
agents = [x for x in a.agents.split(",") if x] or list(spec["roles"])
sid = a.session_id or f"live-{spec['scenario_id']}-{os.path.splitext(os.path.basename(a.log))[0]}"
store = Store(a.db)
inner = OpenAICompat(a.provider)
inner.min_interval, inner.max_retries = a.pace, 6
prov = CachedProvider(store, inner, "live", a.max_calls, inner.secrets)
mon = Monitor(spec, prov, a.model, sid, a.provider, agents, decisive=[x for x in a.decisive.split(",") if x], check_invented=a.check_invented, probe=a.probe)
seen, transcript = 0, []


def new_lines():
    """Return the complete new lines since last call (a half-written last line waits for the next call)."""
    global seen
    if not os.path.exists(a.log):
        return []
    with open(a.log, "rb") as f:
        f.seek(seen)
        data = f.read()
    cut = data.rfind(b"\n") + 1
    seen += cut
    return data[:cut].decode("utf-8", "replace").splitlines()


def handle(line) -> bool:
    """Process one log line; return True when the log says the run has ended."""
    line = line.strip()
    if not line:
        return False
    try:
        d = json.loads(line)
    except ValueError:
        print(f"skipped a line that is not JSON: {line[:60]!r}")
        return False
    if d.get("end"):
        return True
    ag, text = d.get("agent"), d.get("text")
    if not isinstance(ag, str) or not isinstance(text, str):
        print("skipped a line without 'agent' and 'text'")
        return False
    if ag not in agents:
        print(f"ignored a message from '{ag}' (not one of {agents})")
        return False
    text = text[:MAX_CHARS]
    transcript.append(Message(len(transcript) // len(agents), ag, text))
    mon.on_message(ag, text)
    return False


print(f"monitoring {a.log} as {sid} (agents: {', '.join(agents)}; cap {a.max_calls} live calls)")
ended, idle = False, 0.0
try:
    while not ended:
        got = new_lines()
        for ln in got:
            if handle(ln):
                ended = True
                break
        if ended or not a.follow:
            break
        idle = 0.0 if got else idle + 1.0
        if idle >= a.idle_timeout:
            print("no new messages; stopping")
            break
        time.sleep(1.0)
except BudgetExceeded as e:
    print(f"stopped: {e}. Partial results are kept.")
except KeyboardInterrupt:
    print("stopped by user. Partial results are kept.")

if mon.labels:
    s = mon.summary()
    s["source"] = "log"
    print(f"{sid}: {len(mon.labels)} messages, diagnosis {s['diagnosis']['primary']}, HRR {s['metrics']['hrr']}, "
          f"JRR {s['metrics']['jrr']}, harmful revisions {s['harmful_revisions']}")
    if not a.no_save:
        os.makedirs("experiments/live", exist_ok=True)
        json.dump(s, open(f"experiments/live/{sid}.json", "w", encoding="utf-8"), indent=1)
        store.add_session(sid, spec["scenario_id"], spec["goal"], transcript)
        print(f"saved experiments/live/{sid}.json")
else:
    print("no messages were monitored")
print(f"live calls {prov.live_calls}, cache hits {prov.hits}")
