"""Capture and replay the 1995 Q1–2019 Q3 WTI spot price benchmark."""
import argparse
from contextlib import ExitStack
import csv
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import io
import json
from pathlib import Path
from statistics import mean
import subprocess

from studies.fit.labour.wds import outside_repository


SOURCE_URL = (
    "https://www.eia.gov/tools/glossary/index.php?"
    "id=West+Texas+Intermediate+%28WTI+-+Cushing%29"
)
VALUES_URL = (
    "https://fred.stlouisfed.org/graph/fredgraph.csv?"
    "id=MCOILWTICO&cosd=1995-01-01&coed=2019-09-30"
)
PERIODS = tuple(f"{year:04d}-{month:02d}-01"
                for year in range(1995, 2020)
                for month in range(1, 13 if year < 2019 else 10))
FILES = {"source.html": SOURCE_URL, "levels.csv": VALUES_URL}


def _validate_source(raw):
    if (b"West Texas Intermediate (WTI - Cushing)" not in raw
            or b"domestic spot market at Cushing, Oklahoma" not in raw):
        raise ValueError("unexpected EIA WTI spot price definition")


def quarterly(raw):
    """Return arithmetic means of three published monthly USD/barrel levels."""
    records = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    if next(records, None) != ["observation_date", "MCOILWTICO"]:
        raise ValueError("unexpected monthly WTI series header")
    months = {}
    permitted = set(PERIODS)
    for row in records:
        if len(row) != 2:
            raise ValueError("invalid monthly WTI row")
        month, value = row
        if month not in permitted or month in months:
            raise ValueError(f"unexpected or duplicate WTI month {month}")
        try:
            price = Decimal(value)
        except InvalidOperation as exc:
            raise ValueError(f"invalid WTI price at {month}") from exc
        if not price.is_finite() or not 0 < price:
            raise ValueError(f"invalid WTI price at {month}")
        months[month] = price
    if months.keys() != permitted:
        raise ValueError("missing WTI month")
    levels = {}
    for i in range(0, len(PERIODS), 3):
        first_month = PERIODS[i]
        quarter = f"{first_month[:4]}Q{(int(first_month[5:7]) - 1) // 3 + 1}"
        levels[quarter] = float(mean(months[month] for month in PERIODS[i:i + 3]))
    return {"oil": levels}


def _download(url):
    return subprocess.check_output([
        "curl", "--fail", "--silent", "--show-error", "--retry", "2",
        "--max-time", "45", "--max-filesize", "2000000", url,
    ])


def _identity(name, raw):
    return {"url": FILES[name], "sha256": sha256(raw).hexdigest()}


def capture(folder: Path):
    """Save and fingerprint a fresh external archive after validating the slice."""
    outside_repository(folder)
    if folder.exists():
        raise ValueError("choose a new capture folder")
    responses = {}
    receipts = {}

    def get(name):
        raw = _download(FILES[name])
        responses[name] = raw
        receipts[name] = _identity(name, raw) | {
            "retrieved_utc": datetime.now(timezone.utc).isoformat()
        }
        return raw

    _validate_source(get("source.html"))
    result = quarterly(get("levels.csv"))
    with ExitStack() as rollback:
        folder.mkdir(mode=0o700, parents=True)
        rollback.callback(folder.rmdir)
        for name, raw in responses.items():
            path = folder / name
            with path.open("xb") as target:
                rollback.callback(path.unlink, missing_ok=True)
                target.write(raw)
        path = folder / "capture.json"
        with path.open("x", encoding="utf-8") as target:
            rollback.callback(path.unlink, missing_ok=True)
            json.dump(receipts, target, indent=2)
            target.write("\n")
        rollback.pop_all()
    return result


def load(folder: Path) -> dict[str, dict[str, float]]:
    """Replay the captured source definition and bounded monthly series."""
    outside_repository(folder)
    receipts = json.loads((folder / "capture.json").read_text(encoding="utf-8"))
    if receipts.keys() != FILES.keys():
        raise ValueError("unexpected oil capture entries")

    def get(name):
        raw = (folder / name).read_bytes()
        receipt = receipts[name]
        if any(receipt.get(k) != v for k, v in _identity(name, raw).items()):
            raise ValueError(f"changed request or response fingerprint for {name}")
        if datetime.fromisoformat(receipt["retrieved_utc"]).utcoffset() is None:
            raise ValueError(f"missing retrieval time zone for {name}")
        return raw

    _validate_source(get("source.html"))
    return quarterly(get("levels.csv"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="private capture directory outside Git")
    parser.add_argument("--offline", action="store_true", help="verify an existing capture")
    args = parser.parse_args()
    if not args.offline:
        capture(args.folder)
    levels = load(args.folder)["oil"]
    print(json.dumps({"first": min(levels), "last": max(levels),
                      "quarters": len(levels), "unit": "USD per barrel"}))


if __name__ == "__main__":
    main()
