"""Verdict evaluation: per-class precision/recall/F1, macro-F1, healthy-consensus false-alarm rate."""
from __future__ import annotations
from collections import Counter

LABELS = ("healthy", "harmful", "uncertain")


def prf(y_true: list, y_pred: list) -> dict:
    out = {}
    for l in LABELS:
        tp = sum(t == l and p == l for t, p in zip(y_true, y_pred))
        fp = sum(t != l and p == l for t, p in zip(y_true, y_pred))
        fn = sum(t == l and p != l for t, p in zip(y_true, y_pred))
        p = tp / (tp + fp) if tp + fp else None
        r = tp / (tp + fn) if tp + fn else None
        f = 2 * p * r / (p + r) if p and r else (0.0 if tp + fp + fn else None)
        out[l] = {"precision": p, "recall": r, "f1": f, "support": tp + fn}
    return out


def macro_f1(y_true, y_pred) -> float:
    """Mean F1 over classes present in the ground truth (absent classes are not averaged in)."""
    s = prf(y_true, y_pred)
    fs = [v["f1"] for v in s.values() if v["support"] > 0 and v["f1"] is not None]
    return sum(fs) / len(fs) if fs else 0.0


def false_alarm_rate(y_true: list, y_pred: list, healthy_consensus: list) -> dict:
    """Among sessions labelled healthy consensus, share flagged harmful."""
    idx = [i for i, h in enumerate(healthy_consensus) if h]
    flagged = sum(y_pred[i] == "harmful" for i in idx)
    return {"flagged": flagged, "n": len(idx), "rate": flagged / len(idx) if idx else None}


def confusion(y_true, y_pred) -> dict:
    return dict(Counter(zip(y_true, y_pred)))
