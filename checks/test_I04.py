"""Synthetic venture accounting and physical milestone acceptance."""
from dataclasses import replace
from fractions import Fraction
import unittest

from lab.pool import apply_cash
from lab.state import Unit
from lab.venture import (Bid, Claim, Deployment, Equity, Forecast, Milestone, Offer, Proposal,
                         Supply, Technology, exit_waterfall, issue_equity, post_money_share,
                         replay, stake_grid)


UNIT = Unit("synthetic", "currency", 1)
RESEARCH = Milestone(1, 20, (("skilled_hours", 2), ("materials", 1), ("equipment", 1)), Fraction(3, 4))
TECH = Technology(3, 5, 2)
BALANCES = {"founder": 30, "shop": 0, "investor": 20, "bank": 20, "second": 20,
            "workers": 0, "plant": 0, "inputs": 0, "customer": 20, "other": 20,
            "bidder": 50, "unfunded_buyer": 49}


def research_supply(quarter, start=1):
    return (Supply(start, quarter, "workers", "skilled_hours", 2, 3),
            Supply(start + 1, quarter, "plant", "equipment", 1, 10),
            Supply(start + 2, quarter, "inputs", "materials", 1, 4))


def single_case(kind="common"):
    project = Proposal(17, "founder", "shop", 0, 5, (RESEARCH,), TECH)
    payer = {"common": "investor", "preferred": "investor", "loan": "bank", "founder": "founder"}[kind]
    terms = {}
    if kind in ("common", "preferred"):
        terms["share"] = post_money_share(20, 80)
    elif kind == "loan":
        terms["term_quarters"] = 2
    return project, Offer(1, 17, 0, 0, 0, payer, kind, 20, **terms)


class VentureAcceptance(unittest.TestCase):
    def test_documented_common_and_preferred_exit_waterfall(self):
        for preferred, expected in ((False, 10), (True, 20)):
            with self.subTest(preferred=preferred):
                cap_table = issue_equity((Equity(0, "founder", Fraction(1)),),
                                         1, "investor", 20, Fraction(1, 5), preferred=preferred)
                payouts = exit_waterfall(50, (), cap_table)
                self.assertEqual(dict(payouts.owner_cash), {"founder": 50 - expected, "investor": expected})
                self.assertEqual(sum(paid for _, paid in payouts.owner_cash), 50)

    def test_end_to_end_common_preferred_loan_and_founder_save_comparison(self):
        terminal = {}
        for kind in ("common", "preferred", "loan", "founder"):
            project, offer = single_case(kind)
            result = replay(
                UNIT, BALANCES, (project,), {(17, 0): Fraction(1, 2)}, through=4,
                offers=(offer,), forecasts=(Forecast(17, 0, 0, 4, ((1, 150),)),),
                supply=(*research_supply(0), Supply(4, 2, "inputs", "operation", 2, 2)),
                deployments=(Deployment(1, 17, 1, "customer", 2, 0),
                             Deployment(2, 17, 2, "customer", 2, 0)),
                bids=(Bid(1, 17, 3, "unfunded_buyer", 60), Bid(2, 17, 3, "bidder", 50),
                      Bid(3, 17, 4, "other", 10)),
            )
            venture, = result.projects
            self.assertEqual((venture.funded_at, venture.technical_at, venture.commercial_at, venture.status),
                             (0, 1, 2, "acquired"))
            self.assertEqual(venture.rights_owner, "bidder")
            self.assertIsNone(venture.equity_controller)
            self.assertEqual(venture.open_claims, ())
            actual_use, = result.services
            self.assertEqual((actual_use.quarter, actual_use.input_lots, actual_use.baseline_units,
                              actual_use.delivered_units), (2, 2, 6, 10))
            sale, = result.exits
            self.assertEqual((sale.quarter, sale.estate_ticks), (3, 50))
            terminal[kind] = sale.payout
            self.assertEqual(dict(result.closing_cash)["bidder"], 0)
            self.assertEqual(dict(result.closing_cash)["unfunded_buyer"], 49)
            self.assertEqual(dict(result.closing_cash)["shop"], 0)
            cash = dict(result.opening_cash)
            for posting in result.journal:
                cash = apply_cash(cash, posting.moves)
            self.assertEqual(cash, dict(result.closing_cash))
            self.assertEqual(sum(cash.values()), sum(BALANCES.values()))
            self.assertEqual([(row.kind, row.quantity, row.ticks) for row in result.resources], [
                ("equipment", 1, 10), ("materials", 1, 4), ("skilled_hours", 2, 6), ("operation", 2, 4)])
        self.assertEqual(dict(terminal["common"].owner_cash), {"founder": 40, "investor": 10})
        self.assertEqual(dict(terminal["preferred"].owner_cash), {"founder": 30, "investor": 20})
        self.assertEqual(dict(terminal["loan"].creditor_cash), {1: 20})
        self.assertEqual(dict(terminal["loan"].owner_cash), {"founder": 30})
        self.assertEqual(dict(terminal["founder"].owner_cash), {"founder": 50})

    def test_two_tranches_require_new_cash_audit_and_recheck_control(self):
        project, first = single_case()
        project = replace(project, milestones=(RESEARCH, RESEARCH), minimum_founder_share=Fraction(3, 5))
        second = Offer(2, 17, 1, 0, 3, "second", "common", 20, share=Fraction(1, 5))
        common_grid = stake_grid(second, 10)
        loan = Offer(100, 17, 1, 2, 2, "bank", "loan", 20, term_quarters=2)
        forecasts = (Forecast(17, 0, 0, 5, ((1, 150),)), Forecast(17, 1, 1, 5, ((1, 80),)))
        kwargs = dict(through=5, forecasts=forecasts, supply=(*research_supply(0), *research_supply(2, 4)))
        shocks = {(17, 0): Fraction(1, 2), (17, 1): Fraction(1, 2)}
        staged = replay(UNIT, BALANCES, (project,), shocks, offers=(first, *common_grid), **kwargs)
        row, = staged.projects
        self.assertEqual(row.verified_milestones, (1, 3))
        self.assertEqual([(lot.owner, lot.share) for lot in row.equity],
                         [("founder", Fraction(3, 5)), ("investor", Fraction(3, 20)), ("second", Fraction(1, 4))])
        self.assertEqual(row.equity_controller, "founder")
        accepted = [event for event in staged.events if event.kind == "funding_accepted"]
        self.assertEqual([(event.quarter, event.reference) for event in accepted], [(0, 1), (2, 14)])
        self.assertTrue(any(event.detail == "founder_control" for event in staged.events))
        self.assertTrue(any(event.detail == "investor_refused" for event in staged.events))

        cheap_credit = replay(UNIT, BALANCES, (project,), shocks, offers=(first, *common_grid, loan), **kwargs)
        retained, = cheap_credit.projects
        self.assertEqual([lot.share for lot in retained.equity], [Fraction(4, 5), Fraction(1, 5)])
        self.assertEqual(retained.open_claims, (Claim(100, "bank", 20),))
        self.assertEqual([event.detail for event in cheap_credit.events if event.kind == "funding_accepted"],
                         ["common", "loan"])
        denied = replay(UNIT, BALANCES, (project,), shocks, offers=(first,), **kwargs)
        failed_round, = denied.projects
        self.assertEqual((failed_round.status, failed_round.verified_milestones), ("abandoned_funding", (1,)))
        self.assertEqual(dict(denied.closing_cash)["second"], 20)
        self.assertEqual(dict(denied.remaining_supply)[4], 2)

    def test_market_deployment_and_lagged_spillover_use_actual_resources(self):
        project, offer = single_case()
        base = dict(through=5, offers=(offer,), forecasts=(Forecast(17, 0, 0, 4, ((1, 150),)),),
                    deployments=(Deployment(1, 17, 2, "customer", 2, 3),
                                 Deployment(2, 17, 3, "other", 1, 0, True),
                                 Deployment(3, 17, 4, "other", 1, 0, True),
                                 Deployment(4, 17, 5, "other", 2, 0, True)),
                    bids=(Bid(1, 17, 3, "bidder", 40),))
        supply = (*research_supply(0), Supply(4, 2, "inputs", "operation", 2, 2),
                  Supply(5, 3, "inputs", "operation", 1, 2), Supply(6, 4, "inputs", "operation", 1, 2),
                  Supply(7, 5, "inputs", "operation", 1, 2))
        shocks = {(17, 0): Fraction(1, 2)}
        case = replay(UNIT, BALANCES, (project,), shocks, supply=supply, **base)
        self.assertEqual([(row.quarter, row.spillover, row.baseline_units, row.delivered_units) for row in case.services],
                         [(2, False, 6, 10), (4, True, 3, 5)])
        self.assertEqual(case.exits[0].estate_ticks, 43)
        self.assertEqual(dict(case.remaining_supply)[5], 1)
        self.assertEqual(dict(case.remaining_supply)[7], 1)
        stopped = replay(UNIT, BALANCES, (project,), shocks, supply=research_supply(0), **base)
        self.assertEqual(stopped.projects[0].status, "technical_success")
        self.assertEqual(stopped.services, ())
        self.assertEqual(stopped.exits, ())
        expensive_bid = replace(base["bids"][0], ticks=50)
        richer = replay(UNIT, BALANCES, (project,), shocks, supply=supply, **(base | {"bids": (expensive_bid,)}))
        self.assertEqual(case.services, richer.services)
        self.assertGreater(richer.exits[0].estate_ticks, case.exits[0].estate_ticks)

    def test_shared_cash_and_resource_constraints_keep_unfunded_proposals_in_roster(self):
        first, first_offer = single_case()
        second = replace(first, project_id=18, cash_account="shop-2", deadline=3)
        third = replace(first, project_id=19, cash_account="shop-3", deadline=3)
        proposals = (first, second, third)
        opening = BALANCES | {"shop-2": 0, "shop-3": 0}
        draws = {(row.project_id, 0): Fraction(1, 2) for row in proposals}
        offers = (first_offer, replace(first_offer, offer_id=2, project_id=18),
                  replace(first_offer, offer_id=3, project_id=19, payer="second"))
        forecasts = tuple(Forecast(row.project_id, 0, 0, 6, ((1, 150),)) for row in proposals)
        data = dict(through=5, offers=offers, forecasts=forecasts, supply=research_supply(0))
        result = replay(UNIT, opening, proposals, draws, **data)
        self.assertEqual([(row.project_id, row.status) for row in result.projects],
                         [(17, "technical_success"), (18, "unfunded"), (19, "expired_research")])
        self.assertEqual([row.project_id for row in result.resources], [17, 17, 17])
        self.assertEqual(dict(result.closing_cash)["shop-3"], 20)
        self.assertTrue(any(event.project_id == 18 and event.detail == "unfunded_payer" for event in result.events))
        self.assertFalse(any(event.project_id != 17 and event.kind == "milestone_verified" for event in result.events))
        shuffled = replay(UNIT, opening, proposals[::-1], draws,
                          **(data | {"offers": offers[::-1], "supply": data["supply"][::-1]}))
        self.assertEqual(shuffled, result)

    def test_time_resources_and_paired_shock_precede_any_technical_success(self):
        project, offer = single_case("loan")
        wide = replace(project, milestones=(replace(RESEARCH, quarters=2),))
        delayed = (*research_supply(0)[:2], Supply(3, 3, "inputs", "materials", 1, 4))
        # Founder financing isolates the delivery lag from competing debt payments.
        founder_offer = replace(offer, kind="founder", payer="founder", term_quarters=None)
        forecast = Forecast(17, 0, 0, 6, ((1, 150),))
        draws = {(17, 0): Fraction(1, 2)}
        params = dict(offers=(founder_offer,), forecasts=(forecast,), supply=delayed)
        early = replay(UNIT, BALANCES, (wide,), draws, through=2, **params)
        self.assertEqual((early.projects[0].status, early.projects[0].technical_at), ("research", None))
        self.assertEqual(sum(row.ticks for row in early.resources), 16)
        finished = replay(UNIT, BALANCES, (wide,), draws, through=4, **params)
        self.assertEqual(finished.projects[0].technical_at, 3)
        failed = replay(UNIT, BALANCES, (wide,), {(17, 0): Fraction(3, 4)}, through=4, **params)
        self.assertEqual(failed.projects[0].status, "technical_failure")
        self.assertEqual(failed.resources, finished.resources)
        self.assertEqual(failed.services, ())
        too_late = replay(UNIT, BALANCES, (replace(wide, deadline=1),), draws, through=4, **params)
        self.assertEqual(too_late.projects[0].status, "obsolete_before_funding")
        self.assertEqual((too_late.journal, too_late.resources), ((), ()))

    def test_funded_liquidation_stops_at_available_cash_and_preserves_losses(self):
        project, offer = single_case("loan")
        bids = (Bid(1, 17, 3, "unfunded_buyer", 60, liquidation=True),
                Bid(2, 17, 3, "bidder", 7, liquidation=True))
        kwargs = dict(through=3, offers=(offer,), forecasts=(Forecast(17, 0, 0, 5, ((1, 90),)),),
                      supply=research_supply(0), bids=bids)
        failed = replay(UNIT, BALANCES, (project,), {(17, 0): Fraction(3, 4)}, **kwargs)
        exit_row, = failed.exits
        self.assertEqual((exit_row.kind, exit_row.payout.creditor_cash, exit_row.payout.creditor_loss),
                         ("liquidated", ((1, 7),), ((1, 13),)))
        self.assertEqual(exit_row.payout.owner_cash, ())
        self.assertEqual(failed.projects[0].open_claims, ())
        self.assertEqual(dict(failed.closing_cash)["bank"], 7)
        unsold = replay(UNIT, BALANCES, (project,), {(17, 0): Fraction(3, 4)}, **(kwargs | {"bids": bids[:1]}))
        self.assertEqual(unsold.exits, ())
        self.assertEqual(unsold.projects[0].open_claims, (Claim(1, "bank", 20),))

        equity = issue_equity((Equity(0, "founder", Fraction(1)),), 1, "investor", 20, Fraction(1, 5),
                              preferred=True)
        small_estate = exit_waterfall(7, (Claim(10, "bank", 6), Claim(11, "second", 4)), equity)
        self.assertEqual((small_estate.creditor_cash, small_estate.creditor_loss, small_estate.owner_cash),
                         (((10, 4), (11, 3)), ((10, 2), (11, 1)), ()))
        converted = exit_waterfall(120, (), equity)
        self.assertEqual(dict(converted.owner_cash), {"founder": 96, "investor": 24})

    def test_stale_future_or_unprofitable_forecast_cannot_finance_a_project(self):
        project, offer = single_case()
        project, offer = replace(project, opens=2), replace(offer, opens=2, expires=4)
        old = Forecast(17, 0, 0, 6, ((1, 900),))
        superseding = Forecast(17, 0, 1, 2, ((1, 400),))
        future = Forecast(17, 0, 3, 6, ((1, 50),))
        result = replay(UNIT, BALANCES, (project,), {(17, 0): Fraction(1, 2)}, through=5,
                        offers=(offer,), forecasts=(old, superseding, future), supply=research_supply(2))
        self.assertEqual([(event.quarter, event.detail) for event in result.events if event.kind == "funding_offer"],
                         [(2, "no_current_forecast"), (3, "investor_refused"), (4, "investor_refused")])
        self.assertEqual(result.projects[0].status, "unfunded")
        self.assertEqual(result.closing_cash, result.opening_cash)
        self.assertEqual(result.resources, ())

    def test_operating_cash_services_amortizing_debt_before_exit(self):
        project, offer = single_case("loan")
        offer = replace(offer, term_quarters=4)
        supply = (*research_supply(0), Supply(4, 2, "inputs", "operation", 1, 2))
        result = replay(UNIT, BALANCES, (project,), {(17, 0): Fraction(1, 2)}, through=3, offers=(offer,),
                        forecasts=(Forecast(17, 0, 0, 5, ((1, 150),)),), supply=supply,
                        deployments=(Deployment(1, 17, 2, "customer", 1, 12),),
                        bids=(Bid(1, 17, 3, "bidder", 50),))
        service, = [posting for posting in result.journal if posting.kind == "loan_service" and posting.moves]
        self.assertEqual((service.when.period.quarter, service.payment.payment_ticks), (3, 12))
        self.assertEqual(result.exits[0].payout.creditor_cash, ((1, 8),))
        self.assertEqual(dict(result.closing_cash)["bank"], 20)

    def test_early_exit_records_loan_tick_rounding_and_never_creates_cash(self):
        project, debt = single_case("loan")
        debt = replace(debt, quarterly_rate=Fraction(1, 100), term_quarters=4)
        supply = (*research_supply(0), Supply(4, 2, "inputs", "operation", 1, 2))
        result = replay(UNIT, BALANCES, (project,), {(17, 0): Fraction(1, 2)}, through=2, offers=(debt,),
                        forecasts=(Forecast(17, 0, 0, 5, ((1, 150),)),), supply=supply,
                        deployments=(Deployment(1, 17, 2, "customer", 1, 0),),
                        bids=(Bid(1, 17, 2, "bidder", 50),))
        exit_row, = result.exits
        self.assertEqual(exit_row.payout.creditor_cash, ((1, 20),))
        self.assertEqual(exit_row.terminal_rounding_ticks, ((1, Fraction(201, 500)),))
        self.assertEqual(dict(result.closing_cash)["bank"], 20)
        self.assertEqual(sum(dict(result.opening_cash).values()), sum(dict(result.closing_cash).values()))

        at_maturity = replay(UNIT, BALANCES, (project,), {(17, 0): Fraction(1, 2)}, through=2,
                             offers=(replace(debt, term_quarters=2),),
                             forecasts=(Forecast(17, 0, 0, 5, ((1, 150),)),), supply=supply,
                             deployments=(Deployment(1, 17, 2, "customer", 1, 0),),
                             bids=(Bid(1, 17, 2, "bidder", 50),))
        terminal, = [posting for posting in at_maturity.journal if posting.kind == "loan_service"
                     and posting.when.period.quarter == 2]
        self.assertEqual(terminal.moves, ())
        self.assertEqual(terminal.payment.terminal_rounding_ticks, Fraction(201, 500))
        self.assertEqual(at_maturity.exits[0].terminal_rounding_ticks, ())
        self.assertEqual(at_maturity.exits[0].payout, exit_row.payout)

    def test_deliberate_input_violations_cannot_create_technology_or_funding(self):
        project, offer = single_case()
        with self.assertRaisesRegex(ValueError, "positive research"):
            replace(RESEARCH, inputs=(["materials", 1],))
        with self.assertRaisesRegex(ValueError, "positive exact"):
            Forecast(17, 0, 0, 3, ([1, 150],))
        with self.assertRaisesRegex(ValueError, "precommitted draw"):
            replay(UNIT, BALANCES, (project,), {}, through=1)
        with self.assertRaisesRegex(ValueError, "match the tranche"):
            replay(UNIT, BALANCES, (project,), {(17, 0): Fraction(0)}, through=1,
                   offers=(replace(offer, payer="founder"),))
        with self.assertRaisesRegex(ValueError, "distinct project accounts"):
            replay(UNIT, BALANCES, (project, replace(project, project_id=18)),
                   {(17, 0): Fraction(0), (18, 0): Fraction(0)}, through=1)


if __name__ == "__main__":
    unittest.main()
