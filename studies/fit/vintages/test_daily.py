"""Synthetic layouts and adversarial source/chronology checks."""
from datetime import date
from decimal import Decimal
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from studies.fit.vintages.daily import (
    HERE, html_content_hash, observations_for, parse_html, parse_pdf, quarter_label, release, source_bytes,
    with_first_dates,
)

URL = "https://www150.statcan.gc.ca/n1/daily-quotidien/191129/t002a-eng.htm"
PDF_URL = "https://www150.statcan.gc.ca/n1/daily-quotidien/970602/dq970602-eng.pdf"
SYNTHETIC_HTML = """
<table>
<caption>Real gross domestic product by expenditure account, quarterly change —
 Seasonally adjusted at annual rates, chained (2012) dollars</caption>
<tr><th>Account</th><th>First quarter 2019</th><th>Second quarter 2019</th>
<th>Third quarter 2019</th><th>Second quarter 2019</th><th>Third quarter 2019</th></tr>
<tr><th></th><th colspan="3">quarter-to-quarter % change</th><th colspan="2">millions of dollars</th></tr>
<tr><th>Non-profit institutions serving households' final consumption expenditure</th>
<td>9</td><td>9</td><td>9</td><td>10</td><td>11</td></tr>
<tr><th>Household final consumption expenditure</th><td>0.0</td>
<td>-0.8</td><td>1.0</td><td>400,000</td><td>404,000</td></tr>
<tr><th>Gross domestic product at market prices<sup>1</sup></th>
<td>..</td><td>0.2</td><td>2.0</td><td>500,000</td><td>510,000</td></tr>
</table>
"""
SYNTHETIC_PDF_TEXT = """
The Daily, Monday, June 2, 1997

Gross domestic product, expenditure-based
                       1995    1996     Fourth     First     Fourth
                                       quarter   quarter    quarter
                                          1996      1997       1996
                                                                 to
                                                              first
                                                            quarter
                                                               1997
                               seasonally adjusted at annual rates
                                                   % change at quar-
                                                                terly rates
                               $ millions at current prices
Personal expenditure on consumer goods and services    99   99   800   880   10.0
Gross domestic product at market prices                99   99   800   880   10.0
                               $ millions at 1986 prices
Personal expenditure on consumer goods and
  services                                             98   98   800   808   1.0
Gross domestic product at market prices                98   98   800   784  -2.0
"""
KEY_INDICATORS_PDF = """
The Daily, Monday, March 2, 2009
Canadian economic accounts key indicators
    Second    Third     Fourth    2007    2008
   quarter  quarter    quarter
      2008     2008       2008
    seasonally adjusted at annual rates
    millions of chained (2002) dollars
Personal expenditure on consumer goods and
   services    500   495   490     500     495
               0.3  -1.0  -1.0     9.9     9.8
Gross domestic product at market prices    1000  1010  1030  1000  1010
                                            -0.1   1.0   2.0   9.7   9.6
1. The first line is the series itself expressed in millions of dollars,
   seasonally adjusted at annual rates. The second line is the
   quarter-to-quarter percentage change at quarterly rates.
"""
COMPACT_PDF_TEXT = """
The Daily, Friday, August 30, 2002
Canadian economic accounts key indicators
    Second     Second    Second     Third    Fourth     First
   quarter    quarter   quarter   quarter   quarter   quarter
      2001       2002        to        to      2001        to
                          third    fourth        to    second
                        quarter   quarter     first   quarter
                           2001      2001   quarter      2002
                                               2002
    Seasonally adjusted at annual rates
    $ millions at current prices    % change at quarterly rates
    $ millions chained 1997
Personal expenditure               400  440  2.0  1.0  -1.0  0.2
Gross domestic product at market prices    700  680  1.0  1.5  -0.3  0.1
"""

def item(q, day, url):
    return release({"quarter": q, "release_date": day, "source_url": url, "sha256": "0" * 64})


class DailyVintagesTest(unittest.TestCase):
    def test_html_distinguishes_printed_percent_and_volume_ratio(self):
        info = item("2019Q3", "2019-11-29", URL)
        rows = observations_for(info, parse_html(SYNTHETIC_HTML, info))
        keyed = {(r.measure, r.observed_period): r for r in rows}
        hfc = keyed["real_household_consumption_growth_qoq", "2019Q3"]
        gdp = keyed["real_gdp_growth_qoq", "2019Q2"]
        self.assertEqual(hfc.value, Decimal("0.01"))
        self.assertEqual(hfc.available_at, date(2019, 11, 29))
        self.assertEqual(hfc.transform_id, "same_release_volume_ratio")
        self.assertEqual(gdp.value, Decimal("0.002"))
        self.assertEqual(gdp.transform_id, "published_quarter_percent")
        self.assertIsNone(keyed["real_gdp_growth_qoq", "2019Q1"].value)
        self.assertEqual(keyed["real_household_consumption_growth_qoq", "2019Q1"].value, 0)
        self.assertEqual(len(rows), 6)

    def test_html_rejects_annualized_percent_and_transposed_values(self):
        info = item("2019Q3", "2019-11-29", URL)
        wrong_frequency = SYNTHETIC_HTML.replace("quarter-to-quarter % change", "annualized % change")
        with self.assertRaises(ValueError):
            parse_html(wrong_frequency, info)
        inconsistent = SYNTHETIC_HTML.replace("404,000", "444,000")
        with self.assertRaises(ValueError):
            observations_for(info, parse_html(inconsistent, info))
        with self.assertRaises(ValueError):
            parse_html(SYNTHETIC_HTML.replace("2019", "2020"), info)

    def test_legacy_pdf_ignores_nominal_rows_and_does_not_relabel_population(self):
        info = item("1997Q1", "1997-06-02", PDF_URL)
        rows = observations_for(info, parse_pdf(SYNTHETIC_PDF_TEXT, info))
        self.assertEqual({r.measure: r.value for r in rows}, {
            "real_gdp_growth_qoq": Decimal("-0.02"),
            "real_personal_expenditure_growth_qoq": Decimal("0.01"),
        })
        self.assertEqual({r.volume_basis for r in rows}, {"constant_1986"})
        self.assertEqual({r.published_qoq_percent for r in rows}, {Decimal("-2.0"), Decimal("1.0")})
        self.assertTrue(all(r.permitted_role == "train" for r in rows))

    def test_cannot_infer_a_first_release_from_a_revision(self):
        info = item("2019Q3", "2019-11-29", URL)
        rows = with_first_dates(observations_for(info, parse_html(SYNTHETIC_HTML, info)))
        self.assertEqual({r.first_release_date for r in rows if r.observed_period == "2019Q3"},
                         {date(2019, 11, 29)})
        self.assertTrue(all(r.first_release_date is None for r in rows if r.observed_period != "2019Q3"))
        with self.assertRaises(ValueError):
            with_first_dates([*rows, *rows])

    def test_compact_pdf_uses_quarter_growth_not_year_ago_rate(self):
        info = item("2002Q2", "2002-08-30", f"{PDF_URL.split('/970602/')[0]}/020830/dq020830-eng.pdf")
        rows = observations_for(info, parse_pdf(COMPACT_PDF_TEXT, info))
        keyed = {(r.measure, r.observed_period): r for r in rows}
        head = keyed["real_personal_expenditure_growth_qoq", "2002Q2"]
        self.assertEqual(head.value, Decimal("0.002"))
        self.assertEqual(head.transform_id, "published_quarter_percent")
        self.assertEqual(keyed["real_gdp_growth_qoq", "2002Q1"].value, Decimal("-0.003"))
        self.assertEqual(len(rows), 8)

    def test_key_indicators_preserve_earliest_rate_and_exclude_annual_columns(self):
        url = f"{PDF_URL.split('/970602/')[0]}/090302/dq090302-eng.pdf"
        info = item("2008Q4", "2009-03-02", url)
        for wording in ("quarter-to-quarter ", "quarter to quarter ", "period-to-period ", ""):
            with self.subTest(wording=wording):
                pdf = KEY_INDICATORS_PDF.replace("quarter-to-quarter ", wording)
                rows = observations_for(info, parse_pdf(pdf, info))
                keyed = {(r.measure, r.observed_period): r for r in rows}
                early = keyed["real_personal_expenditure_growth_qoq", "2008Q2"]
                self.assertEqual(early.value, Decimal("0.003"))
                self.assertEqual(early.transform_id, "published_quarter_percent")
                self.assertEqual(keyed["real_gdp_growth_qoq", "2008Q4"].published_qoq_percent, Decimal("2.0"))
                self.assertEqual(len(rows), 6)

    def test_cache_needs_recorded_bytes(self):
        raw = SYNTHETIC_HTML.encode()
        info = release({
            "quarter": "2019Q3", "release_date": "2019-11-29", "source_url": URL,
            "sha256": hashlib.sha256(raw).hexdigest(),
        })
        with TemporaryDirectory() as directory:
            cache = Path(directory)
            path = cache / info.cache_name
            path.parent.mkdir()
            path.write_bytes(raw)
            self.assertEqual(source_bytes(info, cache, fetch=False)[1], raw)
            path.write_bytes(raw + b"<p>changed archive</p>")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                source_bytes(info, cache, fetch=False)

    def test_only_request_specific_footer_may_change(self):
        raw = SYNTHETIC_HTML.encode() + b'<script>window.__CF$cv$params={t:"a"};</script></body>\r\n</html>\r\n'
        refreshed = raw.replace(b't:"a"', b't:"b"')
        info = release({
            "quarter": "2019Q3", "release_date": "2019-11-29", "source_url": URL,
            "sha256": hashlib.sha256(raw).hexdigest(), "html_content_sha256": html_content_hash(raw),
        })
        with TemporaryDirectory() as directory:
            cache = Path(directory)
            path = cache / info.cache_name
            path.parent.mkdir()
            path.write_bytes(refreshed)
            self.assertEqual(source_bytes(info, cache, fetch=False)[2], hashlib.sha256(refreshed).hexdigest())
            path.write_bytes(refreshed.replace(b"404,000", b"404,001"))
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                source_bytes(info, cache, fetch=False)
            path.write_bytes(refreshed.replace(b"</body>", b"<a>changed</a><script>extra</script></body>"))
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                source_bytes(info, cache, fetch=False)

    def test_inventory_covers_each_eligible_first_issue_exactly_once(self):
        entries = json.loads((HERE / "releases.json").read_text(encoding="utf-8"))["releases"]
        expected = [f"{y}Q{q}" for y in range(1997, 2020) for q in range(1, 5)][:-1]
        self.assertEqual([quarter_label(release(entry).quarter) for entry in entries], expected)

    def test_release_boundary_validated_before_opening_cache(self):
        for q, day, url in (
            ("2019Q4", "2020-02-28", URL),
            ("2019Q3", "2019-06-01", URL),
            ("2019Q3", "2019-11-29", URL.replace("191129", "190531")),
            ("2019Q3", "2019-11-29", URL.replace("www150.statcan.gc.ca", "example.org")),
        ):
            with self.subTest(q=q, day=day, url=url):
                with self.assertRaises(ValueError):
                    item(q, day, url)


if __name__ == "__main__":
    unittest.main()
