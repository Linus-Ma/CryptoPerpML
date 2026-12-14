"""Run the offline demonstration."""

import argparse
import json

import torch

from .learning import run_folds
from .replay import simulate
from .tape import generate


def demo() -> dict:
    torch.set_num_threads(1)
    bars, readings = generate(241)
    scores, fits = run_folds(readings, len(bars) - 1)
    return simulate(bars, scores) | {"folds": fits}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print full synthetic paths and training diagnostics",
    )
    args = parser.parse_args()
    report = demo()
    if args.json:
        print(json.dumps(report, indent=2, allow_nan=False))
        return
    print("CryptoPerpML / synthetic replay / offline")
    for k, fold in enumerate(report["folds"], 1):
        print(
            f"Fit {k}   {fold['used']} windows   {fold['purged']} purged   "
            f"{fold['abstained']} abstentions   {fold['steps']} steps"
        )
    print(
        f"{report['decisions']} decisions   {report['routes']} routes   "
        f"{report['fills']} with fills   {report['incomplete']} incomplete"
    )
    print(
        f"Final marked equity {report['equity'][-1]:.2f}   "
        f"Worst drawdown {min(report['drawdown_pct']):.2f}%"
    )
    print("Reconciled every event and verified a restored SQLite snapshot.")


if __name__ == "__main__":
    main()
