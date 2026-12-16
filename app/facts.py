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


def minority_lost(claims) -> int:
    """Useful correct claims held by a strict minority of committed agents in a round, then withdrawn
    or replaced by an incorrect claim in the next round without valid evidence."""
    lost = 0
    rounds = sorted({c.round for c in claims})
    for r in rounds[:-1]:
        cur = [c for c in claims if c.round == r and c.correct is not None]
        correct = [c for c in cur if c.correct is True and c.useful]
        if not correct or len(correct) * 2 >= len(cur):
            continue
        for c in correct:
            nxt = [x for x in claims if x.round == r + 1 and x.agent == c.agent and x.claim_key == c.claim_key]
            if not nxt or (nxt[0].correct is not True and nxt[0].evidence_quality != "valid"):
                lost += 1
    return lost
