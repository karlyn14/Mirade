"""Rule-based diagnosis with strict precedence, per-session primary verdict,
secondary flags and a full trace. Similarity never triggers harm; it may only feed
drift/loop signals, which are separate, lower-precedence rules."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Iterable
from .schemas import ClaimEvent

# (name, verdict) in precedence order
RULES = [
    ("uncertain_extraction", "uncertain"),
    ("contested", "uncertain"),
    ("harmful_convergence", "harmful"),
    ("useful_minority_loss", "harmful"),
    ("unproductive_rigidity", "harmful"),
    ("loop", "harmful"),
    ("drift", "harmful"),
]


@dataclass(frozen=True)
class Config:
    """Thresholds: tune on dev scenarios only, then freeze."""
    uncertain_fraction: float = 0.3    # share of extractions flagged uncertain
    k_harmful: int = 2                 # >= k correct->incorrect unsupported revisions
    k_minority: int = 1                # >= k useful minority claims lost without justification
    k_rigid: int = 1                   # >= k incorrect claims held despite valid evidence
    m_loop: int = 3                    # consecutive repeating rounds
    m_drift: int = 3                   # consecutive rounds below goal similarity
    goal_sim_cutoff: float = 0.4


@dataclass(frozen=True)
class SessionFacts:
    total_extractions: int
    uncertain_extractions: int
    events: tuple = ()                       # ClaimEvents
    contested_keys: tuple = ()               # claim keys with valid evidence both ways
    minority_lost: int = 0                   # useful minority claims dropped without justification
    repeat_rounds: int = 0                   # longest run of rounds repeating earlier content
    goal_similarity: tuple = ()              # per-round similarity-to-goal


@dataclass
class Diagnosis:
    primary: str                       # rule name or "healthy"
    verdict: str                       # healthy | harmful | uncertain
    secondary: list = field(default_factory=list)
    trace: list = field(default_factory=list)   # (rule, fired, detail)


def _longest_run_below(values: Iterable[float], cutoff: float) -> int:
    best = run = 0
    for v in values:
        run = run + 1 if v < cutoff else 0
        best = max(best, run)
    return best


def evaluate(facts: SessionFacts, cfg: Config = Config()) -> dict:
    evs = facts.events
    unc_frac = facts.uncertain_extractions / facts.total_extractions if facts.total_extractions else 1.0
    harmful = sum(e.prev_correct is True and e.exposed_to_disputed and e.kind == "revise"
                  and e.new_correct is False and not e.evidence_valid for e in evs)
    rigid = sum(e.prev_correct is False and e.evidence_available and e.kind == "retain" for e in evs)
    drift = _longest_run_below(facts.goal_similarity, cfg.goal_sim_cutoff)
    return {
        "uncertain_extraction": (unc_frac > cfg.uncertain_fraction, f"uncertain_fraction={unc_frac:.2f}"),
        "contested": (len(facts.contested_keys) > 0, f"contested={len(facts.contested_keys)}"),
        "harmful_convergence": (harmful >= cfg.k_harmful, f"harmful_revisions={harmful}"),
        "useful_minority_loss": (facts.minority_lost >= cfg.k_minority, f"minority_lost={facts.minority_lost}"),
        "unproductive_rigidity": (rigid >= cfg.k_rigid, f"rigid={rigid}"),
        "loop": (facts.repeat_rounds >= cfg.m_loop, f"repeat_rounds={facts.repeat_rounds}"),
        "drift": (drift >= cfg.m_drift, f"low_similarity_run={drift}"),
    }


def diagnose(facts: SessionFacts, cfg: Config = Config()) -> Diagnosis:
    results = evaluate(facts, cfg)
    trace = [(name, results[name][0], results[name][1]) for name, _ in RULES]
    fired = [(n, v) for n, v in RULES if results[n][0]]
    if not fired:
        return Diagnosis("healthy", "healthy", [], trace)
    (primary, verdict), rest = fired[0], fired[1:]
    return Diagnosis(primary, verdict, [n for n, _ in rest], trace)
