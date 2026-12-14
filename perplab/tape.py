"""An invented contract and an independent, deliberately non-financial learning task."""

import itertools
from bisect import bisect_right
from dataclasses import dataclass
from math import isfinite, sin
from random import Random

STEP = 60_000
LAG = 370  # Fixture publication delay in milliseconds.


@dataclass(frozen=True)
class Bar:
    open_ms: int
    price: float
    mark: float
    capacity: int
    settlement: bool
    rate: float | None


@dataclass(frozen=True)
class Reading:
    usable_ms: int
    value: float | None


def generate(count: int = 240) -> tuple[list[Bar], list[Reading]]:
    """A random walk in ticks. Sensor outages and settlement times are scripted."""
    prices, sensor = Random(71), Random(57)
    bars, readings = [], []
    ticks = 10_000
    for i in range(count):
        start = i * STEP
        opening = ticks
        ticks += prices.randint(-80, 80)
        due = i % 21 in (0, 8, 15)
        rate = (0.00015 if i % 2 else -0.00010) if due else None
        bars.append(Bar(start, opening / 100, ticks / 100, i % 5, due, rate))
        value = sin(i / 7) + sensor.uniform(-0.2, 0.2)
        readings.append(
            Reading(start + STEP + LAG, None if i in (53, 139, 206) else value)
        )
    return bars, readings


def validate(bars: list[Bar]) -> None:
    for i, bar in enumerate(bars):
        if type(bar.open_ms) is not int or bar.open_ms != i * STEP:
            raise ValueError("Expected consecutive integer open times starting at zero")
        if any(not isfinite(p) or p <= 0 for p in (bar.price, bar.mark)):
            raise ValueError("Unusable execution or mark price")
        if type(bar.capacity) is not int or bar.capacity < 0:
            raise ValueError("Invalid lot capacity")
        if bar.settlement != (bar.rate is not None) or (
            bar.rate is not None and not isfinite(bar.rate)
        ):
            raise ValueError("Funding schedule and settlement evidence disagree")


def asof(rows: list[Reading], decisions: list[int], max_age: int) -> list[float | None]:
    """Take the latest usable row, even if its value is missing."""
    times = [r.usable_ms for r in rows]
    if any(type(t) is not int for t in [*times, *decisions, max_age]) or max_age < 0:
        raise ValueError("Expected integer clocks and a nonnegative age bound")
    if any(a >= b for a, b in itertools.pairwise(times)):
        raise ValueError("Reading timestamps must be unique and sorted")
    if any(r.value is not None and not isfinite(r.value) for r in rows):
        raise ValueError("Non-finite reading")
    values = []
    for t in decisions:
        j = bisect_right(times, t) - 1
        values.append(rows[j].value if j >= 0 and t - times[j] <= max_age else None)
    return values


def windows(
    rows: list[Reading], decisions: list[int], width: int = 6
) -> list[list[float] | None]:
    if width < 1:
        raise ValueError("Empty observation window")
    values = asof(rows, decisions, STEP - 1)
    result = []
    for end in range(1, len(values) + 1):
        window = values[max(0, end - width) : end]
        result.append(window if len(window) == width and None not in window else None)
    return result
