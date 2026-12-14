"""Independent arithmetic for the reported public panels."""

import json
from unittest import TestCase

import numpy as np

from perplab.replay import simulate
from perplab.tape import generate
from tools.measure import ROOT, calendar_fixture, model_inputs, replay_inputs, rolling


class FigureTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report, cls.a, cls.routes, cls.inputs = replay_inputs()

    def test_balance_and_tracking(self):
        a = self.a
        nav = np.array(self.report["equity"])
        np.testing.assert_allclose(nav[1:], a["a"] + a["b"], rtol=0, atol=1e-8)
        self.assertEqual(
            np.count_nonzero(a["filled"] != a["routed"]), self.report["incomplete"]
        )
        self.assertEqual(abs(a["routed"]).sum(), 152)
        self.assertEqual(abs(a["filled"]).sum(), 79)
        np.testing.assert_array_equal(np.cumsum(a["filled"]), a["inventory"])
        self.assertTrue((np.abs(a["net"]) <= a["gross"]).all())
        for key in ("funding", "fees", "slippage"):
            expected = self.report["account"]["shortfall" if key == "slippage" else key]
            self.assertAlmostEqual(a[key][-1], expected)

    def test_observer_isolated(self):
        bars, _ = generate(12)
        scores = dict.fromkeys(range(11), 0.5)

        def mutate(event, requests, books):
            books.net.cash = 0
            event.clear()
            requests.clear()

        self.assertEqual(simulate(bars, scores), simulate(bars, scores, observe=mutate))

    def test_training_and_test_membership(self):
        x, z, (curve, n, m), folds = model_inputs(*self.inputs)
        self.assertEqual((x.shape, n, m), ((81, 6), 57, 22))
        np.testing.assert_allclose(z.mean(0), 0, atol=1e-7)
        np.testing.assert_allclose(z.std(0), 1, atol=1e-7)
        self.assertEqual(curve.shape, (33, 3))
        self.assertTrue(np.isfinite(curve).all())
        self.assertEqual([r[3] for r in folds], [43, 46, 40])
        # Recreate binary losses by indexing the generated release directly.
        rows, probs, _ = self.inputs
        for start, end, _, count, loss, _ in folds:
            costs = []
            for i in range(start, end):
                if probs[i] is None or i + 2 >= len(rows) or rows[i + 2].value is None:
                    continue
                p = probs[i] if rows[i + 2].value > 0 else 1 - probs[i]
                costs.append(-np.log(p))
            self.assertEqual(count, len(costs))
            self.assertAlmostEqual(np.mean(costs), loss)

    def test_calendar_and_risk(self):
        nav, m = calendar_fixture()
        self.assertEqual(m.shape, (3, 12))
        self.assertAlmostEqual(nav[59] / nav[31] - 1, m[0, 1])
        self.assertAlmostEqual(np.prod(1 + m), nav[-1] / nav[0])
        nav = np.array(self.report["equity"])
        t, sd, q, _ = rolling(nav)
        self.assertEqual((t[0], t[-1]), (24, 144))
        for i, j in enumerate(t):
            daily = nav[j - 23 : j + 1] / nav[j - 24 : j] - 1
            self.assertAlmostEqual(100 * np.std(daily, ddof=1), sd[i])
            self.assertAlmostEqual(100 * np.percentile(daily, 10), q[i])

    def test_measured_aggregates(self):
        data = json.loads((ROOT / "evidence/engineering.json").read_text())
        for row in data["coverage"]["feeds"].values():
            self.assertEqual(
                len(row["missing_per_million"]), data["coverage"]["instruments"]
            )
        d = data["monitor"]
        self.assertEqual(d["scheduled_slots"], d["healthy"] + d["failed"] + 1)
        self.assertIn(d["missing_slot_index"], range(d["scheduled_slots"]))
        timing = json.loads((ROOT / "evidence/matcher.json").read_text())
        self.assertEqual(timing["routes"], len(self.routes))
        self.assertEqual(sum(timing["counts"]), len(self.routes) * timing["passes"])
