"""Synthetic market acceptance checks."""
from dataclasses import replace
from fractions import Fraction
import unittest

from lab.draws import CHANNELS, DrawAddress, draw
from lab.market import Lender, Market, Need, Post, ReportingRule, Solution, Sweep
from lab.quotes import BorrowerPath, Product, one_year_example
from lab.state import Period, Stamp


class MarketAcceptanceTest(unittest.TestCase):
    def test_fixed_and_endogenous_pricing_use_e01(self):
        application, segmenter, product, funding, training, _ = one_year_example()
        lender = Lender(1, "available-fund", funding, (training,), (1200, 1225, 1500))
        need = Need(11, 0, application, training.scenarios[0].borrower)
        market = Market(application.quoted_at, segmenter, product, (need,), (lender,))
        segment = training.segment

        fixed = market.clear((Post(1, segment, 1200),))
        self.assertEqual(fixed.decisions[0].reason, "no_viable_price")
        self.assertEqual(fixed.intents, ())
        solved = market.solve()
        self.assertEqual(solved.status, "converged")
        self.assertEqual(solved.clearing.intents[0].offer.coupon_bps, 1225)
        self.assertEqual(solved.clearing.intents[0].funding_account, "available-fund")
        self.assertEqual(solved.clearing.portfolios[0].marginal_baskets, Fraction(1, 40))

    def test_sweep_limit_preserves_opening_commitment_and_clears_tentative_positions(self):
        application, segmenter, product, funding, training, _ = one_year_example()
        funding = replace(funding, subscription_ticks=10_101, fixed_cost_ticks=1)
        lender = Lender(1, "existing-fund", funding, (training,), (1200, 1225),
                        existing_exposure=(("town", 50),), commitment_ticks=10_050)
        need = Need(11, 0, application, training.scenarios[0].borrower)
        market = Market(application.quoted_at, segmenter, product, (need,), (lender,))

        solution = market.solve(max_sweeps=1)
        self.assertEqual(solution.status, "sweep_limit")
        tentative = solution.sweeps[-1].clearing
        self.assertEqual(tentative.decisions[0].reason, "allocated")
        self.assertEqual(tentative.portfolios[0].cash_reserved_ticks, 10_101)
        self.assertEqual(tentative.portfolios[0].new_exposure, (("town", 10_000),))
        self.assert_unresolved(solution, "unresolved_price")
        public_book = solution.clearing.portfolios[0]
        self.assertEqual((public_book.lender_id, public_book.funding_account, public_book.committed_ticks),
                         (1, "existing-fund", 10_101))
        self.assertEqual(market.lenders[0].existing_exposure, (("town", 50),))
        high = replace(lender, existing_exposure=(("town", 51),))
        self.assertEqual(replace(market, lenders=(high,)).clear(
            (Post(1, training.segment, 1225),)).decisions[0].reason, "exposure_limit")

    def assert_unresolved(self, solution, reason):
        clearing = solution.clearing
        self.assertEqual(clearing.status, solution.status)
        self.assertEqual(clearing.intents, ())
        self.assertEqual(clearing.posts, ())
        self.assertEqual({decision.reason for decision in clearing.decisions}, {reason})
        self.assertTrue(all(not decision.attempts for decision in clearing.decisions))
        for row in clearing.portfolios:
            self.assertEqual((row.cash_reserved_ticks, row.fixed_cost_reserve_ticks, row.new_exposure), (0, 0, ()))
            self.assertEqual(row.marginal_baskets, 0)
            self.assertIsNone(row.participant_baskets)

    def test_lottery_and_regional_exposure(self):
        application, segmenter, product, funding, training, _ = one_year_example()
        lender = Lender(1, "available-fund", replace(funding, subscription_ticks=20_200),
                        (training,), (1225,), regional_share=Fraction(1, 2))
        needs = tuple(Need(actor, 0, replace(application, need_id=str(actor)), training.scenarios[0].borrower)
                      for actor in (11, 12))
        market = Market(application.quoted_at, segmenter, product, needs, (lender,))
        posts = (Post(1, training.segment, 1225),)

        cleared = market.clear(posts)
        self.assertEqual(cleared, replace(market, needs=needs[::-1]).clear(posts))
        self.assertEqual(sorted(row.reason for row in cleared.decisions), ["allocated", "exposure_limit"])
        self.assertEqual(cleared.portfolios[0].cash_reserved_ticks, 10_100)

    def test_fixed_equal_value_and_risk_mix(self):
        application, segmenter, product, funding, training, _ = one_year_example()
        lender = Lender(1, "own-account", funding, (training,), (1200, 1225, 1500, 2625, 2650))
        need = Need(2, 0, application, training.scenarios[0].borrower)
        market = Market(application.quoted_at, segmenter, product, (need,), (lender,))
        fixed = market.clear((Post(1, training.segment, 1500),))
        self.assertEqual(fixed.marginal_baskets_per_tick, Fraction(1, 4000))
        equal = market.solve(start="high", hurdle_baskets_per_tick=fixed.marginal_baskets_per_tick)
        self.assertEqual(equal.intents[0].offer.coupon_bps, 1500)

        riskier = replace(training, scenarios=training.scenarios[:8] + (replace(training.scenarios[9], weight=2),))
        riskier_market = replace(market, lenders=(replace(lender, training=(riskier,)),))
        endogenous = riskier_market.solve()
        self.assertEqual(endogenous.intents[0].offer.coupon_bps, 2650)
        self.assertEqual(endogenous.clearing.portfolios[0].participant_baskets, Fraction(1, 5))
        too_low = riskier_market.clear((Post(1, training.segment, 2625),))
        self.assertEqual(too_low.decisions[0].reason, "investor_prefers_alternative")
        self.assertEqual(too_low.portfolios[0].participant_baskets, 0)

        adverse = replace(training, scenarios=tuple(
            replace(row, borrower=replace(row.borrower, coupon_limit_bps=1250))
            if row.borrower.available_ticks[-1] else row for row in training.scenarios))
        adverse_market = replace(market, lenders=(replace(lender, training=(adverse,)),))
        self.assertEqual(adverse_market.clear((Post(1, training.segment, 1500),)).intents, ())
        self.assertEqual(adverse_market.solve(start="high").intents[0].offer.coupon_bps, 1225)

    def test_pool_participation_can_change_repricing(self):
        application, segmenter, product, funding, training, _ = one_year_example()
        funded = replace(funding, subscription_ticks=20_204, fixed_cost_ticks=4)
        lender = Lender(1, "fund-1", funded, (training,), (1225, 1500))
        needs = tuple(Need(actor, 0, replace(application, need_id=str(actor)), training.scenarios[0].borrower)
                      for actor in (1, 2))
        market = Market(application.quoted_at, segmenter, product, needs, (lender,))
        pooled = market.solve()
        self.assertEqual([bid.offer.coupon_bps for bid in pooled.intents], [1225, 1225])
        self.assertEqual(pooled.clearing.portfolios[0].participant_baskets, Fraction(1, 100))
        self.assertEqual(pooled.clearing.portfolios[0].cash_reserved_ticks, 20_204)
        rationed_fund = replace(lender, funding=replace(funded, subscription_ticks=10_104))
        rationed = replace(market, lenders=(rationed_fund,)).solve()
        self.assertEqual([bid.offer.coupon_bps for bid in rationed.intents], [1500])
        self.assertEqual(rationed.clearing.portfolios[0].participant_baskets, Fraction(123, 50))
        self.assertEqual({decision.reason for decision in rationed.clearing.decisions},
                         {"allocated", "insufficient_capacity"})

        rival = replace(lender, lender_id=2, funding_account="fund-2")
        fallback = replace(market, lenders=(rationed_fund, rival)).clear(
            (Post(1, training.segment, 1225), Post(2, training.segment, 1500)))
        self.assertEqual([bid.lender_id for bid in fallback.intents], [2, 2])
        self.assertEqual(fallback.portfolios[0].participant_baskets, Fraction(-3, 200))
        self.assertEqual(fallback.portfolios[0].cash_reserved_ticks, 0)
        self.assertTrue(all(decision.attempts[0].reason == "investor_prefers_alternative"
                            for decision in fallback.decisions))

    def test_reporting_changes_payments_without_changing_true_cash(self):
        application, segmenter, _, funding, training, _ = one_year_example()
        application = replace(application, principal_ticks=900)
        product = Product("cap", 1, 1, Fraction(1, 4))
        forecast = BorrowerPath(6000, (5000,), (1500,))
        training = replace(training, scenarios=(replace(training.scenarios[0], borrower=forecast),))
        lender = Lender(1, "fund", replace(funding, loan_cost_ticks=0), (training,), (4641,))
        need = Need(1, 0, application, forecast)
        market = Market(application.quoted_at, segmenter, product, (need,), (lender,))
        posts = (Post(1, training.segment, 4641),)
        verified = market.clear(posts).intents[0]
        self.assertEqual(verified.report.hidden_share, 0)
        self.assertEqual(verified.expected_marginal_baskets, Fraction(9, 10))

        self_report = ReportingRule((Fraction(0), Fraction(1, 10), Fraction(1, 4)),
                                    audit_probability=Fraction(1, 2), penalty_per_tick=Fraction(1, 100))
        strategic = replace(market, reporting=self_report).clear(posts).intents[0]
        self.assertEqual(strategic.report.hidden_share, Fraction(1, 4))
        self.assertEqual(strategic.report.gross_savings_ticks, 53)
        self.assertEqual(strategic.report.expected_correction_ticks, Fraction(53, 2))
        self.assertEqual(strategic.report.expected_penalty_ticks, Fraction(25, 4))
        self.assertEqual(strategic.report.gain_ticks, Fraction(81, 4))
        self.assertEqual(strategic.expected_marginal_baskets, Fraction(127, 200))
        self.assertEqual(verified.offer, strategic.offer)
        self.assertEqual(need.forecast.earnings_ticks, (5000,))
        self.assertEqual(need.forecast.available_ticks, (1500,))
        audited = replace(market, reporting=replace(self_report, audit_probability=Fraction(1))).clear(posts)
        self.assertEqual(audited.intents[0].report.hidden_share, 0)

    def test_lottery_rechecks_capacity_without_overriding_registered_rank(self):
        application, segmenter, product, funding, training, _ = one_year_example()
        paid = replace(training, scenarios=(training.scenarios[0],))
        regional = replace(application, geography="region2", principal_ticks=6000)
        second_tape = replace(paid, segment=segmenter.classify(regional))
        lenders = (
            Lender(1, "first", replace(funding, subscription_ticks=10_200), (paid, second_tape), (1500,)),
            Lender(2, "cheap", replace(funding, subscription_ticks=6100), (second_tape,), (1225,)),
        )
        applicants = ((8, replace(application, principal_ticks=8000)), (5, replace(application, principal_ticks=4000)),
                      (2, regional), (6, regional), (7, replace(application, principal_ticks=2000)))
        needs = tuple(Need(actor, actor, replace(request, need_id=str(actor)), training.scenarios[0].borrower)
                      for actor, request in applicants)
        market = Market(application.quoted_at, segmenter, product, needs, lenders, study=2, world=1)
        posts = (Post(1, paid.segment, 1500), Post(1, second_tape.segment, 1500),
                 Post(2, second_tape.segment, 1225))
        cleared = market.clear(posts)
        self.assertEqual([(row.actor_id, row.lender_id) for row in cleared.intents], [(2, 1), (5, 1), (6, 2)])
        self.assertEqual(cleared.portfolios[0].cash_reserved_ticks, 10_200)
        for decision in cleared.decisions:
            for attempt in decision.attempts:
                address = DrawAddress(2, 1, decision.actor_id, attempt.lender_id, 0, CHANNELS["credit_lottery"],
                                      decision.slot)
                self.assertEqual(attempt.lottery_rank, draw(address)[0])
        shuffled = replace(market, needs=needs[::-1], lenders=lenders[::-1])
        self.assertEqual(shuffled.clear(posts[::-1]), cleared)

    def test_regional_exposure_prior_claims_and_reserved_cash(self):
        application, segmenter, product, funding, training, _ = one_year_example()
        other = replace(application, need_id="other", geography="other")
        other_tape = replace(training, segment=segmenter.classify(other))
        lender = Lender(1, "fund", replace(funding, subscription_ticks=20_200), (training, other_tape), (1225,),
                        regional_share=Fraction(1, 2), existing_exposure=(("town", 1),), commitment_ticks=20_000)
        market = Market(application.quoted_at, segmenter, product, (
            Need(1, 0, application, training.scenarios[0].borrower),
            Need(2, 0, other, training.scenarios[0].borrower),
        ), (lender,))
        posts = tuple(Post(1, tape.segment, 1225) for tape in lender.training)
        cleared = market.clear(posts)
        self.assertEqual([bid.actor_id for bid in cleared.intents], [2])
        self.assertEqual(cleared.decisions[0].reason, "exposure_limit")
        self.assertEqual(cleared.portfolios[0].new_exposure, (("other", 10_000),))
        self.assertEqual(cleared.portfolios[0].cash_reserved_ticks, 10_100)
        no_prior = replace(lender, existing_exposure=(), regional_share=1)
        self.assertEqual(len(replace(market, lenders=(no_prior,)).clear(posts).intents), 2)
        prior = replace(no_prior, existing_exposure=(("third", 1),))
        self.assertEqual(len(replace(market, lenders=(prior,)).clear(posts).intents), 1)

    def test_actual_price_cycle_and_distinct_low_high_fixed_points(self):
        application, segmenter, product, funding, training, _ = one_year_example()
        applications = tuple(replace(application, need_id=region, geography=region) for region in ("A", "B"))
        tapes = tuple(replace(training, segment=segmenter.classify(request), scenarios=(training.scenarios[0],))
                      for request in applications)
        needs = tuple(Need(idx, idx, request, replace(training.scenarios[0].borrower, coupon_limit_bps=limit))
                      for idx, request, limit in zip((1, 2), applications, (150, 250)))
        first = Lender(1, "first", replace(funding, subscription_ticks=20_200), tapes, (100, 200))
        second = Lender(2, "second", replace(funding, subscription_ticks=10_000, loan_cost_ticks=0),
                        tapes, (100, 200))
        market = Market(application.quoted_at, segmenter, product, needs, (first, second), study=2, world=1)
        for start in ("low", "high"):
            solution = market.solve(start=start)
            self.assertEqual(solution.status, "cycle")
            self.assertEqual(solution.cycle_period, 4)
            self.assert_unresolved(solution, "unresolved_price")
            self.assertEqual(solution.sweeps[0].order, (1, 2))
            self.assertEqual(solution.sweeps[1].order, (2, 1))
            self.assertEqual(solution.sweeps[0].clearing.intents, solution.sweeps[-1].clearing.intents)
        truncated = market.solve(max_sweeps=1)
        self.assertEqual(truncated.status, "sweep_limit")
        self.assertEqual(truncated.intents, ())
        self.assertEqual(truncated.clearing.intents, ())
        self.assertIsNone(truncated.cycle_period)

        improved = replace(second, funding=replace(second.funding, subscription_ticks=20_000, liquid_premium_baskets=1))
        bistable = replace(market, lenders=(first, improved))
        low, high = (bistable.solve(start=start) for start in ("low", "high"))
        self.assertEqual((low.status, high.status), ("converged", "converged"))
        self.assertEqual([(bid.lender_id, bid.offer.coupon_bps) for bid in low.intents], [(2, 100), (2, 100)])
        self.assertEqual([(bid.lender_id, bid.offer.coupon_bps) for bid in high.intents], [(1, 100), (1, 200)])
        one_pool = replace(market, lenders=(second,))
        original = one_pool.solve()
        labels = {"A": "z", "B": "a"}
        renamed = tuple(replace(need, application=replace(need.application, geography=labels[need.application.geography]))
                        for need in needs)
        rerouted = replace(second, training=tuple(replace(tape, segment=replace(tape.segment,
                          geography=labels[tape.segment.geography])) for tape in tapes))
        self.assertEqual([bid.actor_id for bid in original.intents],
                         [bid.actor_id for bid in replace(one_pool, needs=renamed, lenders=(rerouted,)).solve().intents])

    def test_indivisible_allocation_cycle_is_separate_from_a_price_cycle(self):
        application, segmenter, product, funding, training, _ = one_year_example()
        sizes = (4000, 2000, 3000, 3000)
        applications = tuple(replace(application, geography=str(idx), need_id=str(idx), principal_ticks=size)
                             for idx, size in enumerate(sizes))
        tapes = tuple(replace(training, segment=segmenter.classify(request), scenarios=(training.scenarios[0],))
                      for request in applications)
        lenders = tuple(Lender(owner, f"account-{owner}",
                               replace(funding, subscription_ticks=cash, loan_cost_ticks=0), tapes, (100, 200))
                        for owner, cash in ((1, 6000), (2, 5000)))
        needs = tuple(Need(idx, idx, request, training.scenarios[0].borrower)
                      for idx, request in enumerate(applications, 1))
        posts = tuple(Post(owner, tape.segment, 100 if owner == preference else 200)
                      for tape, preference in zip(tapes, (2, 1, 1, 2)) for owner in (1, 2))
        market = Market(application.quoted_at, segmenter, product, needs, lenders, study=2, world=9)
        clearing = market.clear(posts)
        self.assertEqual(clearing.status, "allocation_cycle")
        self.assertEqual(clearing.intents, ())
        self.assertEqual([decision.reason for decision in clearing.decisions], ["unresolved_allocation"] * 4)
        solution = Solution("allocation_cycle", (Sweep(1, (1, 2), clearing),))
        self.assert_unresolved(solution, "unresolved_allocation")
        self.assertEqual(solution.sweeps[0].clearing.posts, clearing.posts)
        self.assertTrue(any(decision.attempts for decision in solution.sweeps[0].clearing.decisions))

    def test_reasons_empty_and_deliberate_input_violations(self):
        application, segmenter, product, funding, training, _ = one_year_example()
        need = Need(1, 0, application, training.scenarios[0].borrower)
        lender = Lender(1, "fund", funding, (training,), (1225,))
        market = Market(application.quoted_at, segmenter, product, (need,), (lender,))
        post = Post(1, training.segment, 1225)
        self.assertEqual(market.clear(()).decisions[0].reason, "no_posted_offer")
        self.assertEqual(replace(market, needs=()).clear(()).status, "no_applicants")
        self.assertEqual(replace(market, lenders=()).clear(()).decisions[0].reason, "no_lenders")
        unknown = replace(application, geography="outside")
        self.assertEqual(replace(market, needs=(replace(need, application=unknown),)).clear((post,)).decisions[0].reason,
                         "underwriting_rejected")
        declined = replace(need, forecast=replace(need.forecast, coupon_limit_bps=1225))
        self.assertEqual(replace(market, needs=(declined,)).clear((post,)).decisions[0].reason, "borrower_declines")
        with self.assertRaisesRegex(ValueError, "duplicate need"):
            replace(market, needs=(need, replace(need, application=replace(application, need_id="different"))))
        with self.assertRaisesRegex(ValueError, "duplicate lender or named funding account"):
            replace(market, lenders=(lender, replace(lender, lender_id=2)))
        with self.assertRaisesRegex(ValueError, "outside lender"):
            market.clear((replace(post, coupon_bps=1200),))
        with self.assertRaisesRegex(ValueError, "outside lender"):
            market.clear((replace(post, lender_id=True),))
        with self.assertRaisesRegex(ValueError, "from the future"):
            future = replace(training, available_at=Stamp(Period(1), 0, 0))
            replace(market, lenders=(replace(lender, training=(future,)),))
        with self.assertRaisesRegex(ValueError, "sweep limit"):
            market.solve(max_sweeps=101)


if __name__ == "__main__":
    unittest.main()
