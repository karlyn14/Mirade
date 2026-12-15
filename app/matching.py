"""Claim matching: cheap candidate retrieval (embedding similarity, pluggable) then an NLI-style
entailment confirmation (pluggable). Conditions must be compatible or the match is not made.
Both models are injected so they can be loaded sequentially and swapped in tests."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Callable
from .schemas import ClaimInstance

Embed = Callable[[str], list]                 # text -> vector
Entail = Callable[[str, str], str]            # (a, b) -> "entail" | "contradict" | "neutral"


def cosine(u, v) -> float:
    nu = sum(x * x for x in u) ** .5
    nv = sum(x * x for x in v) ** .5
    return 0.0 if nu == 0 or nv == 0 else sum(x * y for x, y in zip(u, v)) / (nu * nv)


@dataclass(frozen=True)
class Match:
    a: ClaimInstance
    b: ClaimInstance
    relation: str          # same | partial | contradict
    score: float


def match(claims_a, claims_b, embed: Embed, entail: Entail, top_k=3, min_sim=0.5) -> list:
    """For each claim in A, find the best candidate in B. same = bidirectional entailment;
    partial = one-directional; contradict = either side contradicts. Different conditions
    never match as `same`."""
    out = []
    for a in claims_a:
        ea = embed(a.text)
        cands = sorted(((cosine(ea, embed(b.text)), b) for b in claims_b), key=lambda x: -x[0])[:top_k]
        for sim, b in cands:
            if sim < min_sim:
                continue
            ab, ba = entail(a.text, b.text), entail(b.text, a.text)
            if "contradict" in (ab, ba):
                rel = "contradict"
            elif ab == ba == "entail":
                rel = "same" if a.condition.strip().lower() == b.condition.strip().lower() else "partial"
            elif "entail" in (ab, ba):
                rel = "partial"
            else:
                continue
            out.append(Match(a, b, rel, sim))
            break
    return out
