"""Do between-release revisions to Canadian industry growth predict expenditure revisions?"""
import argparse
from datetime import datetime
from itertools import groupby, pairwise
from pathlib import Path
from statistics import mean

from evidence.ingest.metadata import WDS, coordinate, unique
from studies.fit.canada import panel
from studies.fit.disclosure import vintages
from studies.fit.labour import wds
from studies.fit.rolling import targets
from studies.fit.signals import acquire

TABLE = 36100491
START = "2015-03-03"  # first edition of the monthly archive


def between(dates, start, stop):
    days = sorted(d for d in dates if start <= d < stop)
    if len(set(days)) != 3 or len(days) != 3 or days[0] != start:
        raise ValueError("expected a simultaneous industry issue and two strictly earlier updates")
    return days


def levels(row, spec, vector, months):
    if (row["productId"], row["coordinate"], row["vectorId"]) != (
            TABLE, coordinate(spec.members), vector):
        raise ValueError("wrong industry series")
    results = {}
    for p in row["vectorDataPoint"]:
        m = p["refPer"]
        codes = tuple(p[k] for k in ("frequencyCode", "scalarFactorCode", "decimals",
                                     "symbolCode", "securityLevelCode", "statusCode"))
        if (m in results or p["refPerRaw"] != m or codes != (6, 6, 0, 0, 0, 0)
                or not p["value"] or p["value"] <= 0 or int(p["value"]) != p["value"]):
            raise ValueError(f"unusable monthly observation at {m}")
        results[m] = int(p["value"])
    if set(months) != results.keys():
        raise ValueError("incomplete or extra industry months")
    return [results[m] for m in months]


def load_industry(folder, pairs, capture):
    requests = {"cube": (WDS + "getCubeMetadata", [{"productId": TABLE}])}

    def read(get):
        cubes = get("cube")
        releases = unique(cubes[0]["dimension"], lambda d: d["dimensionNameEn"] == "Release")
        members = {datetime.strptime(m["memberNameEn"], "%B %d, %Y").date().isoformat():
                   m["memberId"] for m in releases["member"]}
        if len(members) != len(releases["member"]):
            raise ValueError("ambiguous release date")
        windows = {start: between(members, start, stop) for start, stop in pairs}
        days = [d for window in windows.values() for d in window]
        specs = {d: panel.Spec(TABLE, (1, 1, 1, 1, members[d]),
                               ("Canada", panel.ANNUAL, "Chained (2017) dollars",
                                "All industries", panel.english_date(d)), frequency=6)
                 for d in days}
        metadata = []
        for i in range(0, len(days), 50):
            key = f"metadata-{i}"
            requests[key] = (WDS + "getSeriesInfoFromCubePidCoord", [
                dict(productId=TABLE, coordinate=coordinate(specs[d].members))
                for d in days[i:i+50]])
            metadata.extend(get(key))
        vectors = acquire._vectors(cubes, specs, metadata)
        result = {}
        for (start, _), t in pairs.items():
            window = windows[start]
            months = panel.periods(6, t+1)[-3*(vintages.WINDOW+4):]
            requests[start] = (WDS + "getDataFromVectorByReferencePeriodRange?vectorIds="
                               + ",".join(str(vectors[d]) for d in window)
                               + f"&startRefPeriod={months[0]}&endReferencePeriod={months[-1]}", None)
            data = get(start)
            if len(data) != len(window):
                raise ValueError("unexpected vintage count")
            for d in window:
                row = unique(data, lambda r: r["vectorId"] == vectors[d])
                result[d] = levels(row, specs[d], vectors[d], months)
        return result

    if capture:
        return wds.capture(folder, requests, read)
    return wds.replay(folder, requests, read, require_timezone=True)


def growth(monthly, age):
    """Annual percent change for the quarter 'age' quarters before the new estimate."""
    end = len(monthly) - 3*(age-1)
    if age < 1 or end < 15 or end % 3:
        raise ValueError("missing full quarters")
    return 100 * (sum(monthly[end-3:end]) / sum(monthly[end-15:end-12]) - 1)


def forecasts(before, original, first, second, history):
    """Signed revisions in points. History contains only prior outcomes in this cell."""
    calendar = mean(history) if history else 0
    news = second-original
    return dict(flat=0, initial_gap=original-before, latest_gap=second-before,
                early_news=first-original, news=news, calendar=calendar,
                calendar_news=calendar+news)


def evaluate(panels, data):
    history = {}
    rows = []
    dates = sorted(panels)
    for start, stop in pairwise(dates):
        old, new = panels[start], panels[stop]
        if len(new) != len(old)+1:
            raise ValueError("nonconsecutive national accounts")
        t = len(old)-1
        fall = targets.quarter(t).endswith("Q2")
        if start >= START:
            days = between(data, start, stop)
        for age in range(1, vintages.WINDOW+1):
            before = vintages.growth(old, t+1-age, "Y")
            cell = history.setdefault((fall, age), [])
            if start >= START:
                rates = [growth(data[d], age) for d in days]
                predictions = forecasts(before, *rates, cell)
            actual = vintages.growth(new, t+1-age, "Y") - before
            if start >= START:
                rows.append(dict(start=start, first=days[1], second=days[2], release=stop,
                                 fall=int(fall), target=targets.quarter(t+1-age), age=age,
                                 before=before, industry_original=rates[0], industry_first=rates[1],
                                 industry_second=rates[2], history=len(cell), **predictions,
                                 actual=actual))
            cell.append(actual)
    return rows


def release_means(rows):
    """Match the expenditure calendar study's 12-release warm-up and signed estimand."""
    result = []
    for day, group in groupby(rows, key=lambda r: r["release"]):
        block = list(group)
        if [r["age"] for r in block] != list(range(1, vintages.WINDOW+1)):
            raise ValueError("incomplete industry window")
        if day >= "2016-03-01":  # 12 earlier national revisions, including December 2015
            means = {k: mean(r[k] for r in block) for k in ("actual", "calendar", "news")}
            result.append(dict(release=day, fall=block[0]["fall"], **means,
                               calendar_news=means["calendar"]+means["news"]))
    return result


def summarize(rows):
    latest = [r for r in rows if r["age"] == 1]
    other = [r for r in latest if r["release"][:4] not in ("2020", "2021")]
    for label, panel_rows in [("all", rows), ("latest", latest), ("latest_ex_2020_21", other)]:
        for group in (None, 0, 1):
            subset = [r for r in panel_rows if group is None or r["fall"] == group]
            mae = {k: round(mean(abs(r["actual"] - r[k]) for r in subset), 6)
                   for k in forecasts(0, 0, 0, 0, [])}
            yield dict(window=label, fall="both" if group is None else group, n=len(subset),
                       changed=sum(r["news"] != 0 for r in subset),
                       wins=sum(abs(r["news"]-r["actual"]) < abs(r["actual"]) for r in subset),
                       **mae)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("rolling", "volumes", "early", "cache", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--capture", action="store_true")
    args = parser.parse_args()
    wds.outside_repository(args.output)
    panels = vintages.load(args.rolling, args.volumes, args.early)
    dates = sorted(d for d in panels if d >= START)
    pairs = {(a, b): len(panels[a])-1 for a, b in pairwise(dates)}
    data = load_industry(args.cache, pairs, args.capture)
    rows = evaluate(panels, data)
    args.output.mkdir(mode=0o700, parents=True)
    vintages.write_csv(args.output / "signed.csv", release_means(rows))
    focus = [r for r in rows if r["release"] in ("2024-11-29", "2025-11-28")
             and "2023Q1" <= r["target"] <= "2025Q4"]
    vintages.write_csv(args.output / "cohort.csv", focus)
    vintages.write_csv(args.output / "leads.csv", rows)
    vintages.write_csv(args.output / "summary.csv", list(summarize(rows)))


if __name__ == "__main__":
    main()
