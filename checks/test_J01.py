"""Exact synthetic bilateral funding and regional aggregation checks."""

from dataclasses import replace
import unittest

from lab.country import run as run_country
from lab.ledger import LedgerError
from lab.state import Amount, Period, Stamp, Unit
from lab.trade import Credit, Order, Region, TradeBook
from lab.trade.country import partition_country, reaggregate


CASH = Unit('LAB', 'currency', 1)
GOOD = Unit('goods', 'goods', 1)


def stamp(step, quarter=1):
    return Stamp(Period(quarter), 1, step)


class TradeChecks(unittest.TestCase):
    def test_three_ticks_and_seven_exports_leave_two_unfunded(self):
        book = TradeBook(CASH, (Region('a', 3, (Amount(7, GOOD),)),
                                Region('b', 9, (Amount(12, GOOD),))))
        book.dispatch(stamp(1), Order('exports', 'a', 'b', GOOD, 7, 1, stamp(2)))
        book.deliver(stamp(2), 'exports')
        shipment = book.dispatch(stamp(3), Order('imports', 'b', 'a', GOOD, 12, 1, stamp(4)))
        self.assertEqual((shipment.quantity, shipment.unfilled_quantity, shipment.reason), (10, 2, 'cash'))
        book.deliver(stamp(4), 'imports')
        a, b = book.snapshot().regions
        self.assertEqual((a.cash_ticks, a.imports_ticks, a.exports_ticks, a.current_account_ticks),
                         (0, 10, 7, -3))
        self.assertEqual((a.goods, b.goods), ((Amount(10, GOOD),), (Amount(9, GOOD),)))
        self.assertEqual((book.snapshot().stock_ticks, a.financial_position_ticks, b.financial_position_ticks),
                         (12, 0, 12))

    def test_funded_twelve_imports_then_named_default(self):
        credit = Credit('trade:3', 'b', 'a', 2, Period(2))
        book = TradeBook(CASH, (Region('a', 3, (Amount(7, GOOD),)),
                                Region('b', 9, (Amount(12, GOOD),))), (credit,))
        book.dispatch(stamp(1), Order('exports', 'a', 'b', GOOD, 7, 1, stamp(2)))
        book.deliver(stamp(2), 'exports')
        advance = book.fund(stamp(3), credit.credit_id, 2)
        self.assertEqual((advance.payer, advance.payee, advance.paid_ticks, advance.reference),
                         ('b', 'a', 2, 'trade:3'))
        dispatch = book.dispatch(stamp(4), Order('imports', 'b', 'a', GOOD, 12, 1, stamp(5)))
        self.assertEqual((dispatch.quantity, dispatch.unfilled_quantity, dispatch.value_ticks), (12, 0, 12))
        a, b = book.snapshot().regions
        self.assertEqual((a.escrow_ticks, a.imports_ticks, b.transit_goods), (12, 0, (Amount(12, GOOD),)))
        book.deliver(stamp(5), 'imports')
        view = book.snapshot()
        a, b = view.regions
        self.assertEqual((a.cash_ticks, b.cash_ticks, a.current_account_ticks, b.current_account_ticks),
                         (0, 12, -5, 5))
        self.assertEqual((a.net_foreign_claims_ticks, b.net_foreign_claims_ticks,
                          a.financial_position_ticks, b.financial_position_ticks), (-2, 2, -2, 14))
        [claim] = view.claims
        self.assertEqual((claim.credit, claim.asset_ticks, claim.liability_ticks), (credit, 2, 2))
        self.assertEqual(view.stock_ticks, 12)
        draw = next(row for row in book.settlement_journal if row.event.kind == 'portfolio_draw')
        self.assertEqual({row.account_id: (row.debit_ticks, row.credit_ticks) for row in draw.postings},
                         {'wallet:b': (0, 2), 'wallet:a': (2, 0),
                          'claim:trade:3': (2, 0), 'debt:trade:3': (0, 2)})

        with self.assertRaisesRegex(LedgerError, 'recorded payment default'):
            book.write_off(stamp(1, 2), credit.credit_id, 2)
        delinquent = book.service(stamp(1, 2), credit.credit_id)
        self.assertEqual((delinquent.paid_ticks, delinquent.unpaid_ticks, delinquent.reason), (0, 2, 'default'))
        self.assertEqual(book.snapshot().claims[0].default_ticks, 2)
        book.remit(stamp(2, 2), 'b', 'a', 1)
        recovery = book.service(stamp(3, 2), credit.credit_id)
        self.assertEqual((recovery.paid_ticks, recovery.unpaid_ticks), (1, 1))
        discharged = book.write_off(stamp(4, 2), credit.credit_id, 1)
        a, b = book.snapshot().regions
        self.assertEqual((a.current_account_ticks, b.current_account_ticks), (-4, 4))
        self.assertEqual((a.net_remittances_ticks, a.writeoff_adjustment_ticks, b.writeoff_adjustment_ticks), (1, 1, -1))
        self.assertEqual((discharged.paid_ticks, discharged.written_off_ticks,
                          a.financial_position_ticks, b.financial_position_ticks), (0, 1, 0, 12))
        [claim] = book.snapshot().claims
        self.assertEqual((claim.asset_ticks, claim.liability_ticks, claim.default_ticks), (0, 0, 0))

    def test_simultaneous_escrows_interrupt_and_dated_delivery(self):
        book = TradeBook(CASH, (Region('a', 6), Region('b', 0, (Amount(6, GOOD),)), Region('c', 5)))
        first = Order('first', 'b', 'a', GOOD, 5, 1, stamp(5))
        second = Order('second', 'b', 'c', GOOD, 3, 1, stamp(6))
        book.dispatch(stamp(1), first)
        order = book.dispatch(stamp(2), second)
        self.assertEqual((order.quantity, order.unfilled_quantity, order.reason), (1, 2, 'inventory'))
        before = book.snapshot(), book.journal, book.settlement_journal
        with self.assertRaisesRegex(LedgerError, 'before its route'):
            book.deliver(stamp(3), first.shipment_id)
        with self.assertRaisesRegex(LedgerError, 'duplicate shipping'):
            book.dispatch(stamp(3), first)
        with self.assertRaisesRegex(LedgerError, 'two named'):
            book.dispatch(stamp(3), replace(first, shipment_id='external', exporter='absent'))
        self.assertEqual((book.snapshot(), book.journal, book.settlement_journal), before)
        remittance = book.remit(stamp(3), 'a', 'c', 6)
        self.assertEqual((remittance.paid_ticks, remittance.unpaid_ticks), (1, 5))
        book.interrupt(stamp(4), first.shipment_id)
        a, b, c = book.snapshot().regions
        self.assertEqual((a.cash_ticks, b.goods, b.transit_goods, c.escrow_ticks),
                         (5, (Amount(5, GOOD),), (Amount(1, GOOD),), 1))
        with self.assertRaisesRegex(LedgerError, 'not in transit'):
            book.deliver(stamp(5), first.shipment_id)
        book.deliver(stamp(6), second.shipment_id)
        with self.assertRaisesRegex(LedgerError, 'not in transit'):
            book.deliver(stamp(7), second.shipment_id)
        a, b, c = book.snapshot().regions
        self.assertEqual((a.imports_ticks, b.exports_ticks, c.imports_ticks, c.net_remittances_ticks), (0, 1, 1, 1))
        self.assertEqual((a.cash_ticks, b.cash_ticks, c.cash_ticks, book.snapshot().stock_ticks), (5, 1, 5, 11))

    def test_portfolio_cash_competition_and_separate_identifier_namespaces(self):
        credits = (Credit('trade:2', 'b', 'a', 5, Period(3)),
                   Credit('reserve', 'b', 'a', 4, Period(3)))
        book = TradeBook(CASH, (Region('a', 0), Region('b', 5)), credits)
        first = book.fund(stamp(1), 'trade:2', 4)
        remit = book.remit(stamp(2), 'a', 'b', 1)
        second = book.fund(stamp(3), 'reserve', 4)
        self.assertEqual((first.paid_ticks, remit.paid_ticks, second.paid_ticks, second.unpaid_ticks), (4, 1, 2, 2))
        self.assertEqual(book.snapshot().stock_ticks, 5)
        self.assertEqual({row.credit.credit_id: row.asset_ticks for row in book.snapshot().claims},
                         {'trade:2': 4, 'reserve': 2})
        with self.assertRaisesRegex(LedgerError, 'already been funded'):
            book.fund(stamp(4), 'reserve', 1)

    def test_detects_unmatched_regional_import_without_changing_world_total(self):
        book = TradeBook(CASH, (Region('a', 5), Region('b', 0, (Amount(5, GOOD),))))
        book.dispatch(stamp(1), Order('one', 'b', 'a', GOOD, 3, 1, stamp(2)))
        book.deliver(stamp(2), 'one')
        book._goods['a', GOOD] += 1
        book._goods['b', GOOD] -= 1
        with self.assertRaisesRegex(LedgerError, 'regional shipment inventory'):
            book.snapshot()
        book._goods['a', GOOD] -= 1
        book._goods['b', GOOD] += 1
        book._shipments['one'] = replace(book._shipments['one'], quantity=2)
        with self.assertRaisesRegex(LedgerError, 'invoice'):
            book.snapshot()

    def test_actual_f04_geography_and_identical_split(self):
        left = run_country()
        right = run_country()
        actors = {row.owner for row in left.quarters[0].money.locations}
        combined = {actor: 'union' for actor in actors}
        split = {1: 'east', 2: 'west', 3: 'east', 4: 'east', 5: 'west', 6: 'east', 7: 'west'}
        partitions = partition_country(left, split)
        self.assertEqual(reaggregate(partitions), reaggregate(partition_country(left, combined)))
        east, west = partitions[:2]
        self.assertEqual((east.totals.person_quarters, west.totals.person_quarters), (2, 2))
        self.assertEqual((east.totals.working_credit_liabilities, west.totals.working_credit_assets), (340, 340))
        self.assertEqual((east.totals.public_bond_liabilities, west.totals.public_bond_assets), (200, 200))
        self.assertEqual((east.totals.real_value_added, west.totals.real_value_added), (940, 0))

        identical = (partition_country(left, {actor: 'east' for actor in actors})
                     + partition_country(right, {actor: 'west' for actor in actors}))
        unsplit = partition_country(left, combined) + partition_country(right, combined)
        self.assertEqual(reaggregate(identical), reaggregate(unsplit))
        self.assertEqual(reaggregate(identical)[0][1].base_ticks, 6680)
        self.assertEqual(reaggregate(identical)[0][1].person_quarters, 8)

        first, *rest = left.quarters
        tampered = replace(first, credit=replace(first.credit, outstanding_ticks=341))
        with self.assertRaisesRegex(LedgerError, 'regional totals do not reaggregate'):
            partition_country(replace(left, quarters=(tampered, *rest)), split)
        swapped = tuple(replace(location, owner={1: 3, 3: 1}.get(location.owner, location.owner))
                        for location in first.money.locations)
        tampered = replace(first, money=replace(first.money, locations=swapped))
        with self.assertRaisesRegex(LedgerError, 'wallet ownership'):
            partition_country(replace(left, quarters=(tampered, *rest)), split)
        with self.assertRaisesRegex(LedgerError, 'each F04 actor'):
            partition_country(left, split | {99: 'elsewhere'})

    def test_empty_union_without_balancing_sector(self):
        book = TradeBook(CASH, ())
        self.assertEqual((book.snapshot().regions, book.snapshot().stock_ticks, book.settlement_journal), ((), 0, ()))


if __name__ == '__main__':
    unittest.main()
