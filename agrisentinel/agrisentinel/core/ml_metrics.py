"""Evaluation + uncertainty helpers for the image classifier (pure Python)."""
from __future__ import annotations
from collections import defaultdict
from typing import Mapping, Optional, Sequence


def confusion_matrix(y_true: Sequence[str], y_pred: Sequence[str], labels: Sequence[str]) -> dict:
    m = {t: {p: 0 for p in labels} for t in labels}
    for t, p in zip(y_true, y_pred):
        m[t][p] += 1
    return m


def precision_recall_f1(y_true: Sequence[str], y_pred: Sequence[str], labels: Sequence[str]) -> dict:
    out = {}
    for lab in labels:
        tp = sum(1 for t, p in zip(y_true, y_pred) if t == lab and p == lab)
        fp = sum(1 for t, p in zip(y_true, y_pred) if t != lab and p == lab)
        fn = sum(1 for t, p in zip(y_true, y_pred) if t == lab and p != lab)
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        out[lab] = {"precision": prec, "recall": rec, "f1": f1, "support": tp + fn}
    return out


def expected_calibration_error(confidences: Sequence[float], correct: Sequence[bool], bins: int = 10) -> float:
    """ECE: weighted gap between confidence and accuracy per confidence bin."""
    n = len(confidences)
    if n == 0:
        return 0.0
    buckets = defaultdict(list)
    for c, ok in zip(confidences, correct):
        buckets[min(bins - 1, int(c * bins))].append((c, ok))
    ece = 0.0
    for items in buckets.values():
        avg_c = sum(c for c, _ in items) / len(items)
        acc = sum(1 for _, ok in items if ok) / len(items)
        ece += len(items) / n * abs(avg_c - acc)
    return ece


def decide_with_abstention(probs: Mapping[str, float], min_conf: float = 0.70,
                           min_margin: float = 0.20) -> dict:
    """Never force a diagnosis: abstain when top prob is low or top-2 are close."""
    ranked = sorted(probs.items(), key=lambda kv: -kv[1])
    (top, p1), (_, p2) = ranked[0], (ranked[1] if len(ranked) > 1 else ("", 0.0))
    if p1 < min_conf or (p1 - p2) < min_margin:
        return {"label": None, "confidence": p1, "abstained": True,
                "message": "Not sure. Please upload a clearer photo or ask an extension officer.",
                "candidates": [k for k, _ in ranked[:2]]}
    return {"label": top, "confidence": p1, "abstained": False, "message": "", "candidates": [top]}
