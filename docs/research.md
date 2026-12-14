[CryptoPerpML](../README.md) / [Documentation](../README.md#documentation) / Research and validation

# What was knowable at the decision?

A bar can be stamped 10:00 even though its closing price becomes available only after 10:01. Joining on the stamp alone would leak that price into an earlier decision. The CTA research pipeline records the observation window, the release and the decision on separate clocks.

## Source evidence and model inputs

In the private store, raw archives are retained alongside their checksums. Normalisation produces typed, time-keyed columns. Contract identity includes the listing lifetime. Coverage checks compare expected intervals against received rows, and disputed prices keep their quality status. A later change to an archive belongs to a new version.

The public [tape](../perplab/tape.py) starts after that boundary. It generates one contract on a regular grid and a separate sensor stream. Three absent readings exercise the missing-data path. Rates are attached to scheduled events at deliberately uneven intervals.

| Question | Where the answer is used |
| --- | --- |
| Has an observation been released and is it fresh? | Feature window |
| Could the contract be traded at the decision? | Action permission in the private system |
| Did a later review reject the reference price? | Fill and scoring rules |
| Has the outcome become observable? | Training eligibility |
| What actually settled? | Account and performance measurement |

The separation matters for sequential models. An earlier implementation applied a decision mask to the observation path. Valid intermediate observations were zeroed before reaching the network. A replay with unchanged parameters showed that this changed decisions. Checking the shape of the input tensor alone would have missed it.

The public sensor shows what reaches the network after the time join. The dashed mean moves to zero after scaling. Nearby lags remain highly correlated. A mask that zeroed intermediate readings would change both distributions and the correlation structure.

[![First training block sensor distributions and lag correlations](../figures/03-features.svg)](../figures/03-features.svg)

## One training row, worked by hand

The illustration uses an integer clock relative to the start of the synthetic stream. A step lasts 60,000 ms. A reading becomes usable 370 ms after its window closes. The prediction target is the sign of the reading released three steps after the decision.

At fit index 96 the last available target belongs to decision 93. Its outcome window opens at step 95 and closes at step 96. The release occurs exactly at the fit time. A label that arrives even one millisecond later is ineligible.

| Decision index | Target release index | At fit 96 |
| --- | --- | --- |
| 93 | 96 | Eligible if inputs and target exist |
| 94 | 97 | Purged |
| 95 | 98 | Purged |
| 96 | 99 | First evaluation decision |

The [splitter](../perplab/splits.py) accepts a separate interval for every sample. It verifies that the label starts at or after the decision, ends after it starts and clears any additional embargo before fitting. An earlier decision with a longer horizon can be excluded while a later one qualifies.

[![Chronological blocks and held-out sensor classification losses](../figures/05-folds.svg)](../figures/05-folds.svg)

## Walk-forward training on the CPU

For each block, [the training loop](../perplab/learning.py) builds six-reading windows, fits a scaler on complete training examples and initialises a small classifier. A model factory lets another classifier accept the same inputs and emit one logit per window. Each fit uses 32 full-batch updates. Inference runs with the fitted transform and gradients disabled.

The fixture has a smooth, noisy sensor and a separately seeded price walk. The label is learnable by construction. Loss reduction checks that gradients reach the network. It says nothing about return predictability.

| Fit index | Time-eligible rows | Complete training rows | Evaluation slots | Abstentions |
| --- | ---: | ---: | ---: | ---: |
| 96 | 94 | 81 | 48 | 4 |
| 144 | 142 | 126 | 48 | 2 |
| 192 | 190 | 170 | 48 | 6 |

An incomplete window keeps its place on the evaluation clock. The sensor book retains its existing inventory. The independent clock book can still trade. Evaluation labels are unnecessary for either action.

## A separate training diagnostic

The [figure calculations](../tools/measure.py) split the first training period again at decision 72. They train a fresh copy of the public classifier on earlier examples and measure validation loss without using the validation rows for scaling or gradient updates. The diagnostic weights are discarded.

[![Training, validation and gradient diagnostics for a separate inner fit](../figures/04-learning.svg)](../figures/04-learning.svg)

There is a further distinction between abstention and a missing outcome. In the first test block, one valid prediction has a missing future reading. In the third, two predictions extend beyond the generated stream. They remain in the account path. [Figure methods](figures.md) gives the score denominators.

## Tests that can change the interpretation

Run `python -m unittest discover -s tests -p test_pipeline.py -v`.

- [Prefix tests](../tests/test_pipeline.py) replace future readings with high values, low values and a truncated stream. Earlier windows must match, and a later window must change on truncation.
- A second fit perturbs future observations and checks earlier predictions. This also exercises scaling and training membership.
- A mixed-horizon example makes the older sample mature later. A fixed row gap fails that example.
- A flat policy passes through the same accounting loop. Any fee, position or movement in its equity would indicate an error.

The private research workflow separates exploratory iterations from frozen comparisons and prospective observations. Reusing a historical period for design makes it development evidence. No historical evaluation or prospective result is included here.

---

[Research pipeline](../README.md#research-pipeline) · [Next · Execution and accounting](execution.md)
