[CryptoPerpML](../README.md) / [Documentation](../README.md#documentation) / Execution and accounting

# Follow a partial fill through the books

A CTA model can request a target position that the account never reaches. To find where the exposure changed, I record the target, internal transfers, the quantity sent to the matcher and each fill. This example follows one request through those records.

## Decision and fill clocks

[The public replay](../perplab/replay.py) passes a step number, a sensor probability or missing value, and a copy of signed inventories to a policy. It expects one integer target per book. The replay checks each target against a demonstration lot limit before crossing. Future prices, available volume and settlement outcomes are absent from the policy interface.

The local matcher waits for the next bar. It uses that bar's open as both a synthetic settlement reference and the unadjusted execution reference. Funding is charged on inventory held just before that boundary. Each external fill incurs two basis points of adverse slippage and three basis points in fees. These are fixture settings. An unfilled remainder expires at the end of the attempt.

The close mark values the resulting inventory. Only quantities flow back to the next policy call. The example does not model a queue, intrabar fill timing, liquidation, collateral tiers or delayed account messages.

## A worked example

Start flat with 1,000 virtual units across two books. At a reference price of 100, book A wants three lots and book B wants to sell one. The opening cross assigns one long to A and one short to B at the same reference. Two lots remain to buy. The matcher has room for one.

| Entry | Book A | Book B | Combined |
| --- | ---: | ---: | ---: |
| Internal transfer | +1 | −1 | 0 |
| External fill | +1 | 0 | +1 |
| Final inventory | +2 | −1 | +1 |
| Fee paid | 0.030006 | 0 | 0.030006 |

The external price is 100.02. At a closing mark of 102 the net account gains 1.98 before fees. Marked equity is **1,001.949994**. Slippage is already in the execution price. Subtracting it again would double count the cost.

For a fill shared by several books, [the allocator](../perplab/execution.py) divides integer lots by outstanding reservations. It assigns whole quotients first, then distributes leftover lots by descending remainder with a stable tie break. The tests enumerate both sides and all feasible fills for small reservations.

The same accounting applies to the longer synthetic run below. The two book contributions use a common opening denominator. Moving a lot between books at one reference price leaves combined equity unchanged.

[![Book exposure and contributions during the 144-step synthetic replay](../figures/07-portfolio.svg)](../figures/07-portfolio.svg)

## Three views of one account

[The ledger](../perplab/ledger.py) checks these views after every event.

1. Each book keeps its own cash, position and average entry. Sum their marked equities.
2. A net wallet sees only external fills. When a fill crosses zero, close the old quantity and set the new entry to the crossing price.
3. A replica subtracts full signed trade consideration, fees and funding from opening cash. It adds the current marked value of signed inventory. This calculation never needs an average entry.

For example, buy two at 100 and sell three at 110. One unit of fees on each side leaves 1,018 in realised cash from a 1,000 start. The remaining short earns another five at a mark of 105, giving equity of 1,023. A test also corrupts the replica by one cent and requires reconciliation to fail.

All three calculations share fill evidence. They can identify a posting error. They cannot discover an order omitted before the matcher saw it. That requires a separate accounting of requests.

## Receipts and incomplete work

[Order.observe](../perplab/execution.py) takes a client identifier and a signed cumulative fill. A repeated quantity posts zero. A different identifier, decreasing magnitude, overfill or change after a terminal receipt raises an error. After a timeout, the example supplies a receipt under the original identity. There is no transport adapter in this repository.

The replay counts one **route** whenever a nonzero residual reaches the matcher. A **route with fills** received at least one lot. An **incomplete route** received less than the requested amount, including zero. These categories overlap.

| Synthetic outcome | Count |
| --- | ---: |
| Full | 31 |
| Partial | 24 |
| Zero fill | 2 |
| Total routed | 57 |

The remaining decision slots required no external route. A standing target may produce a fresh request at a later decision. The router never revives an expired order.

[![Order outcomes, measured local handler timing and marked-equity residuals](../figures/09-execution.svg)](../figures/09-execution.svg)

The [timing benchmark](../tools/measure.py) excludes transport, durable storage and model inference. It times the same set of public requests 50 times. Each time band in the figure gives a fraction of calls, with unequal bin widths shown on the axis. See [the measurement notes](figures.md) for the distinction between requests and quantities.

---

[Execution management](../README.md#execution-management-system) · [Execution tests](../tests/test_execution.py) · [Next · Deployment and recovery](operations.md)
