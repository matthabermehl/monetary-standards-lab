from unittest import TestCase

from .stress import stress


class SupplierStress(TestCase):
    def test_postponement_alone_can_also_trigger_the_loss(self):
        for arm in ("F", "B", "K"):
            rows, states = stress(arm, True)
            delayed, queues = stress(arm, True, "keep_waiting")
            self.assertEqual(queues[1].cancelled[0], 0)
            self.assertEqual(queues[1].deferred[0], states[1].cancelled[0])
            self.assertEqual(rows, delayed)

    def test_loss_reaches_a_separate_healthy_borrower(self):
        for arm in ("F", "B", "K"):
            baseline, normal = stress(arm, False)
            rows, states = stress(arm, True)
            self.assertEqual(rows[0], baseline[0])
            self.assertEqual(states[1].proposed, normal[1].proposed)
            self.assertEqual(states[1].cancelled[0], states[1].proposed[0])
            self.assertGreater(normal[1].receipts[1], 0)
            self.assertEqual(states[1].receipts[1], 0)
            self.assertEqual(states[1].payroll, normal[1].payroll)
            # Every lost tick appears in the supplier's closing cash gap.
            self.assertEqual(baseline[1].book.cash[1] - rows[1].book.cash[1],
                             normal[1].receipts[1])
            self.assertFalse(any(normal[2].defaults))
            self.assertEqual(states[2].defaults, (False, True, False, False, False))
            self.assertLess(rows[1].book.cash[1], rows[2].funding.due[1])
            self.assertEqual(rows[2].funding.paid[1], rows[1].book.cash[1])
            self.assertEqual(states[2].losses[1], rows[1].book.debt[1])
            self.assertEqual(rows[2].book.equity, rows[1].book.equity - states[2].losses[1]
                             + rows[2].funding.retained)
            self.assertEqual(baseline[2].funding.bank_shortfall[4], 0)
            self.assertGreater(rows[2].funding.bank_shortfall[4], 0)
            self.assertGreater(states[2].spread, normal[2].spread)
            for t in (2, 3):
                self.assertFalse(states[t].active[1])
                self.assertEqual((states[t].payroll[1], rows[t].book.cash[1],
                                  rows[t].book.debt[1], states[t].sales[1]), (0, 0, 0, 0))
                self.assertGreater(normal[t].payroll[1], 0)
            self.assertFalse(any(states[3].defaults))
        for adverse in (True, False):
            self.assertEqual(stress("B", adverse), stress("K", adverse))
