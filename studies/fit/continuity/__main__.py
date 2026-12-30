"""Replay selected continuity and renewal diagnostics against dated Canadian outcomes."""
import argparse
import json
import os
from pathlib import Path

from studies.fit.labour.wds import outside_repository
from .fit import arguments
from .replay import HERE, run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    arguments(parser)
    parser.set_defaults(jobs=4)
    parser.add_argument("--calibration", type=Path, default=HERE / "calibration.json")
    args = vars(parser.parse_args())
    archive = args.pop("archive")
    outside_repository(archive)
    with open(archive, "x", opener=lambda path, flags: os.open(path, flags, 0o600)) as stream:
        report = run(**args, archive=stream)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
