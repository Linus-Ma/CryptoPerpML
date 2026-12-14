"""Classify a future sensor reading. Prices never enter this network."""

from collections.abc import Callable
from dataclasses import asdict, dataclass

import torch
from torch import nn

from .splits import walk_forward_folds
from .tape import LAG, STEP, Reading, asof, windows


@dataclass(frozen=True)
class Fit:
    at_ms: int
    eligible: int
    used: int
    purged: int
    decisions: int
    abstained: int
    steps: int
    initial_loss: float
    final_loss: float
    max_grad_norm: float


def classifier(width: int) -> nn.Module:
    return nn.Sequential(nn.Linear(width, 12), nn.Tanh(), nn.Linear(12, 1))


def run_folds(
    readings: list[Reading], count: int, build: Callable[[int], nn.Module] = classifier
):
    """Return one scalar per decision, including explicit abstentions."""
    if count <= 96:
        raise ValueError("The warm-up needs 96 steps before evaluation")
    times = [i * STEP + LAG for i in range(count)]
    features = windows(readings, times)
    starts = [i * STEP + 2 * STEP for i in range(count)]
    maturity = [t + 3 * STEP for t in times]
    labels = asof(readings, maturity, 0)
    folds = walk_forward_folds(
        times,
        starts,
        maturity,
        first_test_start_ms=times[96],
        test_span_ms=48 * STEP,
        end_ms=times[-1] + STEP,
    )
    scores, audit = {}, []
    for fold in folds:
        train = [
            i
            for i in fold.train_idx
            if features[i] is not None and labels[i] is not None
        ]
        test = [i for i in fold.test_idx if features[i] is not None]
        if not train or not test:
            raise ValueError("No complete sensor windows")
        x = torch.tensor([features[i] for i in train], dtype=torch.float32)
        y = torch.tensor([[float(labels[i] > 0)] for i in train])
        centre, scale = x.mean(0), x.std(0, correction=0).clamp_min(1e-6)
        x = (x - centre) / scale
        with torch.random.fork_rng(devices=[]):
            torch.random.default_generator.manual_seed(47)
            net = build(x.size(1))
        optimiser = torch.optim.Adam(net.parameters(), lr=0.02)
        objective = nn.BCEWithLogitsLoss()
        norms = []
        for step in range(32):
            optimiser.zero_grad(set_to_none=True)
            loss = objective(net(x), y)
            if step == 0:
                initial = loss.item()
            loss.backward()
            norm = nn.utils.clip_grad_norm_(
                net.parameters(), 1.0, error_if_nonfinite=True
            )
            norms.append(norm.item())
            optimiser.step()
        net.eval()
        with torch.inference_mode():
            final = objective(net(x), y).item()
            batch = torch.tensor([features[i] for i in test], dtype=torch.float32)
            values = net((batch - centre) / scale).sigmoid().flatten()
            if not torch.isfinite(values).all():
                raise ValueError("Invalid prediction")
        available = dict(zip(test, values.tolist(), strict=True))
        for i in map(int, fold.test_idx):
            if i in scores:
                raise ValueError("Repeated decision")
            scores[i] = available.get(i)
        audit.append(
            asdict(
                Fit(
                    fold.fit_ms,
                    len(fold.train_idx),
                    len(train),
                    fold.n_purged,
                    len(fold.test_idx),
                    len(fold.test_idx) - len(test),
                    len(norms),
                    initial,
                    final,
                    max(norms),
                )
            )
        )
    if list(scores) != list(range(96, count)):
        raise ValueError("Missing decision")
    return scores, audit
