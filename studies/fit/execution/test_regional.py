import unittest

from .regional import panel, replay, paired_cities, scores


def year(issuer, y, nine, total, released, full=False):
    values = {3: nine, 4: total}
    if full:
        values.update({1: 10, 2: 30})
    return [dict(issuer=issuer, end=f"{y}-12-31", quarter=str(q),
                 amount=str(amount), released=released) for q, amount in values.items()]


class RegionalTest(unittest.TestCase):
    def test_late_release_and_current_bookings(self):
        old = year('Toronto', 2017, 60, 100, '2018-03-01')
        late = year('Toronto', 2018, 40, 120, '2019-10-01')
        for nine in (50, 75):
            target = year('Toronto', 2019, nine, 150, '2020-07-31')
            call = replay(panel(target + late + old))[-1]
            self.assertEqual((call['local'], call['flat'], call['actual']), (40, 25, 150-nine))
            self.assertEqual(call['history'], 1)

    def test_partial_and_complete(self):
        series = sum([year('Toronto', y, 60, 100, f'{y+1}-04-01', True)
                      for y in range(2015, 2018)], [])
        calls = replay(panel(series))
        vector = [x for x in calls if x['window'] == 'year']
        self.assertEqual([x['local'] for x in vector], [10, 20, 30, 40])
        self.assertEqual(len([x for x in calls if x['window'] == 'Q4']), 2)
        self.assertEqual(len([x for x in calls if x['window'] == 'H2']), 2)

    def test_transfer_excludes_self_and_net(self):
        rows = (year('Toronto', 2016, 60, 100, '2017-05-01') +
                year('Vancouver', 2016, 70, 100, '2017-05-01') +
                year('Toronto', 2017, 80, 100, '2018-04-01'))
        net = year('QC-net', 2016, 30, 100, '2017-05-01')
        for r in net:
            r['end'] = '2017-03-31'
        self.assertEqual(replay(panel(rows+net))[0]['other'], 30)

    def test_sum_only_on_common_dates(self):
        rows = (year('Toronto', 2016, 60, 100, '2017-05-01') +
                year('Vancouver', 2016, 40, 200, '2017-05-01') +
                year('Toronto', 2017, 80, 100, '2018-04-01') +
                year('Vancouver', 2017, 70, 200, '2018-04-01') +
                year('Toronto', 2018, 90, 100, '2019-07-01'))
        calls = replay(panel(rows))
        combined, = paired_cities(calls)
        self.assertEqual((combined['local'], combined['actual']), (200, 150))
        flat, = [r for r in scores(calls)
                 if r['issuer'] == 'two cities' and r['method'] == 'flat']
        self.assertEqual(flat['pct_annual'], 25)

    def test_invalid_records(self):
        rows = year('Toronto', 2018, 60, 100, '2019-05-01')
        for bad in (rows+rows, rows[:1], [dict(rows[0], released='2018-06-30'),rows[1]],
                    [dict(rows[0], amount='NaN'), rows[1]]):
            with self.assertRaises(ValueError):
                panel(bad)
