import unittest
from dataclasses import replace
from fractions import Fraction

from .adapter import production_replay
from .model import compare, replay, scenario


class StockFlowBenchmark(unittest.TestCase):
    def test_every_event_matches_production(self):
        for default, external in ((True, True), (False, True), (True, False)):
            with self.subTest(default=default, external=external):
                case = scenario(default=default, external_credit=external)
                compare(replay(case), production_replay(case))

    def test_hand_calculated_critical_events(self):
        rows = {row.event: row for row in replay(scenario())}
        keys = ('a_reserves', 'a_loans', 'a_deposits', 'a_equity',
                'b_reserves', 'b_loans', 'b_deposits', 'b_equity')
        expected = {
            'opening': (32, 80, 100, 12, 30, 0, 20, 10),
            'mortgage': (32, 90, 110, 12, 30, 0, 20, 10),
            'renovation': (22, 90, 100, 12, 40, 0, 30, 10),
            'more_credit': (22, 90, 100, 12, 40, 0, 30, 10),
            'facility_draw': (26, 90, 100, 12, 36, 4, 30, 10),
            'partial_payment': (31, 87, 100, 14, 31, 4, 25, 10),
            'mortgage_close': (31, 80, 100, 7, 31, 4, 25, 10),
            'facility_repay': (26, 80, 100, 6, 36, 0, 25, 11),
        }
        for event, values in expected.items():
            with self.subTest(event=event):
                self.assertEqual(tuple(rows[event].stocks[key] for key in keys), values)
        self.assertTrue(all(row.stocks['issuer_reserves_due'] == 62 for row in rows.values()))
        self.assertEqual(rows['mortgage_close'].stocks['borrower_net_worth'], 15)
        self.assertEqual(rows['mortgage_close'].flows.charge_off, 7)
        self.assertEqual(rows['partial_payment'].flows.mortgage_interest, 2)
        self.assertEqual(rows['facility_repay'].flows.interbank_interest, 1)
        self.assertEqual(rows['renovation'].flows.renovation_spending, 10)
        self.assertEqual(rows['renovation'].flows.renovation_units, 5)
        self.assertIsNone(rows['mortgage_close'].stocks['home_lien'])

    def test_same_loan_stock_decline_has_different_bank_equity_and_deposits(self):
        discharge = replay(scenario())[-1]
        payment = replay(scenario(default=False))[-1]
        self.assertEqual((discharge.household_credit, payment.household_credit), (80, 80))
        self.assertEqual((discharge.stocks['a_equity'], payment.stocks['a_equity']), (6, 13))
        self.assertEqual((discharge.stocks['b_deposits'], payment.stocks['b_deposits']), (25, 18))
        self.assertEqual(discharge.real_household_credit, Fraction(80, 3))

    def test_same_size_advance_can_clear_internally_and_fail_externally(self):
        rejected = replay(scenario())[3]
        approved = replay(scenario(external_credit=False))[3]
        self.assertEqual(rejected.outcome, 'reserve_floor')
        self.assertEqual((approved.outcome, approved.household_credit), ('settled', 93))
        self.assertEqual(approved.stocks['a_reserves'], 22)

    def test_corrupt_creditor_and_restore_final_totals_is_detected_at_first_event(self):
        case = scenario()
        correct = replay(case)
        production = list(production_replay(case))
        damaged = production[2]
        stocks = dict(damaged.stocks)
        stocks['borrower_b_deposit'] += stocks['seller_deposit']
        stocks['seller_deposit'] = 0
        production[2] = replace(damaged, stocks=stocks)
        with self.assertRaisesRegex(ValueError, r'Q1 renovation.*borrower_b_deposit'):
            compare(correct, production)

    def test_missing_or_duplicate_event_is_detected(self):
        case = scenario()
        correct = replay(case)
        with self.assertRaisesRegex(ValueError, r'row 2.*renovation'):
            compare(correct, correct[:2] + correct[3:])
        with self.assertRaisesRegex(ValueError, 'duplicate event'):
            replay(replace(case, events=case.events[:2] + case.events[1:]))

    def test_invalid_real_quantity_is_detected(self):
        case = scenario()
        events = list(case.events)
        events[1] = replace(events[1], renovation_units=6)
        with self.assertRaisesRegex(ValueError, 'invoice quantity'):
            replay(replace(case, events=tuple(events)))


if __name__ == '__main__':
    unittest.main()
