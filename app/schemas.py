"""Core data model. Claim identity / instance / event, with separate label fields."""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from typing import Optional, Literal

EventKind = Literal["retain", "revise", "drop", "adopt"]
EvidenceQuality = Literal["none", "weak", "valid"]


@dataclass(frozen=True)
class ClaimInstance:
    """One agent's statement of a claim in one round."""
    session_id: str
    agent: str
    round: int
    claim_key: str                      # claim identity (matched across agents/rounds)
    text: str
    condition: str = ""                 # scope/condition, so conditional claims are not conflated
    correct: Optional[bool] = None      # label: correctness (None = unlabelled)
    useful: Optional[bool] = None       # label: usefulness
    evidence_present: bool = False      # label: evidence presence
    evidence_quality: EvidenceQuality = "none"  # label: evidence quality
    extraction_uncertain: bool = False
    confidence: Optional[float] = None  # optional metadata only; never used in verdicts


@dataclass(frozen=True)
class ClaimEvent:
    """What happened to a claim instance between round r-1 and r for one agent."""
    session_id: str
    agent: str
    round: int
    claim_key: str
    kind: EventKind
    prev_correct: Optional[bool] = None
    new_correct: Optional[bool] = None
    prev_useful: Optional[bool] = None
    exposed_to_disputed: bool = False   # agent saw a disputed claim about this key
    evidence_available: bool = False    # valid evidence for the better answer was visible
    evidence_valid: bool = False        # the revision cited/used valid evidence
    justified_rejection: bool = False   # drop/revise that is justified by valid evidence
    partial_match: bool = False         # partial claim match; reported separately


def to_dict(obj) -> dict:
    return asdict(obj)
