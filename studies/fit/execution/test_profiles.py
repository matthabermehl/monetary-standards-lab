import os
from pathlib import Path
import unittest

from studies.fit.execution import profiles as p


class Profiles(unittest.TestCase):
    def test_reversed_year_and_ytd_order(self):
        html = """<title>Quarter ended December 31, 2024</title>
        <table><caption>Thousands of dollars</caption><tr>
        <th>Vote</th><th>Total available March 31, 2024</th>
        <th>Year to date</th><th>Used during quarter ended December 31, 2023</th>
        <th>Total available March 31, 2025</th>
        <th>Year to date</th><th>Used during quarter ended December 31, 2024</th></tr>
        <tr><th>Vote 5 – Capital expenditures</th><td>65</td><td>40</td><td>18</td>
        <td>90</td><td>51</td><td>20</td></tr></table>"""
        rows = p.extract(html)
        self.assertEqual([(r['year'], r['quarter'], r['used'], r['ytd']) for r in rows],
                         [(2023, 3, 18, 40), (2024, 3, 20, 51)])
        self.assertFalse(p.extract(html.replace('Thousands', 'Millions')))
        self.assertFalse(p.extract(html.replace('Capital', 'Operating and capital')))

    def test_accounting(self):
        sample = [dict(used=v, ytd=y) for v, y in [(4, 4), (11, 15), (21, 36)]]
        self.assertEqual(p.close_year(sample, 50010), [4000, 11000, 21000, 14010])
        sample[1]['used'] = 15
        self.assertRaises(ValueError, p.close_year, sample, 50010)

    def test_future_and_own_exclusion(self):
        a = dict(year=2020, org=1, vote=5, shares=[0, 0, 0, 1])
        b = dict(a, org=2, shares=[0, 1, 0, 0])
        c = dict(b, year=2021, org=1)
        predictions = p.predict([a, b, c], dict(c, year=2022))
        self.assertEqual(predictions['own'], a['shares'])
        self.assertEqual(predictions['peers'], b['shares'])

    def test_publication_dates_and_reporting_break(self):
        old = dict(org=237, vote=5, year=2022, shares=[0, .25, .25, .5],
                   reports=[dict(quarter=3, modified='2023-02-23')])
        self.assertTrue(p.plausible_date(old, 2024))
        self.assertFalse(p.plausible_date(dict(old, reports=[dict(quarter=3, modified='2024-04-01')]), 2024))
        self.assertFalse(p.plausible_date(dict(old, reports=[dict(quarter=3, modified='2022-11-29')]), 2024))
        self.assertFalse(p.predict([old, dict(old, org=133)], dict(old, year=2025)))

    def test_signed_net_adjustments(self):
        rows = [dict(used=15, ytd=15), dict(used=10, ytd=25), dict(used=-1, ytd=24)]
        self.assertEqual(p.close_year(rows, 23000), [15000, 10000, -1000, -1000])

    @unittest.skipUnless(os.getenv('PROFILE_ARCHIVE'), 'requires downloaded federal reports')
    def test_real_reports(self):
        result = p.analyse(Path(os.environ['PROFILE_ARCHIVE']))
        self.assertGreaterEqual(len({r['org'] for r in result['scores'] if r['vote'] == 5}), 5)
        # Independently transcribed from DND QFRs and Public Accounts.
        defence = next(r for r in result['panel'] if (r['year'], r['org'], r['vote']) == (2025, 133, 5))
        self.assertEqual(defence['quarters'], [1637269000, 2869760000, 5193578000, 5846102073])
        for row in result['scores']:
            self.assertTrue(all(y <= row['year'] - 2 for y, _, _ in row['train']))
        for row in result['panel']:
            self.assertEqual(sum(row['quarters']), row['annual'])
            self.assertEqual(row['annual'], row['crosscheck'])
