"""Lineage graph and event derivation. Nodes = claim instances (agent, round, key); edges =
carried-over / revised-from. Events compare an agent's round r-1 instance of a claim key with
round r. Labels (correct/useful/evidence) come from annotation, never from the model's confidence."""
from __future__ import annotations
import networkx as nx
from .schemas import ClaimInstance, ClaimEvent


def derive_events(claims: list, disputed_keys: set = frozenset(), valid_evidence_keys: set = frozenset(),
                  justified: set = frozenset()) -> list:
    """claims: labelled instances with canonical claim_key. justified: {(agent, round, key)} annotated
    as justified rejections. Missing instance in round r => drop; present => retain/revise by `correct`."""
    by = {}
    for c in claims:
        by[(c.agent, c.round, c.claim_key)] = c
    agents = {c.agent for c in claims}
    rounds = sorted({c.round for c in claims})
    events = []
    for agent in agents:
        for r in rounds[1:]:
            for (ag, rr, key), prev in list(by.items()):
                if ag != agent or rr != r - 1:
                    continue
                cur = by.get((agent, r, key))
                kind = "drop" if cur is None else ("revise" if cur.correct != prev.correct else "retain")
                events.append(ClaimEvent(
                    prev.session_id, agent, r, key, kind, prev.correct,
                    None if cur is None else cur.correct, prev.useful,
                    exposed_to_disputed=key in disputed_keys,
                    evidence_available=key in valid_evidence_keys,
                    evidence_valid=bool(cur and cur.evidence_quality == "valid"),
                    justified_rejection=(agent, r, key) in justified))
    return events


def build_graph(claims: list, events: list) -> nx.DiGraph:
    g = nx.DiGraph()
    for c in claims:
        g.add_node((c.agent, c.round, c.claim_key), text=c.text, correct=c.correct,
                   useful=c.useful, evidence=c.evidence_quality)
    for e in events:
        src, dst = (e.agent, e.round - 1, e.claim_key), (e.agent, e.round, e.claim_key)
        if e.kind in ("retain", "revise") and dst in g:
            g.add_edge(src, dst, kind=e.kind)
        elif e.kind == "drop":
            g.nodes[src]["dropped_at"] = e.round
    return g
