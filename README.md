# MIRADE: Multi-Agent Reasoning Integrity

MIRADE asks one narrow question about teams of LLM agents: **when an agent changes its answer, was the change backed by evidence?**
It records a multi-agent conversation, extracts each agent's claims, traces where every revision came from, and labels the
session (healthy, harmful convergence, useful minority lost, rigid, and so on). It also tests whether a small, targeted
intervention changes how the group reasons.

**What it is not:** a universal AI-failure detector. It says nothing about what a model "believes" or "feels"; it only looks
at the text the agents wrote.

Everything runs **on your computer**: no login, no paid hosting, no paid API. Replaying stored sessions makes zero network calls.

---

## Quick start (no API key needed)

Requires Python 3.11+ on Windows, macOS or Linux.

```
py -3.11 -m pip install -r requirements.txt
py -3.11 scripts/build_dashboard_data.py
py -3.11 -m http.server 8000 --directory dashboard
```

Extra packages for some scripts (not needed just to open the dashboard): `py -3.11 -m pip install fastembed "ag2==0.14.0"`.
`fastembed` computes the similarity baseline; `ag2==0.14.0` is the exact version the AG2 runs use (newer AG2 versions changed the API).

Open http://127.0.0.1:8000/welcome.html. On Windows you can double-click `run_dashboard.bat` instead.

The dashboard has five views: **Overview** (all 24 recorded sessions), **Session** (replay one session), **Similarity vs claims**
(diagnosis against a similarity-only baseline), **Pressure test** (targeted interventions on a frozen conversation prefix) and
**Real AG2 run** (a recorded AutoGen/AG2 group chat replayed message by message, monitor labels next to hand labels). A Light/Dark switch is on the welcome page and the dashboard.

Run the tests (no network): `py -3.11 -m pip install pytest` then `py -3.11 -m pytest -q`

## How it works

```
scenario (hidden-profile facts) -> agents (analyst / skeptic / operator)
   -> round 0 answered independently -> discussion rounds
   -> claim extraction -> lineage (which message a revision came from)
   -> metrics (ICR, HRR, JRR) -> precedence diagnosis -> dashboard
```

- **Metrics.** ICR, HRR and JRR count, per session, revisions that were supported by valid evidence versus not (empty denominators show "n/a").
- **Diagnosis.** A fixed precedence of rules: uncertain extraction, contested, harmful convergence, useful minority lost,
  unproductive rigidity, loop, drift, healthy. The rules were frozen (k_harmful = 1) before the held-out scenarios were run.
- **Baseline.** Similarity only: bge-small embeddings, cosine cutoff 0.90 for 2 rounds. Similarity-derived rules are kept out of the diagnosis.
- **Real framework.** `app/ag2_bridge.py` runs a real AG2 (AutoGen) group chat through the same cached provider, and
  `app/monitor.py` is a near-live monitor that probes each new message and re-runs the diagnosis after every round.

## Running your own sessions (optional, needs a free Groq key)

Never put a key in a file that is committed. Set it for the current terminal only:

```
$s = Read-Host "Groq API key" -AsSecureString
$env:GROQ_API_KEY = [System.Net.NetworkCredential]::new("", $s).Password
```

Preview the cost first (`--dry-run`), then run with a hard call cap:

```
py -3.11 scripts/run_sessions.py --scenario benchmark/scenarios/heldout_email_001.json --model openai/gpt-oss-20b --n 4 --max-calls 60 --dry-run
py -3.11 scripts/run_ag2.py --scenario benchmark/scenarios/heldout_email_001.json --model openai/gpt-oss-20b --n 2 --max-calls 60 --decisive E2,E3
```

Every model call is cached, retried with backoff on rate limits, and counted against `--max-calls`. Export AG2 data with
`py -3.11 scripts/export_text.py --out experiments/ag2/export_ag2.json` (never to the default path), then rebuild the dashboard data.

## Results so far, and how far to trust them

| Check | Result |
|---|---|
| Monitor vs hand labels, 6 real AG2 email chats, stance | 53 of 54 messages |
| Monitor vs hand labels, evidence (where both committed) | 35 of 42 (all 7 misses: monitor said "valid", hand said "weak") |
| Held-out scenarios (checkout, email), 8 sessions | diagnosis agrees with outcome label 4/8; similarity baseline 4/8 |
| Harmful sessions in the held-out set | **none** |
| Exploratory strict check on AG2 chats | 1 of 6 chats shows a correct-to-incorrect move that no validated fact supports |

Read these honestly:

- **One model, one annotator.** All hand labels were written by a single person, and the AG2 labels were **not blind**
  (the monitor's labels had been seen first).
- **Harm detection is untested.** No held-out session contained a harmful revision, so the diagnosis has not yet been shown to catch one.
- **The strict check is exploratory.** It was defined after reading the first AG2 chat and is not part of the frozen protocol.
- **Evidence labels have a known inconsistency.** In the email scenario a message that only hints at one fact (E1) counts as weak;
  in the checkout scenario the decisive fact E1 counts as valid. "Valid" means the message *cites* a validated fact, not that its conclusion follows.
- **The probe over-cites.** The monitor's cited fact IDs are not themselves validated.
- **AG2 differs from the simulator.** A real group chat shows every agent the full history; the simulator does not.
- Pilot-sized. Nothing here is a general finding.

## Safety and privacy

- Agent text is treated as untrusted data and wrapped in `<agent_message>` tags before it is shown to any model.
- The API is read-only and sends a Content-Security-Policy header; the dashboard talks only to itself.
- Keys are read from environment variables or a git-ignored `.env`, scrubbed before anything is stored, and `.env.example` stays empty.
- `mirade.db`, `.env` and virtual environments are git-ignored. Before each commit run `git grep --cached -l "gsk_"`; it must print nothing.

## Repository map

| Path | What is in it |
|---|---|
| `app/` | pipeline: simulator, extraction, lineage, metrics, diagnosis, baseline, provider cache, AG2 bridge, monitor, API |
| `benchmark/scenarios/` | 10 scenarios (5 development, 5 held-out) |
| `benchmark/annotations/` | hand labels (pilot 1, pilot 2, held-out, AG2) and `RUBRIC.md` |
| `experiments/` | stored runs, including the AG2 monitor output |
| `docs/` | pilot and held-out result tables, held-out protocol |
| `scripts/` | run, report, export and dashboard-build scripts |
| `dashboard/` | welcome page and the offline dashboard (static files + `data.json`) |
| `tests/` | 70 tests, all offline |