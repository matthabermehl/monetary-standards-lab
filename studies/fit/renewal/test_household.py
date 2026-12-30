"""Synthetic WDS captures for the household liquidity adapter."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from evidence.ingest.metadata import coordinate
from studies.fit.renewal import household


class HouseholdCaptureTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.responses = {'cubes': [], 'vectors': [], 'quarterly': [], 'monthly': []}
        amounts = {'total_currency_and_deposits': 800,
                   'canadian_currency_and_deposits': 700,
                   'foreign_currency_and_deposits': 100,
                   'household_final_consumption_expenditure': 200,
                   'chequable_deposits': 120}
        self.cubes = {}
        for key, (pid, vector, ids, labels, frequency) in household.SERIES.items():
            cube = self.cubes.setdefault(pid, {
                'productId': pid, 'frequencyCode': frequency,
                'cubeTitleEn': household.CUBES[pid], 'releaseTime': '2026-01-01T12:00',
                'dimension': [{'dimensionPositionId': i, 'member': []}
                              for i in range(1, len(ids) + 1)],
            })
            for dimension, member_id, label in zip(cube['dimension'], ids, labels, strict=True):
                row = {'memberId': member_id, 'memberNameEn': label}
                if row not in dimension['member']:
                    dimension['member'].append(row)
            identity = {'productId': pid, 'coordinate': coordinate(ids), 'vectorId': vector}
            self.responses['vectors'].append(identity | {
                'frequencyCode': frequency, 'scalarFactorCode': 6, 'memberUomCode': 81,
                'decimals': 0, 'terminated': 0, 'SeriesTitleEn': ';'.join(labels),
            })
            periods = household.QUARTERS if frequency == 9 else household.MONTHS
            points = [{
                'refPer': p, 'refPerRaw': household.quarter_end_month(p) if frequency == 9 else p,
                'releaseTime': '2026-01-01T12:00', 'value': amounts[key],
                'frequencyCode': frequency, 'decimals': 0, 'scalarFactorCode': 6,
                'securityLevelCode': 0, 'symbolCode': 0, 'statusCode': 0,
            } for p in periods]
            if key == 'chequable_deposits':
                points[1]['value'] = 190  # April must not determine Q2 stock.
                points[-1]['value'] = 130
            self.responses['quarterly' if frequency == 9 else 'monthly'].append(
                identity | {'vectorDataPoint': points})
        self.responses['cubes'] = list(self.cubes.values())

    def write(self):
        manifest = {}
        for key, (url, body) in household.REQUESTS.items():
            response = [{'status': 'SUCCESS', 'object': data | {'responseStatusCode': 0}}
                        for data in self.responses[key]]
            raw = json.dumps(response).encode()
            (self.folder / f'{key}.json').write_bytes(raw)
            manifest[key] = {'url': url, 'body': body, 'sha256': sha256(raw).hexdigest(),
                             'retrieved_utc': '2026-01-01T12:00:00+00:00'}
        (self.folder / 'capture.json').write_text(json.dumps(manifest))

    def test_stock_as_quarters_of_spending_and_month_alignment(self):
        self.write()
        report = household.load(self.folder)
        self.assertEqual(report['sample'], {'first': '1997-Q1', 'last': '2013-Q4', 'quarters': 68})
        ratio = 'chequable_deposits_to_quarterly_expenditure'
        self.assertEqual(report['training_summary'][ratio], {'min': 0.6, 'median': 0.6, 'max': 0.65})
        self.assertEqual(report['quarterly']['1997-Q2'][ratio], 0.6)
        self.assertEqual(report['quarterly']['2013-Q4'][ratio], 0.65)
        self.assertEqual(report['quarterly']['1997-Q1']['total_currency_and_deposits_to_quarterly_expenditure'], 4)
        self.assertEqual(len(report['fingerprints']['monthly']), 64)

    def test_observation_validation_even_after_rehash(self):
        sample = self.responses['quarterly'][0]['vectorDataPoint']
        original = deepcopy(sample)
        for changes, message in [
            ({'scalarFactorCode': 3}, 'unit'), ({'frequencyCode': 6}, 'unit'),
            ({'refPer': '2014-01-01'}, 'period'), ({'refPerRaw': '1997-04-01'}, 'period'),
            ({'refPer': '1997-04-01'}, 'period'), ({'statusCode': 1}, 'unit'),
            ({'value': None}, 'amount'), ({'value': -1}, 'amount'),
            ({'value': 0.25}, 'amount'), ({'value': 801}, 'components'),
        ]:
            with self.subTest(changes=changes):
                sample[:] = deepcopy(original)
                sample[0].update(changes)
                if changes == {'refPer': '1997-04-01'}:
                    sample[0]['refPerRaw'] = '1997-06-01'
                self.write()
                with self.assertRaisesRegex(ValueError, message):
                    household.load(self.folder)
        sample[:] = original[:-1]
        self.write()
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            household.load(self.folder)

    def test_rejects_altered_fingerprint_and_wrong_publisher_unit(self):
        self.write()
        path = self.folder / 'monthly.json'
        path.write_bytes(path.read_bytes() + b' ')
        with self.assertRaisesRegex(ValueError, 'fingerprint'):
            household.load(self.folder)
        self.responses['vectors'][-1]['memberUomCode'] = 17
        self.write()
        with self.assertRaisesRegex(ValueError, 'unit'):
            household.load(self.folder)


if __name__ == '__main__':
    unittest.main()
