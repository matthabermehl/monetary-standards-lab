import json
import os
from pathlib import Path
import unittest

from studies.fit.pulse import advance


class Advances(unittest.TestCase):
    def test_reference_and_direction(self):
        text = ('<meta name="dcterms.issued" content="2023-04-28">'
                'Gross domestic product by industry, February 2023 '
                'Advance information indicates that real GDP edged down 0.1% in March. '
                'Advance information indicates a 0.6% increase in real GDP in the first quarter.')
        target = advance.period(27)
        self.assertEqual(advance.parse(text, "2023-04-28", target), (-.1, "numeric"))
        with self.assertRaisesRegex(ValueError, "publication"):
            advance.parse(text, "2023-04-27", target)
        with self.assertRaisesRegex(ValueError, "month"):
            advance.parse(text, "2023-04-28", advance.period(26))
        with self.assertRaisesRegex(ValueError, "direction"):
            advance.parse(text.replace("edged down", "moved"), "2023-04-28", target)
        flat = text.replace("edged down 0.1%", "was essentially unchanged")
        self.assertEqual(advance.parse(flat, "2023-04-28", target), (None, "qualitative"))
        fixed = text.replace("March.", "March (correction).")
        self.assertEqual(advance.parse(fixed, "2023-04-28", target), (-.1, "corrected"))

    def test_decline_missed_and_false_alarm(self):
        rows = [dict(advance=x, actual=y, flat=0, last=1, mean=-1)
                for x, y in [(-.3, -.2), (.1, -.1), (-.1, 0)]]
        result = advance.score(rows)
        self.assertEqual([result[k] for k in ("negative", "caught", "false_alarms", "wins")],
                         [2, 1, 1, 1])
        self.assertAlmostEqual(result["mae"]["advance"], .4/3)

    @unittest.skipUnless(os.getenv("GDP_PULSE"), "requires Canadian release archives")
    def test_first_print(self):
        root = Path(os.environ["GDP_PULSE"])
        levels = json.loads((root/"nowcast/levels.json").read_text())
        result = advance.replay(root/"advance", levels)
        self.assertEqual(result["scores"]["numeric"]["n"], 55)
        self.assertEqual(result["rows"][-1]["advance"], -.1)
        self.assertIsNone(result["rows"][-1]["actual"])
        october = result["rows"][-2]
        self.assertEqual(october["released"], "2026-12-23")
        self.assertAlmostEqual(october["actual"], 100 * (2390916/2386072-1))
        self.assertAlmostEqual(october["last"], 100 * (2383264/2390036-1))
        del levels["2026-09-29"]
        with self.assertRaisesRegex(ValueError, "consecutive"):
            advance.replay(root/"advance", levels)
