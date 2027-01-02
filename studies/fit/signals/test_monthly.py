"""Synthetic monthly readings and private archive checks."""
from datetime import date, datetime, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import monthly
from .test_acquire import fake_calls, responses


def bank():
    days = (date(2026, 12, 15) - timedelta(days=i) for i in range(70))
    observations = [dict(d=d.isoformat(), V39079=dict(v="2.75" if d.day == 15 else "3"))
                    for d in days if d.weekday() < 5]
    return dict(seriesDetail={"V39079": dict(
        label="Target for the overnight rate (business daily)", dateFormat="daily",
        metadata=dict(unit="Percent", frequency="Business daily"))},
        observations=observations)


def sample():
    cubes, vectors, _, cpi = responses()
    cube = cubes[1]
    meta = next(v for v in vectors if v["vectorId"] == 41690973)
    points = cpi[0]["vectorDataPoint"][-13:]
    cpi[0]["vectorDataPoint"] = points
    cube["cubeEndDate"] = points[-1]["refPer"]
    for i, point in enumerate(points):
        point["value"] = 100 + i
    labels = ["Canada", "Sales of goods manufactured (shipments)", "Total, durable and non-durable goods"]
    sales = dict(cube, productId=16100013, cubeTitleEn="Real manufacturing sales, orders, inventory "
                 "owned and inventory to sales ratio, 2017 dollars, seasonally adjusted",
                 dimension=[dict(dimensionPositionId=i, member=[dict(memberId=1, memberNameEn=s)])
                            for i, s in enumerate(labels, 1)])
    smeta = dict(meta, productId=16100013, coordinate="1.1.1.0.0.0.0.0.0.0", vectorId=123263908,
                 memberUomCode=81, scalarFactorCode=6, SeriesTitleEn=";".join(labels))
    sdata = dict(smeta, vectorDataPoint=[dict(p, decimals=0, scalarFactorCode=6) for p in points])
    return [[cube, sales], [meta, smeta], cpi + [sdata]]


class MonthlyTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "watch"
        clock = patch.object(monthly, "_now", return_value=datetime.fromisoformat("2026-12-31T14:00+00:00"))
        clock.start()
        self.addCleanup(clock.stop)

    def run_check(self, data, rates):
        with patch("subprocess.check_output", side_effect=fake_calls(data) + [json.dumps(rates).encode()]):
            return monthly.check(self.root)

    def test_repeat_revision_and_rollback(self):
        data = sample()
        first = self.run_check(data, bank())
        self.assertEqual(first["cpi"]["yoy_pct"], 12)
        self.assertAlmostEqual(first["sales"]["mom_pct"], 100 / 111, places=5)
        self.assertEqual(first["policy"]["change_bp"], -25)
        self.assertEqual(self.run_check(data, bank())["status"], "unchanged")
        self.assertEqual(len(list((self.root / "editions").iterdir())), 1)
        point = data[2][1]["vectorDataPoint"][-1]
        point.update(value=111, releaseTime="2026-08-01T08:30")
        revised = self.run_check(data, bank())
        self.assertEqual(revised["sales"]["mom_pct"], 0)
        self.assertEqual(revised["status"], "updated")
        self.assertEqual(len(list((self.root / "editions").iterdir())), 2)
        with self.assertRaisesRegex(ValueError, "older"):
            self.run_check(sample(), bank())
        self.assertEqual(json.loads((self.root / "latest-check.json").read_text())["status"], "failed")
        self.assertEqual(self.run_check(data, bank())["status"], "unchanged")

    def test_bad_identity_units_clocks_or_months(self):
        for field, value in (("refPer", "2026-05-01"), ("scalarFactorCode", 3),
                             ("releaseTime", "2027-01-01T08:30"), ("symbolCode", 9),
                             ("value", 0), ("value", 1.23)):
            with self.subTest(field=field):
                data = sample()
                data[2][0]["vectorDataPoint"][-1][field] = value
                with self.assertRaises(ValueError):
                    self.run_check(data, bank())
        data = sample()
        data[0][1]["cubeTitleEn"] = "Real sales, 2012 dollars"
        with self.assertRaisesRegex(ValueError, "definition"):
            self.run_check(data, bank())
        data = sample()
        data[1][0]["memberUomCode"] = 81
        with self.assertRaisesRegex(ValueError, "unit"):
            self.run_check(data, bank())
        self.assertFalse((self.root / "editions").exists())

    def test_terminal_month(self):
        for i, key in enumerate(("cpi", "sales")):
            with self.subTest(key=key):
                data = sample()
                data[0][i]["cubeEndDate"] = "2026-07-01"
                with self.assertRaisesRegex(ValueError, key + " terminal month"):
                    self.run_check(data, bank())

    def test_policy_truncation(self):
        self.assertEqual(self.run_check(sample(), bank())["policy"]["prior_date"], "2026-11-30")
        for backfill in (False, True):
            with self.subTest(backfill=backfill):
                rates = bank()
                obs = rates["observations"]
                obs.remove(next(row for row in obs if row["d"] == "2026-11-30"))
                if backfill:
                    obs.append(dict(d="2026-10-06", V39079=dict(v="3")))
                with self.assertRaisesRegex(ValueError, "incomplete Valet"):
                    self.run_check(sample(), rates)
        self.assertEqual(self.run_check(sample(), bank())["status"], "unchanged")

    def test_policy(self):
        for stamp in ("2027-01-01", "2026-12-02", "2026-09-01"):
            rates = bank()
            rates["observations"][1]["d"] = stamp
            with self.assertRaises(ValueError):
                self.run_check(sample(), rates)
        rates = bank()
        rates["seriesDetail"]["V39079"]["metadata"]["unit"] = "Basis points"
        with self.assertRaisesRegex(ValueError, "units"):
            self.run_check(sample(), rates)
        rates = bank()
        rates["observations"][0]["V39079"]["v"] = "NaN"
        with self.assertRaisesRegex(ValueError, "invalid"):
            self.run_check(sample(), rates)

    def test_archive_integrity(self):
        entry = self.run_check(sample(), bank())["edition"]
        path = self.root / "editions" / entry / "values.json"
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "changed values"):
            self.run_check(sample(), bank())

    def test_failed_refresh_and_recovery(self):
        self.run_check(sample(), bank())
        with patch("subprocess.check_output", side_effect=OSError("offline")), self.assertRaises(OSError):
            monthly.check(self.root)
        receipt = json.loads((self.root / "latest-check.json").read_text())
        self.assertEqual(receipt["status"], "failed")
        self.assertNotIn("cpi", receipt)
        self.assertEqual(self.run_check(sample(), bank())["status"], "unchanged")
