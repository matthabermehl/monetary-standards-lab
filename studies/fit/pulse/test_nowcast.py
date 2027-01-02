import unittest

from studies.fit.pulse import nowcast


class TestNowcast(unittest.TestCase):
    def test_quarter_average_with_flat_fill(self):
        self.assertAlmostEqual(nowcast.bridge([98, 100, 102, 101, 104], 2), 3)
        self.assertAlmostEqual(nowcast.bridge([98, 100, 102], 0), 2)
        self.assertAlmostEqual(nowcast.bridge([98, 101], -1), 1)
        self.assertEqual(nowcast.bridge([98], -2), 0)

    def test_frozen_vintage_and_same_release_denominator(self):
        panels = {"2026-08-28": [{"Y": 95}]*117 + [{"Y": 100}],
                  "2026-11-30": [{"Y": 95}]*117 + [{"Y": 120}, {"Y": 123}]}
        pairs = {("2026-08-28", "2026-11-30"): 117}
        data = {"2026-08-28": [100]*3, "2026-09-29": [100]*3+[101],
                "2026-10-30": [100]*3+[102, 105]}
        rows = nowcast.replay(panels, pairs, data)
        self.assertEqual([r["target"] for r in rows], ["2026Q3"]*3)
        for r, expected in zip(rows, [0, 1, 4], strict=True):
            self.assertAlmostEqual(r["estimate"], expected)
            self.assertAlmostEqual(r["actual"], 2.5)
            self.assertAlmostEqual(r["last"], 100*5/95)
        data["2026-10-30"][-1] = 500
        panels["2026-11-30"][-1]["Y"] = 1
        before = nowcast.replay(panels, pairs, data)[1]
        self.assertEqual(before["estimate"], rows[1]["estimate"])
        self.assertIsNone(before["lower"])

    def test_band_requires_resolved_same_stage_errors(self):
        history = [dict(release="2026-11-30", target=f"{2024+i//4}Q{i%4+1}", stage=1,
                        estimate=0, actual=i+1) for i in range(8)]
        history += [dict(history[0], release="2027-02-26", actual=100),
                    dict(history[0], stage=2, actual=100)]
        row = nowcast.forecast(119, "2026-12-23", [100]*4, 1, history)
        self.assertEqual((row["n"], row["lower"], row["upper"]), (8, -7, 7))

    def test_cached_values_after_failure(self):
        pulse = self.snapshot()
        pulse["groups"] = {"economy": {"checked": pulse["checked"], "error": "failed"}}
        with self.assertRaisesRegex(ValueError, "stale"):
            nowcast.live(pulse, [])

    def snapshot(self):
        release = "2026-12-23T13:30:00+00:00"
        dates = nowcast.panel.periods(6, 120)[-39:-2]
        points = list(zip(dates, [100]*36+[103], strict=True))
        return dict(checked="2027-01-02T12:00:00+00:00",
                    series=dict(gdp=dict(points=points, updates=[release]*37, release=release)))

    def test_calendar_roll_and_separate_preview(self):
        pulse = self.snapshot()
        preview = dict(period="2026-11-01", published="2026-12-23", month_change=-1)
        result = nowcast.live(pulse, [], preview)
        pending, current = result["pending"], result["current"]
        self.assertEqual(result["active"], pending)
        self.assertEqual((pending["target"], pending["months"]), ("2026Q4", 1))
        self.assertAlmostEqual(pending["estimate"], 3)
        self.assertAlmostEqual(pending["advance_estimate"], (3+1.97+1.97)/3)
        self.assertEqual((current["target"], current["months"], current["estimate"]),
                         ("2027Q1", 0, 0))
        pulse["checked"] = "2027-01-01T03:00:00+00:00"  # still December in Toronto
        self.assertIsNone(nowcast.live(pulse, [])["pending"])

    def test_reject_future_revision_and_unmatched_advance(self):
        pulse = self.snapshot()
        for preview in [dict(month="2026-12", growth=.1, release="2026-12-23"),
                        dict(month="2026-11", growth=.1, release="2027-01-31")]:
            with self.assertRaisesRegex(ValueError, "preview"):
                nowcast.live(pulse, [], preview)
        pulse["series"]["gdp"]["updates"][0] = "2027-01-29T13:30:00+00:00"
        with self.assertRaisesRegex(ValueError, "clock"):
            nowcast.live(pulse, [])


class TestTail(unittest.TestCase):
    def test_reject_wrong_date_and_reference_month(self):
        from hashlib import sha256
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from studies.fit.pulse import tail

        record = tail.pulse.encode(dict(requests=tail.pulse.requests("economy"), raw={}))
        gdp = dict(release="2026-12-23T13:30:00+00:00", points=[[m, 100] for m in tail.MONTHS])
        with TemporaryDirectory() as tmp, patch.object(tail.pulse, "read", return_value={"gdp": gdp}):
            edition = Path(tmp)/(sha256(record).hexdigest()+".json")
            edition.write_bytes(record)
            self.assertEqual(tail.december(edition), [100]*4)
            gdp["release"] = "2026-12-22T13:30:00+00:00"
            with self.assertRaisesRegex(ValueError, "December 23"):
                tail.december(edition)
            gdp["release"] = "2026-12-23T13:30:00+00:00"
            gdp["points"][-1][0] = "2026-11-01"
            with self.assertRaisesRegex(ValueError, "through October"):
                tail.december(edition)
            edition.write_bytes(record+b" ")
            with self.assertRaisesRegex(ValueError, "fingerprint"):
                tail.december(edition)
