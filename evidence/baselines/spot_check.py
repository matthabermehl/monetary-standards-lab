"""Verify the frozen development CPI spot checks without emitting observation values."""
import argparse
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import subprocess
import sys

CATALOG = Path(__file__).resolve().parents[1] / "catalog"
sys.path.insert(0, str(CATALOG))

from capture_cpi_keys import DEVELOPMENT_URL, strip_wds_response

MONTHS = frozenset((
    "2015-04", "2016-03", "2016-04", "2016-09", "2017-08", "2017-09",
    "2016-12", "2017-11", "2017-12", "2017-06", "2018-05", "2018-06",
    "2018-03", "2019-02", "2019-03", "2018-09", "2019-08", "2019-09",
))
PUBLISHER_DIGEST = "16801db1c7e9032f8ae77398f0842b7b22b920a41ce69e9d4bdc7bccd29944b9"
RELEASES = ("160520", "171020", "180126", "180720", "190417", "191016")


def calculate_digest(raw):
    if len(raw) > 100000:
        raise ValueError("oversize response")
    strip_wds_response(raw)
    payload = json.loads(raw, parse_float=Decimal)
    if isinstance(payload, list):
        payload = payload[0]
    series = payload["object"]["vectorDataPoint"]
    lines = []
    for row in series:
        month = row["refPer"][:7]
        if month in MONTHS:
            value = Decimal(str(row["value"])) * 10
            if (row["statusCode"], row["securityLevelCode"]) != (0, 0):
                raise ValueError("unusable publisher observation")
            if not value.is_finite() or value <= 0 or value != value.to_integral_value():
                raise ValueError("invalid index scale")
            lines.append(f"{month}={int(value)}\n")
    if len(lines) != len(MONTHS):
        raise ValueError("missing publisher spot-check month")
    return hashlib.sha256("".join(sorted(lines)).encode("ascii")).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group(required=True)
    options.add_argument("--live", action="store_true")
    options.add_argument("--stdin", action="store_true", help="Read a local test stream")
    args = parser.parse_args()
    try:
        if args.live:
            response = subprocess.run([
                "curl", "--fail", "--silent", "--show-error", "--max-time", "20",
                "--max-filesize", "100000", DEVELOPMENT_URL,
            ], capture_output=True)
            if response.returncode:
                sys.exit("CPI development endpoint request failed.")
            raw = response.stdout
        else:
            raw = sys.stdin.buffer.read(100001)
        digest = calculate_digest(raw)
    except (ValueError, TypeError, KeyError, IndexError, ArithmeticError, OSError):
        sys.exit("invalid CPI slice or unusable spot-check observation")
    if digest != PUBLISHER_DIGEST:
        sys.exit("publisher comparison failed against frozen Daily-table evidence")
    print(json.dumps({
        "status": "verified", "series": 41690973, "compared_months": len(MONTHS),
        "independent_release_tables": len(RELEASES), "sha256": digest,
    }, indent=2))


if __name__ == "__main__":
    main()
