from dataclasses import dataclass, replace
from fractions import Fraction as F
from types import SimpleNamespace
from unittest import TestCase

from studies.fit.fiscal import issuers
from studies.fit.growing.credit import FundingError
from studies.fit.housing.demography import Population
from studies.fit.labour.supply import Labour, quarter
from studies.fit.public import bonds
from . import engine, engine_inputs


@dataclass(frozen=True)
class Detail:
    treasury: issuers.State
    orders: tuple = (8, 12)
    previous_orders: tuple = (8, 12)
    consumer_prices: tuple = (70, 72, 76, 78, 80)

    @property
    def protected(self):
        return self.treasury.cash+5


@dataclass(frozen=True)
class Row:
    book: object
    inventory: int = 60
    quote: int = 1


@dataclass(frozen=True)
class State:
    high_savings: object
    inventory: tuple = (25, 15, 20)
    active: tuple = (True, True, False)
    sales: tuple = (80, 100, 0)


class RestartTest(TestCase):
    def setUp(self):
        central = bonds.Bond("central", 14, F(3, 100), 79, F(1, 5))
        federal = bonds.State(cash=8, quarter=71, bonds=(central,), central_equity=2)
        provincial = bonds.State(cash=12, quarter=71)
        self.detail = Detail(issuers.State(federal, provincial))
        self.row = Row(SimpleNamespace(high=120))
        self.state = State(SimpleNamespace(locked=40))
        self.anchor = engine.Anchor(F(1, 2), F(4, 5), F(1, 5), F(3, 10),
                                    F(2, 100), F(3, 100), F(1, 5), F(6, 10),
                                    F(1, 2), (95, 97, 100, 104, 110))
        self.policy = SimpleNamespace(basis=SimpleNamespace(federal_foreign=1000))
        self.nominal = SimpleNamespace(output=100, shelter=10)

    def reset(self, case, **kw):
        return engine.restate(self.detail, self.row, self.state, self.nominal,
                              self.nominal, 1, kw.get("anchor", self.anchor),
                              self.policy, 71, case)

    def test_opening_claim_counterentries(self):
        detail, row, state, receipt = self.reset("fiscal_cash_reset")
        fed, reg = detail.treasury.federal, detail.treasury.provincial
        self.assertEqual((fed.principal, reg.principal), (50, 80))
        self.assertEqual(fed.bonds[0], self.detail.treasury.federal.bonds[0])
        self.assertEqual({b.holder for b in reg.bonds}, {"domestic", "foreign"})
        self.assertEqual(min(b.maturity for b in reg.bonds), 72)
        self.assertEqual(max(b.maturity for b in reg.bonds), 91)
        self.assertEqual(detail.treasury.reserve_counterpart, 12)
        self.assertIs(row, self.row)
        self.assertIs(state, self.state)
        self.assertEqual(receipt["federal_cash"]+receipt["regional_cash"],
                         -receipt["unrestricted_household_cash"])
        self.assertEqual(self.detail.protected, 25)
        self.assertEqual(detail.protected, 55)

    def test_impossible_opening_deposits_rejected(self):
        with self.assertRaisesRegex(FundingError, "reallocatable"):
            self.reset("fiscal_cash_reset", anchor=replace(self.anchor, regional_cash=F(1)))

    def test_all_reset_layers(self):
        reset, row, state, receipt = self.reset("reset")
        self.assertEqual((row.inventory, state.inventory), (20, (13, 7, 0)))
        self.assertIs(row.book, self.row.book)
        self.assertEqual(receipt["inventory_lots"], -40)
        self.assertEqual(reset.orders, (20, 30))
        self.assertEqual(reset.previous_orders, (16, 24))
        self.assertEqual(reset.consumer_prices[-1], 80)
        self.assertAlmostEqual(reset.consumer_prices[-1]/reset.consumer_prices[0], 110/95)
        self.assertEqual(reset.treasury.cash, self.detail.treasury.cash)
        _, demand_row, demand_state, _ = self.reset("demand_reset")
        self.assertEqual(demand_row, self.row)
        self.assertEqual(demand_state, self.state)
        fiscal_detail, _, _, _ = self.reset("fiscal_reset")
        self.assertEqual(fiscal_detail.orders, self.detail.orders)


class ForecastTest(TestCase):
    def test_future_observations_cannot_change_projection(self):
        t = 71
        def inputs(poison):
            raw = {quarter(i): 100+i/10 if i <= t else poison for i in range(-8, 91)}
            supply = tuple(Labour(1, 1, 0) if i <= t+1 else Labour(1, poison, 0)
                           for i in range(91))
            census = tuple(Population(quarter(i), 10_000 if i <= t else int(poison),
                                      50, 25, 30, 12, 5, "known") for i in range(91))
            staff = tuple(2 if i <= t+1 else poison for i in range(91))
            deterioration = tuple(i if i <= t else poison for i in range(90))
            policy = SimpleNamespace(staff=staff, census=census, deterioration=deterioration)
            case = SimpleNamespace(labour=supply, policy=policy)
            foreign = dict.fromkeys(("exports_real", "equipment_relative_price", "cad_per_usd"), raw)
            border = dict.fromkeys(("GDPC1", "GDPDEF", "cad_per_usd"), raw)
            return engine.project(case, t, raw, foreign, border, SimpleNamespace(slope=.005),
                                  dict(export_share=.3, export_growth=0.))

        first = inputs(1234.)
        self.assertEqual(first, inputs(99999.))
        self.assertEqual(len(first.labour), 12)
        self.assertEqual(first.census[t+1].immigrants, 0)
        self.assertEqual(first.census[t+1].total, first.census[t].total)
        self.assertEqual(first.deterioration[-1], t)
        self.assertEqual(first.oil[-1].impulse, 1.)

    def test_incomplete_forecasts_not_replaced_by_survivor_mean(self):
        common = dict(origin="2014-Q4", target="2015-Q1", horizon=1, law="uniform", case="reset")
        one = dict(common, world=1, value=dict(C=1, Y=2, gap=-1, CPI=0), failure=None)
        two = dict(common, world=2, value=None, failure=dict(step=0, reason="opening failure"))
        [result] = engine.summarize([one, two], [1, 2])
        self.assertEqual((result["worlds"], result["completed"], result["means"]), (2, 1, None))
        self.assertEqual(result["failures"], {"opening failure": 1})
        with self.assertRaisesRegex(ValueError, "incomplete"):
            engine.summarize([one], [1, 2])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            engine.summarize([one, one], [1])

    def test_data_bound_rejects_later_observations(self):
        with self.assertRaisesRegex(ValueError, "unexpected or duplicate"):
            engine_inputs.parse_series(engine_inputs.SPECS[0], [{"refPer": "2019-07-01"}])
