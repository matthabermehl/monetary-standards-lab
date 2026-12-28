"""Synthetic two-currency clearing and regional evidence checks."""

from dataclasses import replace
from fractions import Fraction
import unittest

from lab.ledger import LedgerError
from lab.policy import Release
from lab.regions import Debt, Region, RegionalWorld, TradeOrder
from lab.regions.policy import RegionalRelease
from lab.regions.vintage import Geography, Recipe, Vintage
from lab.state import Amount, Event, Period, Stamp, Unit
from lab.regions.fx import FXMatch, FXOrder, clear_orders


class FXChecks(unittest.TestCase):
    def test_funded_volume_precedes_nearer_quote(self):
        orders = (FXOrder('b', 'north', 'buy', 6, Fraction(2)),
                  FXOrder('s', 'south', 'sell', 6, Fraction(1)))
        opening = {('north', False): (0, 6), ('south', False): (6, 0)}
        result = clear_orders(orders, opening, (Fraction(1), Fraction(2)), Fraction(2))
        self.assertEqual((result.rate, result.stale, result.volume_base_ticks), (Fraction(1), False, 6))
        [match] = result.matches
        self.assertEqual((match.buyer, match.seller, match.base_ticks, match.quote_ticks),
                         ('north', 'south', 6, 6))

    def test_price_priority_prorata_exact_lots_and_iterators(self):
        orders = (
            FXOrder('early-price', 'p', 'buy', 2, Fraction(2)),
            FXOrder('equal-a', 'q', 'buy', 4, Fraction(3, 2)),
            FXOrder('equal-b', 'r', 'buy', 4, Fraction(3, 2)),
            FXOrder('seller', 's', 'sell', 8, Fraction(3, 2)),
        )
        funds = {(owner, False): row for owner, row in zip('pqrs', ((0, 3), (0, 6), (0, 6), (8, 0)))}
        result = clear_orders(iter(orders), funds, iter((1, Fraction(3, 2), 2)), Fraction(2))
        self.assertEqual((result.rate, result.volume_base_ticks), (Fraction(3, 2), 8))
        self.assertEqual([(f.order.order_id, f.base_ticks, f.quote_ticks) for f in result.fills],
                         [('early-price', 2, 3), ('equal-a', 4, 6), ('equal-b', 2, 3), ('seller', 8, 12)])
        self.assertEqual(result, clear_orders(reversed(orders), funds, (2, Fraction(3, 2), 1), Fraction(2)))

    def test_caps_shared_cash_and_stale_quote(self):
        orders = (FXOrder('a', 'north', 'buy', 4, Fraction(2)),
                  FXOrder('b', 'north', 'buy', 4, Fraction(2)),
                  FXOrder('c', 'south', 'sell', 20, Fraction(1)))
        funds = {('north', False): (0, 8), ('south', False): (20, 0)}
        result = clear_orders(orders, funds, (Fraction(1), Fraction(2)), Fraction(2),
                              controls={('north', False): 4})
        self.assertEqual((result.rate, result.volume_base_ticks), (Fraction(1), 4))
        self.assertEqual([row.base_ticks for row in result.fills], [2, 2, 4])
        self.assertEqual(clear_orders((), funds, (), Fraction(3, 2)).rate, Fraction(3, 2))
        empty = clear_orders(orders, funds, (1, 2), Fraction(3, 2),
                             controls={('north', False): 0})
        self.assertEqual((empty.rate, empty.stale, empty.volume_base_ticks), (Fraction(3, 2), True, 0))
        self.assertEqual([row.unfilled_base_ticks for row in empty.fills], [4, 4, 20])
        tie = clear_orders((replace(orders[0], base_ticks=2), orders[2]), funds, (1, 2), Fraction(3, 2))
        self.assertEqual(tie.rate, Fraction(1))


A = Unit('A', 'currency', 1)
B = Unit('B', 'currency', 1)
UNION = Unit('U', 'currency', 1)
ORE = Unit('ore', 'goods', 1)
GOODS = Unit('goods', 'goods', 1)
NAMES = ('north', 'south', 'rest')
VINTAGE = Vintage(
    'synth-01', tuple(Geography(f'source-{name}', name) for name in NAMES),
    tuple(Recipe('synth-01', f'source-{name}', 'plant', (Amount(1, ORE),), Amount(2, GOODS))
          for name in NAMES), 'rest')


def stamp(step, quarter=1):
    return Stamp(Period(quarter), 1, step)


def releases(quarter=1):
    return tuple(
        RegionalRelease(name, Release(series, Period(quarter - 1), stamp(1, quarter), value))
        for name in NAMES for series, value in (
            ('inflation', Fraction(0) if name == 'north' else Fraction(1, 25)),
            ('output_gap', Fraction(0)),
        )
    )


def world(regime, *, due=2, vintage=VINTAGE, grid=(1, Fraction(3, 2), 2)):
    a, b = (A, B) if regime == 'N' else (UNION, UNION)
    regions = (Region('north', a, (Amount(30, a),), (Amount(10, GOODS),), (Amount(8, a),)),
               Region('south', b, (Amount(12, b),), ()),
               Region('rest', b, (Amount(8, b),), (Amount(4, ORE),)))
    debts = (Debt('south-note', 'north', 'south', Amount(8, a), Period(due), Fraction(1, 4)),
             Debt('rest-note', 'rest', 'north', Amount(2, b), Period(due)))
    return RegionalWorld(regime, (a, b) if regime == 'N' else (UNION,), regions, vintage, debts,
                         price_grid=grid if regime == 'N' else ())


class WorldChecks(unittest.TestCase):
    def comparison_tape(self, regime):
        book = world(regime)
        a, b = (A, B) if regime == 'N' else (UNION, UNION)
        decisions = book.open_policy(stamp(1), releases())
        book.fund_debt(stamp(2), 'south-note')
        book.fund_debt(stamp(3), 'rest-note')
        if regime == 'N':
            result = book.exchange(stamp(4), (
                FXOrder('intervene', 'north', 'sell', 2, Fraction(2), reserve=True),
                FXOrder('demand', 'south', 'buy', 6, Fraction(2)),
            ))
            self.assertEqual((result.rate, result.volume_base_ticks), (Fraction(2), 2))
            self.assertEqual({row.order.order_id: row.unfilled_base_ticks for row in result.fills}['demand'], 4)
            legs = {p.account_id: (p.amount.unit, p.debit_ticks, p.credit_ticks)
                    for p in book.settlement_journal[-1].postings if p.account_id.startswith('wallet:')}
            self.assertCountEqual(legs.values(), ((A, 0, 2), (A, 2, 0), (B, 0, 4), (B, 4, 0)))
        delivery = book.trade(stamp(5), TradeOrder('main', 'north', 'south', GOODS, 6, Amount(2, a)))
        blocked = book.trade(stamp(6), TradeOrder('blocked', 'rest', 'south', ORE, 2, Amount(1, b)),
                             interrupted=True)
        dry = book.produce(stamp(7), 'south', 'plant', 2)
        later = book.trade(stamp(8), TradeOrder('reopened', 'rest', 'south', ORE, 2, Amount(1, b)))
        production = book.produce(stamp(9), 'south', 'plant', 2)
        self.assertEqual((blocked.reason, blocked.unpaid_quantity, dry.output.ticks,
                          later.quantity, production.inputs[0].ticks, production.output.ticks),
                         ('interruption', 2, 0, 2, 2, 4))
        if regime == 'N':
            self.assertTrue(book.exchange(stamp(10)).stale)
        initial = book.snapshot()
        book.open_policy(stamp(1, 2), releases(2))
        paid = book.service_debt(stamp(2, 2), 'south-note')
        recovered = book.service_debt(stamp(3, 2), 'rest-note')
        self.assertEqual(recovered.principal_paid, 2)
        return decisions, delivery, initial, paid, book.snapshot()

    def test_matched_n_f_b_funding_disruption_and_repricing(self):
        paths = {regime: self.comparison_tape(regime) for regime in ('N', 'F', 'B')}
        national, fiat, bitcoin = (paths[regime] for regime in ('N', 'F', 'B'))
        self.assertEqual(tuple(row.decision.annual_rate for row in national[0]), (Fraction(9, 400), Fraction(3, 80)))
        self.assertEqual(fiat[0][0].decision.annual_rate, Fraction(13, 400))
        self.assertEqual(bitcoin[0], ())
        self.assertEqual(tuple(path[1].quantity for path in paths.values()), (5, 6, 6))
        self.assertEqual(tuple(path[3].arrears for path in paths.values()), (8, 3, 2))
        self.assertEqual(tuple(path[3].coupon_paid for path in paths.values()), (0, 1, 0))
        self.assertEqual(tuple(tuple(a.ticks for a in path[2].stocks) for path in paths.values()),
                         ((38, 20), (58,), (58,)))
        self.assertEqual(national[2].issuer_liabilities, national[2].stocks)
        self.assertEqual(fiat[2].issuer_liabilities, fiat[2].stocks)
        self.assertEqual(bitcoin[2].issuer_liabilities, ())
        self.assertEqual((national[2].rate, national[2].stale), (Fraction(2), True))
        for key, expected_value, expected_reval in (('N', 16, 8), ('F', 8, 0), ('B', 8, 0)):
            state = paths[key][2]
            note = next(row for row in state.debt if row.terms.debt_id == 'south-note')
            self.assertEqual((note.ticks, note.quote_value, note.currency_revaluation),
                             (8, expected_value, expected_reval))
            rest = next(row for row in state.regions if row.region == 'rest')
            self.assertEqual((rest.net_foreign_claims_quote, rest.inventory[1].ticks), (2, 2))
            self.assertEqual(sum(row.net_foreign_claims_quote for row in state.regions), 0)
            self.assertEqual(tuple(sum(row.inventory[i].ticks for row in state.regions) for i in (0, 1)), (14, 2))
            close = paths[key][4]
            self.assertTrue(all(sum(row.current_account[i].ticks for row in close.regions) == 0
                                for i in range(len(close.stocks))))

    def test_fx_posting_refuses_unfunded_second_leg_atomically(self):
        book = world('N')
        warm = book.snapshot(), book.settlement_journal
        invalid = (FXMatch('b', 's', 'south', 'north', False, True, 2, 13),)
        event = Event('invalid', stamp(1), 'fx', 0, 'deliberate unfunded quote leg')
        with self.assertRaisesRegex(LedgerError, 'insufficient available funds'):
            book._book.exchange(event, invalid, book._wallets, (A, B))
        with self.assertRaisesRegex(LedgerError, 'clearing authority'):
            book._book.exchange(replace(event, actor_id=1), invalid, book._wallets, (A, B))
        self.assertEqual((book.snapshot(), book.settlement_journal), warm)
        result = book.exchange(stamp(1), (FXOrder('b', 'south', 'buy', 2, Fraction(2)),
                                          FXOrder('s', 'north', 'sell', 2, Fraction(2), True)))
        self.assertEqual(result.volume_base_ticks, 2)

    def test_debt_uses_draw_quote_and_cannot_skip_policy(self):
        book = world('N', due=3)
        book.open_policy(stamp(1), releases())
        book.exchange(stamp(2), (FXOrder('seller', 'north', 'sell', 2, Fraction(3, 2), True),
                                 FXOrder('buyer', 'south', 'buy', 2, Fraction(3, 2))))
        book.fund_debt(stamp(3), 'south-note')
        debt = next(mark for mark in book.snapshot().debt if mark.terms.debt_id == 'south-note')
        self.assertEqual((debt.quote_value, debt.currency_revaluation), (12, 0))
        before = book.snapshot(), book.journal, book.settlement_journal
        with self.assertRaisesRegex(LedgerError, 'cannot skip'):
            book.open_policy(stamp(1, 3), releases(3))
        self.assertEqual((book.snapshot(), book.journal, book.settlement_journal), before)
        book.open_policy(stamp(1, 2), releases(2))
        book.open_policy(stamp(1, 3), releases(3))
        paid = book.service_debt(stamp(2, 3), 'south-note')
        self.assertEqual((paid.principal_paid, paid.coupon_paid), (8, 1))

    def test_unpaid_coupon_is_paired_and_maturity_does_not_invent_cash(self):
        book = RegionalWorld('B', (UNION,), (
            Region('north', UNION, (Amount(100, UNION),), (Amount(1, GOODS),)),
            Region('south', UNION, (), ()), Region('rest', UNION, (), ())),
            VINTAGE, (Debt('coupon', 'north', 'south', Amount(100, UNION), Period(2), Fraction(11, 10)**4 - 1),))
        book.fund_debt(stamp(1), 'coupon')
        book.trade(stamp(2), TradeOrder('take', 'north', 'south', GOODS, 1, Amount(100, UNION)))
        due = book.service_debt(stamp(1, 2), 'coupon')
        self.assertEqual((due.principal_paid, due.coupon_paid, due.arrears), (0, 0, 110))
        view = book.snapshot()
        [debt] = view.debt
        self.assertEqual((debt.principal_arrears_ticks, debt.coupon_arrears_ticks), (100, 10))
        north, _, south = view.regions
        self.assertEqual((north.net_foreign_claims_quote, south.net_foreign_claims_quote,
                          north.net_coupon_claims[0].ticks, south.net_coupon_claims[0].ticks), (110, -110, 10, -10))

    def test_vintage_geography_material_and_future_release_violations(self):
        with self.assertRaisesRegex(LedgerError, 'mixed input-output vintage'):
            world('N', vintage=replace(VINTAGE, recipes=(replace(VINTAGE.recipes[0], vintage='other'),
                                                         *VINTAGE.recipes[1:])))
        with self.assertRaisesRegex(LedgerError, 'cover every'):
            world('N', vintage=replace(VINTAGE, concordance=VINTAGE.concordance[:-1]))
        book = world('N')
        unavailable = tuple(replace(offer, release=replace(offer.release, published=stamp(2))) for offer in releases())
        with self.assertRaisesRegex(LedgerError, 'no common published lagged'):
            book.open_policy(stamp(1), unavailable)
        self.assertEqual(book.journal, ())
        book.open_policy(stamp(2), unavailable)
        book._inventory['north', GOODS] -= 1
        book._inventory['south', GOODS] += 1
        with self.assertRaisesRegex(LedgerError, 'material movements'):
            book.snapshot()


if __name__ == '__main__':
    unittest.main()
