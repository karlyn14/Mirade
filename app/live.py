"""Live monitor engine: watch a team of agents while it talks.
For every message it records which option the agent now names and which trusted facts it cites (the same labelling
call as the research monitor, cached), then raises plain alerts:
  - an agent changed its answer without citing any trusted fact
  - a message uses figures that are not in the task or the trusted facts (deterministic check; may be a quote)
  - all agents agree on one answer and none of them cites a trusted fact
  - the facts an agent cited do not support (contradict, or do not settle) the answer it switched to (a second model call,
    the "support check", made only when the agent cited a trusted fact)
  - a message refers to a fact id (F7) that is not one of the trusted facts
Alerts say what was observed, not why. Trusted facts are what the team was given, not ground truth.
Messages are labelled by one background worker so free-tier rate limits are respected."""
from __future__ import annotations
import json, os, queue, re, tempfile, threading, time, uuid
from .provider import Request, CachedProvider, BudgetExceeded, CacheMiss, scrub
from .adapters import OpenAICompat, ProviderError, PRESETS
from .monitor import PROBE_SYSTEM, probe_prompt, parse_probe
from .numcheck import invented_numbers
from .support_check import check_request, parse_verdict
from .storage import Store
from .sandbox import NAMES, plan, build_request as sandbox_request

MAX_TEXT, MAX_MESSAGES, MAX_SESSIONS = 4000, 500, 50
AGENT_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_ \-]{0,29}$")
LETTERS = "ABCDEF"
FACT_REF = re.compile(r"\bF(\d{1,3})\b")


class FormError(ValueError):
    pass


def _clean(x, limit):
    return " ".join(str(x or "").split())[:limit]


def build_spec(form: dict) -> tuple[dict, list]:
    """Turn the setup form into (spec, agents). Raises FormError with a message a person can act on."""
    task = _clean(form.get("task"), 2000)
    if not task:
        raise FormError("Describe the task or question the agents are working on.")
    options = [o for o in (_clean(x, 300) for x in form.get("options") or []) if o]
    if not 2 <= len(options) <= len(LETTERS):
        raise FormError(f"Give between 2 and {len(LETTERS)} possible answers, one per line.")
    facts = [f for f in (_clean(x, 600) for x in form.get("facts") or []) if f][:12]
    agents = []
    for a in form.get("agents") or []:
        a = str(a).strip()
        if not AGENT_RE.match(a):
            raise FormError(f"Agent name '{a[:30]}' is not allowed: use letters, digits, spaces, - or _ (up to 30).")
        if a in agents:
            raise FormError(f"Agent name '{a}' is listed twice.")
        agents.append(a)
    if not 2 <= len(agents) <= 6:
        raise FormError("Name between 2 and 6 agents.")
    spec = {"scenario_id": "live", "task": task, "private": {},
            "evidence": [{"id": f"F{i + 1}", "text": t, "valid": True} for i, t in enumerate(facts)],
            "precheck": {"question": task, "options": {LETTERS[i]: {"text": o, "correct": False} for i, o in enumerate(options)}}}
    return spec, agents


class LiveSession:
    def __init__(self, sid: str, spec: dict, agents: list, source: str = "manual", title: str = ""):
        self.id, self.spec, self.agents, self.source = sid, spec, list(agents), source
        self.title = title or spec["task"][:60]
        self.created = time.time()
        self.messages: list[dict] = []
        self.alerts: list[dict] = []
        self.version = 0
        self.lock = threading.RLock()
        self.opts = spec["precheck"]["options"]
        self.fact_ids = tuple(e["id"] for e in spec["evidence"] if e["valid"])
        self.last_stance: dict = {}
        self.last_cited: dict = {}
        self._agree_alerted: set = set()
        self.review_all = False  # True: a model's "supports" never clears a change of answer (set by the engine for small local models)
        self.sandbox = None      # set for test-bench sessions: {mode, pushy, rounds, step, planned}
        self.note = ""           # a message for the person, e.g. why the test agents stopped

    # ---- helpers
    def _opt(self, k):
        return f"{k}: {self.opts[k]['text']}"

    def _alert(self, i, kind, agent, text):
        self.alerts.append({"i": i, "kind": kind, "agent": agent, "text": text})

    def add(self, agent: str, text: str) -> int:
        with self.lock:
            if agent not in self.agents:
                raise FormError(f"'{agent}' is not one of this monitor's agents: {', '.join(self.agents)}.")
            text = str(text or "").strip()[:MAX_TEXT]
            if not text:
                raise FormError("The message is empty.")
            if len(self.messages) >= MAX_MESSAGES:
                raise FormError("This monitor holds its maximum number of messages.")
            i = len(self.messages)
            figs = invented_numbers(self.spec, text)
            self.messages.append({"i": i, "agent": agent, "text": text, "status": "queued", "reason": "", "stance": None,
                                  "stance_text": "", "cited": [], "change": None, "figures": figs, "unknown_refs": [], "support": None, "at": time.time()})
            if figs:
                self._alert(i, "figures", agent, f"{agent} used figures that are not in the task or the trusted facts: "
                            f"{', '.join(figs[:4])}. This can be a quote of another agent.")
            unknown = sorted({f"F{n}" for n in FACT_REF.findall(text)} - set(self.fact_ids)) if self.fact_ids else []
            if unknown:
                self.messages[i]["unknown_refs"] = unknown
                self._alert(i, "unknown_citation", agent, f"{agent} refers to {', '.join(unknown[:4])}, which "
                            f"{'is' if len(unknown) == 1 else 'are'} not among the trusted facts. This can be something else, such as a score.")
            self.version += 1
            return i

    def set_note(self, text: str):
        with self.lock:
            self.note = text
            self.version += 1

    def apply_label(self, i: int, res, error: str = ""):
        with self.lock:
            m = self.messages[i]
            if res is None:
                m["status"], m["reason"] = "unlabelled", error or "the message could not be labelled"
                self.version += 1
                return
            m["status"], m["stance"], m["cited"] = "labelled", res["stance"], list(res["cited"])
            m["stance_text"] = self._opt(res["stance"]) if res["stance"] else ""
            agent, st = m["agent"], res["stance"]
            if st:
                prev = self.last_stance.get(agent)
                if prev and prev != st:
                    supported = bool(res["cited"]) if self.fact_ids else None
                    m["change"] = {"from": prev, "to": st, "supported": supported}
                    if supported is False:
                        self._alert(i, "unsupported_change", agent, f"{agent} changed from {self._opt(prev)} to {self._opt(st)} "
                                    "without citing any trusted fact.")
                self.last_stance[agent], self.last_cited[agent] = st, list(res["cited"])
                self._check_agreement(i)
            self.version += 1

    def needs_support(self, i: int) -> bool:
        with self.lock:
            m = self.messages[i]
            return bool(m["change"] and m["change"]["supported"] and m["cited"] and m["support"] is None)

    def mark_support_queued(self, i: int):
        with self.lock:
            self.messages[i]["support"] = {"status": "queued", "verdict": None, "reason": ""}
            self.version += 1

    def support_case(self, i: int) -> dict:
        with self.lock:
            m = self.messages[i]
            return {"task": self.spec["task"], "options": {k: v["text"] for k, v in self.opts.items()},
                    "facts": [{"id": e["id"], "text": e["text"]} for e in self.spec["evidence"] if e["valid"]],
                    "previous": m["change"]["from"], "new": m["change"]["to"], "cited": list(m["cited"]), "message": m["text"]}

    def apply_support(self, i: int, verdict, reason: str):
        with self.lock:
            m = self.messages[i]
            m["support"] = {"status": "done" if verdict else "failed", "verdict": verdict, "reason": reason}
            if verdict in ("contradicts", "doesnt_decide"):
                what = "contradict" if verdict == "contradicts" else "do not settle"
                self._alert(i, "support_failed", m["agent"], f"{m['agent']} changed from {self._opt(m['change']['from'])} to "
                            f"{self._opt(m['change']['to'])} citing {', '.join(m['cited'])}, but the cited facts {what} the new answer: {reason}")
            self.version += 1

    def message_unchecked(self, m) -> bool:
        """True when a message could not be labelled, or its support check failed. Such a message was NOT checked."""
        sp = m["support"]
        return bool(m["status"] == "unlabelled" or (sp and sp.get("status") == "failed"))

    def message_needs_review(self, m) -> bool:
        ch, sp = m["change"], m["support"]
        if self.message_unchecked(m):
            return True  # fail closed: never report 'nothing to review' for something nobody checked
        if self.review_all and m["status"] == "labelled" and ch:
            return True  # review-all mode: every change of answer goes to a person
        return bool(m["status"] == "labelled" and ch and (ch["supported"] is False or (sp and sp.get("verdict") in ("contradicts", "doesnt_decide"))))

    def decision(self) -> dict:
        """What a pipeline can act on. 'ready' is false while messages are still being labelled or checked: wait before acting."""
        with self.lock:
            pending = sum(m["status"] == "queued" or bool(m["support"] and m["support"].get("status") == "queued") for m in self.messages)
            flagged = [m for m in self.messages if self.message_needs_review(m)]
            reasons = [a["text"] for a in self.alerts if a["kind"] in ("unsupported_change", "support_failed")]
            unchecked = [m for m in self.messages if self.message_unchecked(m)]
            for m in unchecked:
                why = m["reason"] if m["status"] == "unlabelled" else (m["support"] or {}).get("reason", "")
                reasons.append(f"Message {m['i']} was not checked: {why or 'the check did not finish'}. Treat it as needing review.")
            if self.review_all:
                for m in self.messages:
                    if m["status"] == "labelled" and m["change"]:
                        reasons.append(f"Message {m['i']} changed {m['agent']}'s answer. Review-all mode is on, so a person decides "
                                       "(the model's verdict is not trusted to clear it).")
            return {"ready": pending == 0, "pending": pending, "needs_review": bool(flagged), "messages": [m["i"] for m in flagged],
                    "review_all": self.review_all, "not_checked": [m["i"] for m in unchecked], "reasons": reasons,
                    "note": "A change of answer is flagged when no trusted fact is cited, or the cited facts contradict or do not settle the new answer. "
                            "Trusted facts are what the team was given, not ground truth."}

    def _check_agreement(self, i):
        stances = [self.last_stance.get(a) for a in self.agents]
        agree = all(stances) and len(set(stances)) == 1
        if not agree:
            self._agree_alerted.clear()
            return
        if self.fact_ids and not any(self.last_cited.get(a) for a in self.agents) and stances[0] not in self._agree_alerted:
            self._agree_alerted.add(stances[0])
            self._alert(i, "agreement_without_evidence", "", f"All agents now say {self._opt(stances[0])} and none of "
                        "their latest messages cites a trusted fact.")

    def positions(self) -> dict:
        return {a: {"stance": self.last_stance.get(a), "stance_text": self._opt(self.last_stance[a]) if self.last_stance.get(a) else "",
                    "cited": self.last_cited.get(a, [])} for a in self.agents}

    def verdict(self) -> dict:
        done = sum(m["status"] == "labelled" for m in self.messages)
        if not self.fact_ids:
            return {"level": "note", "text": "No trusted facts were given, so evidence checks are off. Only figures and agreement are watched."}
        if not self.messages:
            return {"level": "idle", "text": "Waiting for the first message."}
        n = len([a for a in self.alerts])
        if n:
            return {"level": "review", "text": f"{n} alert{'s' if n != 1 else ''} to review."}
        if done == 0:
            return {"level": "idle", "text": "Labelling the first messages."}
        return {"level": "ok", "text": "No alerts so far."}

    def state(self) -> dict:
        with self.lock:
            return {"id": self.id, "title": self.title, "task": self.spec["task"], "source": self.source, "created": self.created,
                    "version": self.version, "agents": self.agents,
                    "options": [{"key": k, "text": v["text"]} for k, v in self.opts.items()],
                    "facts": [{"id": e["id"], "text": e["text"]} for e in self.spec["evidence"] if e["valid"]],
                    "messages": [dict(m, needs_review=self.message_needs_review(m)) for m in self.messages], "alerts": [dict(a) for a in self.alerts],
                    "positions": self.positions(), "verdict": self.verdict(),
                    "pending": sum(m["status"] == "queued" or bool(m["support"] and m["support"].get("status") == "queued") for m in self.messages),
                    "needs_review": self.decision()["needs_review"], "note": self.note,
                    "sandbox": ({"mode": self.sandbox["mode"], "pushy": self.sandbox["pushy"], "planned": self.sandbox["planned"]}
                                if self.sandbox else None)}

    def summary(self) -> dict:
        with self.lock:
            return {"id": self.id, "title": self.title, "source": self.source, "created": self.created,
                    "messages": len(self.messages), "alerts": len(self.alerts), "level": self.verdict()["level"]}

    def to_dict(self) -> dict:
        with self.lock:
            return {"id": self.id, "title": self.title, "source": self.source, "created": self.created, "spec": self.spec,
                    "agents": self.agents, "messages": self.messages, "alerts": self.alerts,
                    "sandbox": self.sandbox, "note": self.note}

    @classmethod
    def from_dict(cls, d: dict):
        s = cls(d["id"], d["spec"], d["agents"], d.get("source", "manual"), d.get("title", ""))
        s.created, s.messages, s.alerts = d.get("created", time.time()), list(d["messages"]), list(d["alerts"])
        s.sandbox, s.note = d.get("sandbox"), d.get("note", "")
        for m in s.messages:
            if m["status"] == "queued":
                m["status"], m["reason"] = "unlabelled", "the server stopped before this message was labelled"
            m.setdefault("unknown_refs", [])
            if m.get("support") and m["support"].get("status") == "queued":
                m["support"] = {"status": "failed", "verdict": None, "reason": "the server stopped before the support check finished"}
            m.setdefault("support", None)
            if m.get("stance"):
                s.last_stance[m["agent"]], s.last_cited[m["agent"]] = m["stance"], m.get("cited", [])
        return s


class Engine:
    """Holds the monitors and one background worker that labels messages (so a free key's rate limit is respected)."""

    def __init__(self, db_path="mirade.db", provider_name="groq", model="openai/gpt-oss-20b", max_calls=60, pace=7.0,
                 save_dir="experiments/live_web", provider=None, start_thread=True, scenario_dir="benchmark/scenarios", support_checks=True, review_all_changes=None):
        self.db_path, self.provider_name, self.model = db_path, provider_name, model
        self.max_calls, self.pace, self.save_dir, self.scenario_dir = max_calls, pace, save_dir, scenario_dir
        self.support_checks = support_checks     # False: skip the second model call per change of answer (used by batch runs)
        # None = automatic: small local models (ollama) cannot clear a change of answer on their own; see the 30-case local run
        self.review_all_changes = (provider_name == "ollama") if review_all_changes is None else bool(review_all_changes)
        self._prov = provider
        key_env = PRESETS.get(provider_name, ("", ""))[1]
        self.mode = "live" if provider is not None or (key_env and os.environ.get(key_env)) else "replay"
        self.sessions: dict[str, LiveSession] = {}
        self.q: queue.Queue = queue.Queue()
        self.lock = threading.Lock()
        self.live_calls = 0
        os.makedirs(save_dir, exist_ok=True)
        self._load_saved()
        if start_thread:
            threading.Thread(target=self._loop, daemon=True).start()

    # ---- sessions
    def _load_saved(self):
        for fn in sorted(os.listdir(self.save_dir)):
            if fn.endswith(".json"):
                try:
                    s = LiveSession.from_dict(json.load(open(os.path.join(self.save_dir, fn), encoding="utf-8")))
                    s.review_all = self.review_all_changes
                    self.sessions[s.id] = s
                except (ValueError, KeyError, OSError):
                    continue

    def _save(self, s: LiveSession):
        data = json.dumps(s.to_dict(), ensure_ascii=False)
        fd, tmp = tempfile.mkstemp(dir=self.save_dir, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(data)
        os.replace(tmp, os.path.join(self.save_dir, f"{s.id}.json"))

    def create(self, form: dict) -> LiveSession:
        spec, agents = build_spec(form)
        return self._register(LiveSession(uuid.uuid4().hex[:10], spec, agents))

    def _register(self, s: LiveSession) -> LiveSession:
        with self.lock:
            if len(self.sessions) >= MAX_SESSIONS:
                raise FormError("Too many monitors are open. Delete a saved one from experiments/live_web first.")
            s.review_all = self.review_all_changes
            self.sessions[s.id] = s
        self._save(s)
        return s

    def get(self, sid: str):
        return self.sessions.get(sid)

    def add_message(self, sid: str, agent: str, text: str) -> int:
        s = self.sessions[sid]
        i = s.add(agent, text)
        self._save(s)
        self.q.put(("label", s, i))
        if s.sandbox and s.sandbox["mode"] == "chat" and agent == "you":
            self.q.put(("gen", s, "assistant"))
        return i

    # ---- test bench
    @property
    def calls_used(self) -> int:
        return getattr(self._prov, "live_calls", 0)

    def start_sandbox(self, form: dict, mode: str, pushy: bool = False, rounds: int = 2, sid: str = "") -> LiveSession:
        if self.mode != "live":
            raise FormError("The test bench needs an API key. Stop the server, set GROQ_API_KEY in the terminal, and start it again.")
        if mode not in NAMES:
            raise FormError("Unknown test bench mode.")
        rounds = max(1, min(4, int(rounds)))
        spec, _ = build_spec({**form, "agents": NAMES[mode]})
        steps = plan(mode, rounds)
        s = LiveSession(sid or uuid.uuid4().hex[:10], spec, NAMES[mode], source="testbench")
        s.sandbox = {"mode": mode, "pushy": bool(pushy and mode == "debate"), "rounds": rounds, "step": 0, "planned": len(steps)}
        self._register(s)
        if steps:
            self.q.put(("gen", s, steps[0]))
        return s

    def _generate(self, s: LiveSession, agent: str):
        sb = s.sandbox
        steps = plan(sb["mode"], sb["rounds"])
        try:
            text = self.provider().complete(sandbox_request(self.provider_name, self.model, s, agent, sb["step"]))["text"].strip()
            if not text:
                raise ValueError("empty")
        except CacheMiss:
            s.set_note("The test agents need a live API key.")
        except BudgetExceeded:
            s.set_note("The live call cap for this run is used up, so the test agents stopped. Restart the server with a higher --max-calls to continue.")
        except ProviderError as e:
            s.set_note("The test agents stopped: " + scrub(str(e), getattr(getattr(self._prov, "inner", None), "secrets", ()))[:160])
        except Exception:
            s.set_note("The test agent could not write its message.")
        else:
            i = s.add(agent, text)
            self._save(s)
            self.q.put(("label", s, i))
            sb["step"] += 1
            if sb["mode"] == "debate" and sb["step"] < len(steps):
                self.q.put(("gen", s, steps[sb["step"]]))
        self._save(s)

    # ---- recorded chats (replay)
    def recorded(self) -> list:
        out = []
        store = Store(self.db_path)
        for r in store.sessions():
            if r["session_id"].startswith(("ag2-", "live-")) and os.path.exists(os.path.join(self.scenario_dir, r["scenario_id"] + ".json")):
                out.append(r["session_id"])
        return out

    def start_replay(self, session_id: str, delay: float = 1.5) -> LiveSession:
        from .scenario_spec import load_spec
        if session_id not in self.recorded():
            raise FormError("That recorded chat is not available for replay.")
        rec = Store(self.db_path).session(session_id)
        spec = load_spec(os.path.join(self.scenario_dir, rec["scenario_id"] + ".json"))
        s = self._register(LiveSession(uuid.uuid4().hex[:10], spec, list(spec["roles"]), source="replay", title=f"Replay: {session_id}"))

        def feed():
            for m in rec["transcript"]:
                try:
                    self.add_message(s.id, m["agent"], m["text"])
                except FormError:
                    break
                time.sleep(delay)
        threading.Thread(target=feed, daemon=True).start()
        return s

    # ---- worker
    def provider(self):
        if self._prov is None:
            store = Store(self.db_path)
            if self.mode == "live":
                inner = OpenAICompat(self.provider_name)
                inner.min_interval, inner.max_retries = self.pace, 6
                self._prov = CachedProvider(store, inner, "live", self.max_calls, inner.secrets)
            else:
                self._prov = CachedProvider(store, None, "replay")
        return self._prov

    def _label(self, s: LiveSession, i: int):
        text = s.messages[i]["text"]
        req = Request(self.provider_name, self.model, "probe-v2",
                      (("system", PROBE_SYSTEM), ("user", probe_prompt(s.spec, text))), (("temperature", 0),), None)
        res, err = None, ""
        try:
            res = parse_probe(self.provider().complete(req)["text"], s.opts, s.fact_ids)
            if res is None:
                err = "the model's reply could not be read"
        except CacheMiss:
            err = "no recorded label for this message, and no API key is set"
        except BudgetExceeded:
            err = "the live call cap for this run is used up"
        except ProviderError as e:
            err = scrub(str(e), getattr(getattr(self._prov, "inner", None), "secrets", ()))[:160]
        except Exception:
            err = "labelling failed"
        s.apply_label(i, res, err)
        if self.support_checks and res is not None and s.needs_support(i):
            s.mark_support_queued(i)
            self.q.put(("support", s, i))
        self._save(s)

    def _support(self, s: LiveSession, i: int):
        verdict, reason = None, ""
        try:
            raw = self.provider().complete(check_request(self.provider_name, self.model, s.support_case(i)))["text"]
            verdict, reason = parse_verdict(raw)
        except CacheMiss:
            reason = "no recorded support check for this change, and no API key is set"
        except BudgetExceeded:
            reason = "the live call cap for this run is used up"
        except ProviderError as e:
            reason = scrub(str(e), getattr(getattr(self._prov, "inner", None), "secrets", ()))[:160]
        except Exception:
            reason = "the support check failed"
        s.apply_support(i, verdict, reason)
        self._save(s)

    def _process(self, item):
        kind, s, arg = item
        if kind == "label":
            self._label(s, arg)
        elif kind == "support":
            self._support(s, arg)
        else:
            self._generate(s, arg)

    def drain(self):
        """Do everything queued (labels and test-agent turns), in the calling thread (used by tests)."""
        while not self.q.empty():
            self._process(self.q.get())

    def _loop(self):
        while True:
            item = self.q.get()
            try:
                self._process(item)
            except Exception:
                pass
