"""Synthetic checks of the deposit classification and matched prior control."""
from dataclasses import replace
import unittest

from studies.fit.continuity import model, savings as prior
from studies.fit.continuity.test_model import setup
from studies.fit.formation import savings


def evidence():
    # Synthetic pre-2014 summary. Each historical ratio is a separate statistic.
    medians = {
        'personal_deposits_to_expenditure': 2.4,
        'nonterm_to_expenditure': 1.1,
        'term_to_expenditure': 1.35,
        'term_share': .5,
        'chequable_to_expenditure': .6,
    }
    return {'training_summary': {key: {'median': value} for key, value in medians.items()}}


class RenewalTest(unittest.TestCase):
    def test_model_opening_keeps_the_bank_book_and_reclassifies_existing_deposits(self):
        p, _, policy, _ = setup(0, savings_rule=prior.SavingsRule(.5, 1.1))
        base_row, base_state = model.opening(p, policy)
        renewed_row, renewed_state = model.opening(p, replace(policy, savings_rule=savings.rule(evidence())))
        self.assertEqual(renewed_row, base_row)
        for before, after, deposit in (
                (base_state.low_savings, renewed_state.low_savings, renewed_row.book.low),
                (base_state.high_savings, renewed_state.high_savings, renewed_row.book.high)):
            self.assertLess(before.locked, after.locked)
            self.assertLessEqual(after.locked, deposit // 2)
            self.assertLessEqual(max(after.due) - min(after.due), 1)

    def test_mature_balance_rolls_without_income_after_control_runs_off(self):
        rule = prior.SavingsRule(.5, 1, 4)
        opening = prior.open_savings(200, 100, rule)
        self.assertEqual(opening.due, (25, 25, 25, 25))
        renewed = original = opening
        for _ in range(68):
            funds = prior.prepare(200, renewed, 40, 10)
            self.assertEqual((funds.liquid, funds.income, funds.released), (155, 30, 25))
            renewed = savings.close_savings(funds, 30, 0, 100, rule)
            self.assertEqual(renewed, opening)
            savings.validate_settlement(opening, renewed, 200, 200, 0, 100, rule)
            control = prior.prepare(200, original, 40, 10)
            original = prior.close_savings(control, 30, 0, 100, rule)
        self.assertEqual(original.locked, 0)

    def test_purchases_can_use_mature_principal_before_renewal(self):
        rule = prior.SavingsRule(.5, 1, 4)
        before = prior.open_savings(200, 100, rule)
        funds = prior.prepare(200, before, 0, 0)
        with self.assertRaisesRegex(ValueError, 'purchase authority'):
            savings.close_savings(funds, 126, 0, 100, rule)
        closed = savings.close_savings(funds, 110, 0, 100, rule)
        self.assertEqual(closed.due, (25, 25, 25, 0))
        self.assertEqual(prior.prepare(90, closed, 0, 0).liquid, 40)
        savings.validate_settlement(before, closed, 90, 200, 0, 100, rule)
        with self.assertRaisesRegex(ArithmeticError, 'savings settlement'):
            savings.validate_settlement(before, prior.Savings((25, 25, 25, 25)),
                                        90, 200, 0, 100, rule)
        with self.assertRaisesRegex(ArithmeticError, 'savings settlement'):
            savings.validate_settlement(before, closed, 90, 200, 20, 100, rule)

    def test_maturity_and_surplus_can_reach_target_without_reclassifying_old_liquid(self):
        rule = prior.SavingsRule(.5, .7, 4)
        before = prior.open_savings(117, 100, rule)
        self.assertEqual(before.due, (11, 12, 12, 12))
        funds = prior.prepare(117, before, 70, 5)
        closed = savings.close_savings(funds, 35, 5, 100, rule)
        self.assertEqual(closed.due, (12, 12, 12, 40))
        self.assertEqual(prior.prepare(152, closed, 0, 0).liquid, 88)
        savings.validate_settlement(before, closed, 152, 117, 5, 100, rule)
        surplus = prior.prepare(200, prior.Savings((0, 0, 0, 0)), 10, 0)
        self.assertEqual(savings.close_savings(surplus, 0, 0, 100, rule).due, (0, 0, 0, 10))

    def test_zero_balance_and_changed_maturity(self):
        rule = prior.SavingsRule(.5, .6, 4)
        before = prior.Savings((0, 0, 0, 0))
        funds = prior.prepare(0, before, 0, 0)
        self.assertEqual(savings.close_savings(funds, 0, 0, 0, rule), before)
        with self.assertRaisesRegex(ValueError, 'maturity'):
            savings.close_savings(funds, 0, 0, 0, prior.SavingsRule(.5, .6, 3))

    def test_coverage_keeps_inherited_stock_gap_explicit(self):
        report = evidence()
        rule = savings.rule(report)
        self.assertEqual(rule, prior.SavingsRule(.5, .6, 4))
        opening = prior.open_savings(120, 100, rule)
        summary = savings.coverage(120, opening.locked, 100, report)
        self.assertEqual(summary['model'], dict(total=1.2, accessible=.6, term=.6, term_share=.5))
        self.assertEqual(summary['historical'], dict(total=2.4, accessible=1.1, term=1.35, term_share=.5))
        self.assertAlmostEqual(summary['gap']['total'], -1.2)
        self.assertAlmostEqual(summary['gap']['accessible'], -.5)
        self.assertAlmostEqual(summary['gap']['term'], -.75)
        empty = savings.coverage(0, 0, 0, report)
        self.assertIsNone(empty['model']['total'])
        self.assertIsNone(empty['gap']['term_share'])
        with self.assertRaisesRegex(ValueError, 'exceed'):
            savings.coverage(120, 121, 100, report)


if __name__ == '__main__':
    unittest.main()
