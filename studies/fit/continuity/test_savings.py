"""Check synthetic deposit observations and integer household purchase authority."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from evidence.ingest.metadata import coordinate
from studies.fit.continuity import savings
from studies.fit.renewal import household


class SavingsTest(unittest.TestCase):
    def test_floor_maturity_and_after_purchase_dividend(self):
        rule = savings.SavingsRule(.6, 1.05, 4)
        opened = savings.open_savings(161, 100, rule)
        self.assertEqual(opened.due, (14, 14, 14, 14))
        self.assertEqual(opened.locked, 56)
        funds = savings.prepare(161, opened, 10, 2)
        self.assertEqual((funds.liquid, funds.income, funds.released), (127, 8, 14))
        with self.assertRaisesRegex(ValueError, 'purchase authority'):
            savings.close_savings(funds, 128, 20, 100, rule)
        closed = savings.close_savings(funds, 85, 20, 100, rule)
        self.assertEqual(closed.due, (14, 14, 14, 0))
        # 161 + 8 - 85 + 20 = 104, with 42 still restricted.
        next_funds = savings.prepare(104, closed, 0, 0)
        self.assertEqual((next_funds.liquid, next_funds.released), (76, 14))

    def test_restricted_release_cannot_count_as_income_or_relock_itself(self):
        rule = savings.SavingsRule(.5, 0, 4)
        total = 103
        state = savings.open_savings(total, 0, rule)
        self.assertEqual(state.due, (12, 13, 13, 13))
        for due in (12, 13, 13, 13, 0):
            before = state.locked
            funds = savings.prepare(total, state, 0, 0)
            self.assertEqual((funds.liquid, funds.income, funds.released),
                             (total - before + due, 0, due))
            state = savings.close_savings(funds, 0, 0, 0, rule)
        self.assertEqual(state.locked, 0)

    def test_only_new_surplus_enters_the_last_maturity_bucket(self):
        rule = savings.SavingsRule(.5, 1, 4)
        opened = savings.open_savings(30, 100, rule)
        self.assertEqual(opened.locked, 0)
        funds = savings.prepare(30, opened, 110, 5)
        closed = savings.close_savings(funds, 15, 5, 100, rule)
        self.assertEqual(closed.due, (0, 0, 0, 25))
        self.assertEqual(savings.prepare(125, closed, 0, 0).liquid, 100)

    def test_zero_and_overdrawn_tax(self):
        rule = savings.SavingsRule(0, 1, 4)
        opened = savings.open_savings(0, 0, rule)
        funds = savings.prepare(0, opened, 1, 1)
        self.assertEqual(savings.close_savings(funds, 0, 0, 0, rule), opened)
        with self.assertRaisesRegex(ValueError, 'tax'):
            savings.prepare(0, opened, 1, 2)
        with self.assertRaisesRegex(ValueError, 'restricted'):
            savings.prepare(0, savings.Savings((0, 1)), 0, 0)

    def test_integer_rounding_respects_floor_and_cap(self):
        self.assertEqual(savings.open_savings(101, 101, savings.SavingsRule(.5, .5)).locked, 50)
        self.assertEqual(savings.open_savings(101, 100, savings.SavingsRule(.499, .1)).locked, 50)
        self.assertEqual(savings.open_savings(100, 100, savings.SavingsRule(.5, .505)).locked, 49)


class CaptureTest(unittest.TestCase):
    def setUp(self):
        store = TemporaryDirectory()
        self.addCleanup(store.cleanup)
        self.folder = Path(store.name)
        self.responses = {key: [] for key in savings.REQUESTS}
        cubes = {}
        levels = {'personal_deposits': 250, 'chequable': 40, 'notice': 60, 'term': 150,
                  'household_final_consumption_expenditure': 100}
        for key, (pid, vector, ids, labels, freq) in savings.SERIES.items():
            cube = cubes.setdefault(pid, {
                'productId': pid, 'frequencyCode': freq,
                'cubeTitleEn': savings.CUBES[pid], 'releaseTime': '2026-01-01T12:00',
                'dimension': [{'dimensionPositionId': i, 'member': []}
                              for i in range(1, len(ids) + 1)],
            })
            for dimension, member_id, label in zip(cube['dimension'], ids, labels, strict=True):
                member = {'memberId': member_id, 'memberNameEn': label}
                if member not in dimension['member']:
                    dimension['member'].append(member)
            identity = {'productId': pid, 'coordinate': coordinate(ids), 'vectorId': vector}
            self.responses['vectors'].append(identity | {
                'frequencyCode': freq, 'scalarFactorCode': 6, 'memberUomCode': 81,
                'decimals': 0, 'terminated': 0, 'SeriesTitleEn': ';'.join(labels),
            })
            periods = household.QUARTERS if freq == 9 else household.MONTHS
            points = [{
                'refPer': period, 'refPerRaw': household.quarter_end_month(period) if freq == 9 else period,
                'releaseTime': '2026-01-01T12:00', 'value': levels[key],
                'frequencyCode': freq, 'decimals': 0, 'scalarFactorCode': 6,
                'securityLevelCode': 0, 'symbolCode': 0, 'statusCode': 0,
            } for period in periods]
            # April levels still reconcile but must stay out of the Q2 ratio.
            if key in ('chequable', 'personal_deposits'):
                points[1]['value'] += 100
            self.responses['quarterly' if freq == 9 else 'monthly'].append(
                identity | {'vectorDataPoint': points})
        self.responses['cubes'] = list(cubes.values())

    def write(self):
        manifest = {}
        for key, (url, body) in savings.REQUESTS.items():
            response = [{'status': 'SUCCESS', 'object': row | {'responseStatusCode': 0}}
                        for row in self.responses[key]]
            raw = json.dumps(response).encode()
            (self.folder / f'{key}.json').write_bytes(raw)
            manifest[key] = {'url': url, 'body': body, 'sha256': sha256(raw).hexdigest(),
                             'retrieved_utc': '2026-01-01T12:00:00+00:00'}
        (self.folder / 'capture.json').write_text(json.dumps(manifest))

    def test_comparable_quarter_end_calibration(self):
        self.write()
        report = savings.load(self.folder)
        self.assertEqual(report['sample'], {'first': '1997-Q1', 'last': '2013-Q4', 'quarters': 68})
        self.assertEqual(report['rule'], {'term_share': .6, 'liquid_quarters': 1, 'maturity': 4})
        self.assertEqual(report['quarterly']['1997-Q2']['chequable_to_expenditure'], .4)
        self.assertEqual(report['quarterly']['1997-Q2']['notice_share'], .24)
        self.assertEqual(len(report['fingerprints']['monthly']), 64)
        self.assertEqual(report['retrieved_utc']['monthly'], '2026-01-01T12:00:00+00:00')

    def test_future_missing_and_unreconciled_observations_fail(self):
        sample = self.responses['monthly'][0]['vectorDataPoint']
        original = deepcopy(sample)
        for index, changes, pattern in (
            (-1, {'refPer': '2014-01-01'}, 'out-of-window'),
            (1, {'value': 90}, 'components'),
            (1, {'statusCode': 1}, 'status'),
        ):
            with self.subTest(changes=changes):
                sample[:] = deepcopy(original)
                sample[index].update(changes)
                self.write()
                with self.assertRaisesRegex(ValueError, pattern):
                    savings.load(self.folder)
        sample[:] = original[:-1]
        self.write()
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            savings.load(self.folder)

    def test_replay_refuses_metadata_and_byte_changes(self):
        self.write()
        path = self.folder / 'monthly.json'
        path.write_bytes(path.read_bytes() + b' ')
        with self.assertRaisesRegex(ValueError, 'fingerprint'):
            savings.load(self.folder)
        self.responses['vectors'][0]['memberUomCode'] = 17
        self.write()
        with self.assertRaisesRegex(ValueError, 'unit'):
            savings.load(self.folder)


if __name__ == '__main__':
    unittest.main()
