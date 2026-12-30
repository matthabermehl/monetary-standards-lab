"""Synthetic checks; no published observation values are packaged."""
import json
from pathlib import Path
import tempfile
import unittest

from studies.fit.adaptive import insolvency


def fixture():
    tables = []
    for start, end in ((1998, 1999), (2000, 2009), (2010, 2019), (2020, 2025)):
        years = list(range(start, end + 1))
        header = '<tr><th>Province or region</th><th>Rate</th>' + ''.join(
            f'<th>{year}</th>' for year in years) + '</tr>'
        rows = []
        for index, (name, value) in enumerate((('Insolvency', '3.0'),
                                               ('Bankruptcy', '2.0'), ('Proposal', '1.0'))):
            region = '<th rowspan="3">Canada</th>' if index == 0 else ''
            rows.append('<tr>' + region + f'<td>{name}</td>' +
                        ''.join(f'<td>{value}</td>' for _ in years) + '</tr>')
        tables.append('<table><caption>Annual Business Insolvency Rates by Province '
                      f'and Economic Region—{start}–{end}</caption><thead>{header}</thead>'
                      '<tbody>' + ''.join(rows) + '</tbody></table>')
    return ''.join(tables)


class InsolvencyTests(unittest.TestCase):
    def test_slice_keeps_only_allowed_periods_and_population(self):
        data = insolvency.extract(fixture())
        self.assertEqual(set(data), {str(y) for y in range(1998, 2019)})
        self.assertEqual(data['1998']['insolvency_per_1000'], '3.0')

    def test_round_trip_and_tamper(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root) / 'cache'
            insolvency.save(folder, fixture().encode(), '2026-12-26T00:00:00+00:00')
            result = insolvency.load(folder)
            self.assertEqual(len(result['training']), 16)
            self.assertEqual(len(result['comparison']), 5)
            self.assertEqual(result['annual']['2018']['proposal_per_1000'], 1.0)
            json.dumps(result, allow_nan=False)
            path = folder / 'source-slice.json'
            path.write_bytes(path.read_bytes() + b' ')
            with self.assertRaisesRegex(ValueError, 'fingerprint'):
                insolvency.load(folder)

    def test_deliberate_consumer_relabel_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'coverage'):
            insolvency.extract(fixture().replace('Business Insolvency', 'Consumer Insolvency'))

    def test_deliberate_component_discrepancy_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'reconcile'):
            insolvency.extract(fixture().replace('<td>3.0</td>', '<td>9.0</td>'))

    def test_duplicated_historical_table_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            insolvency.extract(fixture() + fixture())

    def test_incomplete_training_period_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'coverage'):
            insolvency.extract(fixture().replace('<th>1998</th>', '<th>1997</th>'))

    def test_independent_rounding_is_permitted(self):
        data = insolvency.extract(fixture().replace('<td>3.0</td>', '<td>3.1</td>'))
        self.assertEqual(data['2000']['insolvency_per_1000'], '3.1')


if __name__ == '__main__':
    unittest.main()
