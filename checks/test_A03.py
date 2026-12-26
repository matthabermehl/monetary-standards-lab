"""Run the bundled BeforeIT replay through its normal offline entry point."""

import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
REPLAY = ROOT / "benchmarks/beforeit/replay.py"


class BeforeITTest(unittest.TestCase):
    def test_bundled_benchmark(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "replay"
            result = subprocess.run(
                [sys.executable, "-B", str(REPLAY), str(output)],
                cwd=ROOT, capture_output=True, text=True, timeout=300,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            run = json.loads((output / "run.json").read_text())
            self.assertEqual(run["iterations"], 2)
            self.assertEqual(run["agents"], 29_916)
            self.assertEqual(run["austria_matlab_horizons"], [1, 5])
            self.assertEqual(run["austria_matlab_comparisons"], 54)
            with (output / "italy-1.csv").open(newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual([int(row["quarter"]) for row in rows], list(range(1, 51)))
            self.assertEqual(
                (output / "italy-1.csv").read_bytes(),
                (output / "italy-2.csv").read_bytes(),
            )

    def test_invalid_evidence_is_rejected(self):
        sys.path.insert(0, str(REPLAY.parent))
        try:
            from replay import check_accounts, check_austria, check_fixture
        finally:
            sys.path.pop(0)
        with tempfile.TemporaryDirectory() as temp:
            accounts = Path(temp) / "italy.csv"
            fields = (
                "quarter,nominal_gdp,nominal_household_consumption,nominal_government_consumption,"
                "nominal_capitalformation,nominal_exports,nominal_imports,"
                "real_gdp,real_household_consumption,real_government_consumption,"
                "real_capitalformation,real_exports,real_imports,"
                "nominal_gva,compensation_employees,operating_surplus,taxes_production,"
                "central_bank_equity,foreign_deposits,government_debt,bank_position,"
                "firm_deposits,household_deposits,bank_equity,firm_loans"
            )
            values = "100,50,20,20,30,20,100,50,20,20,30,20,80,50,20,10,5,10,20,5,7,8,9,19"
            accounts.write_text(fields + "\n" + "".join(f"{q},{values}\n" for q in range(1, 51)))
            check_accounts(accounts)
            accounts.write_text(accounts.read_text().replace("\n30,100,50,", "\n30,101,50,"))
            with self.assertRaisesRegex(ValueError, "GDP mismatch at quarter 30"):
                check_accounts(accounts)
            with self.assertRaisesRegex(ValueError, "Missing benchmark fixture"):
                check_fixture(Path(temp) / "output_t5.mat", "ignored")
            log = Path(temp) / "austria.log"
            log.touch()
            with self.assertRaisesRegex(ValueError, "Missing successful Austria"):
                check_austria(log)
