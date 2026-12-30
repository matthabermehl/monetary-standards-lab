"""Offline guardrails for government fiscal source capture."""
import copy
import unittest
from decimal import Decimal
from studies.fit.fiscal import sources as s


class FiscalSourcesTests(unittest.TestCase):
    def test_windows_are_separate_and_bounded(self):
        self.assertEqual(len(s.expected_dates(s.WINDOWS['training'][9], 9)), 68)
        self.assertEqual(len(s.expected_dates(s.WINDOWS['retrospective'][9], 9)), 23)
        for split in s.WINDOWS:
            for url, body in s.observation_requests(split).values():
                self.assertNotIn('2019-10', url)
                self.assertIsNone(body)

    def test_bond_liabilities_are_not_total_liabilities(self):
        for level, sector, category in [('federal', 29, 62), ('provincial', 31, 63)]:
            bond = next(x for x in s.SERIES if x.name == level + '_bonds_book')
            self.assertEqual(bond.ids, (1, sector, 2, category))
            self.assertEqual(bond.divisor, 1)
            interest = next(x for x in s.SERIES if x.name == level + '_interest')
            self.assertEqual(interest.divisor, 4)

    def test_observations_reject_bad_units_duplicates_and_future(self):
        payload = []
        for spec in s.SERIES:
            payload.append({'status':'SUCCESS','object':{
                'responseStatusCode':0,'vectorId':spec.vector,'productId':str(spec.pid),
                'coordinate':spec.coordinate,'vectorDataPoint':[{
                    'refPer':'1997-01-01','refPerRaw':'1997-03-01','refPer2':'','refPerRaw2':'',
                    'frequencyCode':9,'scalarFactorCode':6,'securityLevelCode':0,
                    'releaseTime':'2026-01-01T00:00','statusCode':0,'value':Decimal(100)}]}})
        parsed = s.parse_observations(payload, frequency=9, bounds=('1997-01-01','1997-01-01'))
        self.assertEqual(parsed['federal_interest']['1997-Q1'], Decimal(25000000))
        self.assertEqual(parsed['federal_bonds_book']['1997-Q1'], Decimal(100000000))
        for field, value in [('scalarFactorCode',0),('refPer','2019-10-01'),('value',Decimal('NaN'))]:
            bad=copy.deepcopy(payload);bad[0]['object']['vectorDataPoint'][0][field]=value
            with self.assertRaises(ValueError):
                s.parse_observations(bad, frequency=9, bounds=('1997-01-01','1997-01-01'))
        bad=copy.deepcopy(payload);bad[0]['object']['vectorDataPoint'] *= 2
        with self.assertRaises(ValueError):
            s.parse_observations(bad, frequency=9, bounds=('1997-01-01','1997-01-01'))

    def test_accounting_checks_detect_missing_grant_and_flow(self):
        values = {}
        for level in ("federal", "provincial"):
            for name, value in (("revenue", 10), ("expenditure", 7), ("balance", 3),
                                ("depreciation", 2), ("capital_acquisition", 4), ("net_lending", 1)):
                values[level + "_" + name] = {"1997-Q1": Decimal(value)}
        values["federal_provincial_grants_paid"] = {"1997-Q1": Decimal(2)}
        values["provincial_federal_grants_received"] = {"1997-Q1": Decimal(2)}
        s.validate_accounts(values)
        for key in ("federal_balance", "provincial_net_lending", "provincial_federal_grants_received"):
            bad = copy.deepcopy(values)
            bad[key]["1997-Q1"] += 1
            with self.assertRaises(ValueError):
                s.validate_accounts(bad)

    def test_rejects_duplicate_responses_and_repository_cache(self):
        item = {"status": "SUCCESS", "object": {"responseStatusCode": 0, "vectorId": 1}}
        with self.assertRaisesRegex(ValueError, "duplicate"):
            s.objects([item, item], lambda row: row["vectorId"])
        with self.assertRaisesRegex(ValueError, "outside"):
            s.capture(s.REPOSITORY / "forbidden-source-cache", splits=("training",))


if __name__ == '__main__':
    unittest.main()
