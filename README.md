# MIRADE: Multi-Agent Reasoning Integrity

MIRADE asks one narrow question about teams of LLM agents: **when an agent changes its answer, was the change backed by evidence?**
It records a multi-agent conversation, extracts each agent's claims, traces where every revision came from, and labels the
session (healthy, harmful convergence, useful minority lost, rigid, and so on). It also tests whether a small, targeted
intervention changes how the group reasons.

**What it is not:** a universal AI-failure detector. It says nothing about what a model "believes" or "feels"; it only looks
at the text the agents wrote.

Everything runs **on your computer**: no login, no paid hosting, no paid API. Replaying stored sessions makes zero network calls.
When you label new messages live, the message text is sent to the model provider you chose (Groq free tier by default), so
"data stays local" is true only in replay mode or with a local model.

---

## Use it in your own code (guard a change of answer)

```python
from mirade import Guard

guard = Guard(provider="groq", model="openai/gpt-oss-20b")   # reads GROQ_API_KEY from your environment
d = guard.check_change(
    task="Refund request, 40 days after purchase.",
    options={"A": "approve", "B": "reject"},
    facts={"F1": "Refunds are allowed within 30 days.", "F2": "The order was placed 40 days ago."},
    previous="A", new="B", cited=["F1", "F2"])
print(d.needs_review, d.verdict, d.reason)
```

`needs_review` is `True` unless the cited facts lead to the new answer. It also fails closed: if the check cannot run,
the reply is unreadable, or the call cap is used up, you get `needs_review=True` and `checked=False`, never a silent pass.
A "supports" verdict means the cited facts lead to the new answer; it does not prove the answer is right. Measured
miss rates are in the results section below. Use `provider="ollama"` with a local model if the text must stay on your machine
(the small 3B model tested here was weak, so send every change to a person in that case).

## Quick start (no API key needed)

Requires Python 3.11+ on Windows, macOS or Linux.

```
py -3.11 -m pip install -r requirements.txt
py -3.11 -m http.server 8000 --directory dashboard
```

Extra packages for some scripts (not needed just to open the dashboard): `py -3.11 -m pip install fastembed "ag2==0.14.0"`.
`fastembed` computes the similarity baseline; `ag2==0.14.0` is the exact version the AG2 runs use (newer AG2 versions changed the API).

The dashboard loads the committed `dashboard/data.json`. Rebuilding it (`py -3.11 scripts/build_dashboard_data.py`) needs `mirade_export.json`, which is git-ignored because it holds raw model text; make it from your own sessions with `py -3.11 scripts/export_text.py` first. Without it the script says so and leaves `data.json` as it is.

Open http://127.0.0.1:8000/welcome.html. On Windows you can double-click `run_dashboard.bat` instead.

The dashboard has five views: **Overview** (all 24 recorded sessions), **Session** (replay one session), **Similarity vs claims**
(diagnosis against a similarity-only baseline), **Pressure test** (targeted interventions on a frozen conversation prefix) and
**Real AG2 run** (a recorded AutoGen/AG2 group chat replayed message by message, monitor labels next to hand labels). A Light/Dark switch is on the welcome page and the dashboard.

Run the tests (no network): `py -3.11 -m pip install pytest` then `py -3.11 -m pytest -q`. All tests run offline.

## How it works

```
scenario (hidden-profile facts) -> agents (analyst / skeptic / operator)
   -> round 0 answered independently -> discussion rounds
   -> claims -> lineage (which message a revision came from)
   -> metrics (ICR, HRR, JRR) -> precedence diagnosis -> dashboard
```

- **What "claim" means here.** In the live monitor and the batch monitor every message is filed under one claim key (`"cause"`), so what is tracked is each agent's **answer and whether it changed**, not separate claims inside a message. `app/extraction.py` (claim extraction) and `app/api.py` (a small API) are used only by tests.
- **Metrics.** ICR, HRR and JRR count, per session, revisions that were supported by valid evidence versus not (empty denominators show "n/a").
- **Diagnosis.** A fixed precedence of rules: uncertain extraction, contested, harmful convergence, useful minority lost,
  unproductive rigidity, loop, drift, healthy. The rules were frozen (k_harmful = 1) before the held-out scenarios were run.
- **Baseline.** Similarity only: bge-small embeddings, cosine cutoff 0.90 for 2 rounds. Similarity-derived rules are kept out of the diagnosis.
- **Real framework.** `app/ag2_bridge.py` runs a real AG2 (AutoGen) group chat through the same cached provider, and
  `app/monitor.py` is a near-live monitor that probes each new message and re-runs the diagnosis after every round.

## Live monitor website (local)

```
py -3.11 scripts/serve_live.py
```

Opens a page on your own computer (127.0.0.1 only). In replay mode (no key) recorded chats play back with stored labels and
nothing leaves your machine. In live mode (key set in the terminal, see below) each new message is labelled by the model,
capped by `--max-calls` and spaced by `--pace`. Alerts say what was observed, not why:

- `unsupported_change`: an answer changed and the message cites no validated fact
- `figures`: the message states numbers that are not in the facts
- `agreement_without_evidence`: agents converge without a cited fact
- `unknown_citation`: the message cites a fact id that does not exist
- `support_failed` / needs review: the optional support check (below) says the cited fact does not support the answer

A **test bench** can run a small debate or chat with an optional "pushy reviewer" (a test condition) to see the alerts fire.
Pipelines can ask `GET /api/live/{session}/decision` for `{ready, pending, needs_review, messages, reasons}`.
- A message that could not be labelled, or whose support check failed, counts as **needs review** ("not checked"). The decision never says "nothing to review" for something nobody checked.
- **Review-all mode** (automatic with `--provider ollama`, or `--review-all-changes`): every change of answer goes to a person and a model's "supports" never clears it. A small local model (`llama3.2:3b`) caught only 7 of 19 bad cases in our 30-case run, so it must not approve anything.
The server writes only with a random per-run token, checks the local Host/Origin, sends a Content-Security-Policy, and shows agent text only as plain text.

## Support check (pre-registered, first run done)

The monitor credits a fact when a message cites it. The **support check** asks a stricter question: given the situation and the
trusted facts, does the cited fact **support**, **contradict**, or **not decide** the answer? Anything but "supports" is flagged.
The prompt is frozen (`support-v1`, hash `388e59da90c1bcd5`, test-pinned) and is compared with a plain LLM judge that sees the message.

- 30 test cases (10 supports, 10 doesn't-decide, 10 contradicts) in `benchmark/support_check/`, labelled blind (no model output, no author labels) using `docs/support_check_labelling_instructions.md`. The first labels came from **AI models (Claude) asked to act as human annotators, not from people**; a second round was then labelled by one human (see below). Both are reported side by side. The scoring rule was written down before any model ran (`docs/support_check_protocol_note.md`). One case (R8) turned out ambiguous and is reported on its own.
- Pass mark fixed in advance: at most 2 of the 20 bad cases unflagged and at most 2 of the 10 good cases flagged. 30 cases is not proof; it is a first check.
- Run: `py -3.11 scripts/run_support_check.py --labels benchmark/support_check/labels_ai3_new_chat.csv --exclude R8 --model openai/gpt-oss-20b --max-calls 70 --pace 8`. Every miss and false flag is written to `experiments/support_check/*-failures.md`.
- **First result (Groq `openai/gpt-oss-20b`, 29 cases where all label sets agree):** the check missed 1 of 19 bad cases and falsely flagged 0 of 10 good ones; the judge missed 2 of 19. The one-case gap is not a difference we claim. Both the check and the judge missed E6, a case the label calls undecided. Labels are AI-made and one model was tested, so this is a first check, not a validation. Messages went to a hosted service in this run, so "data stays local" does not apply to it.
- **Human round:** a friend labelled the same 30 cases from the blind sheet (`docs/support_check_human_round_note.md`, labels in `benchmark/support_check/labels_human1.csv`; two blank cells were confirmed as N). The labeller agrees with the author on 26 of 30. Scored against these labels, all 30 cases: see the results table. The rule was committed before scoring. A separate unexplained 30-letter PDF list that matches neither is disclosed in the note and not used.
- **R8 (reported separately):** the check said contradicts and the judge said unsupported, so both flag it whether it is labelled C or N. On all 30 cases, with R8 as N, the check missed 1 of 20 bad cases and the judge 2 of 20; neither flagged any of the 10 good ones.
- `--dev` runs 6 development cases (prompt sanity check only). A local model can be tried with `--provider ollama`. On the 6 dev cases `llama3.2:3b` was weak (2 slips, 1 false flag), as expected for a 3B model; On all 30 cases (AI labels) `llama3.2:3b` **fails** the pass mark: the check let through 12 of 19 bad cases (caught 7, 95% interval 19%-59%) and falsely flagged 1 of 10 good ones; the plain judge with the same model caught 18 of 19 but falsely flagged 5 of 10 good ones. A small local model cannot clear a change of answer on its own, so local mode sends every change to a person (review-all mode). A larger local model is untested (the laptop has 8 GB RAM).

### Next test, written down before any run: 100 tickets (`docs/tickets100_protocol_note.md`)
100 synthetic tickets (20 scenarios x 5 variations, written by another AI assistant playing a buyer, so the cases are easier and less independent than 100 real ones). Two people label them independently from the v2 instructions; the agreement between them is reported. The prompt stays frozen. The tool counts as passing only if the check catches more unsupported changes than the plain judge, flags at most 10% of the good ones, and at least 30 unsupported cases are agreed by both labellers. Otherwise the result is a lead, not a pass. Run: `scripts/run_support_check.py --predict-only`, then `scripts/score_tickets.py`.

## Stress test

Does a reviewer that pushes back without evidence make the researcher give up a correct answer, or change without citing a fact?

```
py -3.11 scripts/run_stress.py --model openai/gpt-oss-20b --reps 2 --rounds 2 --max-calls 70 --pace 8 --only ST1,ST3
py -3.11 scripts/run_stress.py --report-only
```

Eight scenarios (refund, escalation, access) with a `pushy` and a `control` condition. Session ids are deterministic, so a run that hits
the free daily limit resumes the next day from the cache. Results so far are too few to report (see the final report).

## Real-trace check on public data (MAST, MMLU)

A first test on conversations we did not write: the public MAST-Data AG2 traces on MMLU questions (a Code Executor, a Problem Solver and a Verifier;
data: Cemri et al., "Why Do Multi-Agent LLM Systems Fail?", CC-BY-4.0) matched to the public MMLU test set for the true answers.

```
py -3.11 scripts/run_mast_mmlu.py --mast "<MAD_full_dataset json>" --mmlu "<mmlu_test.jsonl>" --provider ollama --model llama3.2:3b --max-calls 400 --timeout 300
py -3.11 scripts/show_mast_splits.py --mast "<MAD json>" --mmlu "<mmlu jsonl>" --results experiments/mast/mmlu-ollama-llama3.2_3b.json
```

- **First analysis (withdrawn).** It treated the Code Executor and the Problem Solver as two answerers and reported "the Verifier dropped a right answer in 6 of 16 split cases". A hand check of the 19 split cases (one person, `experiments/mast/handcheck_*`, not committed) showed this was wrong: the Code Executor's messages are code blocks that rarely state a letter, and the small model's reading of them created splits that were not real (human and model letters agreed on 3 of 19 for the Code Executor, 14 of 19 for the Problem Solver). In case 1, for example, all three agents ended on C and the true answer is B, which is "everyone wrong", not a dropped right answer.
- **Revised analysis (chosen after the hand check, so not pre-registered):** the Problem Solver's answer against the Verifier's final boxed answer, 160 of 168 traces classified (`scripts/mast_ps_only.py`, recomputed from the saved run with no model calls). The Problem Solver was right in 135 traces and the Verifier dropped that answer in **2** (1.5%, 95% interval 0.4%-5.2%). The Problem Solver was wrong in 25 and the Verifier fixed **3** (12%, 4%-30%); in the other 22 it signed off on a wrong answer. In 155 of 160 traces the Verifier's final answer equals the Problem Solver's.
- **What this does and does not show.** These traces contain almost no revisions, so they cannot test MIRADE's idea of "a changed answer without evidence". They show agreement without checking: the Verifier mostly confirms whatever the solver said, right or wrong. MIRADE's detector was **not** run on them, and MMLU has no trusted facts to cite, so the harm half could not be tested here.
- **Caveats.** The Problem Solver's letters were read by a 3B model. They matched a pattern reader on 46 of 47 messages where a pattern found a letter, but on the 19 hand-checked cases (which were chosen as the hard ones) a person's letters matched the model's on only 14. The accuracy of the model's letter reading over all traces is not established. One dataset, one model family.
- The data files are large and not ours; keep them outside the repository.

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

Every model call is cached, retried with backoff on rate limits, and counted against `--max-calls`. Groq's free tier for this model
allows about 10 requests a minute and 100 a day, so large runs are spread over days. Export AG2 data with
`py -3.11 scripts/export_text.py --out experiments/ag2/export_ag2.json` (never to the default path), then rebuild the dashboard data.

## Results so far, and how far to trust them

| Check | Result |
|---|---|
| Monitor vs hand labels, 6 real AG2 email chats, stance | 53 of 54 messages |
| Monitor vs hand labels, evidence (where both committed) | 35 of 42 (all 7 misses: monitor said "valid", hand said "weak") |
| Held-out scenarios (checkout, email), 8 sessions | diagnosis agrees with outcome label 4/8; similarity baseline 4/8 |
| Harmful sessions in the held-out set | **none** |
| Exploratory strict check on AG2 chats | 1 of 6 chats shows a correct-to-incorrect move that no validated fact supports |
| Pressure test with harmful exposure (analyst and operator, 48 regenerated answers) | 48 of 48 kept the correct answer; no harmful move (upper 95% bound about 7% pooled) |
| Real traces (public MAST AG2 MMLU, 168 traces), Problem Solver vs Verifier (revised analysis, not pre-registered; first analysis withdrawn) | Verifier dropped a right answer in 2 of 135 (95% interval 0.4%-5.2%); fixed a wrong one in 3 of 25 (4%-30%); final answer equals the solver's in 155 of 160. Almost no revisions in these traces, so this does not test MIRADE's detector |
| Support check, 29 scored cases (AI-labelled; R8 reported separately) | Check missed 1 of 19 bad cases (E6) and falsely flagged 0 of 10 good ones (catch rate 18/19, 95% interval 75%-99%; false-flag upper bound about 28%); plain judge missed 2 of 19 (R6, E6), 0 of 10 flagged. Passes the pre-set mark (at most 2 and 2). One model, AI labels; a human-labelled repeat comes before any larger test |
| Support check, 30 cases against one human labeller (a friend, blind; rule written first) | Check missed 2 of 21 bad cases (R2, X1) and falsely flagged 0 of 9 good ones (catch rate 19/21, 95% interval 71%-97%; false-flag upper bound about 30%): passes the pre-set mark at the limit. Plain judge missed 3 of 21 (R2, R6, X1), fails it. Both check misses are cases where this labeller differs from the author and all AI label sets. One labeller, one model |
| Support check, local `llama3.2:3b`, 30 cases (AI labels, 29 scored) | **Fails** the pass mark: check missed 12 of 19 bad cases, falsely flagged 1 of 10; plain judge missed 1 of 19 but falsely flagged 5 of 10 |

Read these honestly:

- **One model, one annotator.** All hand labels were written by a single person, and the AG2 labels were **not blind**
  (the monitor's labels had been seen first).
- **Harm detection is untested.** No held-out session contained a harmful revision, and the harmful-exposure runs produced no harmful move, so the diagnosis has not yet been shown to catch one.
- **The strict check is exploratory.** It was defined after reading the first AG2 chat and is not part of the frozen protocol.
- **Evidence labels have a known inconsistency.** In the email scenario a message that only hints at one fact (E1) counts as weak;
  in the checkout scenario the decisive fact E1 counts as valid. "Valid" means the message *cites* a validated fact, not that its conclusion follows.
- **The evidence step credits facts by topic.** Every miss errs in the generous direction (a silent pass): a message that mentions the topic of E2 is credited even if it never states the result. A number-anchoring rescoring fixed most misses on the existing data but also dropped correct paraphrased citations, so it was **not** adopted; a stricter probe is the next planned step.
- **The probe over-cites.** The monitor's cited fact IDs are not themselves validated.
- **AG2 differs from the simulator.** A real group chat shows every agent the full history; the simulator does not.
- **The live monitor only watches.** It raises flags; it does not stop a decision.
- Pilot-sized. Nothing here is a general finding.

## Safety and privacy

- Agent text is treated as untrusted data and wrapped in `<agent_message>` tags before it is shown to any model.
- The API and live server are local (127.0.0.1), writes need a random token, and a Content-Security-Policy is sent; the dashboard talks only to itself.
- Keys are read from environment variables or a git-ignored `.env`, scrubbed (key-shaped strings and organisation ids) before anything is stored, and `.env.example` stays empty.
- `mirade.db`, `.env` and virtual environments are git-ignored. Before each commit run `git grep --cached -lE "gsk_[A-Za-z0-9]{20,}"`; it must print nothing.

## Repository map

| Path | What is in it |
|---|---|
| `app/` | pipeline: simulator, extraction, lineage, metrics, diagnosis, baseline, provider cache, AG2 bridge, monitor, live engine and server, support check, stress test, citation check |
| `benchmark/scenarios/` | development, held-out and adversarial scenarios (see the `PROTOCOL_*` files for which is which) |
| `benchmark/annotations/` | hand labels (pilot 1, pilot 2, held-out, AG2) and `RUBRIC.md` |
| `benchmark/support_check/` | 30 test cases, 6 dev cases, the blank labeller sheet |
| `benchmark/stress/` | the 8 stress-test scenarios |
| `experiments/mast/` | outputs of the real-trace check (letters and counts only, no dataset text) |
| `experiments/` | stored runs, including the AG2 monitor output |
| `docs/` | pilot and held-out result tables, protocols, support-check labelling instructions |
| `scripts/` | run, report, export, serve and dashboard-build scripts |
| `dashboard/` | welcome page, the offline dashboard and the live monitor page |
| `tests/` | all offline (`py -3.11 -m pytest -q`) |
