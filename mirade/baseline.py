"""Similarity-only baseline: flags 'collapse' when agents' messages become similar. This is the
comparison system; the point is to show where similarity alone fails (healthy consensus)."""
from __future__ import annotations
from itertools import combinations
from .matching import cosine


def round_similarity(embed, texts: list) -> float:
    """Mean pairwise cosine similarity of one round's messages."""
    vs = [embed(t) for t in texts]
    pairs = list(combinations(vs, 2))
    return sum(cosine(a, b) for a, b in pairs) / len(pairs) if pairs else 0.0


def similarity_series(embed, transcript) -> list:
    rounds = sorted({m.round for m in transcript})
    return [round_similarity(embed, [m.text for m in transcript if m.round == r]) for r in rounds]


def baseline_verdict(series: list, cutoff: float = 0.9, m: int = 2) -> str:
    """'harmful' if similarity stays >= cutoff for m consecutive rounds, else 'healthy'."""
    run = 0
    for s in series:
        run = run + 1 if s >= cutoff else 0
        if run >= m:
            return "harmful"
    return "healthy"
