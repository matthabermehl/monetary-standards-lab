"""Offline Canadian productivity replay. Print aggregate results to stdout."""
import argparse
import json
from pathlib import Path

from .replay import run
from .wds import outside_repository


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("directory", "wds", "cpi", "archive"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    outside_repository(args.archive)
    with args.archive.open("x") as output:
        report = run(args.directory, args.wds, args.cpi, output)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
