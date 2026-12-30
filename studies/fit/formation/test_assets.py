"""Test calendar isolation, asset intentions and conserved installations."""
from dataclasses import replace
from hashlib import sha256
import json
from math import exp, log
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from studies.fit.formation import assets


class DemandTests(unittest.TestCase):
    def setUp(self):
        fit = assets.fit_response((-.04, -.01, .02, .03), (-.08, -.02, .04, .06))
        self.model = assets.AssetDemand((.25, .50, .09, .15, .01), (fit,) * 5)
        self.before = SimpleNamespace(period=1, consumption=100, output=200, produced=180,
            public=40, payroll_low=60, payroll_high=60, quote=1)

    def test_calibration_uses_a_centered_response(self):
        response = self.model.fits[0]
        self.assertAlmostEqual(response.center, 0.)
        self.assertAlmostEqual(response.slope, 2.)
        self.assertAlmostEqual(response.r_squared, 1.)
        self.assertAlmostEqual(response.factor(log(1.01)), 1.01**8)
        self.assertEqual(response.factor(-50), .8)
        self.assertEqual(response.factor(50), 1.2)

    def test_housing_demand_changes_prior_to_order_and_conserves_deliveries(self):
        opening = SimpleNamespace(**vars(self.before) | {"period": 0})
        neutral = assets.plan(self.model, opening, None, 10)
        self.assertEqual(neutral.multipliers, (1.,) * 10)
        self.assertEqual(assets.allocate((100,) * 10, neutral), (250, 500, 90, 150, 10))

        after = SimpleNamespace(**vars(self.before) | {"period": 2, "consumption": 104})
        intentions = assets.plan(self.model, after, self.before, 10)
        self.assertEqual(intentions.index, (1.2, 1., 1., 1., 1.))
        self.assertGreater(intentions.multipliers[2], intentions.multipliers[0])
        self.assertAlmostEqual(intentions.multipliers[2], 1 + .25*(1.2**1.5 - 1))
        result = assets.allocate((107, 0, 283, 0, 15, 0, 0, 99, 0, 3), intentions)
        self.assertEqual(sum(result), 507)
        self.assertGreater(result[0], .25 * 507)
        self.assertEqual(assets.allocate((0,) * 10, intentions), (0,) * 5)

    def test_only_adjacent_closed_periods_are_admissible(self):
        with self.assertRaisesRegex(ValueError, "adjacent"):
            assets.plan(self.model, self.before, self.before, 10)
        bad = replace(self.model, weights=(.25, .50, .09, .15, 0.))
        with self.assertRaisesRegex(ValueError, "weights"):
            assets.plan(bad, self.before, None, 10)


    def test_each_quarter_proxy_has_its_own_response(self):
        def response(**changes):
            after = SimpleNamespace(**vars(self.before) | {"period": 2} | changes)
            return assets.plan(self.model, after, self.before, 10).index

        self.assertEqual(response(output=220), (1., 1.2, 1., 1., 1.))
        self.assertEqual(response(produced=186), (1., 1., 1.2, 1., 1.))
        self.assertEqual(response(public=42), (1., 1., 1., 1.2, 1.))
        self.assertEqual(response(produced=186, payroll_high=66), (1., 1., 1., 1., 1.2))

    def test_shutdown_and_restart_use_bounded_response(self):
        before = SimpleNamespace(**vars(self.before) | {"public": 0})
        after = SimpleNamespace(**vars(self.before) | {"public": 0, "period": 2})
        self.assertEqual(assets.plan(self.model, after, before, 10).index[3], 1.)
        self.assertEqual(assets.plan(self.model, after, self.before, 10).index[3], .8)
        after.public = self.before.public
        self.assertEqual(assets.plan(self.model, after, before, 10).index[3], 1.2)


class CaptureTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        specs = list(assets.OPENING.values()) + list(assets.TRAINING_SERIES.values())
        cubes = []
        for table in sorted({spec.table for spec in specs}):
            group = [spec for spec in specs if spec.table == table]
            dimensions = []
            for i in range(len(group[0].members)):
                members = {(spec.members[i], spec.labels[i]) for spec in group}
                dimensions.append(dict(dimensionPositionId=i + 1,
                                       member=[dict(memberId=n, memberNameEn=label)
                                               for n, label in sorted(members)]))
            cubes.append(dict(productId=table, dimension=dimensions, frequencyCode=9))
        vectors = [dict(self.identity(s), SeriesTitleEn="; ".join(s.labels), terminated=0,
                        frequencyCode=9, scalarFactorCode=6, memberUomCode=81) for s in specs]
        opening = [self.record(s, (1000 if name == "broad" else 200,), assets.TRAINING[:1])
                   for name, s in assets.OPENING.items()]
        training = [self.record(s, tuple(10000 + 31*i + 5*n*((i+3) % 7)**2 for i in range(68)),
                                assets.TRAINING)
                    for n, s in enumerate(assets.TRAINING_SERIES.values(), 1)]
        self.rows = dict(cubes=cubes, vectors=vectors, opening=opening, training=training)

    @staticmethod
    def identity(spec):
        return dict(productId=spec.table, vectorId=spec.vector,
                    coordinate=assets.coordinate(spec.members))

    def record(self, spec, levels, dates):
        return dict(self.identity(spec), vectorDataPoint=[
            dict(refPer=period, value=value, frequencyCode=9, scalarFactorCode=6,
                 symbolCode=0, securityLevelCode=0, statusCode=0, decimals=0,
                 releaseTime="2026-12-29T08:30") for value, period in zip(levels, dates, strict=True)
        ])

    def write_capture(self):
        manifest = {}
        for name, (url, body) in assets._requests().items():
            rows = [dict(status="SUCCESS", object=dict(row, responseStatusCode=0,
                                                        releaseTime="2026-12-29T08:30"))
                    for row in self.rows[name]]
            raw = json.dumps(rows).encode()
            (self.folder / f"{name}.json").write_bytes(raw)
            manifest[name] = dict(url=url, body=body, sha256=sha256(raw).hexdigest(),
                                  retrieved_utc="2026-12-29T13:30:00+00:00")
        (self.folder / "capture.json").write_text(json.dumps(manifest))

    def test_offline_replay_checks_identity_and_fingerprint(self):
        self.write_capture()
        fitted = assets.load(self.folder)
        self.assertEqual(fitted.weights, (.2,) * 5)
        self.assertEqual(tuple(response.count for response in fitted.fits), (66,) * 5)
        self.assertEqual(len({response.slope for response in fitted.fits}), 5)
        with (self.folder / "training.json").open("a") as target:
            target.write(" ")
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            assets.load(self.folder)

    def test_rehashed_future_observation_fails(self):
        self.rows["training"][0]["vectorDataPoint"][-1]["refPer"] = "2014-01-01"
        self.write_capture()
        with self.assertRaisesRegex(ValueError, "out-of-window"):
            assets.load(self.folder)

    def test_rehashed_new_price_basis_fails(self):
        cube = next(row for row in self.rows["cubes"] if row["productId"] == assets.continuity.TABLE)
        cube["dimension"][1]["member"][0]["memberNameEn"] = "Chained (2012) dollars"
        self.write_capture()
        with self.assertRaisesRegex(ValueError, "member labels"):
            assets.load(self.folder)

    def test_lag_alignment(self):
        # Independent levels give exact synthetic log growth before fixture rounding.
        signal = tuple((i - 33) / 1000 for i in range(67))
        prior = (.044,) + signal[:-1]
        def levels_of(changes):
            return tuple(exp(sum(changes[:i])) for i in range(68))

        drivers = {name: levels_of(signal) for name in (*assets.PROXIES, "nominal_gdp")}
        growth = tuple(3*x + y for x, y in zip(prior, signal, strict=True))
        levels = drivers | {name: levels_of(growth) for name in assets.COMPONENTS}
        fit = assets._fit((.2,) * 5, levels)
        self.assertAlmostEqual(fit.fits[0].slope, 3.)
        self.assertAlmostEqual(fit.fits[0].r_squared, 1.)


if __name__ == "__main__":
    unittest.main()
