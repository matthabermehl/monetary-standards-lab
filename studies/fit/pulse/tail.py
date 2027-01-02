"""Complete the monthly release windows used by the Canadian advance study."""
import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path

from evidence.ingest.metadata import WDS, coordinate
from studies.fit.canada import panel
from studies.fit.disclosure import industry
from studies.fit.execution import pulse
from studies.fit.labour import wds
from studies.fit.signals import acquire


NOVEMBER = "2026-11-30"
DECEMBER = "2026-12-23"
MONTHS = ["2026-07-01", "2026-08-01", "2026-09-01", "2026-10-01"]


def november(folder, capture=False):
    spec = panel.Spec(industry.TABLE, (1, 1, 1, 1, 142),
                      ("Canada", panel.ANNUAL, "Chained (2017) dollars",
                       "All industries", panel.english_date(NOVEMBER)), frequency=6)
    requests = {
        "cube": (WDS+"getCubeMetadata", [dict(productId=industry.TABLE)]),
        "meta": (WDS+"getSeriesInfoFromCubePidCoord",
                 [dict(productId=industry.TABLE, coordinate=coordinate(spec.members))]),
    }

    def read(get):
        vector = acquire._vectors(get("cube"), {NOVEMBER: spec}, get("meta"))[NOVEMBER]
        requests["levels"] = (WDS+f"getDataFromVectorByReferencePeriodRange?vectorIds={vector}"
                              f"&startRefPeriod={MONTHS[0]}&endReferencePeriod={MONTHS[2]}", None)
        row, = get("levels")
        return industry.levels(row, spec, vector, MONTHS[:3])

    if capture:
        return wds.capture(folder, requests, read)
    return wds.replay(folder, requests, read, require_timezone=True)


def december(edition):
    content = edition.read_bytes()
    if sha256(content).hexdigest()+".json" != edition.name:
        raise ValueError("economy archive fingerprint mismatch")
    record = json.loads(content)
    if pulse.encode(record["requests"]) != pulse.encode(pulse.requests("economy")):
        raise ValueError("wrong archived economy request")
    close = datetime.fromisoformat(DECEMBER+"T23:59:59").replace(tzinfo=acquire.TORONTO)
    gdp = pulse.read(record["raw"], "economy", close)["gdp"]
    if (datetime.fromisoformat(gdp["release"]).astimezone(acquire.TORONTO).date().isoformat()
            != DECEMBER or [d for d, _ in gdp["points"][-4:]] != MONTHS):
        raise ValueError("expected the December 23 release through October 2026")
    return [v for _, v in gdp["points"][-4:]]


def complete(windows, november_levels, december_levels):
    days = sorted(windows)
    if len(days) != 141 or days[0] != industry.START or days[-1] != "2026-10-30":
        raise ValueError("expected March 2015 through October 2026 industry issues")
    result = windows | {NOVEMBER: november_levels, DECEMBER: december_levels}
    for i, day in enumerate(sorted(result)):
        reference = 2014*12 + 11 + i
        released = datetime.fromisoformat(day)
        lag = released.year*12 + released.month-1 - reference
        if lag not in (2, 3) or len(result[day]) != 3 + i % 3:
            raise ValueError("misaligned industry issue "+day)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("industry", "november", "economy", "output"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--capture", action="store_true")
    args = parser.parse_args()
    wds.outside_repository(args.output)
    data = complete(json.loads(args.industry.read_bytes()), november(args.november, args.capture),
                    december(args.economy))
    with args.output.open("x") as f:
        json.dump(data, f, sort_keys=True)


if __name__ == "__main__":
    main()
