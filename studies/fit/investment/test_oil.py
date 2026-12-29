"""Checks for the bounded FRED WTI price capture."""
import csv
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import oil


def monthly_csv(rows):
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["observation_date", "MCOILWTICO"])
    writer.writerows(rows)
    return output.getvalue().encode()


def fixture_rows():
    return [(f"{year:04d}-{month:02d}-01", str(15 + month))
            for year in range(1995, 2020)
            for month in range(1, 13 if year < 2019 else 10)]


SOURCE = (b'<p><strong>West Texas Intermediate (WTI - Cushing):</strong>'
          b' traded in the domestic spot market at Cushing, Oklahoma.</p>')


class OilCaptureTests(unittest.TestCase):
    def test_quarterly_transform_and_final_quarter(self):
        values = oil.quarterly(monthly_csv(fixture_rows()))
        self.assertEqual(len(values["oil"]), 99)
        self.assertEqual(tuple(values["oil"])[0], "1995Q1")
        self.assertEqual(tuple(values["oil"])[-1], "2019Q3")
        self.assertEqual(values["oil"]["1995Q1"], 17.)
        self.assertEqual(values["oil"]["2019Q3"], 23.)

    def test_reject_absent_duplicated_or_later_month(self):
        valid = fixture_rows()
        for rows in [valid[:-1], valid[:-1] + valid[:1], valid + [("2019-10-01", "50.00")]]:
            with self.subTest(last=rows[-1]), self.assertRaisesRegex(ValueError, "month"):
                oil.quarterly(monthly_csv(rows))

    def test_reject_series_or_unusable_price(self):
        valid = monthly_csv(fixture_rows())
        with self.assertRaisesRegex(ValueError, "series"):
            oil.quarterly(valid.replace(b"MCOILWTICO", b"DCOILWTICO"))
        for price in (".", "NaN", "Infinity", "0", "-1"):
            rows = fixture_rows()
            rows[0] = (rows[0][0], price)
            with self.subTest(price=price), self.assertRaisesRegex(ValueError, "price"):
                oil.quarterly(monthly_csv(rows))

    def test_capture_replay_and_checksum(self):
        with TemporaryDirectory() as tmp:
            cache = Path(tmp) / "capture"
            raw = monthly_csv(fixture_rows())
            with patch.object(oil, "_download", side_effect=[SOURCE, raw]) as receive:
                captured = oil.capture(cache)
                self.assertEqual([call.args[0] for call in receive.call_args_list],
                                 [oil.SOURCE_URL, oil.VALUES_URL])
            self.assertEqual(oil.load(cache), captured)
            self.assertEqual((cache / "levels.csv").read_bytes(), raw)
            with self.assertRaisesRegex(ValueError, "new capture"):
                oil.capture(cache)
            (cache / "levels.csv").write_bytes(raw + b"\n")
            with self.assertRaisesRegex(ValueError, "fingerprint"):
                oil.load(cache)

    def test_invalid_metadata_stops_before_value_request(self):
        with TemporaryDirectory() as tmp:
            cache = Path(tmp) / "capture"
            with patch.object(oil, "_download", return_value=b"Unrelated source") as receive:
                with self.assertRaisesRegex(ValueError, "definition"):
                    oil.capture(cache)
                self.assertEqual(receive.call_count, 1)
                self.assertFalse(cache.exists())


if __name__ == "__main__":
    unittest.main()
