"""Deterministic offline checks for survey measurement, timing and replay."""
from datetime import date
from math import exp
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from studies.fit.adaptive.beliefs import initial
from studies.fit.continuity import survey


def synthetic_bos():
    return {
        "seriesDetail": {key: {"label": label, "description": survey.QUESTION, "dateFormat": "quarterly"}
                         for key, label in survey.LABELS.items()},
        "observations": [
            {"d": day} | {key: {"v": str(value)}
                          for key, value in zip(survey.LABELS, (4, 30, 49, 7, 9))}
            for day in survey._month_range(survey.FIRST_BOS, survey.LAST_BOS, 3)
        ],
    }


def synthetic_cpi():
    return [{"status": "SUCCESS", "object": {
        "responseStatusCode": 0,
        "vectorId": 41690973,
        "productId": 18100004,
        "coordinate": "2.2.0.0.0.0.0.0.0.0",
        "vectorDataPoint": [
            dict(refPer=day, refPerRaw=day, value=100., decimals=1, scalarFactorCode=0,
                 symbolCode=0, statusCode=0, securityLevelCode=0, frequencyCode=6,
                 releaseTime=day + "T08:30")
            for day in survey._month_range(survey.FIRST_CPI, survey.LAST_CPI, 1)
        ],
    }}]


class SurveyTests(unittest.TestCase):
    def test_categories_condition_on_response_mass(self):
        payload = synthetic_bos()
        observed = survey._bos(json.dumps(payload))
        self.assertEqual(len(observed), 50)
        self.assertEqual(observed["2001-04-01"], (4 / 90, 30 / 90, 49 / 90, 7 / 90))
        payload["observations"][-1]["d"] = "2013-10-01"
        with self.assertRaisesRegex(ValueError, "coverage"):
            survey._bos(json.dumps(payload))
        payload = synthetic_bos()
        payload["seriesDetail"]["ONETWO"]["description"] = "Forecast next year"
        with self.assertRaisesRegex(ValueError, "metadata"):
            survey._bos(json.dumps(payload))

    def test_cpi_rejects_extra_month_and_status(self):
        payload = synthetic_cpi()
        self.assertEqual(len(survey._cpi(json.dumps(payload))), 222)
        points = payload[0]["object"]["vectorDataPoint"]
        points[-1]["statusCode"] = 1
        with self.assertRaisesRegex(ValueError, "status"):
            survey._cpi(json.dumps(payload))
        points[-1]["statusCode"] = 0
        points.append(points[-1] | {"refPer": "2013-07-01"})
        with self.assertRaisesRegex(ValueError, "coverage"):
            survey._cpi(json.dumps(payload))

    def test_previous_quarter_is_newest_and_seasonal_pattern_is_removed(self):
        index = lambda i: 100 * (1.006 ** i) * (1., .98, 1.02, 1.01)[i % 4]
        monthly = [index(i) for i in range(74) for _ in range(3)]
        for change in survey._quarter_rates(monthly):
            self.assertAlmostEqual(change, .006, places=13)
        baseline = dict(survey._learning_series(monthly, .10))
        shocked = dict(survey._learning_series(monthly[:-3] + [v * 1.01 for v in monthly[-3:]], .10))
        self.assertAlmostEqual(baseline["2013-07-01"], 100 * (1.006 ** 4 - 1))
        self.assertEqual(baseline["2013-04-01"], shocked["2013-04-01"])
        self.assertAlmostEqual(shocked["2013-07-01"] - baseline["2013-07-01"],
                               10 * ((1.006 * 1.01) ** 4 - 1.006 ** 4))

    def test_runtime_anchor_and_recency_are_immutable(self):
        belief = initial(-.02)
        first = survey.update_belief(belief, survey.base_forecast(belief), .01, .10)
        self.assertEqual(survey.base_forecast(belief), -.02)
        self.assertAlmostEqual(first.learned, .04060401)
        self.assertAlmostEqual(first.error, .06060401)
        second = survey.update_belief(first, survey.base_forecast(first), 0., .10)
        self.assertAlmostEqual(second.learned, .90 * .04060401)
        self.assertAlmostEqual(survey.base_forecast(second), .80 * -.02 + .20 * second.learned)
        self.assertEqual((second.anchor, second.credibility, second.experience), (-.02, .8, 2))

    def test_profile_recovers_free_location_scale_and_weight_from_bins(self):
        def observed(value):
            location = 2.3 + .4 * (value - 2)
            cumulative = [0., *(1 / (1 + exp(-(cut - location) / .4)) for cut in (1, 2, 3)), 1.]
            return tuple(b - a for a, b in zip(cumulative, cumulative[1:]))

        fit = survey._fit_profile_point(.10, [(v, observed(v)) for v in (0., 1., 2., 3., 4.)])
        self.assertAlmostEqual(fit.credibility, .6, places=5)
        self.assertAlmostEqual(fit.location_pp, 2.3, places=5)
        self.assertAlmostEqual(fit.dispersion_pp, .4, places=5)

    def test_offline_replay_rejects_date_and_mutated_bytes(self):
        with TemporaryDirectory() as scratch:
            folder = Path(scratch)
            rows = {"bos": synthetic_bos(), "cpi": synthetic_cpi()}
            manifest = {}
            for name, table in rows.items():
                raw = json.dumps(table).encode()
                (folder / f"{name}.json").write_bytes(raw)
                manifest[name] = {"url": survey.REQUESTS[name], "bytes": len(raw),
                                  "sha256": survey.sha256(raw).hexdigest(),
                                  "retrieved_utc": "2026-12-30T17:00:00+00:00"}
            path = folder / "capture.json"
            path.write_text(json.dumps(manifest))
            actual, index = survey._replay(folder)
            self.assertEqual((len(actual), len(index)), (50, 222))
            manifest["bos"]["retrieved_utc"] = "2026-12-30T17:00:00"
            path.write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, "retrieval UTC timestamp"):
                survey._replay(folder)
            manifest["bos"]["retrieved_utc"] += "+00:00"
            path.write_text(json.dumps(manifest))
            (folder / "bos.json").write_text(json.dumps(rows["bos"]) + "\n")
            with self.assertRaisesRegex(ValueError, "changed input"):
                survey._replay(folder)


if __name__ == "__main__":
    unittest.main()
