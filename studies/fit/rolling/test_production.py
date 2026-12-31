"""Protect exact funding, previous-quarter inputs, and domestic value added."""
from dataclasses import dataclass
from types import SimpleNamespace
from unittest import TestCase

from studies.fit.fiscal import external, model as fiscal
from studies.fit.firms.bank import Book
from studies.fit.growing.model import Parameters, Shock
from studies.fit.public import trade, volume
from . import production, production_data, production_volume


class ProductionTest(TestCase):
    def test_pay_for_inputs_before_equipment_without_spending_reserves(self):
        result = production.procure(stock=15, produced=100, forecast=110, cash=200,
                                    reserve=90, quote=10, equipment=4, intensity=1000,
                                    adjustment=2500)
        self.assertEqual(result, (16, 11, 10, 0, 0, 110))
        unfunded = production.procure(stock=15, produced=100, forecast=110, cash=95,
                                      reserve=90, quote=10, equipment=4, intensity=1000,
                                      adjustment=2500)
        self.assertEqual(unfunded, (5, 0, 10, 0, 11, 0))
        with self.assertRaisesRegex(ArithmeticError, "undelivered"):
            production.procure(stock=9, produced=100, forecast=100, cash=500,
                               reserve=0, quote=10, equipment=0, intensity=1000,
                               adjustment=2500)

    def test_stock_adjustment_uses_existing_buffer_and_funded_equipment(self):
        result = production.procure(stock=30, produced=100, forecast=100, cash=200,
                                    reserve=20, quote=10, equipment=5, intensity=1000,
                                    adjustment=10_000)
        # Opening stock 30 leaves 20 after use, above the buffer target of 5.
        # The firm finances all five equipment lots without any new input buy.
        self.assertEqual(result, (20, 0, 10, 5, 0, 50))

    def test_cash_settlement_preserves_deposits_equity_and_earmarks(self):
        book = Book((100, 20, 0, 0, 0), 60, 190, (50, 20, 0, 0, 0), 40)
        row = _Row(book)
        detail = production.Detail(
            trade=trade.Settlement(trade.State(100, 1.), 10, (0, 0), (0, 0), (0, 0, 0), 0),
            foreign=external.State(80, 20), education_cash=100, stocks=(),
            balance=None)
        after, settled = production.settle(row, detail, (60, 10, 0, 0, 0), "stock")
        self.assertEqual(after.book.cash, (40, 10, 0, 0, 0))
        self.assertEqual(after.book.deposits, book.deposits)
        self.assertEqual(after.book.equity, book.equity)
        self.assertEqual(after.book.high, 260)
        self.assertEqual(settled.foreign.cash, 170)
        self.assertEqual(settled.trade.state.cash, 170)
        self.assertEqual(settled.education_cash, 170)
        with self.assertRaisesRegex(ArithmeticError, "unfunded"):
            production.settle(row, detail, (101, 0, 0, 0, 0), "stock")
        with self.assertRaisesRegex(ValueError, "nonnegative"):
            production.settle(row, detail, (101, -1, 0, 0, 0), "stock")

    def test_gdp_nets_equipment_once_and_inventory_when_consumed(self):
        opening = _quarter(0, 5)
        row = _quarter(1, 10)
        plain = _detail()
        imported = _detail(production.Inputs(received=(10,), used=(6,), equipment=(2,),
                                              stock=(4,), paid=(48,)))
        without, with_imports = (
            production_volume.basket(row, detail, opening) for detail in (plain, imported)
        )
        base = without.values_at(without)
        actual = with_imports.values_at(with_imports)
        self.assertEqual(actual.private_investment - base.private_investment, 8)
        self.assertEqual(actual.inventory - base.inventory, 16)
        self.assertEqual(actual.imports - base.imports, -48)
        self.assertEqual(actual.domestic_goods, base.domestic_goods)
        self.assertEqual(actual.output - base.output, -24)
        histories = production_volume.measure((opening, row), (plain, imported))
        self.assertAlmostEqual(sum(histories[1].contribution),
                               histories[1].output / histories[0].output - 1)

    def test_opening_valuation_subtracts_inputs_without_a_cash_flow(self):
        opening, next_quarter = _quarter(0, 5), _quarter(1, 10)
        without_inputs = _detail(production.Inputs())
        past_use = _detail(production.Inputs(stock=(15,), paid=(60,), opening_use=(13,)))
        next_use = _detail(production.Inputs(stock=(15,), received=(13,), used=(13,), paid=(52,)))
        base = production_volume.measure((opening,), (without_inputs,))[0]
        initial, current = production_volume.measure((opening, next_quarter), (past_use, next_use))
        self.assertEqual(initial.nominal.output, base.nominal.output - 52)
        self.assertEqual(initial.nominal.imports, base.nominal.imports)
        self.assertEqual(initial.nominal.output, current.nominal.output)
        self.assertEqual(initial.output, current.output)
        with self.assertRaisesRegex(ValueError, "opening input-use"):
            production_volume.measure((opening, next_quarter), (past_use, past_use))

    def test_joint_fiscal_basis_counts_only_private_inputs_after_public_split(self):
        from fractions import Fraction
        from unittest.mock import patch
        from studies.fit.public import model as public

        policy = SimpleNamespace(business_imports=True, input_intensity_bps=1300, net_fiscal_basis=True,
                                 inherited=True, portfolio_mode="stock",
                                 basis=SimpleNamespace(federal_ratio=Fraction(1, 2), provincial_ratio=1,
                                                       federal_coupon=Fraction(1, 100),
                                                       provincial_coupon=Fraction(1, 100), federal_foreign=0))
        row = _Row(Book((1000, 0, 0, 0, 0), 60, 190, (50, 0, 0, 0, 0), 400))
        pooled = SimpleNamespace(produced=(200,))
        market = SimpleNamespace(produced=(100, 0, 0, 0, 0), active=(True, False, False, False, False))
        item = public.Detail(trade=_detail().trade, education_cash=100, stocks=(), balance=None)
        priced = SimpleNamespace(nominal=SimpleNamespace(output=1000))
        with patch.object(public, "transfer", return_value=(row, market, item)), \
                patch.object(volume, "measure", return_value=(priced,)):
            _, _, result = production.transfer(row, pooled, item, policy)
            self.assertEqual(result.inputs.opening_use, (13, 0, 0, 0, 0))
            self.assertEqual(result.opening_gdp, 948)
            self.assertEqual(result.treasury.federal.principal, 474)
            self.assertEqual(result.treasury.provincial.principal, 948)
            policy.net_fiscal_basis = False
            _, _, control = production.transfer(row, pooled, item, policy)
            self.assertEqual(control.opening_gdp, 1000)
            self.assertEqual(control.inputs, result.inputs)

    def test_foreign_replenishment_observes_both_classes_of_import_receipts(self):
        portfolio = external.State(1000, 10, 5000)
        issue = SimpleNamespace(issued_foreign=0, matured_foreign=0, interest_foreign=0, foreign_delta=0)
        prior = SimpleNamespace(trade=SimpleNamespace(state=trade.State(1010, 1.), import_cost=(50, 50)),
                                inputs=production.Inputs(paid=(400, 500)))
        results = []
        for kind in (fiscal.Operations, production.Operations):
            operations = object.__new__(kind)
            operations.portfolio = SimpleNamespace(state=portfolio, bid=0)
            operations.policy = SimpleNamespace(portfolio_mode="stock")
            results.append(operations.external_funds(prior, issue))
        self.assertEqual(results, [(1000, 0), (1000, 100)])

    def test_total_allocations_keep_domestic_receipts_and_add_only_imported_equipment(self):
        domestic = (2, 4, 5, 3, 1)
        run = SimpleNamespace(allocations=((), domestic), details=(
            _detail(), _detail(production.Inputs(received=(10, 10), equipment=(3, 2)))))
        self.assertEqual(production.all_allocations(run), ((), (2, 9, 5, 3, 1)))
        self.assertEqual(run.allocations, ((), domestic))

    def test_volume_control_matches_pr19(self):
        rows = (_quarter(0, 5), _quarter(1, 10))
        details = (_detail(), _detail())
        a = volume.measure(rows, details)
        b = production_volume.measure(rows, details)
        self.assertEqual(a[1].nominal, b[1].nominal)
        self.assertAlmostEqual(a[1].output, b[1].output)

    def test_lagged_relative_price_changes_only_producer_cost(self):
        parameters, shock = Parameters(cost_sd=.002), Shock(technology=1., demand=.5, costs=.5)
        policy = SimpleNamespace(input_costs=True, input_intensity_bps=1300)
        p, experienced = production._cost_shock(parameters, shock, _quarter(0, 5), _detail(), policy)
        self.assertAlmostEqual(p.cost_sd * experienced.costs, .001 - .13 * .2)
        self.assertEqual((experienced.technology, experienced.demand), (1., .5))
        policy.input_costs = False
        self.assertEqual(production._cost_shock(
            parameters, shock, _quarter(0, 5), _detail(), policy), (parameters, shock))

    def test_official_inventory_requests_stop_in_development(self):
        request, _ = production_data.requests()["values"]
        self.assertIn("62305834", request)
        self.assertIn("endReferencePeriod=2019-07-01", request)
        self.assertEqual(len(production_data.DATES), 91)


@dataclass(frozen=True)
class _Row:
    book: Book


def _quarter(period, inventory):
    return SimpleNamespace(period=period, quote=5, conversion=1., price=5, purchases=80,
                           produced=100, investment=10, public=5, inventory=inventory)


def _detail(inputs=production.Inputs()):
    return SimpleNamespace(
        trade=trade.Settlement(trade.State(100, 1.), 4, (2, 3), (8, 12), (0, 0, 0), 0),
        services=SimpleNamespace(procurement_lots=3, capital_lots=2, service_volume=5,
                                 service_price=2, compensation_ticks=10, depreciation_lots=1,
                                 depreciation_ticks=5),
        market=SimpleNamespace(regions=(SimpleNamespace(name="metro", occupied=4, rent=7),)),
        setup=0, inputs=inputs)
