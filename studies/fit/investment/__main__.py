"""Replay the eight calibrated specifications and matched controls offline."""
import argparse
import json
from pathlib import Path

from studies.fit.labour.wds import outside_repository
from .replay import HERE, run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("labour", "external", "wds", "cpi", "archive"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--fits", type=Path, default=HERE)
    args = parser.parse_args()
    outside_repository(args.archive)
    with args.archive.open("x") as out:
        report = run(args.labour, args.external, args.wds, args.cpi, out, args.fits)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
