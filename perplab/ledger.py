"""Marked linear contracts and an independent cash-flow reconciliation."""

from dataclasses import dataclass, field
from math import copysign, isclose, isfinite


@dataclass
class Wallet:
    cash: float
    qty: int = 0
    entry: float = 0.0
    fees: float = 0.0
    funding: float = 0.0
    shortfall: float = 0.0

    def trade(self, qty: int, price: float, fee: float, reference: float) -> None:
        if (
            type(qty) is not int
            or not qty
            or min(price, reference) <= 0
            or fee < 0
            or not all(map(isfinite, (price, reference, fee)))
        ):
            raise ValueError("Invalid fill")
        previous, entry = self.qty, self.entry
        after = previous + qty
        closing = min(abs(previous), abs(qty)) if previous * qty < 0 else 0
        self.cash += closing * copysign(1.0, previous) * (price - entry) - fee
        self.fees += fee
        self.shortfall += qty * (price - reference)
        if not after:
            self.entry = 0.0
        elif previous * qty >= 0:
            self.entry = (abs(previous) * entry + abs(qty) * price) / abs(after)
        elif previous * after < 0:
            self.entry = price
        self.qty = after

    def settle(self, mark: float, rate: float) -> float:
        payment = self.qty * mark * rate
        self.cash -= payment
        self.funding += payment
        return payment

    def nav(self, mark: float) -> float:
        return self.cash + self.qty * (mark - self.entry)


@dataclass
class Books:
    sleeves: dict[str, Wallet] = field(
        default_factory=lambda: {"sensor": Wallet(600.0), "clock": Wallet(400.0)}
    )
    net: Wallet = field(default_factory=lambda: Wallet(1000.0))
    # Independent replication: start with cash, post full signed consideration,
    # then add the liquidation value of inventory at the current mark.
    replica_cash: float = 1000.0
    replica_qty: int = 0

    def post(self, event: dict) -> float:
        filled, price, fee = event["filled"], event["price"], event["fee"]
        allocations = event["allocations"]
        if sum(allocations.values()) != filled or any(
            q * filled <= 0 for q in allocations.values() if q
        ):
            raise ValueError("Unallocated fill")
        if not filled and fee:
            raise ValueError("Fee without a fill")
        if sum(event["internal"].values()) != 0:
            raise ValueError("Unbalanced internal match")
        mark = event["mark"]
        if not isfinite(mark) or mark <= 0:
            raise ValueError("Invalid mark")
        if event["settlement"]:
            rate, opening = event["rate"], event["open"]
            if rate is None or not isfinite(rate):
                raise ValueError("Unknown settlement")
            for book in [self.net, *self.sleeves.values()]:
                book.settle(opening, rate)
            self.replica_cash -= self.replica_qty * opening * rate
        for name, qty in event["internal"].items():
            if qty:
                self.sleeves[name].trade(qty, event["open"], 0.0, event["open"])
        if filled:
            self.net.trade(filled, price, fee, event["open"])
            self.replica_cash -= filled * price + fee
            self.replica_qty += filled
            for name, qty in event["allocations"].items():
                if qty:
                    self.sleeves[name].trade(
                        qty, price, fee * qty / filled, event["open"]
                    )
        return self.verify(mark)

    def verify(self, mark: float) -> float:
        equity = self.net.nav(mark)
        if (
            not self.replica_qty
            == self.net.qty
            == sum(w.qty for w in self.sleeves.values())
        ):
            raise ValueError("Inventory mismatch")
        checks = [
            (equity, sum(w.nav(mark) for w in self.sleeves.values())),
            (equity, self.replica_cash + self.replica_qty * mark),
        ]
        for key in ("fees", "funding", "shortfall"):
            checks.append(
                (
                    getattr(self.net, key),
                    sum(getattr(w, key) for w in self.sleeves.values()),
                )
            )
        if any(not isclose(a, b, rel_tol=1e-11, abs_tol=1e-8) for a, b in checks):
            raise ValueError("Account mismatch")
        return equity
