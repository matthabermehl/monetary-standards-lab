import json
import os
import unittest
from pathlib import Path

from studies.fit.execution import closing as c


def report(org, year, q, used, ytd, day):
    return dict(year=year, vote=5, quarter=q, used=used, ytd=ytd, reference=100,
                modified=day, source=f'q{org}_{year}{q}')


class Closing(unittest.TestCase):
    def test_origin_and_scale(self):
        q2 = report(1, 2024, 2, 15, 40, '2024-11-29')
        past = [report(org, 2023, 2, 30, 50, '2023-11-27') for org in (1, 2)]
        past += [report(1, 2023, 3, 10, 60, '2024-02-28'),
                 report(2, 2023, 3, 30, 80, '2024-02-28')]
        later = report(1, 2024, 3, 40, 80, '2025-02-24')
        origin = c.forecasts(past + [q2, later])[2024, 1, 5]
        self.assertEqual(origin['predictions'], dict(repeat=15000, pace=20000,
                          even=30000, own=48000, peers=24000, last=48000))
        for date in (None, '2024-09-10', '2024-12-31', '2025-01-01'):
            self.assertNotIn((2024, 1, 5), c.forecasts(past + [dict(q2, modified=date)]))
        past[2]['modified'] = '2025-01-01'
        self.assertNotIn('own', c.forecasts(past + [q2])[2024, 1, 5]['predictions'])

    def test_reject_different_september_report(self):
        q2 = report(1, 2024, 2, 15, 40, '2024-11-29')
        panel = dict(year=2024, org=1, vote=5, annual=90000,
                     reports=[{}, dict(q2, ytd=42), dict(ytd=70, source='q1_20243')])
        with self.assertRaisesRegex(ValueError, "September report"):
            c.analyse(dict(quarterly=[q2], panel=[panel]))

    def test_vintage_control(self):
        reports = [report(1, 2022, q, 10, q*10, day) for q, day in
                   enumerate(('2022-08-10', '2022-11-10', '2023-02-10'), 1)]
        own = dict(year=2022, org=1, vote=5, reports=reports, quarters=[10000]*4, shares=[.25]*4)
        peers = dict(own, org=2, quarters=[10000]*3+[30000])
        recent = dict(own, year=2023, quarters=[90000]*4)
        key = (2024, 1, 5)
        result = c.legacy([own, peers, recent], key)
        self.assertEqual(result['utilization'], .125)
        self.assertEqual(result['peer_utilization'], .375)
        self.assertEqual(result['repeat_q4'], 10000)
        reports[0]['modified'] = '2025-01-01'
        self.assertFalse(c.legacy([own, peers], key))

    @unittest.skipUnless(os.getenv('PROFILE_ARCHIVE'), 'requires federal report archive')
    def test_real(self):
        data = json.loads((Path(os.environ['PROFILE_ARCHIVE'])/'profiles.json').read_text())
        result = c.analyse(data)
        dnd = next(r for r in result['rows'] if r['key'] == [2025, 133, 5])
        self.assertEqual(dnd['actual'], 5846102073)
        self.assertEqual(dnd['predictions']['even'], (11707647-1637269-2869760)*500)
        for row in result['rows']:
            for h in row['history']:
                self.assertLess(h['year'], row['key'][0])
