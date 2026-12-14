"""Expanding folds adapted from the research splitter. All intervals use integer ms."""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Fold:
    fit_ms: int
    train_idx: np.ndarray
    test_idx: np.ndarray
    n_purged: int


def walk_forward_folds(
    decision_ms,
    label_start_ms,
    label_usable_ms,
    *,
    first_test_start_ms: int,
    test_span_ms: int,
    end_ms: int,
    embargo_ms: int = 0,
) -> list[Fold]:
    """Only the training set depends on label maturity. Test blocks are half open."""
    d, s, u = (np.asarray(a) for a in (decision_ms, label_start_ms, label_usable_ms))
    if any(x.ndim != 1 or x.dtype.kind != "i" for x in (d, s, u)):
        raise TypeError("Expected signed integer time vectors")
    if not (d.shape == s.shape == u.shape) or (s < d).any() or (u <= s).any():
        raise ValueError("Invalid label intervals")
    if any(
        type(x) is not int
        for x in (first_test_start_ms, test_span_ms, end_ms, embargo_ms)
    ):
        raise TypeError("Expected integer boundaries")
    if test_span_ms <= 0 or embargo_ms < 0 or first_test_start_ms >= end_ms:
        raise ValueError("Invalid fold plan")
    folds = []
    for t in range(first_test_start_ms, end_ms, test_span_ms):
        before = d < t
        usable = u <= t - embargo_ms
        train = np.flatnonzero(before & usable)
        test = np.flatnonzero((d >= t) & (d < min(t + test_span_ms, end_ms)))
        if not train.size or not test.size:
            raise ValueError("Empty training or test block")
        folds.append(Fold(t, train, test, int((before & ~usable).sum())))
    return folds
