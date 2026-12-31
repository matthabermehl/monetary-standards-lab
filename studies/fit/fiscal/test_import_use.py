"""Check exact partition, dated source coverage and the ordinary trade entrypoint."""

import csv
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from studies.fit.public import trade

from . import import_use


def chart():
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(("Title",))
    writer.writerow(("", "Intermediate goods", "Consumption goods", "Capital goods", "Passenger motor cars"))
    for year in import_use.YEARS:
        writer.writerow((year, 40, 25, 20, 10))
    return buffer.getvalue()


def national():
    return [
        dict(status="SUCCESS", object=dict(
            responseStatusCode=0, productId=36100104, vectorId=vector,
            coordinate=f"1.2.1.{member}.0.0.0.0.0.0",
            vectorDataPoint=[
                dict(refPer=date, value=amount, frequencyCode=9, scalarFactorCode=6, statusCode=0,
                     securityLevelCode=0) for date in sorted(import_use.DATES)
            ],
        ))
        for vector, member, amount in zip(import_use.VECTORS, (26, 27, 28), (100, 80, 20), strict=True)
    ]


class ImportUseTest(TestCase):
    def test_cash_conserves_for_reference_and_all_household(self):
        self.assertEqual(tuple(import_use.allocate(10000).values()), (1565, 1509, 4300, 2626))
        # With one tick, the largest remainder goes to intermediate imports.
        self.assertEqual(tuple(import_use.allocate(1).values()), (0, 0, 1, 0))
        for amount in (0, 99, 3 * 10**15 + 199):
            self.assertEqual(sum(import_use.allocate(amount).values()), amount)
            self.assertEqual(tuple(import_use.allocate(amount, all_household=True).values()), (amount, 0, 0, 0))
        for invalid in (-1, True, 1.5):
            with self.assertRaises(ValueError):
                import_use.allocate(invalid)

    def test_settled_trade_envelope_is_split_without_reposting(self):
        orders = trade.prepare(trade.Basis(.4, .3, .2, 1.), trade.State(1000, 1.),
                               trade.Signal(), budgets=(500, 500), quote=2, scale=1000, students=0)
        settled = trade.close(orders, orders.exports)
        total = sum(settled.import_cost)
        by_use = import_use.allocate(total)
        self.assertGreater(by_use["equipment"], 0)
        self.assertEqual(settled.state.cash, 1000 + sum(by_use.values()) - settled.export_receipts)

    def test_archived_estimation_keeps_services_residual_and_ignores_later_chart_rows(self):
        with TemporaryDirectory() as name:
            root = Path(name)
            (root / "bec-shares.csv").write_text(chart() + "2014,poisoned,ignore,this,row\n")
            nominal = root / "imports-nominal.json"
            payload = national()
            nominal.write_text(json.dumps(payload))
            # 80% goods. 25% of goods for consumption, 20% for capital and
            # 40% for intermediate use. Services, cars and other goods remain.
            self.assertEqual(import_use.estimate(root), (2000, 1600, 3200, 3200))
            payload[2]["object"]["vectorDataPoint"][0]["value"] += 1
            nominal.write_text(json.dumps(payload))
            with self.assertRaisesRegex(ValueError, "goods and services identity"):
                import_use.estimate(root)
            payload = national()
            payload[0]["object"]["vectorDataPoint"][0]["refPer"] = "2014-01-01"
            nominal.write_text(json.dumps(payload))
            with self.assertRaisesRegex(ValueError, "national imports observation"):
                import_use.estimate(root)
