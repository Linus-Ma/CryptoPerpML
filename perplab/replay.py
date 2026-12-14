"""One decision, one subsequent bar, one durable event. All liquidity expires at bar end."""

from collections.abc import Callable
from contextlib import closing
from copy import deepcopy
from dataclasses import asdict
from math import copysign
from pathlib import Path
from tempfile import TemporaryDirectory

from .execution import Order, Status, allocate, cross, guard
from .journal import append, open_journal, replay, verify_backup
from .ledger import Books
from .tape import LAG, STEP, Bar, validate

Policy = Callable[[int, float | None, dict[str, int]], dict[str, int]]


def toy_targets(
    i: int, score: float | None, inventory: dict[str, int]
) -> dict[str, int]:
    """Arbitrary lot requests chosen to exercise both sides of the execution code."""
    current = inventory["sensor"]
    desired = current if score is None else (5 if score >= 0.5 else -5)
    return {"sensor": desired, "clock": (i // 5) % 5 - 2}


def execute(i: int, requests: dict[str, int], bar: Bar) -> dict:
    if bar.open_ms != (i + 1) * STEP or bar.open_ms <= i * STEP + LAG:
        raise ValueError("Expected the next open after the decision")
    internal, remaining = cross(requests)
    routed = sum(remaining.values())
    filled, status, delayed = 0, "no_route", False
    if routed:
        key = f"fixture-{i}"
        order = Order(key, routed)
        delayed = i % 7 == 0
        if delayed:
            order.timeout()
        # A simulated lookup by original ID and an ordinary reply use the same reducer.
        available = min(abs(routed), bar.capacity)
        cumulative = available if routed > 0 else -available
        filled = order.observe(key, cumulative)
        if order.status != Status.FILLED:
            order.observe(key, cumulative, cancelled=True)
        status = order.status.value
    price = bar.price * (1 + copysign(0.0002, filled)) if filled else bar.price
    return {
        "i": i,
        "open": bar.price,
        "mark": bar.mark,
        "settlement": bar.settlement,
        "rate": bar.rate,
        "routed": routed,
        "filled": filled,
        "internal": internal,
        "allocations": allocate(filled, remaining),
        "price": price,
        "fee": abs(filled) * price * 0.0003,
        "status": status,
        "delayed": delayed,
    }


def simulate(
    bars: list[Bar],
    scores: dict[int, float | None],
    policy: Policy = toy_targets,
    *,
    observe: Callable[[dict, dict[str, int], Books], None] | None = None,
) -> dict:
    """Optionally inspect isolated copies after each successful posting."""
    validate(bars)
    if (
        not scores
        or list(scores) != list(range(min(scores), len(bars) - 1))
        or min(scores) < 0
    ):
        raise ValueError("Expected contiguous decisions with one subsequent bar each")
    books = Books()
    equity = [books.net.cash]
    routes = fills = incomplete = lookups = 0
    with (
        TemporaryDirectory() as folder,
        closing(open_journal(Path(folder) / "run.sqlite")) as db,
    ):
        for i, score in scores.items():
            inventory = {k: w.qty for k, w in books.sleeves.items()}
            targets = policy(i, score, inventory.copy())
            if targets.keys() != inventory.keys():
                raise ValueError("Expected one target for each book")
            requests = {
                k: guard(q, targets[k], fresh=True, reconciled=True, limit=3) - q
                for k, q in inventory.items()
            }
            event = execute(i, requests, bars[i + 1])
            nav = books.post(event)
            if not append(db, str(i), event):
                raise ValueError("Repeated event")
            equity.append(nav)
            if observe is not None:
                observe(*deepcopy((event, requests, books)))
            routes += int(bool(event["routed"]))
            fills += int(bool(event["filled"]))
            incomplete += int(event["routed"] != event["filled"])
            lookups += int(event["delayed"])
        rebuilt, head = replay(db)
        restored = verify_backup(db, Path(folder).resolve() / "copy.sqlite", head)
        if rebuilt != books or restored != books:
            raise ValueError("Restore mismatch")
    peak, drawdown = equity[0], []
    for value in equity:
        peak = max(peak, value)
        drawdown.append(100 * (value / peak - 1))
    return {
        "source": "synthetic",
        "decisions": len(scores),
        "routes": routes,
        "fills": fills,
        "incomplete": incomplete,
        "lookups": lookups,
        "account": asdict(books.net),
        "equity": equity,
        "drawdown_pct": drawdown,
        "restore_verified": True,
    }
