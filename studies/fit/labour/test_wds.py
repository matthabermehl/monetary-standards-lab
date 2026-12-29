"""Check live capture and replay using representative publisher envelopes."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from evidence.ingest.metadata import WDS
from . import wds


class WDSCaptureTest(TestCase):
    def test_capture_checks_metadata_before_values_and_replays_the_original_bytes(self):
        requests = {
            "metadata": (WDS + "getCubeMetadata", [{"productId": 14100287}]),
            "values": (
                WDS + "getDataFromVectorByReferencePeriodRange?vectorIds=2062809"
                "&startRefPeriod=1996-01-01&endReferencePeriod=2019-09-01",
                None,
            ),
        }

        def payload(value):
            return json.dumps([{
                "status": "SUCCESS",
                "object": {"responseStatusCode": 0, "value": value},
            }]).encode()

        metadata = payload("Canada")
        values = payload(1.25)

        def verified(get):
            if get("metadata")[0]["value"] != "Canada":
                raise ValueError("unexpected country")
            return get("values")[0]["value"]

        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "capture"
            with patch.object(wds.subprocess, "check_output", return_value=payload("Other")) as curl:
                with self.assertRaisesRegex(ValueError, "country"):
                    wds.capture(folder, requests, verified)
                self.assertEqual(curl.call_count, 1)
                self.assertFalse(folder.exists())

            with patch.object(wds.subprocess, "check_output", side_effect=(metadata, values)) as curl:
                result = wds.capture(folder, requests, verified)
                self.assertEqual(curl.call_count, 2)
                post, get = [call.args[0] for call in curl.call_args_list]
                self.assertIn(requests["metadata"][0], post)
                self.assertEqual(json.loads(post[post.index("--data") + 1]), requests["metadata"][1])
                self.assertIn(requests["values"][0], get)
                self.assertNotIn("--data", get)

            self.assertEqual((folder / "metadata.json").read_bytes(), metadata)
            self.assertEqual((folder / "values.json").read_bytes(), values)
            self.assertEqual(wds.replay(folder, requests, verified, require_timezone=True), result)
            with self.assertRaisesRegex(ValueError, "new capture"):
                wds.capture(folder, requests, verified)

    def test_failed_manifest_write_can_retry_and_preserves_unrelated_files(self):
        requests = {"cube": (WDS + "getCubeMetadata", None)}
        raw = b'[{"status":"SUCCESS","object":{"responseStatusCode":0}}]'
        with TemporaryDirectory() as tmp, patch.object(wds.subprocess, "check_output", return_value=raw):
            folder = Path(tmp) / "cache"
            for existing in (False, True):
                if existing:
                    folder.mkdir()
                    (folder / "notes.txt").write_text("preserve")
                with patch.object(wds.json, "dump", side_effect=OSError("full disk")):
                    with self.assertRaisesRegex(OSError, "full disk"):
                        wds.capture(folder, requests, lambda get: get("cube"), allow_existing=existing)
                self.assertEqual(folder.exists(), existing)
                self.assertFalse((folder / "cube.json").exists())
                self.assertFalse((folder / "capture.json").exists())
            wds.capture(folder, requests, lambda get: get("cube"), allow_existing=True)
            self.assertEqual((folder / "notes.txt").read_text(), "preserve")
            self.assertEqual((folder / "cube.json").read_bytes(), raw)
