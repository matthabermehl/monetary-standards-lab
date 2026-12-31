"""Canadian first-release growth and dated history. No current-vintage actuals."""
import argparse
from pathlib import Path

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique
from studies.fit.canada import panel
from studies.fit.cpi import archive
from studies.fit.labour import wds


MEMBERS = {
    "Y": (30, "Gross domestic product at market prices"),
    "C": (2, "Household final consumption expenditure"),
    "N": (8, "Non-profit institutions serving households' final consumption expenditure"),
    "G": (9, "General governments final consumption expenditure"),
    "I": (10, "Gross fixed capital formation"),
    "BI": (11, "Business gross fixed capital formation"),
    "H": (12, "Residential structures"),
    "B": (13, "Non-residential structures, machinery and equipment"),
    "K": (15, "Machinery and equipment"),
    "IP": (16, "Intellectual property products"),
    "GI": (18, "General governments gross fixed capital formation"),
    "X": (23, "Exports of goods and services"),
    "M": (26, "Less: imports of goods and services"),
}
RELEASES = range(71, 91)  # 2014 Q4 to 2019 Q3 inclusive
DEVELOPMENT = range(72, 91)


def quarter(t):
    return f"{1997 + t//4}Q{1 + t%4}"


def release(t):
    if t not in RELEASES:
        raise ValueError("unavailable headline release")
    return panel.DATES[t-70]


def spec(t, k):
    member, label = MEMBERS[k]
    return panel.Spec(panel.VINTAGE, (1, 1, 1, member, t-61),
                      ("Canada", "Chained (2017) dollars", panel.ANNUAL, label,
                       panel.english_date(release(t))))


def metadata_requests():
    rows = [dict(productId=panel.VINTAGE, coordinate=coordinate(spec(t, k).members))
            for t in RELEASES for k in MEMBERS]
    return {"cube": (WDS+"getCubeMetadata", [dict(productId=panel.VINTAGE)])} | {
        str(i): (WDS+"getSeriesInfoFromCubePidCoord", rows[i:i+55]) for i in range(0, len(rows), 55)
    }


def metadata(get):
    cubes = get("cube")
    note = unique(cubes[0]["footnote"], lambda f: f["footnoteId"] == 2)
    if any(s not in note["footnotesEn"] for s in (panel.MARKER, panel.NEXT_BASE)):
        raise ValueError("recheck historical reference prices")
    vectors = [r for key in metadata_requests() if key != "cube" for r in get(key)]
    ids = {}
    for t in RELEASES:
        for k in MEMBERS:
            s = spec(t, k)
            vector = unique(vectors, lambda x: x["coordinate"] == coordinate(s.members))["vectorId"]
            if type(vector) is not int or vector <= 0 or vector in ids.values():
                raise ValueError("invalid or duplicate release vector")
            resolve_wds((k, s.table, vector, s.members, s.labels, 9, 6, 81, ""), cubes, vectors)
            ids[t, k] = vector
    return ids


def data_requests(ids):
    return {str(t): (WDS+"getDataFromVectorByReferencePeriodRange?vectorIds="
                      + ",".join(str(ids[t, k]) for k in MEMBERS)
                      + "&startRefPeriod=1997-01-01&endReferencePeriod=" + panel.periods(count=t+1)[-1],
                      None) for t in RELEASES}


def changes(previous, current):
    for row in (previous, current):
        if row.keys() != MEMBERS.keys() or any(not v.is_finite() or v <= 0 for v in row.values()):
            raise ValueError("expected complete positive volume levels")
    out = {k: float(100*(current[k]/previous[k]-1)) for k in MEMBERS}
    # Approximation only. Chain-volume components generally do not add up.
    for name, a, b in (("personal_proxy", "C", "N"), ("business_proxy", "B", "IP"),
                       ("government_proxy", "G", "GI")):
        out[name] = float(100*((current[a]+current[b])/(previous[a]+previous[b])-1))
    out["gap"] = out["C"]-out["Y"]
    return out


def read(get, ids):
    history = {}
    for t in RELEASES:
        rows = get(str(t))
        periods = panel.periods(count=t+1)
        if len(rows) != len(MEMBERS):
            raise ValueError("unexpected component count")
        series = {}
        for k in MEMBERS:
            s = spec(t, k)
            record = unique(rows, lambda x: x["vectorId"] == ids[t, k])
            if (record["productId"], record["coordinate"]) != (s.table, coordinate(s.members)):
                raise ValueError("wrong series or release")
            series[k] = panel.observations(s, record["vectorDataPoint"], periods)
        levels = [{k: series[k][q] for k in MEMBERS} for q in periods]
        history[t] = {i: changes(levels[i-1], levels[i]) for i in range(1, t+1)}
    return history


def load(folder, *, capture=False):
    wds.outside_repository(folder)
    def obtain(part, requests, reader):
        if capture:
            return wds.capture(folder / part, requests, reader)
        return wds.replay(folder / part, requests, reader, require_timezone=True)
    ids = obtain("metadata", metadata_requests(), metadata)
    return obtain("releases", data_requests(ids), lambda get: read(get, ids))


def actuals(history, cpi):
    prices = {k.replace("-", ""): v for k, v in archive.development_levels(cpi).items()}
    return {t: history[t][t] | {"CPI": 100*(prices[quarter(t)]/prices[quarter(t-4)]-1)}
            for t in DEVELOPMENT}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--capture", action="store_true")
    panel_history = load(**vars(parser.parse_args()))
    print(len(panel_history), "dated panels,", sum(map(len, panel_history.values())), "growth rows")
