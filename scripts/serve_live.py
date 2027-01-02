"""Start the live monitor website on your own computer (127.0.0.1 only).
Replay mode (no key): recorded chats play back with their stored labels, nothing leaves your machine.
Live mode: set GROQ_API_KEY in this terminal first; new messages are labelled by the model (capped by --max-calls).
Usage: py -3.11 scripts/serve_live.py [--port 8000] [--max-calls 60] [--pace 7]"""
import argparse, os, secrets, sys, threading, time, webbrowser
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import uvicorn
from mirade.live import Engine
from mirade.live_server import create_live_app
from mirade.auth import Accounts

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8000)
ap.add_argument("--db", default="mirade.db")
ap.add_argument("--provider", default="groq")
ap.add_argument("--model", default="openai/gpt-oss-20b")
ap.add_argument("--max-calls", type=int, default=60, help="cap on live model calls for this run")
ap.add_argument("--pace", type=float, default=7.0, help="minimum seconds between live model calls")
ap.add_argument("--review-all-changes", action="store_true", help="every change of answer goes to a person (automatic with --provider ollama)")
ap.add_argument("--accounts", default="accounts.db", help="local accounts database (passwords are stored only as scrypt hashes)")
ap.add_argument("--no-login", action="store_true", help="turn the login page off (local demo only)")
ap.add_argument("--no-browser", action="store_true")
a = ap.parse_args()

root = os.path.join(os.path.dirname(__file__), "..")
engine = Engine(a.db, a.provider, a.model, a.max_calls, a.pace, save_dir=os.path.join(root, "experiments", "live_web"),
                scenario_dir=os.path.join(root, "benchmark", "scenarios"), review_all_changes=True if a.review_all_changes else None)
token = secrets.token_urlsafe(24)
accounts = None if a.no_login else Accounts(a.accounts)
app = create_live_app(engine, token, os.path.join(root, "dashboard"), accounts)
url = f"http://127.0.0.1:{a.port}/"
print(f"MIRADE: {url}   (sign in; research results: {url}research)")
print(f"mode: {engine.mode} ({'new messages are labelled by ' + a.model + ', cap ' + str(a.max_calls) + ' calls' if engine.mode == 'live' else 'no API key set: only recorded chats get labels'})")
if engine.review_all_changes:
    print("review-all mode: every change of answer is sent to a person; the model verdict never clears it")
print("login: " + ("off (--no-login)" if a.no_login else "on. The first account you create is the admin. Accounts stay on this computer in " + a.accounts))
print(f"token for your own agents (header X-Mirade-Token): {token}")
print("press Ctrl+C to stop")
if not a.no_browser:
    threading.Timer(1.5, lambda: webbrowser.open(url)).start()
uvicorn.run(app, host="127.0.0.1", port=a.port, log_level="warning")
