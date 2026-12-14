from dataclasses import replace
from unittest import TestCase

import torch

from perplab.learning import run_folds
from perplab.replay import simulate
from perplab.splits import walk_forward_folds
from perplab.tape import LAG, STEP, Reading, asof, generate, validate, windows


class TimingTests(TestCase):
    def test_asof_boundary_null_and_age(self):
        rows = [Reading(8, 1.0), Reading(10, None), Reading(13, 2.0)]
        self.assertEqual(
            asof(rows, [7, 8, 9, 10, 12, 14, 15], 1), [None, 1, 1, None, None, 2, None]
        )
        with self.assertRaises(ValueError):
            asof(rows[::-1], [10], 0)

    def test_purge_is_specific_to_label(self):
        folds = walk_forward_folds(
            [0, 1, 2, 3, 4, 5],
            [0, 1, 2, 3, 4, 5],
            [4, 2, 3, 4, 5, 6],
            first_test_start_ms=3,
            test_span_ms=2,
            end_ms=6,
        )
        self.assertEqual(folds[0].train_idx.tolist(), [1, 2])
        self.assertEqual(folds[0].test_idx.tolist(), [3, 4])
        self.assertEqual(folds[1].test_idx.tolist(), [5])

    def test_future_edits_and_truncation(self):
        _, rows = generate()
        times = [i * STEP + LAG for i in range(len(rows))]
        original = windows(rows, times)
        for i in (19, 74, 140):
            prefix = rows[:i]
            for suffix in (
                [],
                [replace(r, value=-99.0) for r in rows[i:]],
                [replace(r, value=99.0) for r in rows[i:]],
            ):
                self.assertEqual(
                    windows(prefix + suffix, times)[: i + 1], original[: i + 1]
                )
            self.assertNotEqual(windows(prefix, times)[i + 1 :], original[i + 1 :])

    def test_gap_or_unknown_settlement_stops_the_run(self):
        bars, _ = generate()
        for invalid in (
            bars[:2] + bars[3:],
            [replace(bars[0], rate=None)],
            [replace(bars[0], mark=float("nan"))],
        ):
            with self.assertRaises(ValueError):
                validate(invalid)

    def test_flat_control_and_policy_boundary(self):
        bars, _ = generate(12)
        scores = dict.fromkeys(range(11), 0.5)
        flat = simulate(bars, scores, lambda i, p, q: dict.fromkeys(q, 0))
        self.assertEqual(flat["equity"], [1000] * 12)
        self.assertEqual(flat["routes"], 0)
        with self.assertRaisesRegex(ValueError, "one target"):
            simulate(bars, scores, lambda i, p, q: {})

    def test_pipeline_and_future_perturbation(self):
        torch.set_num_threads(1)
        bars, rows = generate(241)
        scores, fits = run_folds(rows, 240)
        alternate, _ = run_folds(
            rows[:130] + [replace(r, value=80.0) for r in rows[130:]], 240
        )
        self.assertEqual(
            [scores[i] for i in range(96, 131)], [alternate[i] for i in range(96, 131)]
        )
        self.assertEqual([f["purged"] for f in fits], [2, 2, 2])
        self.assertTrue(
            all(
                f["initial_loss"] > f["final_loss"] and f["max_grad_norm"] > 0
                for f in fits
            )
        )
        self.assertEqual(sum(v is None for v in scores.values()), 12)
        report = simulate(bars, scores)
        self.assertEqual(len(report["equity"]), 145)
        self.assertGreater(report["incomplete"], 0)
        self.assertGreater(report["lookups"], 0)
        self.assertTrue(report["restore_verified"])
