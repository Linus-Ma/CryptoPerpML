[CryptoPerpML](../README.md) / [Documentation](../README.md#documentation) / Figure methods

# What each figure measures

Select a figure title to open its SVG, or choose PNG for the 300 dpi version. The [Matplotlib source](../tools/draw.py) draws all twelve figures from three kinds of input.

- [Engineering measurements](../evidence/engineering.json) contain aggregate counts, quantiles and resource summaries. They come from separate data audits, load tests and availability checks. They carry no instrument names, live addresses, credentials or account records.
- [Local timings](../evidence/matcher.json) are binned durations from an offline CPU benchmark. The stored counts make the published plot repeatable across machines.
- [Generated inputs](../tools/measure.py) use the public sensor and price simulators. All performance, model and inventory observations come from these fixtures. The synthetic price path contains no historical prices.

## From inputs to forecasts

### [01 · Inventory tracking](../figures/01-tracking.svg) · [PNG](../figures/01-tracking.png)

At a decision, the router crosses opposing orders and sends the residual. Requested net inventory is the previous net quantity plus the signed residual request. Booked inventory uses the signed fill instead. Their difference gives the unfilled lots at that attempt. The lower panel is positive for missed buys and negative for missed sells.

### [02 · Archive quality](../figures/02-coverage.svg) · [PNG](../figures/02-coverage.png)

The audit covers an earlier frozen data build. All four feeds share a denominator of 46,149,001 contract-minutes across 15 instruments. The percentages beside the boxes use exact pooled counts. Each box gives the middle half of the **per-contract** missing rates, with a median line and full-range whiskers. The ticks below each box show individual rates rounded to whole parts per million. Tied values overlap. Rates are sorted independently to avoid linking a contract across feeds.

| Feed | Missing minutes | Blocked intervals |
| --- | ---: | ---: |
| Trade price | 1,361 | 326 |
| Mark | 651 | 58 |
| Index | 633 | 53 |
| Premium | 2,594 | 129 |

The quality register can block an interval for reasons other than missing data. Neither durations nor fill probabilities can be recovered from the interval counts. The asset set used in this audit does not specify the paper portfolio.

### [03 · Sensor windows](../figures/03-features.svg) · [PNG](../figures/03-features.png)

Fit 1 has 81 complete training examples. Each lag is centred and divided by its own population standard deviation on these rows. The two histograms use the same numeric bins. Dashed lines show the mean. The matrix reports Pearson correlations after scaling. Lag zero is the most recent release. Overlapping windows share readings, so these are descriptive associations.

### [04 · Learning diagnostics](../figures/04-learning.svg) · [PNG](../figures/04-learning.png)

A separate fit uses only data available at the first outer boundary. Of the 81 complete examples, 57 labels are mature by decision 72, two are purged there, and 22 later examples have matured by decision 96. Inputs use statistics fitted on the 57 training examples.

The curve records the same public classifier and optimiser settings as the replay. Step zero precedes the first update. Each point reports mean binary cross-entropy over the indicated set and the L2 norm of training gradients before clipping. The final gradient is measured without taking another update. One fixed initialisation and 32 updates are used. No point is selected by the validation curve.

### [05 · Walk-forward comparison](../figures/05-folds.svg) · [PNG](../figures/05-folds.png)

The timeline uses half-open blocks. Blue spans represent time eligibility before checking missing observations. The thin amber band covers the two outcomes still pending at each fit. The teal segment holds all 48 test decisions. The right panel averages binary cross-entropy only over decisions with both a prediction and an available target. The constant half-probability forecast gives a reference loss of ln(2).

| Block | Predictions | Scored outcomes | Mean loss | Sign accuracy |
| --- | ---: | ---: | ---: | ---: |
| 1 | 44 | 43 | 0.181 | 95.35% |
| 2 | 46 | 46 | 0.179 | 91.30% |
| 3 | 42 | 40 | 0.206 | 90.00% |

One missing future reading affects the first block. Two targets lie beyond the end of the third block. No missing label cancels a trade. The comparison uses a deliberately predictable sensor and a single seeded run. It carries no evidence of a trading edge.

## From a request to a return

### [06 · Calendar benchmark](../figures/06-backtest.svg) · [PNG](../figures/06-backtest.png)

The generator creates 1,096 bars, including the pre-execution bar. The accounting fixture assigns **one execution and marking interval per synthetic day** over three non-leap years. Each day requests a target of one lot in the first book and zero in the second. This separate run uses no model predictions. Calendar labels express simulated time only. The price generator and its seed are shared with the short example, so the two fixtures are not independent evidence.

Net return compares each mark with opening equity. Drawdown compares each mark with the highest equity so far, including the opening balance. The histogram uses simple one-day returns in basis points. Each monthly cell compares the last mark of that month with the prior month-end or the opening balance. The product of all monthly gross returns is checked against final divided by opening equity. The final mark includes inventory still held.

### [07 · Portfolio](../figures/07-portfolio.svg) · [PNG](../figures/07-portfolio.png)

The sensor and clock books begin with 600 and 400 synthetic units. Gross exposure uses the sum of absolute position values, signed net exposure uses their sum with signs, and both divide by current total equity. Each contribution is the change in that book's marked equity divided by the portfolio's initial 1,000 units. End shares include the change in book values.

### [08 · Rolling risk](../figures/08-risk.svg) · [PNG](../figures/08-risk.png)

Each rolling point uses 24 consecutive simple returns ending at that step. Dispersion is the sample standard deviation with one degree of freedom removed. The lower-tail statistic uses NumPy's linearly interpolated 10th percentile. Neither series is annualised. The shaded warm-up has too few observations for a full window. The drawdown series uses every mark from inception.

### [09 · Execution](../figures/09-execution.svg) · [PNG](../figures/09-execution.png)

The size groups contain 27 one-lot requests, four two-lot requests and 26 requests for at least three lots. For each group the denominator includes zero fills. There are 31 full, 24 partial and two empty executions in total. Whole-lot fill rate is 79 divided by 152. Request fill rate depends on whether partial fills count.

The benchmark repeatedly calls `execute` with the 57 synthetic requests that required routing. Five warm-up passes precede 50 timed passes. The timer is `perf_counter_ns`. It includes crossing, receipt handling and allocation, excludes SQLite writes and networking, and measures local runtime on one machine. The median, 95th and 99th percentiles were 16.000, 29.165 and 153.069 microseconds. The chart groups the recorded counts into labelled time bands. Each band includes its lower endpoint. Repeated inputs measure execution cost, not independent market events or exchange fill speed.

The residuals subtract net marked equity from the sum of book equities and from the signed cash-flow replica. Values are plotted in trillionths of one virtual unit to make floating-point differences visible.

## Operating measurements and account results

### [10 · Resource use](../figures/10-cloud.svg) · [PNG](../figures/10-cloud.png)

Test A spans 11.22 seconds of a cold-start load test. Test B spans 10.23 seconds with public sampling and backup work. Both use generated model inputs. The CPU fraction comes from host activity counters. Peak memory belongs to the process group. Disk and network totals come from whole-host counters and include unrelated activity. These short tests provide sizing evidence under the observed workloads. There is one run per condition and no estimate of steady-state throughput.

### [11 · Availability and recovery](../figures/11-monitoring.svg) · [PNG](../figures/11-monitoring.png)

| Successful public calls | Median | P95 | P99 |
| --- | ---: | ---: | ---: |
| Clock | 527 ms | 664 ms | 681 ms |
| Contract catalogue | 336 ms | 356 ms | 378 ms |
| Minute bars | 164 ms | 174 ms | 185 ms |

The fixed 72-hour window has 864 five-minute slots. Each heatmap cell holds 12 scheduled checks within an elapsed hour. The second day's highlighted hour contains 11 successful samples and one missed sample. No attempted probe failed. Missing probes are excluded from latency estimates and retained in the coverage denominator.

The weight series comes from four consecutive responses to a separate public mark-price probe. Values represent reported cumulative use and may include other traffic. They do not measure the cost of one request. A stream reconnect and a forced watcher restart were measured in separate controlled drills, one event each. These timings do not estimate a recovery-time distribution.

### [12 · Synthetic paper account](../figures/12-paper.svg) · [PNG](../figures/12-paper.png)

The paper path and the execution panels use the same continuous 144-step account. Blue-green shading indicates equity above the initial balance, orange below it. Net funding is signed, fees are cumulative charges, and slippage measures adverse execution relative to the reference. The bars compare changes across three consecutive 48-step blocks with no reset. Block amounts are rounded for display.

## Reproduction

Run `python -m tools.draw` in the project root after installing the listed dependencies. SVGs contain selectable text. PNGs are exported at 300 dpi. The renderer writes only the named chart exports. A repeated `python -m tools.measure` prints the timing distribution for the current machine without modifying the recorded evidence.

The [figure tests](../tests/test_figures.py) independently check sample membership, loss, compounding, risk windows, account totals, observer isolation and measurement counts. Runtime measurements, fonts and rasterisation can vary across environments.

---

[Overview](../README.md#overview) · [Run the replay](../README.md#quick-start)
