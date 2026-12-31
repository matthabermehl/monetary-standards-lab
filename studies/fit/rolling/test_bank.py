import copy
from decimal import Decimal
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from studies.fit.rolling import bank


def fixture(vintage):
    codes = bank.symbols(vintage)
    metadata = {code: {"label": f"{prefix} - Staff Projection {vintage}", "dateFormat": "quarterly"}
                for code, prefix in codes.items()}
    return {
        "seriesDetail": metadata,
        "observations": [
            {"d": "2014-03-31", f"SWP-PCPI{vintage}": {"v": "1.25"}},
            {"d": "2014-12-31", f"SWP-GDP{vintage}": {"v": "100"},
             f"SWP-C{vintage}": {"v": "25"}, f"SWP-M{vintage}": {"v": "50"}},
            {"d": "2015-03-31", f"SWP-GDP{vintage}": {"v": "101.25"},
             f"SWP-PCPI{vintage}": {"v": "1.30"}, f"SWP-C{vintage}": {"v": "25.5"},
             f"SWP-M{vintage}": {"v": None}, f"SWP-IINVT{vintage}": {"v": "-2.5"}},
            {"d": "2015-06-30", f"SWP-GDP{vintage}": {"v": "102"},
             f"SWP-M{vintage}": {"v": "55"}},
        ],
    }


class BankProjectionTest(unittest.TestCase):
    def setUp(self):
        self.vintage = "2015Q1"

    def test_request_boundaries_and_authorized_series(self):
        self.assertEqual(len(bank.VINTAGES), 39)
        self.assertEqual(bank.VINTAGES[0], "2010Q1")
        self.assertEqual(bank.VINTAGES[-1], "2019Q3")
        self.assertEqual(parse_qs(urlparse(bank.request(self.vintage)).query),
                         {"start_date": ["1996-01-01"], "end_date": ["2019-09-30"]})
        self.assertIn("SWP-GDP2010Q1", bank.symbols("2010Q1"))
        self.assertNotIn("SWP-C2011Q1", bank.symbols("2011Q1"))
        self.assertIn("SWP-C2011Q2", bank.symbols("2011Q2"))
        for outside in ("2009Q4", "2019Q4", "2020Q1", "2019Q9"):
            with self.subTest(outside=outside), self.assertRaises(ValueError):
                bank.request(outside)

    def test_same_vintage_growth_and_signed_flows(self):
        data = bank.read_vintage(json.dumps(fixture(self.vintage)), self.vintage)
        self.assertEqual(data["2015Q1"]["GDP"], Decimal("101.25"))
        cases = bank.transform(data)
        self.assertEqual(cases["2015Q1"]["real_gdp_growth_qoq"], 1.25)
        self.assertEqual(cases["2015Q1"]["real_personal_consumption_growth_qoq"], 2.0)
        self.assertEqual(cases["2015Q1"]["cpi_growth_yoy"], 4.0)
        self.assertEqual(cases["2015Q1"]["real_inventory_investment_level"], -2.5)
        self.assertNotIn("real_imports_growth_qoq", cases["2015Q2"])
        views = bank.coverage({self.vintage: cases})[self.vintage]
        self.assertEqual(views["real_gdp_growth_qoq"]["projection"],
                         {"first": "2015Q1", "last": "2015Q2", "count": 2, "gaps": []})
        self.assertNotIn("history", views["real_gdp_growth_qoq"])

    def test_missing_prior_quarter_never_borrows_later_vintage(self):
        data = bank.read_vintage(json.dumps(fixture(self.vintage)), self.vintage)
        del data["2015Q1"]
        cases = bank.transform(data)
        self.assertNotIn("real_gdp_growth_qoq", cases["2015Q2"])

    def test_frozen_capture_rejects_altered_bytes(self):
        with TemporaryDirectory() as temp, patch.object(bank, "VINTAGES", (self.vintage,)):
            folder = Path(temp)
            raw = json.dumps(fixture(self.vintage)).encode()
            response = folder / f"{self.vintage}.json"
            response.write_bytes(raw)
            entry = bank.receipt(self.vintage, raw) | {"retrieved_utc": "2026-01-01T10:00:00+00:00"}
            (folder / "capture.json").write_text(json.dumps({self.vintage: entry}), encoding="utf-8")
            self.assertEqual(bank.load(folder)[self.vintage]["2015Q1"]["real_gdp_growth_qoq"], 1.25)
            response.write_bytes(raw + b" ")
            with self.assertRaisesRegex(ValueError, "changed capture identity"):
                bank.load(folder)

    def test_rejects_post_boundary_unverified_and_duplicate_rows(self):
        reference = fixture(self.vintage)
        for bogus in ("2019-12-31", "1995-12-31", "2015-06-29", "2015-03-31"):
            sample = copy.deepcopy(reference)
            sample["observations"].append({"d": bogus})
            with self.subTest(bogus=bogus), self.assertRaises(ValueError):
                bank.read_vintage(json.dumps(sample), self.vintage)

    def test_rejects_changed_source_and_nonfinite_levels(self):
        sample = fixture(self.vintage)
        sample["seriesDetail"]["SWP-GDP2015Q1"]["label"] = "GDP - Staff Projection 2015Q2"
        with self.assertRaisesRegex(ValueError, "changed series"):
            bank.read_vintage(json.dumps(sample), self.vintage)
        sample = fixture(self.vintage)
        sample["observations"][1]["SWP-GDP2015Q1"]["v"] = "NaN"
        with self.assertRaisesRegex(ValueError, "nonfinite"):
            bank.read_vintage(json.dumps(sample), self.vintage)
        sample["observations"][1]["SWP-GDP2015Q1"]["v"] = "0"
        with self.assertRaisesRegex(ValueError, "nonpositive"):
            bank.transform(bank.read_vintage(json.dumps(sample), self.vintage))


if __name__ == "__main__":
    unittest.main()
