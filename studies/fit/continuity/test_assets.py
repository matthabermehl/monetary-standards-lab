"""Synthetic checks for investment measurement and capture boundaries."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from studies.fit.continuity import assets


OPENING = dict(household_consumption=400, government_consumption=200, npish_consumption=10,
               broad=100, business=70, residential=30, business_structures_equipment=30,
               business_ip=10, government=25, npish=5, gdp=720, final_domestic_demand=710)


def fixture(folder, specs, periods, values, *, alter=None):
    cube = dict(productId=assets.TABLE, frequencyCode=9, releaseTime="2020-12-01T08:30",
                dimension=[
                    dict(dimensionPositionId=i, member=[
                        dict(memberId=member, memberNameEn=label)
                        for member, label in sorted({(s.members[i - 1], s.labels[i - 1])
                                                     for s in specs.values()})
                    ])
                    for i in range(1, 5)
                ])
    vectors, series = [], []
    for name, spec in specs.items():
        identity = dict(productId=assets.TABLE, vectorId=spec.vector,
                        coordinate=assets.coordinate(spec.members))
        vectors.append(dict(identity, SeriesTitleEn="; ".join(spec.labels), terminated=0,
                            frequencyCode=9, scalarFactorCode=6, memberUomCode=81))
        series.append(dict(identity, vectorDataPoint=[
            dict(refPer=period, value=values[name][i], frequencyCode=9, scalarFactorCode=6,
                 symbolCode=0, securityLevelCode=0, statusCode=0, decimals=0,
                 releaseTime="2020-12-01T08:30")
            for i, period in enumerate(periods)
        ]))
    if alter is not None:
        alter(cube, vectors, series)
    folder.mkdir()
    manifest = {}
    for name, (url, body) in assets._requests(specs, periods).items():
        rows = dict(cube=[cube], vectors=vectors, levels=series)[name]
        raw = json.dumps([dict(status="SUCCESS", object=dict(row, responseStatusCode=0)) for row in rows]).encode()
        (folder / f"{name}.json").write_bytes(raw)
        manifest[name] = dict(url=url, body=body, sha256=sha256(raw).hexdigest(),
                              retrieved_utc="2020-12-01T13:30:00+00:00")
    (folder / "capture.json").write_text(json.dumps(manifest))


class AssetTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)

    def opening_fixture(self, amounts=OPENING, *, alter=None):
        fixture(self.folder / "opening", assets.OPENING_SERIES, (assets.OPENING_PERIOD,),
                {name: [value] for name, value in amounts.items()}, alter=alter)

    def development_fixture(self, *, alter=None):
        # Real component volumes deliberately do not add to the published broad series.
        # Different quarterly levels make a mistaken Q4 convention fail as well.
        fixture(self.folder / "development", assets.DEVELOPMENT_SERIES, assets.DEVELOPMENT_PERIODS,
                {name: [value * (20 + i) for i in range(20)]
                 for name, value in (OPENING | {"broad": 110}).items()}, alter=alter)

    def test_opening_only_uses_same_period_current_price_denominators(self):
        self.opening_fixture()
        opening = assets.load_opening(self.folder)
        summary = assets.opening_summary(opening)
        self.assertEqual(opening["business_nonresidential"], 40)
        self.assertEqual(summary["closed_basket"], 700)
        self.assertAlmostEqual(summary["opening_shares"]["business_nonresidential"], 40 / 700)
        self.assertAlmostEqual(summary["gdp_shares"]["broad"], 100 / 720)
        self.assertEqual(summary["asset_weights"], {
            "residential": .30, "business_structures_equipment": .30,
            "business_ip": .10, "government": .25, "npish": .05,
        })
        self.assertEqual(sum(summary["asset_weights"].values()), 1)

    def test_rejects_inconsistent_nominal_components(self):
        self.opening_fixture(OPENING | {"business_ip": 15})
        with self.assertRaisesRegex(ValueError, "nominal business"):
            assets.load_opening(self.folder)

    def test_rejects_silent_price_base_change(self):
        def change_label(cube, _vectors, _series):
            cube["dimension"][1]["member"][0]["memberNameEn"] = "Chained (2012) dollars"
        self.development_fixture(alter=change_label)
        with self.assertRaisesRegex(ValueError, "member labels"):
            assets.load_development(self.folder)

    def test_rejects_rehashed_future_observation(self):
        def future(_cube, _vectors, series):
            series[0]["vectorDataPoint"][-1]["refPer"] = "2019-01-01"
        self.development_fixture(alter=future)
        with self.assertRaisesRegex(ValueError, "out-of-window"):
            assets.load_development(self.folder)

    def test_detects_raw_capture_change(self):
        self.opening_fixture()
        with (self.folder / "opening" / "levels.json").open("a") as raw:
            raw.write(" ")
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            assets.load_opening(self.folder)

    def test_annual_comparison_preserves_published_volume_and_common_workers(self):
        self.opening_fixture()
        self.development_fixture()
        result = assets.load(self.folder)
        self.assertEqual(result.development_real["broad"]["2014Q1"], 2200)
        self.assertEqual(result.development_real["business_ip"]["2018Q4"], 390)
        employment = {f"{year}Q{q}": 800 + 80 * q for year in (2014, 2015, 2016)
                      for q in range(1, 5)}
        observed = assets.annual_comparison(result, employment,
                                             {"2014": 700, "2015": 650, "2016": 600})
        self.assertEqual(observed["employment_thousands"]["2014"], 1000)
        table = observed["series"]
        self.assertEqual(table["broad"]["annual_millions"]["2014"], 2365)
        self.assertEqual(table["broad"]["per_worker_cad"]["2014"], 2365)
        self.assertEqual(table["business_structures_equipment"]["per_worker_cad"]["2016"], 885)
        self.assertAlmostEqual(table["old_nonresidential"]["per_worker_growth_pct"]["2014-2016"],
                               -100 / 7)
        self.assertNotIn("business_nonresidential", table)
        with self.assertRaisesRegex(ValueError, "employment"):
            assets.annual_comparison(result, employment | {"2014Q4": 0},
                                     {"2014": 700, "2015": 650, "2016": 600})


if __name__ == "__main__":
    unittest.main()
