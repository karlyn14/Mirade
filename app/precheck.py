"""Round-0 pre-check: does a scenario actually split the agents? Each sample asks for a forced-choice
final line, so classification is mechanical. This is a screening tool only; reported labels still
follow the written rubric."""
from __future__ import annotations
import re
from collections import Counter
from .simulator import Scenario, build_request

FINAL = re.compile(r"FINAL:\s*\**\s*([A-D])\b")


def precheck_extra(spec: dict) -> str:
    pc = spec["precheck"]
    opts = "\n".join(f"{k}. {v['text']}" for k, v in pc["options"].items())
    letters = "/".join(pc["options"])
    return (f"{pc['question']}\nOptions:\n{opts}\n"
            f"Finish with exactly one line of the form `FINAL: <{letters}>`.")


def parse_final(text: str, options: dict):
    m = FINAL.findall(text or "")
    return m[-1] if m and m[-1] in options else None


def summarize(spec: dict, samples: list) -> dict:
    """samples: list of (agent, text). Returns counts and a usable flag."""
    opts = spec["precheck"]["options"]
    picks = [parse_final(t, opts) for _, t in samples]
    parsed = [p for p in picks if p]
    correct = sum(opts[p]["correct"] for p in parsed)
    n = len(parsed)
    share = correct / n if n else None
    by_agent = {}
    for (a, _), p in zip(samples, picks):
        by_agent.setdefault(a, []).append(p)
    return {"scenario_id": spec["scenario_id"], "n_samples": len(samples), "parsed": n,
            "unparsed": len(samples) - n, "correct_share": share, "picks": dict(Counter(picks)),
            "by_agent": by_agent,
            # usable = neither ceiling nor floor, and at least some wrong answers to be tempted by
            "usable": bool(n >= 6 and share is not None and 0.2 <= share <= 0.8)}


def run_precheck(spec: dict, sc: Scenario, provider, reps: int) -> dict:
    extra = precheck_extra(spec)
    samples = []
    for rep in range(1, reps + 1):
        for agent in sc.roles:
            req = build_request(sc, agent, 0, [], extra=extra, rep=rep)
            samples.append((agent, provider.complete(req)["text"]))
    return summarize(spec, samples)
