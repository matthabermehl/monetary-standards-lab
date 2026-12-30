"""Synthetic public checks for bounded Canadian formation inputs."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from evidence.ingest.metadata import coordinate
from studies.fit.formation import prehistory


def fixture():
    """Use different denominators, with a quarterly base and a monthly step."""
    monthly_values = [80, 100, 120, 99, 110, 121] + [110] * 21
    anchors = {
        "gdp_real": (200, 220), "gdp_nominal": (300, 363),
        "consumption_real": (100, 110), "consumption_nominal": (200, 198),
        "investment_real": (50, 60), "investment_nominal": (150, 144),
        "hours": (100, 105), "compensation_per_hour": (100, 120),
        "payroll": (600, 720),
        "cash": (10, 20), "receivables": (40, 90), "payables": (50, 120),
        "revenue": (120, 300),
    }
    result = {"cubes": [], "vectors": [], "quarterly": [], "monthly": []}
    cubes = {}
    for key, spec in prehistory.SERIES.items():
        coord = coordinate(spec.members)
        result["vectors"].append({
            "productId": spec.table, "vectorId": spec.vector, "coordinate": coord,
            "frequencyCode": spec.frequency, "scalarFactorCode": spec.scale,
            "memberUomCode": spec.uom, "decimals": spec.decimals, "terminated": 0,
            "SeriesTitleEn": ";".join(spec.labels),
        })
        cube = cubes.setdefault(spec.table, {
            "productId": spec.table, "frequencyCode": spec.frequency,
            "releaseTime": "2000-01-01T08:30",
            "dimension": [{"dimensionPositionId": i + 1, "member": []}
                          for i in range(len(spec.members))],
        })
        for dimension, member, label in zip(cube["dimension"], spec.members, spec.labels, strict=True):
            item = {"memberId": member, "memberNameEn": label}
            if item not in dimension["member"]:
                dimension["member"].append(item)
        monthly = spec.frequency == 6
        periods = prehistory.MONTHS if monthly else prehistory.QUARTERS
        if monthly:
            values = monthly_values
        else:
            a, b = anchors[key]
            values = [a] + [b] * 8
        result["monthly" if monthly else "quarterly"].append({
            "productId": spec.table, "vectorId": spec.vector, "coordinate": coord,
            "vectorDataPoint": [
                {"refPer": period, "refPerRaw": period, "releaseTime": "2000-01-01T08:30",
                 "value": value, "frequencyCode": spec.frequency, "scalarFactorCode": spec.scale,
                 "decimals": spec.decimals, "symbolCode": 0, "securityLevelCode": 0,
                 "statusCode": 0}
                for period, value in zip(periods, values, strict=True)],
        })
    result["cubes"] = list(cubes.values())
    return result


class PrehistoryTest(TestCase):
    def test_growth_prices_and_stock_flow_denominators(self):
        history = prehistory._read(fixture().__getitem__)
        self.assertEqual([q.period for q in history], [
            "1995Q1", "1995Q2", "1995Q3", "1995Q4", "1996Q1", "1996Q2", "1996Q3", "1996Q4"])
        q = history[0]
        values = {
            "gdp_growth": .1, "consumption_growth": .1, "investment_growth": .2,
            "gdp_deflator_growth": .1, "consumption_deflator_growth": -.1,
            "investment_deflator_growth": -.2, "cpi_growth": .1, "employment_growth": .1,
            "hours_growth": .05, "compensation_per_hour_growth": .2,
            "compensation_growth": .26, "payroll_growth": .2, "payroll_millions": 180,
            "cash_to_revenue": 1 / 15, "receivables_to_revenue": .3, "payables_to_revenue": .4,
            "cash_to_payroll": 1 / 9,
        }
        for name, expected in values.items():
            with self.subTest(name=name):
                self.assertAlmostEqual(getattr(q, name), expected)

    def test_exclude_wrong_or_unusable_observations(self):
        for field, bad in (("refPer", "1997-01-01"), ("refPerRaw", "1997-01-01"),
                           ("statusCode", 1), ("scalarFactorCode", 3),
                           ("value", 0), ("value", float("nan")),
                           ("releaseTime", "1994-09-30T08:30")):
            with self.subTest(field=field, bad=bad):
                response = fixture()
                response["quarterly"][0]["vectorDataPoint"][0][field] = bad
                with self.assertRaises(ValueError):
                    prehistory._read(response.__getitem__)
        response = fixture()
        points = response["monthly"][0]["vectorDataPoint"]
        points[-1] = deepcopy(points[0])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            prehistory._read(response.__getitem__)
        points.pop()
        with self.assertRaisesRegex(ValueError, "incomplete"):
            prehistory._read(response.__getitem__)

    def test_replay_checks_request_and_response_fingerprints(self):
        response = fixture()
        with TemporaryDirectory() as temp:
            path = Path(temp)
            manifest = {}
            for name, (url, body) in prehistory.REQUESTS.items():
                raw = json.dumps([{"status": "SUCCESS", "object": obj | {"responseStatusCode": 0}}
                                  for obj in response[name]]).encode()
                (path / f"{name}.json").write_bytes(raw)
                manifest[name] = {"url": url, "body": body, "sha256": sha256(raw).hexdigest(),
                                  "retrieved_utc": "2000-01-01T00:00:00+00:00"}
            manifest_file = path / "capture.json"
            manifest_file.write_text(json.dumps(manifest))
            self.assertEqual(prehistory.load(path), prehistory._read(response.__getitem__))
            manifest["quarterly"]["url"] += "&endReferencePeriod=1997-01-01"
            manifest_file.write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, "fingerprint"):
                prehistory.load(path)
            manifest["quarterly"]["url"] = prehistory.REQUESTS["quarterly"][0]
            manifest_file.write_text(json.dumps(manifest))
            (path / "monthly.json").write_text("[]")
            with self.assertRaisesRegex(ValueError, "fingerprint"):
                prehistory.load(path)
