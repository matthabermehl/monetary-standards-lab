"""Bind published numbers to both retained experiments and their identical comparison sets."""
import json
from unittest import TestCase

from studies.fit.public import fit as predecessor
from . import fit, replay


def read(name):
    return json.loads((replay.HERE/name).read_text())


class Published(TestCase):
    def test_rejections_and_coverage(self):
        older = read("stress-report.json")
        current = read("report.json")
        self.assertEqual(current["development"], older["development"])
        self.assertNotEqual(current["training_sha256"], older["training_sha256"])
        actual = current["development"]
        self.assertAlmostEqual(actual["I_2014_16"], -10.83937, places=5)
        self.assertAlmostEqual(actual["lagged_broad_2014_16"], -10.74679, places=5)
        self.assertEqual(len(set(fit.SEARCH+fit.CONFIRM+replay.TRAINING+replay.DEVELOPMENT)), 320)
        for report, prefix, expected in ((older, "stress-", 0), (current, "", 2)):
            calibration = read(prefix+"calibration.json")
            self.assertEqual(report["calibration_sha256"], predecessor.fingerprint(calibration))
            replay.selection(fit, calibration, report["training_sha256"], report["training"])
            for law in fit.LAWS:
                result = calibration["fits"][law]
                self.assertFalse(any(r["passes"] for r in result["candidates"]))
                self.assertEqual(len(result["candidates"]), 48)
                group = report["laws"][law]
                cases = set(replay.CONTROLS) | {"training"}
                if prefix:
                    cases.remove("flow_stress")
                self.assertEqual(set(group), cases)
                for stage in (result["search"], result["confirmation"], group["training"]):
                    self.assertEqual(len(stage["checks"]), 8)
                    self.assertEqual(sum(x["passes"] for x in stage["checks"].values()), expected)
                for arm in group.values():
                    self.assertEqual(arm["worlds"], 128)
                    if arm["failures"]:
                        self.assertNotIn("estimates", arm)
                        self.assertNotIn("minus_fiscal", arm)
                        self.assertLessEqual(sum(r["count"] for r in arm["failures"]), 128)
                        self.assertTrue(all("world" not in r for r in arm["failures"]))
                    else:
                        for value in arm["estimates"].values():
                            self.assertEqual(value["mean"] is None, value["n"] < 128)
                self.assertTrue(group["no_foreign_bonds"]["failures"])
                self.assertIn("estimates", group["fiscal"])
                self.assertEqual(group["pr18"]["estimates"]["asset_government_2014_16"]["n"], 0)
                for name in ("pr18", "pr18_no_ei", "pr18_no_tax", "pr18_neither"):
                    self.assertEqual(group[name]["estimates"], current["laws"][law][name]["estimates"])

    def test_balances_and_paired_effects(self):
        report = read("report.json")
        annual = read("accounts.json")
        self.assertEqual(annual["calibration_sha256"], report["calibration_sha256"])
        for law in fit.LAWS:
            group = report["laws"][law]
            def m(key, name="fiscal"):
                return group[name]["estimates"][key]["mean"]
            accounts = annual["laws"][law]["estimates"]
            imports = sum(accounts["allocated_"+k]["mean"] for k in annual["import_bps"])
            self.assertAlmostEqual(imports, m("imports_gdp_share"))
            self.assertAlmostEqual(accounts["pooled_household"]["mean"], imports)
            self.assertAlmostEqual(m("federal_capital_gdp_share")+m("provincial_capital_gdp_share"),
                                   m("government_investment_gdp_share"))
            self.assertAlmostEqual(m("federal_debt_gdp_share")+m("provincial_debt_gdp_share"),
                                   m("debt_gdp_share"))
            self.assertEqual(m("federal_debt_gdp_share"), 0)
            self.assertEqual(m("no_capital_quarters"), 0)
            self.assertEqual(m("no_capital_quarters", "pr18"), 19)
            self.assertLess(m("asset_residential_2014_16"), 0)
            for label, names in replay.FACTORIALS.items():
                contrast = report["interactions"][law][label]
                self.assertEqual(contrast["cells"], list(names))
                for key in ("government_investment_gdp_share", "asset_residential_2014_16"):
                    y, a, b, n = [m(key, name) for name in names]
                    self.assertAlmostEqual(contrast["estimates"][key]["mean"], y-a-b+n)
