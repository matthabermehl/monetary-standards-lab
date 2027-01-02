import unittest

from studies.fit.direction.labour import parse_table, predict, score, signal, supplement, verify_hours


class TestLabour(unittest.TestCase):
    def test_reviewed_hours_sign_and_magnitude(self):
        for text, value in [('Total hours worked fell 1.3%', -1.3),
                            ('Total hours worked were little changed (+0.3%)', .3),
                            ('Total actual hours edged down (-0.2%)', -.2),
                            ('Total hours worked rose by 1.3%', 1.3)]:
            verify_hours(text, 'issue', value)
            with self.assertRaises(ValueError):
                verify_hours(text, 'issue', -value)
        with self.assertRaises(ValueError):
            verify_hours('Total hours worked rose 11.3%', 'issue', 1.3)

    def test_alert_includes_exactly_one_third(self):
        rows = [dict(forecast=dict(balance=p, bridge=.2), signal=dict(has_hours=False),
                     contraction=y) for p, y in [(1/3, True), (.5, False), (.33, False)]]
        alerts = score(rows)['alerts']
        self.assertEqual(alerts['balance'], dict(hits=1, false_alarms=1))
        self.assertEqual(alerts['bridge'], dict(hits=0, false_alarms=0))

    def test_table_changes_are_same_issue(self):
        def row(label, *cells):
            return '<tr><th>' + label + '</th>' + ''.join(f'<td>{c}</td>' for c in cells) + '</tr>'

        table = ('<title>Labour force characteristics by age and sex, seasonally adjusted</title>'
                 '<th id="hdt001r1c3">January<br />2015</th>'
                 + row('Employment', '17,851.5', '17,886.9', 28.8, 35.4, 127.6)
                 + row('Unemployment rate', 6.7, 6.6, .2, -.1, .4)
                 + row('Employment', 500, 515, 1, 15, 82))
        self.assertEqual(parse_table(table, '2015-01'),
                         dict(employment=35.4, employed=17886.9, unemployment=6.6,
                              unemployment_change=-.1))
        with self.assertRaises(ValueError):
            parse_table(table, '2015-02')

    def test_exclude_post_release_levels_and_retain_bulletin(self):
        r = dict(period='2026-01', released='2026-02-06', hours=None)
        points = {'2025-12': ('2026-01-26', 200), '2026-01': ('2026-02-06', 201)}
        self.assertEqual(supplement([r.copy()], points)[0]['hours'], .5)
        self.assertEqual(supplement([dict(r, hours=-.1)], points)[0]['hours'], -.1)
        for key in points:
            revised = {**points, key: ('2026-02-07', 199)}
            self.assertIsNone(supplement([r.copy()], revised)[0]['hours'])

    def test_cutoff_and_quarter(self):
        r = dict(period='2025-01', released='2025-02-07', employment=-15,
                 unemployment_change=.1, hours=None)
        series = [r, dict(r, period='2025-02', released='2025-03-07', hours=1.2),
                  dict(r, period='2025-04', released='2025-05-09', hours=-.4)]
        first = signal(dict(target='2025Q1', cutoff='2025-03-06'), series)
        self.assertEqual(first['scores']['balance'], 1)
        self.assertEqual(first['scores']['hours'], 0)
        for day in ('2025-03-07', '2025-05-10'):
            current = signal(dict(target='2025Q1', cutoff=day), series)
            self.assertEqual(current['scores']['balance'], 1/3)

    def test_weighted_errors_only_after_resolution(self):
        row = dict(target='2025Q1', stage=0, cutoff='2025-02-28', estimate=.5,
                   probabilities={'contraction': .5}, n=2)
        past = dict(target='2024Q3', stage=0, estimate=1., actual=0., release='2024-11-30')
        history = [past, dict(past, target='2024Q4', release='2025-02-28', actual=.5),
                   dict(past, target='2024Q2', release='2025-03-01'), dict(past, stage=1)]
        signals = {(q, 0): dict(scores={'balance': b}) for q, b in
                   [('2024Q3', 1), ('2024Q4', -1), ('2025Q1', 1)]}
        self.assertEqual(predict(row, history, signals)['forecast'], dict(bridge=.5, balance=.75))
        with self.assertRaises(ValueError):
            predict(row, history + [past], signals)
