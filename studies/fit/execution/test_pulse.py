import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from . import pulse


class Releases(unittest.TestCase):
    def test_missing_or_nonconsecutive_month(self):
        with self.assertRaises(ValueError):
            pulse.months([("2026-01-01", 3), ("2026-03-01", 4)], 2)

    def test_repeated_update_and_failure(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            fixture = {"gdp": {"points": [["2026-09-01", 1]], "release": "2026-11-12"}}
            with patch.object(pulse, "fetch", return_value={"r": "data"}), patch.object(
                    pulse, "read", return_value=fixture):
                first, state = pulse.update(folder, "economy")
                again, later = pulse.update(folder, "economy")
                self.assertEqual(again, first)
                self.assertEqual(state["edition"], later["edition"])
                self.assertIsNone(later["error"])
            with patch.object(pulse, "fetch", side_effect=OSError("offline")), patch.object(
                    pulse, "read", return_value=fixture):
                saved, stale = pulse.update(folder, "economy")
                self.assertEqual(saved, first)
                self.assertEqual(stale["checked"], later["checked"])
                self.assertTrue(stale["error"])

    def test_older_observation(self):
        prior = {"x": {"points": [["2026-01-02", 4]], "release": None}}
        with self.assertRaises(ValueError):
            pulse.progress(prior, {"x": {"points": [["2026-01-01", 3]], "release": None}})

    def test_reject_unit_or_frequency_change(self):
        _, table, vector, coord, scale, title = pulse.STAT["gdp"]
        record = dict(productId=table, vectorId=vector, coordinate=coord+".0"*6,
                      terminated=0, SeriesTitleEn=title, scalarFactorCode=scale,
                      memberUomCode=81, frequencyCode=6)
        for override in (dict(memberUomCode=42), dict(frequencyCode=9)):
            with patch.object(pulse, "stat_rows", return_value={vector: record | override}):
                with self.assertRaisesRegex(ValueError, "definition"):
                    pulse.economy({"series": "[]", "levels": "[]"}, None)

    def test_nondeterministic_source_order(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            fixture = {"a": {"points": [["2026-01-01", 5]], "release": None}}
            with patch.object(pulse, "fetch", side_effect=[{"r": "a,b"}, {"r": "b,a"}]), patch.object(
                    pulse, "read", return_value=fixture):
                _, first = pulse.update(folder, "economy")
                _, second = pulse.update(folder, "economy")
                self.assertEqual(first["edition"], second["edition"])
                self.assertIsNone(second["error"])
