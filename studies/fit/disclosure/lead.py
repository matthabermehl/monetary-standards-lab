"""Replay annual Canadian GDP disclosures and their transfer to individual quarters."""
import argparse
from datetime import date, datetime, timezone
from hashlib import sha256
import html
import json
from pathlib import Path
import re
from statistics import mean
import subprocess

from studies.fit.labour import wds
from studies.fit.rolling.targets import quarter
from . import vintages


PAGES = ("131108b 141105a 151110a 161109a 171108b 181108a 191107a "
         "201109b 211109a 221108a 231108b 241107a 251106a 261105a").split()


def extract(page, day):
    """Read the national real rate in The Daily, never a provincial or nominal rate."""
    year = date.fromisoformat(day).year - 1
    text = " ".join(html.unescape(re.sub("<[^>]+>", "", page)).split())
    if (f"Provincial and territorial economic accounts, {year}" not in text
            or f"Released: {day}" not in text):
        raise ValueError("wrong dated provincial release")
    if year == 2012:
        pattern = r"Nationally, real gross domestic product \(GDP\) increased "
    elif year == 2013:
        pattern = r"Nationally, real GDP rose "
    else:
        pattern = f"Real GDP – Canada {year} "
    matches = re.findall(pattern + r"(-?\d+\.\d)%", text)
    if len(matches) != 1:
        raise ValueError("ambiguous national real GDP disclosure")
    return float(matches[0])


def releases(folder, capture=False):
    wds.outside_repository(folder)
    manifest = folder / "receipts.json"
    if capture:
        folder.mkdir(mode=0o700, parents=True)
        receipts = []
    else:
        receipts = json.loads(manifest.read_text())
        if len(receipts) != len(PAGES):
            raise ValueError("incomplete archive")
    records = []
    for i, code in enumerate(PAGES):
        day = datetime.strptime(code[:6], "%y%m%d").date()
        url = f"https://www150.statcan.gc.ca/n1/daily-quotidien/{code[:6]}/dq{code}-eng.htm"
        path = folder / f"{day.year}.htm"
        if capture:
            data = subprocess.check_output(["curl", "-fsSL", "--max-time", "35", "--retry", "2", url])
            receipts.append(dict(url=url, retrieved=datetime.now(timezone.utc).isoformat(),
                                 sha256=sha256(data).hexdigest()))
            path.write_bytes(data)
        else:
            data = path.read_bytes()
        receipt = receipts[i]
        if (receipt["url"] != url or receipt["sha256"] != sha256(data).hexdigest()
                or datetime.fromisoformat(receipt["retrieved"]).utcoffset() is None):
            raise ValueError("changed source or receipt")
        rate = extract(data.decode(), day.isoformat())
        records.append((day.isoformat(), rate, url))
    if capture:
        manifest.write_text(json.dumps(receipts, indent=2) + "\n")
    return records


def annual(rows, year):
    stop = (year + 1 - 1997) * 4
    if not 8 <= stop <= len(rows):
        raise ValueError("need two full calendar years")
    earlier, later = (sum(float(r["Y"]) for r in rows[i:i+4]) for i in (stop-8, stop-4))
    return 100 * (later / earlier - 1)


def compare(previous, old, day, rate, release, new, history_shift=0.0):
    cutoff = date.fromisoformat(day)
    y = cutoff.year
    end = (y - 1997) * 4
    if not (date(y, 6, 30) < date.fromisoformat(previous) <= date(y, 9, 30) < cutoff
            < date.fromisoformat(release) <= date(y, 12, 31)
            and len(old) == end + 2 and len(new) == end + 3):
        raise ValueError("need a disclosure strictly between Q2 and Q3 editions")
    before = annual(old, y-1)
    # Compare headlines at their common precision. Carry the same shift to all four rates.
    shift = round(rate - round(before, 1), 1)
    calls = {t: vintages.growth(old, t, "Y") for t in range(len(old)-vintages.WINDOW, len(old))}
    after = annual(new, y-1)
    quarters, unchanged = [], []
    for t, prior in calls.items():
        actual = vintages.growth(new, t, "Y")
        if not end-4 <= t < end:
            unchanged.append(abs(actual-prior))
            continue
        quarters.append(dict(quarter=quarter(t), prior=prior, adjusted=prior+shift,
                             history=prior+history_shift, history_error=abs(actual-(prior+history_shift)),
                             actual=actual, prior_error=abs(actual-prior),
                             adjusted_error=abs(actual-(prior+shift)),
                             same_direction=shift*(actual-prior) > 0))
    return dict(calendar_year=y-1, previous=previous, day=day, release=release,
                days=(date.fromisoformat(release)-cutoff).days, before=before,
                headline=rate, after=after, shift=shift, history_shift=history_shift,
                prior_error=abs(after-before),
                headline_error=abs(after-rate), quarters=quarters,
                window_prior=mean(unchanged + [q["prior_error"] for q in quarters]),
                window_adjusted=mean(unchanged + [q["adjusted_error"] for q in quarters]))


def summary(rows):
    quarters = [q for row in rows for q in row["quarters"]]
    return dict(events=len(rows), prior_mae=mean(r["prior_error"] for r in rows),
                headline_mae=mean(r["headline_error"] for r in rows),
                losses=sum(r["headline_error"] > r["prior_error"] for r in rows),
                headline_matches=sum(round(r["after"], 1) == r["headline"] for r in rows),
                prior_matches=sum(round(r["after"], 1) == round(r["before"], 1) for r in rows),
                quarters=len(quarters), shifted=4*sum(r["shift"] != 0 for r in rows),
                same_direction=sum(q["same_direction"] for q in quarters),
                quarter_prior_mae=mean(q["prior_error"] for q in quarters),
                quarter_history_mae=mean(q["history_error"] for q in quarters),
                quarter_adjusted_mae=mean(q["adjusted_error"] for q in quarters),
                window_prior_mae=mean(r["window_prior"] for r in rows),
                window_adjusted_mae=mean(r["window_adjusted"] for r in rows),
                quarter_wins=sum(q["adjusted_error"] < q["prior_error"] for q in quarters),
                quarter_losses=sum(q["adjusted_error"] > q["prior_error"] for q in quarters))


def study(panels, records):
    rows = []
    for day, rate, url in records:
        previous = max(d for d in panels if d < day)
        release = min(d for d in panels if d >= day)
        if rows and rows[-1]["release"] >= day:
            raise ValueError("earlier outcome unavailable at the cutoff")
        history = [q["actual"]-q["prior"] for r in rows for q in r["quarters"]]
        row = compare(previous, panels[previous], day, rate, release, panels[release],
                      mean(history) if history else 0.0)
        row["major"] = row["window_prior"] >= vintages.MAJOR
        rows.append(dict(row, url=url))
    groups = dict(all=rows, earlier=[r for r in rows if r["day"] < "2014"],
                  same_day=[r for r in rows if "2014" <= r["day"] < "2020"],
                  later=[r for r in rows if r["day"] >= "2020"])
    return dict(summary={k: summary(group) for k, group in groups.items()}, events=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("rolling", "volumes", "early", "annual"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--capture", action="store_true", help="fetch The Daily into a fresh folder")
    args = parser.parse_args()
    records = releases(args.annual, args.capture)
    panels = vintages.load(args.rolling, args.volumes, args.early)
    print(json.dumps(study(panels, records), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
