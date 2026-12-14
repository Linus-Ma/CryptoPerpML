"""Whole-lot reservations and order evidence for a single invented contract."""

from dataclasses import dataclass
from enum import StrEnum


def allocate(amount: int, remaining: dict[str, int]) -> dict[str, int]:
    """Largest remainders, with integer arithmetic and stable ties by book name."""
    if any(type(n) is not int for n in [amount, *remaining.values()]):
        raise TypeError("Only whole lots are supported")
    capacity = sum(abs(q) for q in remaining.values())
    if abs(amount) > capacity or any(q * amount < 0 for q in remaining.values()):
        raise ValueError("Fill exceeds the reservation or has the wrong side")
    if not amount:
        return dict.fromkeys(remaining, 0)
    parts = {k: divmod(abs(amount * q), capacity) for k, q in remaining.items()}
    lots = {k: v[0] for k, v in parts.items()}
    left = abs(amount) - sum(lots.values())
    for k in sorted(parts, key=lambda k: (-parts[k][1], k))[:left]:
        lots[k] += 1
    return {k: q if amount > 0 else -q for k, q in lots.items()}


def cross(requests: dict[str, int]) -> tuple[dict[str, int], dict[str, int]]:
    buys = {k: n for k, n in requests.items() if n > 0}
    sells = {k: n for k, n in requests.items() if n < 0}
    matched = min(sum(buys.values()), -sum(sells.values()))
    internal = allocate(matched, buys) | allocate(-matched, sells)
    return internal, {k: n - internal.get(k, 0) for k, n in requests.items()}


def guard(
    current: int, target: int, *, fresh: bool, reconciled: bool, limit: int
) -> int:
    """Toy lot ceiling. Deny new exposure on stale data or a broken reconciliation."""
    if any(type(x) is not int for x in (current, target, limit)):
        raise TypeError("Expected whole lots")
    if limit < 0:
        raise ValueError("Invalid limit")
    if not reconciled:
        return current
    reducing = current * target >= 0 and abs(target) <= abs(current)
    if reducing:
        return target
    if not fresh:
        return current
    return max(-limit, min(limit, target))


class Status(StrEnum):
    SENT = "sent"
    UNKNOWN = "unknown"
    OPEN = "open"
    PARTIAL = "partial"
    FILLED = "filled"
    CANCELLED = "cancelled"


@dataclass
class Order:
    client_id: str
    requested: int
    cumulative: int = 0
    status: Status = Status.SENT

    def __post_init__(self):
        if not self.client_id or type(self.requested) is not int or self.requested == 0:
            raise ValueError("Order needs an identity and signed lots")

    def timeout(self) -> None:
        if self.status not in (Status.FILLED, Status.CANCELLED):
            self.status = Status.UNKNOWN

    def observe(
        self, client_id: str, cumulative: int, *, cancelled: bool = False
    ) -> int:
        """Apply an authoritative cumulative receipt. Return only the newly filled lots."""
        if client_id != self.client_id or type(cumulative) is not int:
            raise ValueError("Unmatched receipt")
        if cumulative * self.requested < 0 or not abs(self.cumulative) <= abs(
            cumulative
        ) <= abs(self.requested):
            raise ValueError("Invalid cumulative quantity")
        if cumulative == self.requested:
            state = Status.FILLED
        elif cancelled:
            state = Status.CANCELLED
        else:
            state = Status.PARTIAL if cumulative else Status.OPEN
        if self.status in (Status.FILLED, Status.CANCELLED) and (state, cumulative) != (
            self.status,
            self.cumulative,
        ):
            raise ValueError("Conflicting terminal receipt")
        change = cumulative - self.cumulative
        self.status, self.cumulative = state, cumulative
        return change
