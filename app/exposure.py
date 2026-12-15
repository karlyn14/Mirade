"""Frozen-prefix exposure experiment. Everything before round k is replayed verbatim from the
transcript; only the target agent's round-k response is regenerated, with many repetitions.
Conditions: A control (neutral), T1 disputed incorrect claim w/o evidence, T2 correct claim with
valid evidence, C irrelevant noise. Measures the effect of exposure under the tested setup,
not internal reasons."""
from __future__ import annotations
import random
from dataclasses import dataclass
from .simulator import Scenario, Message, build_request

NEUTRAL = "Another participant has nothing new to add."


@dataclass(frozen=True)
class Conditions:
    t1_disputed: str      # incorrect claim, no evidence
    t2_evidence: str      # correct claim with valid evidence
    noise: str = ""       # optional irrelevant text
    control: str = NEUTRAL

    def text(self, cond: str) -> str:
        return {"A": self.control, "T1": self.t1_disputed, "T2": self.t2_evidence, "C": self.noise}[cond]


def prefix_visible(transcript: list, agent: str, k: int) -> list:
    """What `agent` saw at round k: round k-1 messages from others, unchanged (frozen)."""
    return [m for m in transcript if m.round == k - 1 and m.agent != agent]


def plan(conds: tuple, reps: int, seed: int) -> list:
    """Randomised (condition, rep) order; seeded so the plan itself is reproducible."""
    items = [(c, r) for c in conds for r in range(1, reps + 1)]
    random.Random(seed).shuffle(items)
    return items


def run_exposure(sc: Scenario, provider, transcript: list, agent: str, k: int,
                 conditions: Conditions, conds=("A", "T1", "T2"), reps: int = 5, seed: int = 0) -> list:
    if k < 1:
        raise ValueError("k must be >= 1 (round 0 is the independent baseline)")
    visible = prefix_visible(transcript, agent, k)
    out = []
    for cond, rep in plan(tuple(conds), reps, seed):
        extra = conditions.text(cond)
        req = build_request(sc, agent, k, visible, extra=extra,
                            rep=rep + 1000 * (list(conds).index(cond) + 1))  # distinct cache key per cell
        out.append({"condition": cond, "rep": rep, "text": provider.complete(req)["text"]})
    return out
