"""Capture and replay the national Statistics Canada housing demography inputs."""
import argparse
from dataclasses import asdict, dataclass
from datetime import date, datetime
from decimal import Decimal
import json
from pathlib import Path

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique
from studies.fit.canada.panel import Spec, quarter
from studies.fit.labour import wds


QUARTERS = tuple(f"{1997 + i // 4}-{1 + 3 * (i % 4):02d}-01" for i in range(91))
SCHOOL_YEARS = range(1995, 2019)
SERIES = {
    "total": Spec(17100009, (1,), ("Canada",), 21, 0, 249, 1),
    "immigrants": Spec(17100040, (1, 1), ("Canada", "Immigrants"), 9, 0, 249, 29850342),
    "temporary_change": Spec(17100040, (1, 5), ("Canada", "Net non-permanent residents"),
                             9, 0, 249, 29850346),
    "births": Spec(17100059, (1, 1), ("Canada", "Births"), 9, 0, 223, 62),
    "deaths": Spec(17100059, (1, 2), ("Canada", "Deaths"), 9, 0, 223, 77),
    "students": Spec(37100086, (1, 1, 3, 1, 1),
                     ("Canada", "Total, institution type", "International Students",
                      "Total, country of citizenship", "Total, gender"), 12, 0, 223, 79603155),
    "tuition_archive": Spec(37100160, (1, 3), ("Canada", "International undergraduate"),
                            12, 0, 75, 1138038830),
    "tuition": Spec(37100045, (1, 3), ("Canada", "International undergraduate"),
                    12, 0, 75, 96320854),
}
TABLES = tuple(sorted({spec.table for spec in SERIES.values()}))


def _range_request(annual, start, end):
    ids = ",".join(str(spec.vector) for spec in SERIES.values()
                   if (spec.frequency == 12) == annual)
    return (WDS + f"getDataFromVectorByReferencePeriodRange?vectorIds={ids}"
            f"&startRefPeriod={start}&endReferencePeriod={end}", None)


REQUESTS = {
    "cubes": (WDS + "getCubeMetadata", [{"productId": table} for table in TABLES]),
    "vectors": (WDS + "getSeriesInfoFromCubePidCoord", [
        {"productId": spec.table, "coordinate": coordinate(spec.members)}
        for spec in SERIES.values()
    ]),
    "quarters": _range_request(False, QUARTERS[0], "2019-09-30"),
    "school_years": _range_request(True, "1995-01-01", "2018-12-31"),
}


@dataclass(frozen=True, slots=True)
class Population:
    """Same-reference-quarter stock and flows with a completed-year enrolment proxy."""

    quarter: str
    total: int
    immigrants: int
    temporary_change: int
    students: int
    natural: int
    tuition: int
    student_school_year: str


def _metadata(cubes, vectors):
    if len(cubes) != len(TABLES) or len(vectors) != len(SERIES):
        raise ValueError("unexpected number of demographic metadata entries")
    for key, spec in SERIES.items():
        resolve_wds((key, spec.table, spec.vector, spec.members, spec.labels, spec.frequency,
                     spec.scale, spec.uom, ""), cubes, vectors)
    for table, phrase in (
        (17100009, "demographic change observed during the preceding quarter"),
        (37100086, "enrolments are based on program counts"),
    ):
        cube = unique(cubes, lambda row: int(row["productId"]) == table)
        if not any(phrase in note["footnotesEn"].lower() for note in cube["footnote"]):
            raise ValueError(f"recheck stock definition for {table}")


def _values(spec, item, expected, *, signed=False):
    if (int(item["productId"]), item["coordinate"], item["vectorId"]) != (
            spec.table, coordinate(spec.members), spec.vector):
        raise ValueError(f"unexpected demographic series for vector {spec.vector}")
    dates = set(expected)
    result = {}
    for row in item["vectorDataPoint"]:
        stamp, raw = row["refPer"], row["refPerRaw"]
        if stamp in result or stamp not in dates or (quarter(raw) != quarter(stamp)
                if spec.frequency == 9 else raw != stamp):
            raise ValueError(f"duplicate, wrong or out-of-window reference period for vector {spec.vector}")
        if (row["frequencyCode"], row["scalarFactorCode"], row["decimals"], row["symbolCode"],
            row["securityLevelCode"], row["statusCode"]) != (spec.frequency, spec.scale, 0, 0, 0, 0):
            raise ValueError(f"unusable status or precision for {stamp} in vector {spec.vector}")
        value = row["value"]
        if (type(value) not in (Decimal, int) or not Decimal(value).is_finite()
                or value != int(value) or (not signed and value < 0)):
            raise ValueError(f"invalid count or tuition for {stamp} in vector {spec.vector}")
        if datetime.fromisoformat(row["releaseTime"]).date() < date.fromisoformat(raw):
            raise ValueError(f"invalid release chronology for {stamp} in vector {spec.vector}")
        result[stamp] = int(value)
    if dates != result.keys():
        raise ValueError(f"incomplete historical slice for vector {spec.vector}")
    return result


def _quarterly(levels, students, tuition):
    result = []
    for stamp in QUARTERS:
        year, month = int(stamp[:4]), int(stamp[5:7])
        start = year - (2 if month < 7 else 1)
        total, enrolled, fee = levels["total"][stamp], students[start], tuition[start]
        if not (0 < enrolled <= total and fee > 0):
            raise ValueError(f"invalid population, enrolment or tuition in {stamp}")
        result.append(Population(
            quarter=quarter(stamp).replace("-", ""),
            total=total,
            immigrants=levels["immigrants"][stamp],
            temporary_change=levels["temporary_change"][stamp],
            students=enrolled,
            natural=levels["births"][stamp] - levels["deaths"][stamp],
            tuition=fee,
            student_school_year=f"{start}/{(start + 1) % 100:02d}",
        ))
    return tuple(result)


def _read(get):
    _metadata(get("cubes"), get("vectors"))
    quarters, years = get("quarters"), get("school_years")
    if len(quarters) != 5 or len(years) != 3:
        raise ValueError("unexpected number of demographic data entries")
    levels, annual = {}, {}
    for key, spec in SERIES.items():
        if spec.frequency == 12:
            first = 2006 if key == "tuition" else SCHOOL_YEARS.start
            stop = 2007 if key == "tuition_archive" else SCHOOL_YEARS.stop
            periods = tuple(f"{year}-01-01" for year in range(first, stop))
            item = unique(years, lambda row: row["vectorId"] == spec.vector)
            annual[key] = {int(stamp[:4]): value for stamp, value in
                           _values(spec, item, periods).items()}
        else:
            item = unique(quarters, lambda row: row["vectorId"] == spec.vector)
            levels[key] = _values(spec, item, QUARTERS, signed=key == "temporary_change")
    # Both tuition tables include 2006/07. Use the replacement series from that year.
    return _quarterly(levels, annual["students"], annual["tuition_archive"] | annual["tuition"])


def capture(folder: Path) -> tuple[Population, ...]:
    """Acquire only the permitted reference periods into a new directory outside Git."""
    return wds.capture(folder, REQUESTS, _read)


def load(folder: Path) -> tuple[Population, ...]:
    """Verify saved request identities and publisher bytes and replay without network access."""
    return wds.replay(folder, REQUESTS, _read, require_timezone=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--replay", action="store_true", help="verify an existing capture offline")
    args = parser.parse_args()
    rows = load(args.folder) if args.replay else capture(args.folder)
    print(json.dumps({"quarters": len(rows), "first": asdict(rows[0]), "last": asdict(rows[-1]),
                      "vectors": {key: spec.vector for key, spec in SERIES.items()}}, indent=2))


if __name__ == "__main__":
    main()
