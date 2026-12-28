"""Exact synthetic adoption, liquidity and exit acceptance checks."""
from dataclasses import replace
from fractions import Fraction
import unittest

from lab.adoption import (Debt, Household, IOURule, Policy, PortfolioOrder, Quarter, Redemption,
                          Scenario, Transfer, Wallet, redenominate, replay)
from lab.regions.fx import FXOrder
from lab.state import Unit

LEGACY = Unit("old", "currency", 1)
ADOPTED = Unit("new", "currency", 1)


def wallet_map(quarter):
    return {row.account: (row.legacy, row.adopted) for row in quarter.balances}


def stress_case():
    return Scenario(
        LEGACY, ADOPTED,
        (Wallet("owner", 0, 8), Wallet("worker", 7, 0), Wallet("entrant", 0, 0),
         Wallet("merchant", 0, 0), Wallet("reserve", 4, 0), Wallet("public", 7, 0),
         Wallet("provider", 0, 0)),
        (Household("owner", 0, 1, "incumbent", 1),
         Household("worker", 0, 2, "incumbent", 1, Fraction(3)),
         Household("entrant", 2, 1, "newborn", 1)),
        Policy(1, 1, 0, "reserve", Fraction(2), exit_rule="vote", switch_payer="public",
               switch_provider="provider", switch_cost=2),
        (Quarter(2, 2, 0),
         Quarter(2, 2, 4, redemptions=(Redemption("run-1", "owner", 8),), accepts_iou=True),
         Quarter(2, 2, 4, redemptions=(Redemption("run-2", "owner", 1),),
                 transfers=(Transfer("gift", "public", "entrant", "legacy", 2, "inheritance"),)),
         Quarter(2, 2, 4, transfers=(Transfer("benefit", "public", "worker", "legacy", 2, "benefit", True),))),
        "merchant", iou=IOURule(Fraction(1, 2), 8, 1, 0),
    )


class AdoptionAcceptance(unittest.TestCase):
    def test_pure_redenomination_preserves_cash_and_delivered_services(self):
        scenario = Scenario(
            Unit("old", "currency", 1), Unit("new", "currency", 1),
            (Wallet("family", 10, 4), Wallet("merchant", 0, 0), Wallet("reserve", 2, 6)),
            (Household("family", 0, 1, "incumbent", 2),),
            Policy(0, 1, 1, "reserve", Fraction(1)),
            (Quarter(5, 2, 2), Quarter(5, 2, 2)),
            "merchant",
        )
        simple = replay(scenario)
        scaled = replay(redenominate(scenario, 7))
        self.assertEqual([w.delivered for quarter in simple.quarters for w in quarter.welfare], [2, 2])
        self.assertEqual([row.welfare for row in simple.quarters], [row.welfare for row in scaled.quarters])
        self.assertEqual([row.balances for row in scaled.quarters],
                         [tuple(Wallet(w.account, 7 * w.legacy, 7 * w.adopted) for w in row.balances)
                          for row in simple.quarters])

    def test_opening_quarter_can_switch_without_a_dual_invoicing_window(self):
        config = stress_case()
        policy = replace(config.policy, notice=0, adoption=0, dual_through=-1, exit_rule="continue")
        result = replay(replace(config, policy=policy, quarters=(Quarter(2, 2, 3),)))
        self.assertEqual(result.quarters[0].regime, "adopted")
        self.assertEqual(next(row for row in result.quarters[0].welfare if row.account == "worker").delivered, 0)

    def test_announced_portfolio_exchange_transfers_finite_stock_and_changes_access(self):
        q0 = Quarter(2, 1, 0, prices=(Fraction(2), Fraction(3)), orders=(
            PortfolioOrder(FXOrder("buy", "buyer", "buy", 3, Fraction(2)), True),
            PortfolioOrder(FXOrder("sell", "owner", "sell", 3, Fraction(2))),
        ))
        config = Scenario(
            LEGACY, ADOPTED,
            (Wallet("buyer", 6, 0), Wallet("owner", 0, 9), Wallet("reserve", 0, 1), Wallet("merchant", 0, 0)),
            (Household("buyer", 0, 1, "incumbent", 2),),
            Policy(0, 1, 0, "reserve", Fraction(2)),
            (q0, Quarter(2, 1, 2)),
            "merchant",
        )
        announced = replay(config)
        surprise = replay(replace(config, policy=replace(config.policy, notice=1)))
        self.assertEqual(announced.opening_ownership, surprise.opening_ownership)
        self.assertEqual(announced.opening_ownership.concentration, Fraction(41, 50))
        self.assertEqual(announced.opening_ownership.top_share, Fraction(9, 10))
        self.assertEqual(announced.quarters[0].ownership.concentration, Fraction(23, 50))
        self.assertEqual(wallet_map(announced.quarters[0])["buyer"], (0, 3))
        self.assertEqual(wallet_map(announced.quarters[0])["owner"], (6, 6))
        self.assertEqual(wallet_map(surprise.quarters[0])["buyer"], (6, 0))
        self.assertEqual(surprise.quarters[0].inactive_fx, (("buy", "not_announced"),))
        self.assertEqual((announced.quarters[1].welfare[0].delivered, surprise.quarters[1].welfare[0].delivered), (2, 0))
        self.assertEqual((announced.quarters[1].fx_mark, announced.quarters[1].fx_stale), (2, True))
        self.assertEqual(announced.stocks, surprise.stocks)
        dispersed = replace(config, wallets=(Wallet("buyer", 6, 3), Wallet("owner", 0, 6),
                                             Wallet("reserve", 0, 1), Wallet("merchant", 0, 0)))
        self.assertEqual(replay(dispersed).opening_ownership.concentration, Fraction(23, 50))

    def test_stressed_reserves_private_ious_and_funded_exit_preserve_people_and_loss(self):
        config = stress_case()
        left = replay(config)
        continued = replay(replace(config, policy=replace(config.policy, exit_rule="continue")))
        q1, q2, q3 = left.quarters[1:]
        self.assertEqual((q1.reserve.requested, q1.reserve.eligible, q1.reserve.filled, q1.reserve.legacy_budget),
                         (8, 8, 2, 4))
        self.assertEqual(q1.reserve.state, "rationed")
        self.assertEqual(wallet_map(q1)["reserve"], (0, 2))
        self.assertEqual((q1.exit.status, q1.exit.votes, q1.exit.eligible_people, q1.exit.cost_paid),
                         ("exit_approved", 2, 3, 2))
        self.assertEqual((left.exited_at, q2.regime, q3.regime), (1, "post_exit", "post_exit"))
        self.assertEqual(q2.reserve.state, "suspended")
        self.assertEqual(continued.quarters[1].exit.status, "committed_continuation")
        self.assertEqual(continued.quarters[2].reserve.state, "rationed")
        self.assertEqual((continued.quarters[2].reserve.eligible, continued.quarters[2].reserve.filled), (1, 0))

        claim, = q1.claims
        self.assertEqual((claim.borrower, claim.creditor, claim.face, claim.denomination), ("worker", "merchant", 8, "legacy"))
        worker = next(row for row in q1.welfare if row.account == "worker")
        self.assertEqual((worker.delivered, worker.delivered_on_iou), (2, 2))
        paid, loss = q2.claim_events
        self.assertEqual((paid.action, paid.paid_ticks, paid.successor.face), ("arrear", 7, 1))
        self.assertEqual((loss.action, loss.claim.creditor, loss.written_down_baskets), ("writeoff", "merchant", Fraction(1, 2)))
        self.assertEqual(q2.claims, ())
        self.assertEqual(continued.quarters[2].claim_events, q2.claim_events)
        self.assertEqual(wallet_map(q3)["provider"], (2, 0))
        self.assertEqual([(row.account, row.cohort, row.delivered) for row in q2.welfare],
                         [("entrant", "newborn", 1), ("owner", "incumbent", 1), ("worker", "incumbent", 0)])
        self.assertEqual(sum(row.people for quarter in left.quarters for row in quarter.welfare), 14)
        self.assertEqual(sum(row.people for quarter in continued.quarters for row in quarter.welfare), 14)
        self.assertEqual(next(row for row in continued.quarters[2].welfare if row.account == "entrant").delivered, 0)
        self.assertEqual(next(row for row in q3.welfare if row.account == "worker").delivered, 1)
        self.assertEqual(left.stocks, continued.stocks)

    def test_reserve_floor_and_unfunded_exit_do_not_transfer_extra_cash(self):
        config = stress_case()
        restricted = replace(config, policy=replace(config.policy, reserve_floor=2, switch_cost=8))
        result = replay(restricted)
        quarter = result.quarters[1]
        self.assertEqual((quarter.reserve.eligible, quarter.reserve.filled, quarter.reserve.legacy_budget), (8, 1, 2))
        self.assertEqual(wallet_map(quarter)["reserve"], (2, 1))
        self.assertEqual((quarter.exit.status, quarter.exit.cost_due, quarter.exit.cost_paid), ("unfunded_switch", 8, 0))
        self.assertEqual(wallet_map(quarter)["provider"], (0, 0))
        self.assertIsNone(result.exited_at)
        no_credit = replace(config, households=tuple(replace(row, max_iou_cost=Fraction(2)) if row.account == "worker"
                                                     else row for row in config.households))
        quarter = replay(no_credit).quarters[1]
        self.assertEqual(quarter.claims, ())
        self.assertEqual(next(row for row in quarter.welfare if row.account == "worker").delivered, 0)

    def test_legacy_converted_and_indexed_debt_preserve_contract_and_bilateral_recovery(self):
        config = Scenario(
            LEGACY, ADOPTED,
            (Wallet("old-debtor", 4, 0), Wallet("converted-debtor", 0, 2), Wallet("indexed-debtor", 0, 3),
             Wallet("creditor", 0, 0), Wallet("donor", 1, 2), Wallet("reserve", 0, 0), Wallet("merchant", 0, 0)),
            tuple(Household(account, 0, 1, "incumbent", 1)
                  for account in ("old-debtor", "converted-debtor", "indexed-debtor", "creditor")),
            Policy(1, 1, 0, "reserve", Fraction(2)),
            (Quarter(2, 1, 0), Quarter(2, 2, 0), Quarter(2, 6, 0, transfers=(
                Transfer("gift-legacy", "donor", "old-debtor", "legacy", 1, "inheritance"),
                Transfer("gift-indexed", "donor", "indexed-debtor", "adopted", 2, "inheritance"),
            ))),
            "merchant",
            (Debt("old", "old-debtor", "creditor", "legacy", 6, 1, writeoff=2),
             Debt("converted", "converted-debtor", "creditor", "converted", 8, 1, haircut=Fraction(1, 4)),
             Debt("indexed", "indexed-debtor", "creditor", "indexed", 2, 1)),
        )
        result = replay(config)
        q0, q1, q2 = result.quarters
        self.assertEqual([(row.debt_id, row.denomination, row.face) for row in result.opening_claims],
                         [("converted", "legacy", 8), ("indexed", "basket", 2), ("old", "legacy", 6)])
        self.assertEqual(result.opening_claims, q0.claims)
        self.assertEqual([(row.debt_id, row.denomination, row.face) for row in q1.claims],
                         [("converted", "adopted", 1), ("indexed", "basket", Fraction(1, 2)), ("old", "legacy", 2)])
        conversion = next(event for event in q1.claim_events if event.action == "conversion")
        self.assertEqual((conversion.claim.face, conversion.successor.face, conversion.written_down_baskets),
                         (8, 3, 1))
        self.assertEqual((conversion.claim.borrower, conversion.successor.borrower),
                         ("converted-debtor", "converted-debtor"))
        self.assertEqual((conversion.claim.creditor, conversion.successor.creditor), ("creditor", "creditor"))
        self.assertEqual([(row.debt_id, row.denomination, row.face) for row in q2.claims],
                         [("converted", "adopted", 1), ("indexed", "basket", Fraction(1, 6))])
        loss = next(event for event in q2.claim_events if event.action == "writeoff")
        self.assertEqual((loss.claim.debt_id, loss.claim.face, loss.written_down_baskets), ("old", 1, Fraction(1, 2)))
        self.assertEqual(wallet_map(q2)["creditor"], (5, 7))
        self.assertEqual(result.stocks, (5, 7))
        self.assertEqual(replay(replace(config, quarters=())).opening_claims, q0.claims)

    def test_indexed_debt_keeps_its_basket_face_on_the_first_post_exit_quarter(self):
        config = stress_case()
        config = replace(config, debts=(Debt("basket", "owner", "provider", "indexed", 1, 2),))
        left = replay(config)
        stayed = replay(replace(config, policy=replace(config.policy, exit_rule="continue")))
        self.assertEqual([(row.denomination, row.face) for row in left.quarters[1].claims if row.debt_id == "basket"],
                         [("basket", 1)])
        exit_payment = next(event for event in left.quarters[2].claim_events if event.claim.debt_id == "basket")
        staying_payment = next(event for event in stayed.quarters[2].claim_events if event.claim.debt_id == "basket")
        self.assertEqual((exit_payment.action, exit_payment.settlement_currency, exit_payment.paid_ticks),
                         ("settled", "legacy", 2))
        self.assertEqual((staying_payment.action, staying_payment.settlement_currency, staying_payment.paid_ticks),
                         ("settled", "adopted", 2))

    def test_fractional_fx_lots_loss_and_public_cost_scale_at_the_existing_quantum(self):
        config = stress_case()
        config = replace(config, policy=replace(config.policy, redemption_rate=Fraction(3, 2)))
        result = replay(config)
        scaled = replay(redenominate(config, 7))
        q1 = result.quarters[1]
        self.assertEqual((q1.reserve.filled, wallet_map(q1)["reserve"]), (2, (1, 2)))
        self.assertEqual((scaled.quarters[1].reserve.filled, wallet_map(scaled.quarters[1])["reserve"]), (14, (7, 14)))
        self.assertEqual(result.exited_at, scaled.exited_at)
        for nominal, redenominated in zip(result.quarters, scaled.quarters):
            self.assertEqual(nominal.welfare, redenominated.welfare)
            self.assertEqual(nominal.ownership.shares, redenominated.ownership.shares)
            self.assertEqual(nominal.unused_service, redenominated.unused_service)
            self.assertEqual(nominal.fx_mark, redenominated.fx_mark)
            self.assertEqual([event.written_down_baskets for event in nominal.claim_events],
                             [event.written_down_baskets for event in redenominated.claim_events])
            self.assertEqual([(leg.currency, leg.source, leg.destination, leg.ticks * 7)
                              for entry in nominal.journal for leg in entry.moves],
                             [(leg.currency, leg.source, leg.destination, leg.ticks)
                              for entry in redenominated.journal for leg in entry.moves])
        self.assertEqual(scaled.stocks, tuple(7 * value for value in result.stocks))
        labels = replace(config, legacy=replace(config.legacy, code="one"), adopted=replace(config.adopted, code="two"))
        self.assertEqual(replace(replay(labels), legacy=result.legacy, adopted=result.adopted), result)

    def test_every_journal_leg_and_service_unit_reconciles_before_and_after_exit(self):
        config = stress_case()
        result = replay(config)
        cash = {row.account: {"legacy": row.legacy, "adopted": row.adopted} for row in result.opening_balances}
        for tape, quarter in zip(config.quarters, result.quarters):
            for entry in quarter.journal:
                self.assertEqual(entry.when.period.quarter, quarter.quarter)
                for leg in entry.moves:
                    self.assertGreaterEqual(cash[leg.source][leg.currency], leg.ticks)
                    cash[leg.source][leg.currency] -= leg.ticks
                    cash[leg.destination][leg.currency] += leg.ticks
            self.assertEqual({owner: (positions["legacy"], positions["adopted"]) for owner, positions in cash.items()},
                             wallet_map(quarter))
            self.assertEqual(sum(row.delivered for row in quarter.welfare) + quarter.unused_service, tape.service_stock)
            self.assertEqual((sum(x["legacy"] for x in cash.values()), sum(x["adopted"] for x in cash.values())),
                             result.stocks)

    def test_deliberate_ownership_and_future_birth_violations_fail_closed(self):
        config = stress_case()
        with self.assertRaisesRegex(ValueError, "duplicate wallet"):
            replay(replace(config, wallets=(*config.wallets, config.wallets[0])))
        with self.assertRaisesRegex(ValueError, "future-born"):
            replay(replace(config, wallets=tuple(replace(row, adopted=1) if row.account == "entrant" else row
                                                 for row in config.wallets)))
        with self.assertRaisesRegex(ValueError, "inherited debt"):
            replay(replace(config, debts=(Debt("future-credit", "entrant", "merchant", "legacy", 2, 3),)))
        with self.assertRaisesRegex(ValueError, "invalid inherited obligation"):
            Debt("own-credit", "worker", "worker", "legacy", 1, 0)
        with self.assertRaisesRegex(ValueError, "settlement grid"):
            replay(replace(config, tick_multiple=2))
        # A dated benefit, reserve order or inherited gift cannot place money in a wallet before birth.
        early = Transfer("early", "public", "entrant", "legacy", 2, "inheritance")
        q0 = replace(config.quarters[0], transfers=(early,))
        result = replay(replace(config, quarters=(q0, *config.quarters[1:]),
                                policy=replace(config.policy, switch_provider="entrant")))
        self.assertEqual(result.quarters[0].transfers, (("early", 2, 0, "before_birth"),))
        self.assertEqual(result.quarters[1].exit.status, "unfunded_switch")
        self.assertEqual(wallet_map(result.quarters[1])["entrant"], (0, 0))


if __name__ == "__main__":
    unittest.main()
