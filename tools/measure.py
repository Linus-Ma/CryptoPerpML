"""Numerical inputs to the public figures. Run directly to repeat the local timing test."""

import json
from pathlib import Path
from time import perf_counter_ns

import numpy as np
import torch
from torch import nn

from perplab.learning import classifier, run_folds
from perplab.replay import execute, simulate
from perplab.tape import LAG, STEP, asof, generate, windows

ROOT = Path(__file__).resolve().parents[1]


def inner_diagnostic(x, labels, rows):
    """Separate fixed-budget fit within the first 96 steps. No checkpoint selection."""
    train = rows[(rows < 72) & (rows + 3 <= 72)]
    valid = rows[(rows >= 72) & (rows + 3 <= 96)]
    inputs = torch.as_tensor(x, dtype=torch.float32)
    target = torch.as_tensor((labels > 0)[:, None], dtype=torch.float32)
    centre = inputs[train].mean(0)
    scale = inputs[train].std(0, correction=0).clamp_min(1e-6)
    z = (inputs - centre) / scale
    with torch.random.fork_rng(devices=[]):
        torch.random.default_generator.manual_seed(47)
        model = classifier(x.shape[1])
    optimiser = torch.optim.Adam(model.parameters(), lr=0.02)
    criterion = nn.BCEWithLogitsLoss()
    history = []
    for step in range(33):
        optimiser.zero_grad(set_to_none=True)
        model.train()
        loss = criterion(model(z[train]), target[train])
        loss.backward()
        norm = nn.utils.clip_grad_norm_(
            model.parameters(), 1.0, error_if_nonfinite=True
        )
        model.eval()
        with torch.no_grad():
            check = criterion(model(z[valid]), target[valid])
        history.append((loss.item(), check.item(), norm.item()))
        if step < 32:
            optimiser.step()
    return np.array(history), len(train), len(valid)


def model_inputs(readings, scores, fits):
    times = [i * STEP + LAG for i in range(240)]
    x = np.array(
        [r if r is not None else [np.nan] * 6 for r in windows(readings, times)]
    )
    labels = np.array(asof(readings, [t + 3 * STEP for t in times], 0), dtype=float)
    rows = np.flatnonzero(np.isfinite(x).all(axis=1) & np.isfinite(labels))
    first = rows[rows + 3 <= 96]
    raw = x[first]
    scaled = (raw - raw.mean(axis=0)) / raw.std(axis=0, ddof=0)
    diagnostics = inner_diagnostic(x, labels, first)
    folds = []
    for fit in fits:
        start = (fit["at_ms"] - LAG) // STEP
        end = start + fit["decisions"]
        test = rows[(rows >= start) & (rows < end)]
        p = np.array([scores[i] for i in test], dtype=float)
        observed = labels[test] > 0
        loss = -np.log(np.where(observed, p, 1 - p)).mean()
        train = rows[rows + 3 <= start]
        if len(train) != fit["used"] or not np.isfinite(loss):
            raise ValueError("Fold membership or scoring error")
        folds.append(
            (
                start,
                end,
                fit["purged"],
                len(test),
                loss,
                np.mean((p >= 0.5) == observed),
            )
        )
    return raw, scaled, diagnostics, folds


def replay_inputs():
    """Collect only from the generated public replay. The observer cannot alter the account."""
    torch.set_num_threads(1)
    bars, readings = generate(241)
    scores, fits = run_folds(readings, 240)
    trace, routes = [], []

    def record(event, requests, books):
        p = event["mark"]
        a, b = books.sleeves["sensor"], books.sleeves["clock"]
        nav = books.net.nav(p)
        if event["routed"]:
            routes.append((event["i"], requests, bars[event["i"] + 1]))
        trace.append(
            {
                "filled": event["filled"],
                "routed": event["routed"],
                "inventory": books.net.qty,
                "gross": (abs(a.qty) + abs(b.qty)) * p / nav * 100,
                "net": books.net.qty * p / nav * 100,
                "a": a.nav(p),
                "b": b.nav(p),
                "fees": books.net.fees,
                "funding": books.net.funding,
                "slippage": books.net.shortfall,
                "sleeve_error": a.nav(p) + b.nav(p) - nav,
                "cash_error": books.replica_cash + books.replica_qty * p - nav,
            }
        )

    report = simulate(bars, scores, observe=record)
    arrays = {k: np.array([row[k] for row in trace]) for k in trace[0]}
    return report, arrays, routes, (readings, scores, fits)


def local_timing(routes, repeats=50):
    """Measure the local order handler only. A rerun prints a new sample without replacing the reference."""
    for _ in range(5):
        for args in routes:
            execute(*args)
    durations = []
    for _ in range(repeats):
        for args in routes:
            start = perf_counter_ns()
            execute(*args)
            durations.append((perf_counter_ns() - start) / 1000)
    edges = [0, 4, 6, 8, 10, 12, 16, 20, 32, 50, 100, 250]
    counts, _ = np.histogram(durations, [*edges, np.inf])
    return {
        "handler": "execute",
        "unit": "microseconds",
        "routes": len(routes),
        "passes": repeats,
        "bin_lower": edges,
        "counts": counts.tolist(),
        "p50_p95_p99": np.percentile(durations, [50, 95, 99]).round(3).tolist(),
    }


def calendar_fixture():
    """Three synthetic non-leap years, one generated event per accounting day."""
    lengths = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31] * 3
    days = sum(lengths)
    bars, _ = generate(days + 1)
    result = simulate(
        bars,
        dict.fromkeys(range(days)),
        policy=lambda i, score, q: {"sensor": 1, "clock": 0},
    )
    nav = np.array(result["equity"])
    closes = nav[np.cumsum([0, *lengths])]
    months = (np.diff(closes) / closes[:-1]).reshape(3, 12)
    np.testing.assert_allclose(
        np.prod(1 + months), nav[-1] / nav[0], atol=1e-12, rtol=0
    )
    return nav, months


def rolling(nav, span=24):
    changes = np.diff(nav) / nav[:-1] * 100
    blocks = np.lib.stride_tricks.sliding_window_view(changes, span)
    return (
        np.arange(span, len(nav)),
        blocks.std(axis=1, ddof=1),
        np.quantile(blocks, 0.1, axis=1),
        changes,
    )


if __name__ == "__main__":
    print(json.dumps(local_timing(replay_inputs()[2]), indent=2))
