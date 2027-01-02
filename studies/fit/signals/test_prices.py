"""Synthetic monthly releases and private archive replay."""
from datetime import date
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from studies.fit.cpi import archive
from studies.fit.signals import prices


def table(code, prior_year, previous, current, period):
    year, month = map(int, period.split("-"))
    prev = date.fromordinal(date(year, month, 1).toordinal() - 1)
    return f"""
    <meta name="dcterms.issued" title="W3CDTF" content="20{code[:2]}-{code[2:4]}-{code[4:]}"/>
    <meta name="dcterms.modified" title="W3CDTF" content="20{code[:2]}-{code[2:4]}-{code[4:]}"/>
    <a href="dq{code}a-eng.htm">Main article</a>
    <table>
    <caption>{archive.DAILY_CAPTION}</caption>
    <tr><th></th><th>Relative importance</th><th>{archive.MONTH_NAMES[month-1]} {year-1}</th>
        <th>{archive.MONTH_NAMES[prev.month-1]} {prev.year}</th><th>{archive.MONTH_NAMES[month-1]} {year}</th></tr>
    <tr><th></th><td>%</td><td colspan="3">(2002=100)</td></tr>
    <tr><th>All-items</th><td>100.00</td><td>{prior_year}</td><td>{previous}</td><td>{current}</td></tr>
    </table>""".encode()


class PriceTest(unittest.TestCase):
    def setUp(self):
        cache = TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        self.folder = Path(cache.name)
        base = {f"2018-{m}": archive.Month(1000, date(2019, 1, 1)) for m in (10, 11, 12)}
        base["2019-09"] = archive.Month(1000, date(2019, 10, 16))
        self.enterContext(patch.object(prices, "_base", side_effect=lambda *_: base.copy()))
        self.pages = [
            table("191120", "100.0", "100.0", "102.1", "2019-10"),
            table("191218", "100.0", "102.1", "104.0", "2019-11"),
            table("200122", "100.0", "104.0", "106.0", "2019-12"),
        ]
        self.fetch = self.enterContext(patch.object(prices, "_fetch", side_effect=self.pages))

    def test_bounded_capture_and_offline_replay(self):
        prices.capture(self.folder, "2019-12")
        self.assertEqual(self.fetch.call_count, 3)
        (self.folder / "200122.html").write_bytes(b"changed")
        partial = prices.months(self.folder, "2019-11")
        self.assertNotIn("2019-12", partial)
        self.assertNotIn("2019-Q4", archive.quarter_means(partial))
        with self.assertRaisesRegex(ValueError, "checksum"):
            prices.months(self.folder, "2019-12")
        (self.folder / "200122.html").write_bytes(self.pages[2])
        full = prices.months(self.folder, "2019-12")
        self.assertEqual(archive.quarter_means(full)["2019-Q4"],
                         archive.Quarter(Fraction(3121, 30), date(2020, 1, 22)))
        self.assertEqual(full["2019-10"], archive.Month(1021, date(2019, 11, 20)))
        prices.capture(self.folder, "2019-12")
        self.assertEqual(self.fetch.call_count, 3)

    def test_reject_conflicting_overlap_and_false_issue(self):
        for old, new in ((b"100.0</td>", b"101.0</td>"), (b"2019-11-20", b"2019-11-18"),
                         (b"October 2019", b"September 2019"), (b"2002=100", b"1992=100")):
            self.fetch.side_effect = [self.pages[0].replace(old, new)]
            with self.subTest(original=old), self.assertRaises(ValueError):
                prices.capture(self.folder, "2019-10")
            self.assertFalse((self.folder / "191120.html").exists())

    def test_later_modification_requires_review(self):
        field = b'dcterms.modified" title="W3CDTF" content="2019-11-2'
        page = self.pages[0].replace(field + b"0", field + b"1")
        self.fetch.side_effect = [page]
        with self.assertRaisesRegex(ValueError, "modified after publication"):
            prices.capture(self.folder, "2019-10")

    def test_dated_table_variants(self):
        self.assertTrue(prices._url("200819").endswith("/200819/t001b-eng.htm"))
        page = table("210120", "100.0", "110.0", "120.0", "2020-12")
        history = {}
        prices._add(history, "2020-12", "210120", page.replace(b"All-items", b"All items"))
        self.assertEqual(history["2020-12"].tenths, 1200)

        page = table("260817", "100.0", "110.0", "120.0", "2026-07")
        for field in (b"<th>Relative importance</th>", b"<td>%</td>", b"<td>100.00</td>"):
            page = page.replace(field, b"")
        prices._add(history, "2026-07", "260817", page)
        self.assertEqual(history["2026-07"], archive.Month(1200, date(2026, 8, 17)))
        for old, new in ((b"2002=100", b"2024=100"), (b"July 2025", b"June 2025"),
                         (b"dq260817a", b"dq260817b"), (b"All-items", b"Food")):
            with self.subTest(field=old), self.assertRaises(ValueError):
                prices._add(history, "2026-07", "260817", page.replace(old, new))

    def test_reject_out_of_scope_before_fetch(self):
        for month in ("2019-13", "2026-10", "2020-1", "1996-12"):
            with self.subTest(month=month), self.assertRaises(ValueError):
                prices.capture(self.folder, month)
        self.fetch.assert_not_called()
