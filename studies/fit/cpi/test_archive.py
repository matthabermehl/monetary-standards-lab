from datetime import date
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from studies.fit.cpi import archive


class ArchiveTest(unittest.TestCase):
    def test_quarter_requires_all_months(self):
        months = {
            "2016-01": archive.Month(1010, date(2016, 2, 19)),
            "2016-02": archive.Month(985, date(2016, 3, 18)),
            "2016-03": archive.Month(1043, date(2016, 4, 22)),
            "2016-04": archive.Month(1202, date(2016, 5, 20)),
            "2016-05": archive.Month(1201, date(2016, 6, 17)),
        }
        self.assertEqual(archive.quarter_means(months), {
            "2016-Q1": archive.Quarter(Fraction(3038, 30), date(2016, 4, 22)),
        })

    def test_daily_checks_units_dates_and_all_items(self):
        html = f'''
        <a href="dq160219a-eng.htm">Back to main article</a>
        <table>
        <caption>{archive.DAILY_CAPTION}</caption>
        <tr><th></th><th>Relative importance</th><th>January<br/>2015</th>
            <th>December<br/>2015</th><th>January<br/>2016</th><th>Test</th></tr>
        <tr><th></th><td>%</td><td>(2002=100)</td><td>(2002=100)</td>
            <td>(2002=100)</td><td>% change</td></tr>
        <tr><th>All-items</th><td>100.00</td><td>101.7</td><td>105.5</td><td>105.4</td><td>-0.1</td></tr>
        <tr><th>All-items (1992=100)</th><td>100.00</td><td>98.0</td><td>98.1</td><td>98.2</td><td>0.1</td></tr>
        </table>
        '''
        period, day = "2016-01", date(2016, 2, 19)
        self.assertEqual(archive.daily_months(html, period, day), {
            "2015-01": 1017, "2015-12": 1055, "2016-01": 1054,
        })
        with self.assertRaisesRegex(ValueError, "column|dates"):
            archive.daily_months(html, "2016-02", day)
        with self.assertRaisesRegex(ValueError, "units"):
            archive.daily_months(html.replace("2002", "1992"), period, day)
        with self.assertRaisesRegex(ValueError, "dated release"):
            archive.daily_months(html, period, date(2016, 2, 20))
        with self.assertRaisesRegex(ValueError, "all-items row"):
            archive.daily_months(html.replace("All-items</th>", "All-items excluding food</th>"), period, day)

    def test_replay_rejects_substituted_snapshot_and_repo_directory(self):
        with TemporaryDirectory() as cache:
            (Path(cache) / archive.SNAPSHOT_FILE).write_bytes(b"wrong or newer archive")
            with self.assertRaisesRegex(ValueError, "checksum"):
                archive.training_levels(cache)
        with self.assertRaisesRegex(ValueError, "outside the repository"):
            archive.training_levels(archive.REPO)

    def test_cdn_email_and_footer_are_excluded_from_html_hash(self):
        def html(token, cell):
            return (f'<td>{cell}</td><a href="/cdn-cgi/l/email-protection#{token}">'
                    f'<span data-cfemail="{token}">email</span></a>\n'
                    f'<script>window.__CF$cv$params={token}</script></body>\n</html>\n').encode()

        expected = archive.content_hash(html("aa11", "101.0"), "table.html")
        self.assertEqual(expected, archive.content_hash(html("bb22", "101.0"), "table.html"))
        self.assertNotEqual(expected, archive.content_hash(html("bb22", "102.0"), "table.html"))
