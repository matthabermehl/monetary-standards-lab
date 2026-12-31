"""Publish counts for interrupted histories while leaving individual records private."""
import argparse
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path


def aggregate(report):
    output = deepcopy(report)
    for cases in output["laws"].values():
        for case in cases.values():
            failures = case["failures"]
            if failures and ("estimates" in case or "minus_fiscal" in case):
                raise ValueError("failed case has survivor statistics")
            if len({f["world"] for f in failures}) != len(failures) or len(failures) > case["worlds"]:
                raise ValueError("inconsistent failure count")
            counts = Counter((f["completed"], f["failure"]) for f in failures)
            case["failures"] = [dict(completed=t, reason=reason, count=count)
                                for (t, reason), count in sorted(counts.items())]
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    result = aggregate(json.loads(parser.parse_args().report.read_text()))
    print(json.dumps(result, indent=2, allow_nan=False))
