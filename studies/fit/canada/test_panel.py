"""Synthetic perturbations of the information boundary."""
import unittest
from decimal import Decimal as D

from .panel import SERIES, observations, growth, reconcile, quarter


def point(period, value):
    return dict(refPer=period, value=value, statusCode=0, symbolCode=0,
                securityLevelCode=0, frequencyCode=9, scalarFactorCode=6,
                decimals=0, releaseTime="2026-01-01T08:30")


class CanadianPanelTests(unittest.TestCase):
    def test_date_members_and_growth(self):
        self.assertEqual(quarter("2014-07-01"), "2014-Q3")
        self.assertEqual(growth("C", "2014-11-28", {
            "1997-01-01": D(200), "1997-04-01": D(210), "1997-10-01": D(231)
        }), [("C", "1997-Q2", "2014-11-28", D(5))])

    def test_strict_slice(self):
        spec = SERIES["C9"]
        a = point("1997-01-01", 200)
        b = point("1997-04-01", 210)
        keys = [a["refPer"], b["refPer"]]
        self.assertEqual(observations(spec, [b, a], keys)[keys[0]], 200)
        for rows in ([a, a], [a], [a, b, point("2022-01-01", 220)],
                     [a, b | {"statusCode": 2}], [a, b | {"value": 0}],
                     [a, b | {"scalarFactorCode": 0}], [a, b | {"symbolCode": 6}]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                observations(spec, rows, keys)

    def test_ratio_of_totals(self):
        amounts = dict(income=10000, service=1500, principal=1000, interest=500,
                       mortgage=950, mprincipal=600, minterest=350, dsr=15, mdsr=D("9.5"))
        self.assertEqual(reconcile(amounts), (D(0), D(0)))
        for key in amounts:
            with self.subTest(key=key), self.assertRaises(ValueError):
                reconcile(amounts | {key: amounts[key] + 50})

    def test_dated_training_ignores_later_revisions(self):
        from .panel import periods, training
        rows = [(key, quarter(p), "2014-11-28", D("0.25")) for p in periods(count=71)[1:] for key in "CY"]
        late = ("C", "2014-Q3", "2015-03-03", D(99))
        self.assertEqual(training([late] + rows)["C"], (.25,) * 70)
        for case in (rows[1:], rows + rows[:1]):
            with self.assertRaises(ValueError):
                training(case)

    def test_reference_month_and_published_precision(self):
        spec = SERIES["C9"]
        row = point("1997-01-01", 123)
        self.assertEqual(observations(spec, [row | {"refPerRaw": "1997-03-01"}], ["1997-01-01"]),
                         {"1997-01-01": 123})
        for patch in ({"refPerRaw": "1997-04-01"}, {"decimals": 2}, {"value": D("123.45")}):
            with self.assertRaises(ValueError):
                observations(spec, [row | patch], ["1997-01-01"])

    def test_first_growth_never_uses_the_last_quarter(self):
        from .panel import periods, revised_table
        amounts = dict(income=10000, service=1500, principal=1000, interest=500,
                       mortgage=950, mprincipal=600, minterest=350, dsr=15, mdsr=D("9.5"))
        history = {k: dict.fromkeys(periods(), D(v)) for k, v in amounts.items()}
        for key in ("gdp_real", "consumption"):
            history[key] = dict.fromkeys(periods(), D(250))
            history[key]["1997-04-01"] = D(275)
            history[key]["2019-10-01"] = D(1000)
        for key in ("cpi", "unemployment"):
            history[key] = dict.fromkeys(periods(6), D(100))
        table = revised_table(history)
        for key in ("gdp_real_growth_pct", "consumption_growth_pct"):
            self.assertIsNone(table[0][key])
            self.assertEqual(table[1][key], 10)
        self.assertIsNone(table[3]["cpi_yoy_pct"])
        self.assertEqual(table[4]["cpi_yoy_pct"], 0)
