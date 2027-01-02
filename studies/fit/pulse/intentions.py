"""Dated Canadian capital plans. All amounts are nominal CAD millions."""
import argparse
import csv
import io
import re
from datetime import datetime
from pathlib import Path
from statistics import mean
from zipfile import ZipFile

from studies.fit.execution.flexibility import airline

ARCHIVE = "https://www150.statcan.gc.ca/n1/tbl/csv/34100278-eng.zip"
INDUSTRIES = {"manufacturing": "Manufacturing [31-33]", "oil": "Oil and gas extraction [211]"}
# Release date, Daily table suffix, intention, preliminary prior year, revised two years back.
PRIVATE = [
    ("2015-07-06", "a", 171756.3, 184656.1, None),
    ("2016-05-10", "a", 157434.2, 173628.7, None),
    ("2017-02-28", "c", 149795.1, 152217.1, 173351.9),
    ("2018-02-28", "b", 148428.2, 150120.7, 153922.4),
    ("2019-02-28", "c", 161567.0, 157227.6, 156106.7),
    ("2020-02-27", "b", 177574.3, 176009.8, 172203.8),
    ("2021-02-26", "b", 159578.6, 151140.6, 181511.3),
    ("2022-02-25", "a", 181425.4, 168236.7, 155208.3),
]
# Same ordering. Letters record quality flags for each of the three amounts.
MANUFACTURING = [
    ("2015-07-06", "BB-", 17524.4, 17062.4, None),
    ("2016-05-10", "BBB", 17033.8, 19122.7, 17937.1),
    ("2017-02-28", "BBB", 15195.6, 15901.3, 18693.9),
    ("2018-02-28", "BBB", 15951.3, 15022.0, 16491.4),
    ("2019-02-28", "BBB", 19145.6, 18252.1, 15366.8),
    ("2020-02-27", "CBC", 22420.3, 22147.8, 21219.0),
    ("2021-02-26", "CBC", 20229.3, 18173.2, 23459.4),
    ("2022-02-25", "CBC", 21761.2, 21791.6, 20081.9),
    ("2023-02-28", "CBC", 27209.7, 24173.2, 25035.4),
    ("2024-02-27", "BBC", 36243.6, 27657.0, 26251.4),
    ("2025-02-26", "BBC", 38405.1, 33263.0, 28602.7),
    ("2026-02-25", "BBC", 33927.3, 34045.4, 34961.1),
]
OIL = [
    ("2015-07-06", "EB-", 55593.0, 68585.0, None),
    ("2016-05-10", "AAA", 36519.5, 49538.9, 76070.0),
    ("2017-02-28", "BBC", 36406.3, 35600.2, 51064.8),
    ("2018-02-28", "BAB", 33183.0, 37542.4, 37604.7),
    ("2019-02-28", "BBA", 36707.3, 36721.8, 40248.1),
    ("2020-02-27", "CBA", 33716.5, 33274.2, 37052.3),
    ("2021-02-26", "CBA", 22143.9, 21715.9, 33920.2),
    ("2022-02-25", "AAB", 29184.5, 23940.5, 21804.7),
    ("2023-02-28", "BBA", 35111.1, 31940.3, 24686.2),
    ("2024-02-27", "BBA", 42437.7, 39206.5, 35029.0),
    ("2025-02-26", "BBA", 46005.7, 42990.0, 39201.8),
    ("2026-02-25", "AAB", 43601.3, 42038.0, 43652.4),
]
SERIES = {"private": PRIVATE, "manufacturing": MANUFACTURING, "oil": OIL}


def source(name, entry):
    if name != "private":
        return ARCHIVE
    stamp = entry[0].replace("-", "")[2:]
    return f"https://www150.statcan.gc.ca/n1/daily-quotidien/{stamp}/t001{entry[1]}-eng.htm"


def verify(raw):
    """Cross-check the compact releases against external publisher downloads."""
    for row in PRIVATE:
        html = (raw / (row[0][:4]+".htm")).read_text(encoding="utf-8")
        table = html.split("Total, private capital expenditures")[1].split("</tr>")[0]
        numbers = re.findall(r"[0-9,]+\.\d", table)
        levels = [float(x.replace(",", "")) for x in numbers[:-1]]
        columns = re.findall(r'<th[^>]*id="hdt001r1c\d+"[^>]*>(\d{4})(?! to)', html)
        year = int(row[0][:4])
        if (columns != [str(y) for y in range(year-len(levels)+1, year+1)]
                or f'content="{row[0]}"' not in html or "millions of dollars" not in html
                or levels[::-1][:3] != [x for x in row[2:] if x is not None]):
            raise ValueError(f"Private release changed {row[0]}")
    expected = {(label, stamp, int(stamp[:4])-lag): (value, flags[lag])
                for name, label in INDUSTRIES.items()
                for stamp, flags, *levels in SERIES[name]
                for lag, value in enumerate(levels) if value is not None}
    with ZipFile(raw / "34100278.zip") as z, z.open("34100278.csv") as stream:
        for fields in csv.reader(io.TextIOWrapper(stream, encoding="utf-8-sig")):
            year, geo, _, item, label, release = fields[:6]
            if geo != "Canada" or item != "Capital expenditures" or label not in INDUSTRIES.values():
                continue
            stamp = datetime.strptime(release, "%B %d, %Y").date().isoformat()
            key = label, stamp, int(year)
            if key in expected and (fields[6:10] != ["Dollars", "81", "millions", "6"]
                                     or (float(fields[12]), fields[13]) != expected.pop(key)):
                raise ValueError(f"Industry release changed {key}")
    if expected:
        raise ValueError(f"Missing releases {expected}")


def survey(name):
    rows = SERIES[name]
    for i, (stamp, flags, plan, flat, _) in enumerate(rows[:-1]):
        year = int(stamp[:4])
        first = rows[i+1]
        later = rows[i+2] if i+2 < len(rows) else None
        if int(first[0][:4]) != year+1 or (later and int(later[0][:4]) != year+2):
            raise ValueError("Annual releases must be consecutive")
        actual = first[3]
        revised = later[4] if later else None
        yield dict(series=name, year=year, cutoff=stamp, flat=flat, plan=plan,
                   released=first[0], actual=actual, surprise=round(actual-plan, 1),
                   revision_date=later[0] if later else None, revised=revised,
                   revision=round(revised-actual, 1) if later else None,
                   plan_status=flags[0] if name != "private" else None,
                   origin_source=source(name, rows[i]), outcome_source=source(name, first),
                   revision_source=source(name, later) if later else None)


def issuer():
    rows = {r["year"]: r for r in airline()}
    for year, row in rows.items():
        # At Q3 of y-1 the last full-year statement covers y-2.
        prior = rows.get(year-2)
        if prior and prior["released"] >= row["cutoff"]:
            raise ValueError("Unavailable financial control")
        yield dict(**row, surprise=row["actual"]-row["plan"],
                   flat=prior["actual"] if prior else None,
                   flat_release=prior["released"] if prior else None,
                   flat_source=prior["outcome"] if prior else None)


def compare(group, rows, arms=("flat", "plan"), target="actual"):
    for arm in arms:
        gaps = [r[target]-r[arm] for r in rows]
        control = [abs(r[target]-r[arms[0]]) for r in rows]
        yield dict(group=group, target=target, arm=arm, n=len(rows),
                   mae=mean(map(abs, gaps)), mean_error=mean(gaps),
                   beats_control=sum(abs(e) < c for e, c in zip(gaps, control)))


def scores():
    for name in SERIES:
        rows = list(survey(name))
        matched = [r for r in rows if r["revised"] is not None]
        yield from compare(name, rows)
        yield from compare(name+"_matched", matched)
        yield from compare(name+"_revised", matched, target="revised")
        yield from compare(name+"_from_2017", [r for r in rows if r["year"] >= 2017])
        yield from compare(name+"_without_2020", [r for r in rows if r["year"] != 2020])
    rows = list(issuer())
    yield from compare("issuer", rows, ("trailing", "financial", "plan"))
    yield from compare("issuer_flat", [r for r in rows if r["flat"] is not None],
                       ("flat", "trailing", "financial", "plan"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify", type=Path, help="folder of archived releases")
    args = parser.parse_args()
    if args.verify:
        verify(args.verify)
    args.output.mkdir(parents=True, exist_ok=True)
    for name, rows in [("survey", [r for key in SERIES for r in survey(key)]),
                       ("issuer", list(issuer())), ("scores", list(scores()))]:
        with (args.output / f"{name}.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    main()
