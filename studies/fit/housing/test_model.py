"""Integration and deliberate violations on synthetic, bounded Canadian fixtures."""
from dataclasses import fields, replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from studies.fit.growing.fit import measures
from studies.fit.growing.model import innovations
from studies.fit.labour import metrics
from studies.fit.labour.supply import quarter
from studies.fit.transition import entry, test_entry, test_model
from . import demography, diagnostics, fit, market, model, persistence, portfolio, replay, volume


def fixture(n=16):
    p, labour, previous, signals = test_model.setup(n)
    people = tuple(demography.Population(quarter(i), 30_000_000+i*100_000, 80_000, 10_000,
                                         60_000+i*2_000, 15_000, 10_000, "synthetic")
                   for i in range(n+1))
    policy = model.Design(**{f.name: getattr(previous, f.name) for f in fields(previous)},
                          vacancy=(.01, .02, .04), land_ratio=.9, census=people,
                          education_scale=.0000015)
    return replay.Case(p, labour, policy, signals)


class LedgerTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case = fixture()
        cls.draw = innovations(14001, 16)
        cls.runs = cls.case.run(cls.draw)

    def test_settlement_and_consolidation(self):
        self.assertEqual(self.runs["B"], self.runs["K"])
        self.assertEqual(self.runs["F"].prefix, self.runs["B"].prefix)
        for run in self.runs.values():
            self.assertIsNone(run.failure)
            self.assertEqual(run.rows[0].book.deposits, run.prefix.rows[-1].book.deposits)
            for t, d in enumerate(run.details[1:], 1):
                last, q = run.details[t-1], run.rows[t]
                m = d.mortgage_flow
                self.assertEqual(q.book.low, q.funding.book.low + q.payroll_low-q.tax_low
                                 - q.low*q.quote-d.rent_paid-m.payment)
                self.assertEqual(d.loan.liability+m.interest+m.principal_paid+m.recovery+m.loss,
                                 last.loan.liability+m.interest_accrued+m.originated+m.cash_out)
                self.assertEqual(d.loan.fund_asset, d.loan.liability)
                self.assertLessEqual(d.protected+run.states[t].high_savings.locked, q.book.high)
                self.assertEqual(sum(diagnostics.wealth(q, d)), q.book.high+q.book.low+d.market.value)
                self.assertEqual(d.market.pending + d.market.stock, sum(row[0] for row in d.stocks))
                self.assertLessEqual(d.investors.owned+d.loan.owned, d.market.stock)
                self.assertEqual(d.investors.foreign.cash-last.investors.foreign.cash,
                                 q.quote*d.capital_imports+d.foreign_rent-d.transaction.foreign_flow)
                self.assertEqual(d.education_cash-last.education_cash,
                                 q.quote*(d.imports-d.capital_imports-d.exports))
                self.assertEqual(d.exports, min(d.exports, d.student_orders, q.high))
                self.assertEqual(d.transaction.foreign_flow, sum(
                    n*r.price for n, r in zip(d.transaction.foreign_lots, last.market.regions)))
                self.assertGreaterEqual(d.rent_due, d.rent_paid)

    def test_new_foreign_flows_are_funded_and_do_not_force_purchases(self):
        def arm(**changes):
            case = replace(self.case, policy=replace(self.case.policy, **changes))
            return case.run(self.draw)["B"]
        none = arm(mode="off")
        self.assertTrue(all(d.investors.owned == 0 for d in none.details))
        self.assertTrue(all(d.imports >= d.capital_imports for d in none.details))
        self.assertGreater(none.details[-1].investors.foreign.cash, none.details[0].investors.foreign.cash)
        no_funds = arm(mode="off", external_share=0.)
        self.assertEqual(no_funds.details[-1].investors.foreign.cash, none.details[0].investors.foreign.cash)
        local = self.runs["B"]
        shared = arm(global_money=True)
        self.assertEqual(local.details[0], shared.details[0])
        self.assertNotEqual(shared.details[1].transaction.foreign_buys,
                            local.details[1].transaction.foreign_buys)
        self.assertEqual(shared.details[1].transaction.domestic_buys,
                         local.details[1].transaction.domestic_buys)
        self.assertEqual(arm(mode="unchanged"), arm(mode="unchanged", global_money=True))
        no_premium = arm(mode="no_premium", global_money=True)
        self.assertLess(no_premium.details[1].investors.foreign.owned,
                        shared.details[1].investors.foreign.owned)

    def test_partial_rebalancing_changes_orders_before_cash_and_title_checks(self):
        start = (20, 7, 0)
        target = (1, 6, 29)
        self.assertEqual(portfolio.adjust(start, target, 4), (16, 7, 7))
        self.assertEqual(portfolio.adjust(start, target, 1), target)
        with self.assertRaises(ValueError):
            portfolio.adjust(start, target, 0)
        partial = replace(self.case, policy=replace(self.case.policy, adjustment_quarters=4))
        runs = partial.run(self.draw)
        self.assertEqual(runs["B"], runs["K"])
        for arm, run in runs.items():
            self.assertIsNone(run.failure)
            self.assertEqual(self.runs[arm].details[0], run.details[0])
            old = self.runs[arm].details[1].transaction.foreign_lots
            self.assertEqual(tuple(n//4 for n in old), run.details[1].transaction.foreign_lots)
            self.assertNotEqual(run.details[1].investors, self.runs[arm].details[1].investors)

    def test_pooled_title_mark_has_no_overlap_at_regional_premiums(self):
        homes = market.opening(100, 100, vacancy=(0, 0, 0), land_ratio=.5)
        inv = portfolio.Portfolio(portfolio.Account(0), portfolio.Account(0, (7, 17, 26)))
        _, value, remaining = model.marks(homes, inv)
        self.assertEqual(value+remaining, homes.value)
        self.assertLess(remaining, 50*homes.price)

    def test_resident_imports_protect_one_month_before_entry(self):
        args = test_entry.fixture(high=180)
        _, _, wrong = entry.opening(*args, protected=10)
        self.assertTrue(wrong.entered[0])
        _, _, correct = entry.opening(*args, protected=10, purchases=11)
        self.assertFalse(any(correct.entered))
        with self.assertRaises(ValueError):
            entry.opening(*args, protected=-1)

    def test_inherited_arrears_retain_failure_instead_of_throwing(self):
        plan = self.case.policy
        high_rate = replace(plan.account_rule, interest_rate=.10)
        failed = replace(self.case, policy=replace(plan, account_rule=high_rate)).run(self.draw)
        self.assertTrue(failed["F"].failure.startswith("opening:"))
        self.assertEqual(len(failed["F"].rows), 1)
        with self.assertRaises(ValueError):
            replace(plan, mortgage=False)

    def test_no_extra_population_from_redistribution_and_no_lookahead(self):
        people = self.case.policy.census
        changes = list(people)
        changes[3] = replace(changes[3], total=3, students=9_000_000)
        self.assertEqual(model.needs(changes, 3), model.needs(people, 3))
        last = model.needs(people, 4, students=False)
        self.assertAlmostEqual(sum(w*x for w, x in zip((.07, .17, .76), last)),
                               people[3].total/people[0].total)
        later = replace(self.case.policy, census=tuple(changes))
        run = replace(self.case, policy=later).run(self.draw[:3])
        self.assertEqual(run["F"].rows, self.runs["F"].rows[:4])
        self.assertEqual(run["F"].details, self.runs["F"].details[:4])

    def test_smoothing_filters_orders_without_smoothing_production_inputs(self):
        toggle = replace(self.case.policy, smooth_income=False)
        other = replace(self.case, policy=toggle).run(self.draw)["F"]
        self.assertEqual(other.prefix, self.runs["F"].prefix)
        self.assertEqual([x.efficiency for x in other.rows], [x.efficiency for x in self.runs["F"].rows])
        self.assertEqual(len(other.details[-1].growth), 4)
        self.assertEqual(other.details[-1].growth, self.runs["F"].details[-1].growth)


class ReportTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case = fixture(90)
        cls.tape = innovations(143001, 90, study=2)
        cls.runs = cls.case.run(cls.tape)
        cls.volumes = volume.measure(cls.runs["F"].rows, cls.runs["F"].details)
        cls.actual = metrics.trajectory(cls.volumes)

    def test_direct_and_replay_measurement_agree(self):
        with patch.object(replay.Case, "run", return_value=self.runs):
            window, records, _ = replay.evaluate(self.case, {143001: self.tape}, self.actual)
        self.assertEqual(window["dated_errors"]["F"]["Y"]["rmse"], 0.)
        self.assertEqual(window["B_minus_K"]["foreign_flow"]["mean"], 0.)
        measures = records["F"][143001]
        self.assertEqual(measures["foreign_title_share"], measures["canada_foreign_title_share"])
        self.assertGreater(measures["shelter_gdp_share"], 0)
        self.assertLess(measures["shelter_gdp_share"]+measures["residential_investment_gdp_share"], 100)
        self.assertAlmostEqual(measures["money_purchasing_power_growth"],
                               100*(self.volumes[71].price/self.volumes[90].price-1))
        before = self.case.policy.census[71].total
        after = self.case.policy.census[90].total
        self.assertAlmostEqual(records["F"][143001]["population_growth"], 100*(after/before-1))
        self.assertEqual(window["worlds"], 1)
        run = self.runs["F"]
        income = sum(row.payroll_low-row.tax_low+row.funding.repo_interest for row in run.rows[76:80])
        payments = sum(d.rent_paid+d.mortgage_flow.interest+d.mortgage_flow.principal_paid
                       for d in run.details[80:84])
        self.assertAlmostEqual(records["F"][143001]["borrower_service_share_2017"], 100*payments/income)

    def test_disposable_flows_count_actual_bank_payouts_only(self):
        run = self.runs["F"]
        gross = []
        for q, last in zip(run.rows[1:], run.rows[:-1], strict=True):
            low, high = diagnostics.disposable(q)
            payout = max(0, q.funding.interest-q.funding.repo_interest)-q.funding.retained
            self.assertEqual(low, q.payroll_low-q.tax_low+q.funding.book.low-last.book.low)
            self.assertEqual(high, q.payroll_high-q.tax_high+q.dividend+payout)
            gross.append(q.funding.repo_interest+payout)
        self.assertGreater(sum(gross), 0)
        q = run.rows[-1]
        no_income = replace(q, payroll_low=q.tax_low, funding=replace(q.funding, repo_interest=0))
        self.assertIsNone(diagnostics.borrower_payments([no_income], [run.details[-1]], [0]))

    def test_survey_components_exclude_external_cash_and_fund_claim(self):
        q, d = self.runs["F"].rows[79], self.runs["F"].details[79]
        shares = diagnostics.survey_shares(q, d)
        low, high, _ = diagnostics.wealth(q, d)
        deposits = q.book.low+q.book.high-d.education_cash-d.investors.foreign.cash
        self.assertGreater(d.loan.fund_asset, 0)
        self.assertAlmostEqual(shares["deposits"], 100*q.book.low/deposits)
        self.assertAlmostEqual(shares["equity_plus_deposits"], 100*low/(low+high-d.loan.fund_asset))
        self.assertAlmostEqual(shares["equity"], 100*(low-q.book.low)/(low+high-d.loan.fund_asset-deposits))
        self.assertEqual(diagnostics.portfolio_stats(replace(
            d, investors=portfolio.Portfolio(portfolio.Account(0), portfolio.Account(0))
        ))["foreign_property_share"], None)

    def test_failed_arm_withheld_from_comparisons(self):
        broken = replace(self.runs["B"], failure="quarter 3: synthetic",
                         rows=self.runs["B"].rows[:3], states=self.runs["B"].states[:3])
        group = dict(self.runs, B=broken, K=broken)
        with patch.object(replay.Case, "run", side_effect=[self.runs, group]):
            result, records, log = replay.evaluate(
                self.case, {143001: self.tape, 143002: self.tape}, self.actual)
        self.assertEqual(result["complete_arms"], ["F"])
        self.assertEqual(result["pair_worlds"]["B_minus_F"], 1)
        self.assertIsNone(result["B_minus_F"])
        self.assertTrue(any("failures" in record for record in log))
        keys = ("housing", "common_prior", "global_money", "partial_foreign", "no_haven_premium",
                "no_foreign_bids", "no_speculation")
        paired, asymmetric = replay.contrasts(dict.fromkeys(keys, records), 2)
        self.assertIsNone(paired["no_foreign_bids"]["B"])
        self.assertIsNone(asymmetric["global_money"])

    def test_drift_sensitivity_preserves_every_training_close(self):
        shifted = replace(self.case, labour=fit.adjusted(self.case.labour, .005))
        restored = persistence.stop_drift(shifted, self.case.labour)
        self.assertEqual(restored.labour[:68], shifted.labour[:68])
        self.assertNotEqual(restored.labour[68], shifted.labour[68])
        self.assertEqual(restored.labour[68:], self.case.labour[68:])
        a, b = shifted.run(self.tape[:69]), restored.run(self.tape[:69])
        for arm in a:
            self.assertEqual(a[arm].rows[:68], b[arm].rows[:68])
            self.assertEqual(a[arm].details[:68], b[arm].details[:68])
            self.assertNotEqual(a[arm].rows[68].efficiency, b[arm].rows[68].efficiency)
        with self.assertRaises(ValueError):
            persistence.stop_drift(shifted, self.case.labour[:-1])

    def test_training_only_draws_and_score(self):
        self.assertEqual(fit.DRAWS.search, tuple(range(141001, 141033)))
        self.assertEqual(fit.DRAWS.replay, tuple(range(141033, 141065)))
        target = measures(self.volumes[:68], detail=False)
        restricted = self.case.run(self.tape[:67])
        self.assertEqual(restricted["F"].rows, self.runs["F"].rows[:68])
        with patch.object(replay.Case, "run", return_value=restricted):
            result, _, _ = replay.evaluate(self.case, {142001: self.tape[:67]}, target, training=True)
        self.assertTrue(all(x["residual"] == 0 for x in result["checks"].values()))
        self.assertTrue(all(not x["passes"] for x in result["checks"].values()))

    def test_saved_calibration_detects_changes(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"fixture.json"
            path.write_text('{"fits": {}, "housing": {"vacancy": [0.04]}}')
            with self.assertRaisesRegex(ValueError, "changed housing calibration"):
                replay.calibration_choices(path, {"housing": {"vacancy": [.01]}})
