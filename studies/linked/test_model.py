import unittest
from dataclasses import replace
from unittest.mock import patch

from studies.fit.growing.model import Shock, innovations
from .bank import Bank, buy, fund
from .model import Scenario, check, opening, simulate, step
from .run import design, summarize


class Linked(unittest.TestCase):
    def test_application_precedes_new_information(self):
        scenario = Scenario()
        start = opening("F", scenario)
        normal = step("F", scenario, start, .02, Shock())
        shock = step("F", scenario, start, .02, Shock(costs=1.))
        self.assertEqual((normal.new_mortgage, normal.mortgage_rate), (390_000_000_000, .045))
        self.assertEqual(shock.new_mortgage, normal.new_mortgage)
        self.assertEqual(shock.mortgage_rate, normal.mortgage_rate)
        self.assertNotEqual(shock.state.quote, normal.state.quote)
        self.assertEqual(shock.state.belief, normal.state.belief)

    def test_headline_and_policy_use_different_lags(self):
        tape = (Shock(),) * 9
        b = simulate("B", Scenario(), tape).rows
        for f in b[:4]:
            self.assertEqual(f.expected, -.02)
        self.assertAlmostEqual(b[0].price_signal, .02)
        observed = b[3].state.quote / 1_000_000 - 1
        self.assertEqual(b[4].price_signal, observed)
        self.assertAlmostEqual(b[4].expected, -.012 + .2 * observed)
        self.assertEqual(b[:6], simulate("B", Scenario(), tape[:6]).rows)

    def test_identical_funding_and_rate_rules_remove_the_label_effect(self):
        # Force fiat to read the fixed funding rules, independent of its label.
        sc = Scenario(prior="common", stress=True)
        tape = innovations(52001, 130, study=6, law="downturn")
        b = simulate("B", sc, tape)
        self.assertEqual(b, simulate("K", sc, tape))
        from . import model
        original = model._rates
        with patch.object(model, "_rates", lambda regime, *args: original("B", *args)), \
                patch.object(model, "fund", lambda bank, regime, *args: fund(bank, "B", *args)), \
                patch.object(model, "check", lambda old, flow, regime: check(old, flow, "B")):
            self.assertEqual(b, simulate("F", sc, tape))

    def test_new_mortgage_competes_for_the_same_bank_capital(self):
        bank = Bank(1000, 625, 625, 0, 2000, 500)
        self.assertEqual(bank.equity, 250)
        for arm in "FBK":
            result = fund(bank, arm, 3000, 9000, 0.)
            self.assertEqual(result.draw, 500)
            sale = buy(bank, 400)
            self.assertEqual(sale.equity, 250)
            self.assertEqual(sale.high, 1025)
            self.assertEqual(fund(sale, arm, 3000, 9000, 0.).draw, 100)
        with self.assertRaises(ValueError):
            buy(bank, 501)

    def test_adverse_audit_rejects_tampering(self):
        sc = Scenario(stress=True)
        h = simulate("B", sc, (Shock(),) * 96)
        i = next(i for i, r in enumerate(h.rows) if r.cash_gap)
        old, f = h.rows[i - 1].state, h.rows[i]
        book = f.state.book
        corrupt = replace(book, reserves=book.reserves + 1, advance=1)
        for bad in (replace(f, state=replace(f.state, book=corrupt)),
                    replace(f, cash_gap=f.cash_gap - 1, supply_gap=f.supply_gap + 1),
                    replace(f, pension_owed=f.pension_owed + 1),
                    replace(f, credit_gap=f.credit_gap + 1), replace(f, loss=f.loss + 1),
                    replace(f, state=replace(f.state, inventory=f.state.inventory + 1))):
            with self.assertRaises(ArithmeticError):
                check(old, bad, "B")

    def test_retain_losses_and_reconcile_every_quarter(self):
        sc = Scenario(1.6, stress=True)
        tape = (Shock(),) * 400
        h = simulate("F", sc, tape)
        self.assertFalse(h.stop)
        old = opening("F", sc).book
        for f in h.rows:
            end = f.state.book
            self.assertEqual(end.deposits - old.deposits, f.firm_draw + f.new_mortgage
                             - f.interest + f.coupon - f.paid + f.payout)
            self.assertEqual(end.equity - old.equity, f.interest - f.coupon
                             + f.accrued - f.loss - f.payout)
            old = end
        summary = summarize(h, sc)
        self.assertGreater(summary["defaults"], 0)
        self.assertGreater(summary["rationed_quarters"], 0)
        buffered = replace(sc, buffer=True)
        self.assertLess(summarize(simulate("F", buffered, tape), buffered)["rationed_quarters"],
                        summary["rationed_quarters"])
        self.assertNotEqual(simulate("F", replace(sc, covenant=False), tape).rows[-1].state.capital,
                            h.rows[-1].state.capital)

    def test_birth_response_is_lagged_and_changes_output(self):
        tape = (Shock(),) * 200
        sc = Scenario(1.6, stress=True)
        normal = simulate("F", sc, tape).rows
        feedback = simulate("F", replace(sc, feedback=True), tape).rows
        i = next(i for i, r in enumerate(normal) if r.delivered[0] < r.state.people.needs[0])
        end_year = (i // 4 + 1) * 4
        self.assertEqual(normal[:end_year], feedback[:end_year])
        self.assertLess(feedback[end_year].state.people.children, normal[end_year].state.people.children)
        self.assertEqual(feedback[end_year+79].state.people.workers, normal[end_year+79].state.people.workers)
        self.assertLess(feedback[end_year+80].state.people.workers, normal[end_year+80].state.people.workers)
        self.assertNotEqual(feedback[-1].state.produced, normal[-1].state.produced)

    def test_unsmoothed_control_keeps_failure(self):
        sc = Scenario(1.6, pricing="none", smoothing=False, damped=False)
        path = simulate("F", sc, (Shock(),) * 400)
        self.assertEqual(path.stop, "unfunded production")
        self.assertEqual(len(path.rows), 58)
        self.assertTrue(all(r.state.people.labour == 1 for r in path.rows))

    def test_design_has_no_duplicates(self):
        cases = list(design())
        self.assertEqual(len(cases), 40)
        self.assertEqual(len({k for k, _ in cases}), 40)
        self.assertEqual(len({c for _, c in cases}), 40)
        with self.assertRaises(ValueError):
            Scenario(feedback=True, migration="positive")
