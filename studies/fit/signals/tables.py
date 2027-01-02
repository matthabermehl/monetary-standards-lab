"""Export aggregate loss tables and derived GDP forecast errors from an existing score."""
import argparse
import csv
from pathlib import Path
from studies.fit.labour.wds import outside_repository
from studies.fit.yearahead.replay import read
from .panel import digest


def export(archive, output):
    outside_repository(output)
    scored = read(archive / "scores.json")
    calls = read(archive / "forecasts.json")
    if digest(calls) != scored["seal"]:
        raise ValueError("forecast ledger changed")
    output.mkdir(parents=True, exist_ok=False)
    with (output / "measures.csv").open("x", newline="") as f:
        data = csv.writer(f, lineterminator="\n")
        columns = (
            "n",
            "mae",
            "bias",
            "rmse",
            "hits80",
            "width80",
            "hits95",
            "width95",
            "declines",
            "caught",
            "false",
            "adjacent_hits",
            "adjacent_n",
            "relative_hits",
        )
        data.writerow(["window", "series", "method", "vintage", *columns])
        for role, series in scored["measures"].items():
            for key, record in series.items():
                for method, results in record["all"].items():
                    for vintage, r in results.items():
                        data.writerow(
                            [
                                role,
                                key,
                                method,
                                vintage,
                                *(round(r[k], 6) if k in r else "" for k in columns),
                            ]
                        )
    with (output / "gdp-errors.csv").open("x", newline="") as f:
        data = csv.writer(f, lineterminator="\n")
        methods = ("core", "persist", "ar", "fixed", "rolling", "step", "trailing", "population")
        data.writerow(["window", "issue", "target", "first_release", "vintage", *methods])
        for role, series in scored["measures"].items():
            for q in series["Y"]["origins"]:
                r = scored["outcomes"][q]
                for vintage in ("first", "revised"):
                    y = r[vintage]["Y"]
                    data.writerow(
                        [
                            role,
                            q,
                            r["target"],
                            r["release"],
                            vintage,
                            *(
                                round(calls[q]["methods"][m]["Y"]["point"] - y, 6)
                                if m in calls[q]["methods"]
                                else ""
                                for m in methods
                            ),
                        ]
                    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    export(args.archive, args.output)
