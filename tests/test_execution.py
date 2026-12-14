from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from perplab.execution import Order, Status, allocate, cross, guard
from perplab.journal import append, open_journal, replay, verify_backup
from perplab.ledger import Books, Wallet
from perplab.replay import execute
from perplab.tape import STEP, Bar


def example():
    return execute(0, {"sensor": 3, "clock": -1}, Bar(STEP, 100, 102, 1, False, None))


class ExecutionTests(TestCase):
    def test_largest_remainders(self):
        for sign in (1, -1):
            for a in range(6):
                for b in range(6):
                    for n in range(a + b + 1):
                        lots = allocate(n * sign, {"a": a * sign, "b": b * sign})
                        self.assertEqual(sum(lots.values()), n * sign)
                        self.assertTrue(
                            0 <= lots["a"] * sign <= a and 0 <= lots["b"] * sign <= b
                        )
        self.assertEqual(allocate(1, {"b": 1, "a": 1}), {"a": 1, "b": 0})
        with self.assertRaises(ValueError):
            allocate(-1, {"a": 1})

    def test_internal_cross_and_short_fill(self):
        internal, residual = cross({"a": -3, "b": 2})
        self.assertEqual(sum(internal.values()), 0)
        self.assertEqual(residual, {"a": -1, "b": 0})
        event = example()
        self.assertEqual((event["filled"], event["routed"]), (1, 2))
        self.assertAlmostEqual(Books().post(event), 1000 + 2 - 0.02 - 100.02 * 0.0003)

    def test_invalid_attribution_and_cost_without_fill(self):
        event = example()
        with self.assertRaisesRegex(ValueError, "Unallocated"):
            Books().post(event | {"allocations": {"sensor": 2, "clock": -1}})
        with self.assertRaisesRegex(ValueError, "Fee without"):
            Books().post(event | {"filled": 0, "allocations": {}})

    def test_stale_reduction_and_reconciliation(self):
        self.assertEqual(guard(5, 4, fresh=False, reconciled=True, limit=3), 4)
        self.assertEqual(guard(5, -1, fresh=False, reconciled=True, limit=3), 5)
        self.assertEqual(guard(1, 5, fresh=True, reconciled=False, limit=3), 1)

    def test_cumulative_receipts_and_finality(self):
        order = Order("a", -3)
        order.timeout()
        self.assertEqual(order.status, Status.UNKNOWN)
        self.assertEqual(order.observe("a", -2), -2)
        self.assertEqual(order.observe("a", -2), 0)
        self.assertEqual(order.status, Status.PARTIAL)
        for invalid in (("b", -2), ("a", -1), ("a", -4)):
            with self.assertRaises(ValueError):
                order.observe(*invalid)
        self.assertEqual(order.observe("a", -2, cancelled=True), 0)
        with self.assertRaises(ValueError):
            order.observe("a", -3)

    def test_reversal_and_funding_on_old_inventory(self):
        w = Wallet(1000)
        w.trade(2, 100, 1, 100)
        w.trade(-3, 110, 1, 110)
        self.assertEqual((w.qty, w.entry, w.nav(105)), (-1, 110, 1023))
        b = Books()
        b.post(example())
        b.post(
            execute(
                1, {"sensor": -1, "clock": 0}, Bar(2 * STEP, 120, 122, 1, True, 0.01)
            )
        )
        self.assertAlmostEqual(b.net.funding, 1.2)
        self.assertEqual(b.net.qty, 0)
        b.replica_cash += 0.01
        with self.assertRaisesRegex(ValueError, "Account mismatch"):
            b.verify(122)

    def test_duplicate_conflict_restore_and_damage(self):
        with (
            TemporaryDirectory() as folder,
            closing(open_journal(Path(folder) / "events.sqlite")) as db,
        ):
            self.assertTrue(append(db, "one", example()))
            self.assertFalse(append(db, "one", example()))
            with self.assertRaisesRegex(ValueError, "Conflicting"):
                append(db, "one", example() | {"fee": 1})
            books, head = replay(db)
            copy = Path(folder).resolve() / "snapshot.sqlite"
            self.assertEqual(verify_backup(db, copy, head), books)
            with self.assertRaises(FileExistsError):
                verify_backup(db, copy, head)
            with self.assertRaisesRegex(ValueError, "head"):
                replay(db, "wrong")
            db.execute("UPDATE events SET payload='{}'")
            db.commit()
            with self.assertRaisesRegex(ValueError, "chain"):
                open_journal(Path(folder) / "events.sqlite")
            with self.assertRaisesRegex(ValueError, "chain"):
                replay(db)
