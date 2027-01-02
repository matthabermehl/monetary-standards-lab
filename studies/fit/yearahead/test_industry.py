"""Synthetic releases, including a base change, revisions and a delayed issue."""
from unittest import TestCase

from . import industry as i


class IndustryTest(TestCase):
    def test_same_release_growth_and_sales_weighted_balance(self):
        # A change of real-dollar basis in February must not reweight growth.
        reports = [
            dict(month=m, released=d, real=now, real_year_ago=old, sales=s, orders=o)
            for m, d, now, old, s, o in (
                ("2014-11", "2015-01-15", 110, 100, 100, 150),
                ("2014-12", "2015-02-15", 900, 1000, 200, 180),
                ("2015-01", "2015-03-31", 500, 500, 300, 330),
                ("2015-02", "2015-04-01", 999, 10, 100, 90),
            )]
        row = i.signals(reports, "2015Q1")
        self.assertAlmostEqual(row["factory_sales"], 0)
        self.assertAlmostEqual(row["order_balance"], 10)
        reports[2]["released"] = "2015-04-01"
        self.assertEqual(i.signals(reports, "2015Q1"), {})

    def test_direction_of_trade_and_prior_year_column(self):
        def row(label, old, prior, new, rate):
            cells = "".join(f"<td>{v}</td>" for v in (old, prior, new, 0, rate))
            return f"<tr><th>{label}</th>{cells}</tr>"
        machinery = "Industrial machinery, equipment and parts"
        doc = """<a href="dq150306a-eng.htm">Article</a>
        <caption>Merchandise trade: North American Product Classification System
        – Seasonally adjusted, current dollars</caption>
        <tr><th></th><th>January 2014</th><th>December 2014</th><th>January 2015</th></tr>
        <tr><th>millions of dollars</th></tr>"""
        doc += row("Total exports", 500, 500, 500, 0)
        doc += row("Energy products", 100, 200, 120, 20) + row(machinery, 100, 50, 70, -30)
        doc += row("Total imports", 500, 500, 500, 0)
        doc += row("Energy products", 100, 10, 50, -50) + row(machinery, 200, 400, 180, -10)
        entry = i.parse("trade", "2015-01", "2015-03-06", doc)
        self.assertEqual((entry["energy"], entry["equipment"]), (120, 180))
        self.assertEqual((entry["energy_year_ago"], entry["equipment_year_ago"]), (100, 200))
        for bad in ("2015-02", "2016-01"):
            with self.assertRaises(ValueError):
                i.parse("trade", bad, "2015-03-06", doc)
        with self.assertRaises(ValueError):
            i.parse("trade", "2015-01", "2015-03-06", doc.replace("January 2014", "January 2013"))

    def test_different_release_dates_and_no_carry(self):
        reports = [dict(month=m, released=d, energy=70, energy_year_ago=100,
                        equipment=44, equipment_year_ago=40)
                   for m, d in (("2018-11", "2019-01-08"), ("2018-12", "2019-03-06"),
                                ("2019-01", "2019-03-27"))]
        row = i.signals(reports, "2019Q1")
        self.assertAlmostEqual(row["energy_exports"], -30)
        self.assertAlmostEqual(row["machinery_imports"], 10)
        self.assertEqual(i.signals(reports, "2019Q2"), {})
        with self.assertRaises(ValueError):
            i.signals(reports * 2, "2019Q1")

    def test_order_change_uses_revised_prior_in_same_report(self):
        doc = """<a href="dq150317a-eng.htm">Article</a>
        <caption>Manufacturing: Principal statistics – Seasonally adjusted</caption>
        <tr><th></th><th>January 2014</th><th>December 2014 r</th><th>January 2015 p</th></tr>
        <tr><th>millions of dollars</th></tr>"""
        for label, old, prior, new in (
            ("Manufacturing sales (current dollars)", 100, 90, 100),
            ("Manufacturing sales (2007 constant dollars)", 100, 80, 90),
            ("New orders", 100, 100, 110),
            ("Unfilled orders", 200, 230, 240),
        ):
            doc += f"<tr><th>{label}</th>"
            doc += "".join(f"<td>{v}</td>" for v in (old, prior, new, 0, new-old if old == 100 else 20))
            doc += "</tr>"
        entry = i.parse("factory", "2015-01", "2015-03-17", doc)
        self.assertEqual(entry["orders"] - entry["sales"], 10)
        self.assertEqual(entry["stock"] - entry["previous_stock"], 10)
        with self.assertRaisesRegex(ValueError, "reconcile"):
            i.parse("factory", "2015-01", "2015-03-17", doc.replace("230", "210"))
        with self.assertRaisesRegex(ValueError, "publication"):
            i.parse("factory", "2015-01", "2015-03-16", doc)

    def test_public_calendar(self):
        for names in i.TABLES.values():
            self.assertEqual(len(set(names)), 57)
            self.assertEqual(names, sorted(names))
            for index, name in enumerate(names):
                published = i.date.fromisoformat("20" + name[:6])
                issue = i.quarter(i.DEVELOPMENT.start + index // 3)
                self.assertLessEqual(published, i.quarter_end(issue))
