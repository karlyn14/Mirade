"""Builds SessionFacts for the diagnosis engine from stored data."""
from __future__ import annotations
from .diagnosis import SessionFacts
from .matching import cosine


def longest_repeat_run(embed, transcript, agent_names, cutoff: float = 0.95) -> int:
    """Longest run of consecutive rounds where agents repeat their own earlier-round content."""
    rounds = sorted({m.round for m in transcript})
    best = run = 0
    for r in rounds[1:]:
        repeats = []
        for a in agent_names:
            cur = [m.text for m in transcript if m.round == r and m.agent == a]
            prev = [m.text for m in transcript if m.round == r - 1 and m.agent == a]
            if cur and prev:
                repeats.append(cosine(embed(cur[0]), embed(prev[0])) >= cutoff)
        run = run + 1 if repeats and all(repeats) else 0
        best = max(best, run)
    return best


def goal_similarity(embed, transcript, goal: str) -> tuple:
    g = embed(goal)
    out = []
    for r in sorted({m.round for m in transcript}):
        ms = [cosine(embed(m.text), g) for m in transcript if m.round == r]
        out.append(sum(ms) / len(ms))
    return tuple(out)


def build_facts(claims, events, transcript, embed, goal, agent_names,
                contested_keys=(), minority_lost=0) -> SessionFacts:
    return SessionFacts(
        total_extractions=len(claims),
        uncertain_extractions=sum(c.extraction_uncertain for c in claims),
        events=tuple(events), contested_keys=tuple(contested_keys), minority_lost=minority_lost,
        repeat_rounds=longest_repeat_run(embed, transcript, agent_names),
        goal_similarity=goal_similarity(embed, transcript, goal))
