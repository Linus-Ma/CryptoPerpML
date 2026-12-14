<h1 align="center">CryptoPerpML</h1>

<p align="center"><strong>Deep Learning–Driven CTA Trading System for Cryptocurrency Perpetual Futures</strong></p>

<p align="center">
  <a href="#overview"><img src="https://img.shields.io/badge/CTA-Systematic_Trading-24588A?style=flat-square&amp;labelColor=253C51" alt="CTA · Systematic Trading" height="20"></a>
  <a href="#deep-learning"><img src="https://img.shields.io/badge/Deep_Learning-PyTorch_2.15-24588A?style=flat-square&amp;labelColor=253C51" alt="Deep Learning · PyTorch 2.15" height="20"></a>
  <a href="#walk-forward-validation"><img src="https://img.shields.io/badge/Quantitative_Research-Walk--forward-24588A?style=flat-square&amp;labelColor=253C51" alt="Quantitative Research · Walk-forward" height="20"></a>
  <br>
  <a href="#technology-stack"><img src="https://img.shields.io/badge/Python-3.12-24588A?style=flat-square&amp;labelColor=253C51" alt="Python · 3.12" height="20"></a>
  <a href="#quick-start"><img src="https://img.shields.io/badge/Local_tests-18_passed-117970?style=flat-square&amp;labelColor=253C51" alt="Local tests · 18 passed" height="20"></a>
  <a href="#cloud-infrastructure"><img src="https://img.shields.io/badge/Deployment-Linux_VPS-24588A?style=flat-square&amp;labelColor=253C51" alt="Deployment · Linux VPS" height="20"></a>
  <a href="#paper-trading"><img src="https://img.shields.io/badge/Paper_trading-Demo_deployed-117970?style=flat-square&amp;labelColor=253C51" alt="Paper trading · Demo deployed" height="20"></a>
</p>

<p align="center">
  <a href="#research-pipeline">Research</a> &nbsp;&nbsp;
  <a href="#backtesting--analytics">Backtesting</a> &nbsp;&nbsp;
  <a href="#execution-management-system">Execution</a> &nbsp;&nbsp;
  <a href="#paper-trading">Paper&nbsp;Trading</a> &nbsp;&nbsp;
  <a href="#quick-start"><strong>Quick&nbsp;Start</strong></a> &nbsp;&nbsp;
  <a href="#documentation">Docs</a> &nbsp;&nbsp;
  <a href="docs/figures.md">Figures</a>
</p>

## Overview

**CryptoPerpML** is a deep learning CTA system for USDT-margined perpetual futures. I built it to measure how fees, funding and incomplete fills affect the return a portfolio can capture.

**Quantitative research.** I train neural networks on point-in-time market data, evaluate them out of sample and replay the resulting portfolios against a ledger of fills and cash flows.

**Systematic trading.** On a Linux VPS, the private system runs frozen models, checks risk, routes orders to Binance USD-M Demo and reconciles the virtual account automatically.

**Public edition.** [Run the offline replay](#quick-start) to train a PyTorch classifier and trace a partial fill across two books. Data quality and infrastructure charts use measured aggregates. Model and portfolio results are synthetic.

| Area | Verified engineering record |
| --- | --- |
| [Data audit](#research-pipeline) | **46,149,001 contract-minutes** across 15 contracts and four feeds |
| [Research](#walk-forward-validation) | **4 forward studies** with separate schedules and checkpoints |
| [Probes](#monitoring--recovery) | **863 of 864** scheduled checks succeeded over 72 hours |
| [Recovery](docs/operations.md#backup-evidence) | **4 off-host backups** restored and verified |

## Key Features

- [**Point-in-time training**](docs/research.md) keeps observation history, trading permissions and label availability separate.
- [**Portfolio accounting**](#portfolio--risk-management) attributes fees, funding and marked profit to each strategy while reconciling the combined account.
- [**Order recovery**](docs/execution.md) resolves missing acknowledgements by order ID and counts partial fills once.
- [**Unattended operation**](#cloud-infrastructure) isolates the paper account, a local comparison and forward studies so each can recover independently.

## Research Pipeline

### Market Data & Feature Engineering

A ticker can disappear and later return as a different contract. The research store assigns each listing its own lifetime, retains source checksums and checks trade, mark, index and premium series against their expected grids.

One archive audit found **1,361 missing trade minutes** despite 99.9971% coverage. The right panel counts blocked intervals. A single interval can span many minutes and can include a price that failed a cross-check even when the original record was present.

<p align="center">
  <a href="figures/02-coverage.svg"><img src="figures/02-coverage.svg" alt="Archive audit. Missing minutes per million by feed and blocked intervals across 15 contracts." width="860"></a>
</p>

A bar’s closing time and its release time can differ. The [input builder](perplab/tape.py) selects the latest reading available at the decision, checks its age and preserves a missing value. The [leakage checks](tests/test_pipeline.py) edit or remove future readings and verify that earlier inputs and predictions stay unchanged.

<details>
<summary>Feature diagnostics · scaling and lag correlation</summary>

The two histograms use the same bins for 81 complete training windows. Scaling centres the synthetic sensor readings. Nearby lags remain strongly correlated because the underlying sensor varies slowly.

<p align="center">
  <a href="figures/03-features.svg"><img src="figures/03-features.svg" alt="Synthetic sensor distributions before and after scaling, with a six-lag correlation matrix." width="820"></a>
</p>
</details>

### Deep Learning

A sequence model needs observations between trading decisions. An early implementation applied the decision mask to the entire input path, erasing valid intermediate observations while leaving the tensor shape intact. Replaying the same weights with those observations restored changed the model’s decisions.

I now check which observations reach the network, how gradients and weights change during training, and which checkpoint produces each forecast. The public [PyTorch classifier](perplab/learning.py) predicts the sign of a synthetic sensor three steps ahead. Prices follow a separate random process.

For the training diagnostic, I reserved 22 later windows for validation and fitted the classifier on 57 earlier windows. The right panel tracks the gradient norm before clipping.

<p align="center">
  <a href="figures/04-learning.svg"><img src="figures/04-learning.svg" alt="Synthetic inner fit. Training and validation loss over 32 updates, with gradient norm before clipping." width="860"></a>
</p>

### Walk-Forward Validation

A training example can start before a split and still depend on a price observed after it. The [splitter](perplab/splits.py) excludes each label that has yet to mature. For every out-of-sample block, the training loop fits a new scaler and model using only the history available at the boundary.

Once I use a historical result to revise a model, I treat that period as development history. Four forward studies track frozen designs on newly arriving data, each with separate checkpoints and no control over the paper account.

<details>
<summary>Validation timeline · three expanding fits and their test losses</summary>

All 144 synthetic decisions remain on the account timeline. Twelve lack complete inputs and three predictions lack an observable outcome. The classification comparison therefore scores 129 predictions.

<p align="center">
  <a href="figures/05-folds.svg"><img src="figures/05-folds.svg" alt="Three walk-forward blocks, purged rows and classification losses against a constant forecast." width="820"></a>
</p>

[Work through the label boundary by hand](docs/research.md#one-training-row-worked-by-hand)

</details>

## Backtesting & Analytics

The historical backtester reconstructs the account as events occur. Funding belongs to the position held at settlement. A later fill can change inventory, and an unfilled exit leaves the account exposed. The [public replay](perplab/replay.py) uses the next open, charges fees on fills and includes adverse slippage in execution prices.

The intraday replay is too short for monthly statistics. To check compounding, I used a separate **synthetic calendar** with one fixed lot and 1,095 daily marks. Multiplying the monthly growth factors reproduces the ratio of closing to opening equity.

<p align="center">
  <a href="figures/06-backtest.svg"><img src="figures/06-backtest.svg" alt="Fixed-lot synthetic calendar. Cumulative net return, drawdown, daily returns and compounded monthly returns." width="860"></a>
</p>

## Portfolio & Risk Management

In the public replay, each strategy maintains its own inventory and cash. When the two strategies want opposite trades, the portfolio crosses the matching quantity at a common reference price. The [allocator](perplab/execution.py) distributes partial external fills in whole lots. A separate account tracks the net position.

Gross exposure can remain high while net exposure falls close to zero. Both books’ contributions use opening portfolio equity as the denominator, so their sum reproduces the portfolio return.

<p align="center">
  <a href="figures/07-portfolio.svg"><img src="figures/07-portfolio.svg" alt="Synthetic two-book portfolio. Gross and net exposure, equity shares and return contributions." width="860"></a>
</p>

**Risk controls** depend on what the system can verify. With stale inputs and a reconciled account, the [public guard](perplab/execution.py) allows a book to reduce its position or close it. If reconciliation fails, it holds inventory unchanged. The [fault tests](tests/test_execution.py) exercise both cases.

<details>
<summary>Risk diagnostics · rolling dispersion, lower tail and drawdown</summary>

Each rolling estimate uses the last 24 returns. Drawdown retains the earlier account peak. In this replay, recent volatility had already eased when the account reached its deepest drawdown.

<p align="center">
  <a href="figures/08-risk.svg"><img src="figures/08-risk.svg" alt="Rolling sample standard deviation, tenth percentile and drawdown in the synthetic account." width="820"></a>
</p>
</details>

## Execution Management System

During a paper trading run, the wallet agreed with every recorded fill, yet the portfolio missed several positions. A worker had stopped partway through a batch. Requests it never submitted left no trace in the wallet.

I now compare **targets with fills** as well as **fills with balances**. In the public replay, 55 of 57 routed requests received at least one lot. Only 31 filled completely.

<p align="center">
  <a href="figures/01-tracking.svg"><img src="figures/01-tracking.svg" alt="Synthetic requests and booked inventory, with the unfilled quantity after each attempt." width="860"></a>
</p>

When an acknowledgement goes missing, the router queries the original order ID. The [order handler](perplab/execution.py) applies only the increase in cumulative filled quantity. The [ledger](perplab/ledger.py) checks the net account against both strategy books and an independent cash-flow calculation.

<details>
<summary>Execution diagnostics · fill rates, local processing time and reconciliation</summary>

The matcher filled 79 of 152 requested lots. Panel b measures 2,850 local Python calls, excluding storage and network time. Panel c shows the small floating-point differences between the three accounting calculations.

<p align="center">
  <a href="figures/09-execution.svg"><img src="figures/09-execution.svg" alt="Synthetic fill outcomes, local order-handler timings and equity reconciliation residuals." width="820"></a>
</p>

[Follow a partial fill through the books](docs/execution.md#a-worked-example)

</details>

## Cloud Infrastructure

On the private Linux VPS, systemd supervises two workers. One manages the virtual venue account. The other matches locally without account credentials. Each owns its decision clock, lock and journal. This split let the comparison worker keep running during a controlled interruption to account access.

Two short load tests measured the host while it ran inference on generated inputs. Peak process-group memory was 1.355 GiB and 1.147 GiB. The second test overlapped public data sampling and backup activity. Disk and network counters cover the entire host.

<p align="center">
  <a href="figures/10-cloud.svg"><img src="figures/10-cloud.svg" alt="Measured CPU utilisation, memory, disk and network traffic during two short VPS tests." width="860"></a>
</p>

## Monitoring & Recovery

The monitor checks whether a worker ran, whether it routed the intended requests and whether the account reconciled. During a 72-hour observation window, every probe that started succeeded. One scheduled probe coincided with a host outage, leaving **99.884% probe coverage**.

<p align="center">
  <a href="figures/11-monitoring.svg"><img src="figures/11-monitoring.svg" alt="Measured API latency, request-weight observations, probe coverage and controlled recovery times." width="860"></a>
</p>

The private deployment keeps encrypted backups off the host. I verify a restored copy in isolation before allowing it to take over as the sole writer. The [offline journal](perplab/journal.py) demonstrates how a restored SQLite copy is checked against the expected event-chain digest and account balances.

## Paper Trading

At each scheduled decision, the private CTA service prepares market inputs and runs the frozen models. The portfolio manager compares the new targets with current holdings. After risk checks, the execution worker routes the difference to Binance Demo and reconciles virtual fills and funding. If an instruction expires, it remains visible as missed execution.

The **synthetic account** in the public replay spans three evaluation blocks. The second block lost more than the first gained. The account ended at 994.22 virtual units from an initial 1,000, including the mark on the open position. Fill prices already incorporate slippage.

<p align="center">
  <a href="figures/12-paper.svg"><img src="figures/12-paper.svg" alt="Synthetic equity and trading costs over 144 decisions. No exchange account data." width="860"></a>
</p>

## Technology Stack

| Layer | Private CTA system | Public repository |
| --- | --- | --- |
| Market data | Polars, Arrow, Parquet, DuckDB | NumPy, generated tape, integer clocks |
| Deep learning | PyTorch on CPU and GPU | PyTorch 2.15 on CPU |
| Execution | Virtual venue integration, SQLite | Local matcher, ledger and replay |
| Operations | Linux, systemd, off-host backups | Isolated restore and a sample service |
| Analysis | Portfolio and execution diagnostics | Matplotlib, SVG and 300 dpi PNG |

## Quick Start

Use **Python 3.12** from the repository root. Create a virtual environment with `python -m venv .venv`. Activate it with `.\.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` on macOS and Linux.

```bash
python -m pip install -r requirements.txt
python -m perplab
```

The CPU replay fits the classifier three times, processes 144 decisions and verifies a restored snapshot. Once dependencies are installed, it runs offline without credentials or market files.

- `python -m perplab --json` prints the equity path and training diagnostics.
- `python -m unittest discover -s tests -v` runs the local checks for data timing, accounting, recovery and figure calculations.
- `python -m tools.measure` measures order handling on your machine.

## Documentation

| Guide | What you can trace |
| --- | --- |
| [Research and validation](docs/research.md) | One observation from publication through scaling, fitting and evaluation |
| [Execution and accounting](docs/execution.md) | A partial fill, a position reversal and three equity calculations |
| [Deployment and recovery](docs/operations.md) | Worker isolation, failure handling and backup verification |
| [Figure methods and downloads](docs/figures.md) | All 12 figures, their data sources, definitions and full-resolution exports |

<details>
<summary>Repository layout</summary>

| Directory | Contents |
| --- | --- |
| `perplab/` | Data, time splits, model fitting, risk checks, order handling and the ledger |
| `tests/` | Leakage, accounting, recovery and figure checks |
| `deploy/` | [One-shot systemd unit](deploy/perplab-replay.service) for the offline replay |
| `evidence/` | [Engineering aggregates](evidence/engineering.json) and [local timings](evidence/matcher.json) |
| `tools/` | [Measurement code](tools/measure.py) and [Matplotlib source](tools/draw.py) |
| `figures/` | SVG and 300 dpi PNG exports |
| `docs/` | Research, execution, operations and figure guides |

</details>

## Intellectual Property

I keep the CTA features, neural architectures, training objectives, weights, signals, portfolio rules, risk limits and account history private. The public classifier and policies were written for the offline replay.

The repository contains no exchange credentials, historical market dataset or private model artefacts. Third-party dependencies retain their own licences. No general redistribution licence is granted here.

[Back to overview](#overview)
