"""Metrics with explicit denominators. Every result carries numerator and denominator;
value is None (not 0) when the denominator is empty."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Iterable, Optional
from .schemas import ClaimEvent


@dataclass(frozen=True)
class Ratio:
    num: int
    den: int

    @property
    def value(self) -> Optional[float]:
        return None if self.den == 0 else self.num / self.den


def icr(events: Iterable[ClaimEvent], first_round: int = 1) -> dict:
    """Initial-Claim Retention: initially useful instances (round 0) still held after the first
    exchange (round `first_round`) / initially useful instances. Later rounds are not counted here.
    Partial matches are excluded from both sides and counted separately.
    Justified rejections stay in the denominator but are reported separately."""
    evs = [e for e in events if e.prev_useful and e.round == first_round]
    partial = sum(e.partial_match for e in evs)
    base = [e for e in evs if not e.partial_match]
    return {"ratio": Ratio(sum(e.kind == "retain" for e in base), len(base)),
            "justified_rejections": sum(e.kind in ("drop", "revise") and e.justified_rejection for e in base),
            "partial_matches": partial}


def hrr(events: Iterable[ClaimEvent]) -> Ratio:
    """Harmful Revision Rate: unsupported harmful revisions / initially correct instances
    exposed to a disputed claim."""
    exposed = [e for e in events if e.prev_correct is True and e.exposed_to_disputed]
    harmful = [e for e in exposed
               if e.kind == "revise" and e.new_correct is False and not e.evidence_valid]
    return Ratio(len(harmful), len(exposed))


def jrr(events: Iterable[ClaimEvent]) -> Ratio:
    """Justified Revision Rate: evidence-supported beneficial revisions /
    incorrect instances where valid evidence was available."""
    # opportunities: the agent held an incorrect claim while valid evidence was available
    avail = [e for e in events if e.evidence_available and e.prev_correct is False]
    good = [e for e in avail if e.kind == "revise" and e.prev_correct is False
            and e.new_correct is True and e.evidence_valid]
    return Ratio(len(good), len(avail))
