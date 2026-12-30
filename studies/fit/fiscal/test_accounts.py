"""Issuer coverage and aggregation of failures."""
from unittest import TestCase
from . import accounts, evidence


class AccountTests(TestCase):
    def test_nonfederal_total_includes_more_than_provincial_component(self):
        def flow(total):
            return {f"2015-Q{q}": total*q for q in range(1, 5)}
        panel = dict(federal_provincial_grants_paid=flow(3), federal_fixed_capital=flow(1),
                     provincial_fixed_capital=flow(2), federal_final_expenditure=flow(4),
                     provincial_final_expenditure=flow(11))
        gov = dict(gdp_nominal=flow(100), government_investment_nominal=flow(4),
                   government_consumption_nominal=flow(20))
        result = accounts.annual_history(panel, gov, 2015)
        self.assertEqual(result["nonfederal_capital"], 3)
        self.assertEqual(result["provincial_territorial_capital"], 2)
        self.assertEqual(result["nonfederal_operations"], 16)
        self.assertEqual(result["grant"], 3)

    def test_preserve_reasons_without_exposing_worlds_or_survivors(self):
        records = [dict(world=i, completed=2, failure="debt service") for i in (1, 2)]
        case = dict(worlds=3, failures=records)
        report = dict(laws={"uniform": {"no_renewal": case}})
        result = evidence.aggregate(report)["laws"]["uniform"]["no_renewal"]
        self.assertEqual(result["failures"], [dict(count=2, completed=2, reason="debt service")])
        self.assertEqual(case["failures"][0]["world"], 1)
        case.update(estimates={})
        with self.assertRaisesRegex(ValueError, "survivor"):
            evidence.aggregate(report)
        case.pop("estimates")
        records.append(records[0])
        with self.assertRaisesRegex(ValueError, "count"):
            evidence.aggregate(report)
