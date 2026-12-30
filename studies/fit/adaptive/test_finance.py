"""Synthetic financial transformation and hostile-input acceptance checks."""
import copy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from decimal import Decimal
import unittest
from studies.fit.adaptive import finance


class FinanceTests(unittest.TestCase):
    def test_stock_flow_units_and_training_boundary(self):
        levels = {s: {p: dict(assets=Decimal(500), cash=Decimal(20),
                  liabilities=Decimal(300), borrowings=Decimal(120), equity=Decimal(200),
                  revenue=Decimal(100), operating_profit=Decimal(10), interest=Decimal(2))
                  for p in finance.PERIODS} for s in finance.SECTORS}
        panel = finance.transform(levels)
        self.assertEqual(panel['unit'], 'millions of current Canadian dollars')
        self.assertEqual(panel['quarterly']['construction']['1999-Q1']['cash_to_revenue'], .2)
        annual = panel['annual']['construction']['1999']
        self.assertEqual(annual['cash_to_revenue'], .05)
        self.assertEqual(annual['borrowings_to_revenue'], .3)
        self.assertEqual(annual['interest_coverage'], 5)
        self.assertEqual(annual['assets'], 500)
        self.assertEqual(annual['revenue'], 400)
        levels['construction']['2014-01-01']['cash'] = Decimal(999)
        self.assertEqual(finance.transform(levels)['training_summary'], panel['training_summary'])
        self.assertNotIn('2019', panel['annual']['construction'])
        for date, row in levels['construction'].items():
            if date.startswith('2012-'):
                row['interest'] = Decimal(0)
        summary = finance.transform(levels)['training_summary']['construction']
        for statistic in ('mean', 'median'):
            self.assertIsNone(summary[statistic]['interest_coverage'])
            self.assertAlmostEqual(summary[statistic]['cash_to_revenue'], .05)

    def test_negative_profit_is_observed_not_clipped(self):
        row = dict(assets=Decimal(500), cash=Decimal(20), liabilities=Decimal(300),
                   borrowings=Decimal(120), equity=Decimal(200), revenue=Decimal(100),
                   operating_profit=Decimal(-10), interest=Decimal(2))
        self.assertEqual(finance.ratios(row)['interest_coverage'], -5)
        row['interest'] = Decimal(0)
        self.assertIsNone(finance.ratios(row)['interest_coverage'])

    def test_deliberate_future_and_status_violation(self):
        point = dict(refPer='1999-01-01', refPerRaw='1999-03-01', value=Decimal(12),
                     decimals=0, scalarFactorCode=6, symbolCode=0, statusCode=4,
                     securityLevelCode=0, releaseTime='2008-05-22T08:30', frequencyCode=9)
        self.assertEqual(finance.points([point], ['1999-01-01']), {'1999-01-01': Decimal(12)})
        for update in ({'refPer':'2020-01-01'}, {'statusCode':8},
                       {'scalarFactorCode':3}, {'value':Decimal('NaN')},
                       {'releaseTime':'1998-01-01T08:30'}):
            bad = point | update
            with self.assertRaises(ValueError):
                finance.points([bad], ['1999-01-01'])
        with self.assertRaises(ValueError):
            finance.points([point, point], ['1999-01-01'])

    def fixture(self):
        dimensions = []
        for position, members in ((1, {1: 'Canada'}),
                                  (2, {m: label for m, label in finance.SECTORS.values()}),
                                  (3, {m: label for m, label in finance.MEASURES.values()})):
            dimensions.append(dict(dimensionPositionId=position,
                              member=[dict(memberId=m, memberNameEn=label) for m, label in members.items()]))
        cube = dict(responseStatusCode=0, productId=str(finance.TABLE),
                    cubeTitleEn='Quarterly balance sheet and income statement, by industry, inactive',
                    frequencyCode=9, releaseTime='2023-11-16T15:00', dimension=dimensions,
                    footnote=[dict(footnoteId=k, footnotesEn=text, link=dict(dimensionPositionId=0))
                              for k,text in ((19,'Starting in the first quarter of 2011'),
                               (21,'2012 North American Industry Classification System'),
                               (23,'As of January 1, 2019, a new accounting standard on Leases'))])
        vectors, levels = [], []
        values = dict(assets=500, cash=20, liabilities=300, borrowings=120,
                      equity=200, revenue=100, operating_profit=10, interest=2)
        for (sector,key),(v,ids,labels) in finance.SPECS.items():
            coord = finance.coordinate(ids)
            vectors.append(dict(responseStatusCode=0, productId=finance.TABLE,
                coordinate=coord, vectorId=v, frequencyCode=9, scalarFactorCode=6,
                memberUomCode=81, terminated=0, SeriesTitleEn=';'.join(labels)))
            levels.append(dict(responseStatusCode=0, productId=finance.TABLE,
                coordinate=coord, vectorId=v, vectorDataPoint=[dict(refPer=p,
                value=values[key], decimals=0, scalarFactorCode=6, symbolCode=0,
                statusCode=0, securityLevelCode=0, releaseTime='2020-06-09T08:30',
                frequencyCode=9) for p in finance.PERIODS]))
        return dict(cube=[cube], vectors=vectors, levels=levels)

    def test_literal_metadata_renames_and_unit_changes_fail(self):
        original = self.fixture()
        self.assertIn('nonfinancial', finance._read(original.__getitem__)['annual'])
        for group, key, value in (('vectors','scalarFactorCode',3),
                                  ('vectors','SeriesTitleEn','Canada;Wrong population;Cash'),
                                  ('cube','cubeTitleEn','New table')):
            changed = copy.deepcopy(original)
            changed[group][0][key] = value
            with self.assertRaises(ValueError):
                finance._read(changed.__getitem__)

    def test_offline_capture_tamper_and_request_fingerprint(self):
        fixture = self.fixture()
        with TemporaryDirectory(prefix='adaptive-fin-test-') as temp:
            folder = Path(temp)
            manifest = {}
            for name, objects in fixture.items():
                raw = json.dumps([dict(status='SUCCESS',object=obj) for obj in objects]).encode()
                (folder / (name+'.json')).write_bytes(raw)
                url,body = finance.REQUESTS[name]
                manifest[name] = dict(url=url, body=body, sha256=hashlib.sha256(raw).hexdigest(),
                                      retrieved_utc='2026-12-26T12:00:00+00:00')
            (folder/'capture.json').write_text(json.dumps(manifest))
            self.assertEqual(finance.load(folder)['training_summary']['construction']['median']['interest_coverage'],5)
            with (folder/'levels.json').open('ab') as target:
                target.write(b' ')
            with self.assertRaisesRegex(ValueError, 'fingerprint'):
                finance.load(folder)


if __name__ == '__main__':
    unittest.main()
