"""Acceptance tests for the fixed-opportunity synthetic cohort."""

from dataclasses import replace
from fractions import Fraction
import unittest

from lab.ledger import Ledger
from lab.state import Account, Actor, Amount, Event, Period, Stamp
from studies.cohort import credit_fixture, replay, replay_all, verify_replay


class CohortReplayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.arms = replay_all()

    def test_frozen_needs_and_full_followup(self):
        arms = self.arms
        self.assertEqual(set(arms), {"level", "cap", "extension_only", "share"})
        level = arms["level"]
        self.assertEqual(len(level.opportunities), 3)
        expected_rows = {(quarter, household) for quarter in range(1, 61)
                         for household in (1, 2, 3)}
        for arm in arms.values():
            self.assertEqual(arm.opportunities, level.opportunities)
            self.assertEqual(arm.rentals, level.rentals)
            self.assertEqual(arm.collateral_bid_ticks, level.collateral_bid_ticks)
            self.assertEqual(arm.opening_cash, level.opening_cash)
            self.assertEqual(arm.basket_price_ticks, 4_000)
            self.assertEqual([(row.household_id, row.funded_ticks, row.reason)
                              for row in arm.approvals], [
                (1, 100_000, "committed"), (2, 100_000, "committed"),
                (3, 0, "insufficient_unencumbered_cash"),
            ])
            self.assertEqual({(row.outcome.quarter, row.outcome.state.household_id)
                              for row in arm.households}, expected_rows)
            self.assertEqual(len(arm.households), len(expected_rows))
            self.assertEqual(arm.hardship.person_quarters, 240)
            self.assertEqual(arm.funded_approval_rate, Fraction(2, 3))
            self.assertFalse(arm.breaches)
            self.assertEqual([entry.when.period.quarter for entry in arm.journal
                              if entry.kind == "draw"], [0, 0])
            self.assertEqual(len([row for row in arm.households if not row.funded]), 60)

        rows = {(row.outcome.quarter, row.outcome.state.household_id): row
                for row in level.households}
        self.assertEqual(rows[5, 2].auction.reason, "waiting")
        self.assertEqual(rows[5, 2].outcome.housing_reason, "existing_owner")
        sale = rows[6, 2].auction
        self.assertEqual((sale.sale_ticks, sale.cost_ticks, sale.movements[0].paid_ticks,
                          sale.movements[0].loss_ticks), (50_000, 2_000, 48_000, 52_000))
        self.assertTrue(rows[6, 2].outcome.displaced)
        self.assertTrue(rows[60, 2].ever_displaced)
        self.assertEqual(rows[60, 2].loan_status, "default")
        self.assertIsNone(rows[60, 2].payment)
        self.assertIsNone(rows[1, 2].outcome.required_hours)
        self.assertEqual(rows[60, 3].outcome.housing_reason, "no_rental_offer")
        self.assertFalse(rows[60, 3].funded)

    def test_rebound_and_maturity_are_independent(self):
        share = self.arms["share"]
        without_rebound = replay("share", rebound=False)
        cap = self.arms["cap"]
        short_cap = replay("cap", cap_extension=False)
        extension = self.arms["extension_only"]
        self.assertEqual((extension.approvals[0].terms.design,
                          extension.approvals[0].terms.amortization_quarters), ("level", 60))
        self.assertEqual(cap.opportunities, short_cap.opportunities)
        self.assertEqual(cap.approvals[0].terms.expiry_quarter, 60)
        self.assertEqual(short_cap.approvals[0].terms.expiry_quarter, 40)
        self.assertEqual(share.opening_cash, without_rebound.opening_cash)
        self.assertEqual(share.approvals[0].terms, without_rebound.approvals[0].terms)
        self.assertEqual(share.opportunities[1:], without_rebound.opportunities[1:])
        self.assertEqual(share.opportunities[0].earnings_ticks[:8],
                         without_rebound.opportunities[0].earnings_ticks[:8])
        self.assertEqual(share.opportunities[0].earnings_ticks[16:],
                         without_rebound.opportunities[0].earnings_ticks[16:])
        self.assertEqual(without_rebound.opportunities[0].earnings_ticks[8:16], (10_000,) * 8)
        self.assertNotEqual(share.valuation.discounted, without_rebound.valuation.discounted)
        for arm, faces in ((cap, {"loan:home-2": 22_240}),
                           (short_cap, {"loan:home-1": 8_120, "loan:home-2": 65_440}),
                           (share, {"loan:home-2": 68_000}),
                           (without_rebound, {"loan:home-1": 9_000, "loan:home-2": 68_000})):
            self.assertEqual({row.claim_id: row.face for row in arm.terminal.claims}, faces)
            self.assertTrue(all(row.proceeds == 0 for row in arm.terminal.claims))
        cap_44, cap_45 = [row for row in cap.households if row.outcome.state.household_id == 1][43:45]
        self.assertEqual(cap_44.payment.state.closure, "repaid")
        self.assertEqual(cap_45.loan_status, "repaid")
        self.assertIsNone(cap_45.payment)

    def test_fund_cash_and_basket_value_match_counterparties(self):
        for design, arm in self.arms.items():
            with self.subTest(design=design):
                self.assertEqual(arm.valuation.discounted, arm.valuation.discounted_reconciled)
                self.assertEqual(arm.valuation.unit_real, arm.valuation.unit_real_reconciled)
                self.assertEqual(arm.fund_quarters[-1].closing_ticks, 0)
                self.assertEqual(arm.terminal.unpaid_costs, 0)
                self.assertEqual(sum(dict(arm.opening_cash).values()), sum(dict(arm.closing_cash).values()))

        # Level pays three 2,500 instalments after a 1,500 first payment. Both sales
        # net 48,000 each. Fixed costs are 1,900 and eight services cost 80.
        level = self.arms["level"]
        exact_cash = 9_000 + 2 * 48_000 - 200_000 - 1_900 - 80
        self.assertEqual(level.valuation.unit_real, Fraction(exact_cash, 4_000))
        self.assertEqual(sum(row.recoveries_ticks for row in level.fund_quarters), 96_000)

        opening = dict(level.opening_cash)
        actors = {name: i for i, name in enumerate(opening, 1)}
        ledger = Ledger(
            actors=tuple(Actor(actor, "fixture", Period(0), "town") for actor in actors.values()),
            accounts=tuple(Account(name, actor, Amount(0, level.unit)) for name, actor in actors.items()),
            opening={name: balance for name, balance in opening.items() if balance},
            as_of=Stamp(Period(0), 0, 0),
        )
        sequence = 0
        for entry in level.journal:
            for move in entry.moves:
                sequence += 1
                event_id = f"cash-{sequence}"
                event = Event(event_id, Stamp(entry.when.period, 0, sequence), entry.kind,
                              actors[move.source], "cohort")
                ledger.transfer(event, event_id, move.source, move.destination, Amount(move.ticks, level.unit))
        self.assertEqual(ledger.stock(level.unit), sum(opening.values()))
        self.assertEqual({name: ledger.account(name).balance.ticks for name in opening},
                         dict(level.closing_cash))

    def test_deliberate_violations_reject_duplicate_cash_or_missing_followup(self):
        level = self.arms["level"]
        journal = level.journal
        with self.assertRaisesRegex(ValueError, "cash journal stamps"):
            verify_replay(replace(level, journal=(journal[0], *journal)))
        with self.assertRaisesRegex(ValueError, "household-quarter coverage"):
            verify_replay(replace(level, households=level.households[:-1]))
        redemption = replace(level.custody_journal[-1], when=Stamp(Period(59), 0, 1))
        with self.assertRaisesRegex(ValueError, "dated investor valuations"):
            verify_replay(replace(level, custody_journal=(level.custody_journal[0], redemption)))

    def test_credit_chapter_pilot_remains_reproducible(self):
        self.assertEqual([(row.design, row.closure_quarter, row.collected_ticks, row.loss_ticks)
                          for row in credit_fixture()], [
            ("level", 16, 32_000, 68_000),
            ("cap_40", 40, 91_000, 9_000),
            ("cap_60", 44, 100_000, 0),
            ("share", 40, 100_000, 0),
        ])


if __name__ == "__main__":
    unittest.main()
