"""Canadian first-published monthly orders and railway freight signals."""
import argparse
from datetime import date, datetime
from html import unescape
import json
from pathlib import Path
import re
from statistics import mean
import subprocess

from studies.fit.labour import wds
from studies.fit.pulse import regime

BASE = "https://www150.statcan.gc.ca/n1/daily-quotidien/"


def table_name(page):
    return re.search(r'href="(t\d+[a-z]\d*-eng.htm)"[^<]{0,100}<span[^<]+</span>\s*'
                     r'<span[^\n]*?Manufacturing: Principal statistics', page)[1]


def capture(root, seed):
    """Follow The Daily's own links back to the first 2015 reference month."""
    stamp = seed
    while stamp >= "150301a":
        def get(name, local):
            path = root/local
            if not path.exists():
                data = subprocess.check_output(["curl", "-fsSL", "--max-time", "30", "--retry", "2",
                                                BASE + stamp[:6] + "/" + name])
                path.write_bytes(data)
            return path.read_text()

        name = f"dq{stamp}-eng.htm"
        page = get(name, name)
        if "Manufacturing: Principal statistics" in page:
            table = table_name(page)
            get(table, stamp + table)
        previous = re.search(r'href="[^"]*dq(\d{6}[a-z])-eng.htm">Previous release', page)[1]
        if previous >= stamp:
            raise ValueError(stamp)
        stamp = previous


def plain(page):
    return " ".join(unescape(re.sub("<[^>]+>", "", page)).split())


def rail(text):
    match = re.search(r"Railway carloadings, total tonnage [^%]{1,85}?([-+]?\d+\.\d+)% \(12-month change\)", text)
    if match:
        return float(match[1])
    early = re.search(r"volume of rail freight carried in Canada totalled [^%]+? (down|up) "
                      r"(\d+\.\d+)% from the same month", text)
    if not early:
        raise ValueError(text[:220])
    return float(early[2]) * (-1 if early[1] == "down" else 1)


def orders(table, period):
    header = plain(re.search(r'<th [^>]*id="hdt\d+r1c5"[^>]*>(.*?)</th>', table, re.S)[1])
    preliminary = re.search(r'<th [^>]*id="hdt\d+r1c4"[^>]*>(.*?)</th>', table, re.S)[1]
    if (not header.endswith(" to "+period) or "Seasonally adjusted" not in table
            or 'title="preliminary"' not in preliminary):
        raise ValueError(header)
    result = {}
    for label, key in [("New orders", "orders_mom"), ("Unfilled orders", "unfilled_mom")]:
        row = re.search(r">"+label+r"</th>(.*?)</tr>", table, re.S)[1]
        cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
        prior, current, change = [float(plain(re.sub(r"<sup>.*?</sup>", "", cell)).replace(",", ""))
                                  for cell in cells[1:4]]
        if abs(100*(current/prior-1) - change) > .06:
            raise ValueError((period, label, prior, current, change))
        result[key] = change
        result[key+"_caution"] = "use with caution" in cells[2]
    return result


def extract(root):
    series = []
    for path in sorted(root.glob("dq*-eng.htm")):
        page = path.read_text()
        title = plain(re.search(r"<h1[^>]*>(.*?)</h1>", page)[1])
        subject, period = title.removesuffix(" (final)").split(", ")
        day = re.search(r"Released: (\d{4}-\d\d-\d\d)", plain(page))[1]
        stamp = path.name[2:9]
        if date.fromisoformat(day).strftime("%y%m%d") != stamp[:6]:
            raise ValueError(path)
        url = BASE + stamp[:6] + "/"
        row = dict(released=day, period=datetime.strptime(period, "%B %Y").strftime("%Y-%m"),
                   source=url+path.name)
        if subject == "Railway carloadings":
            row.update(rail_yoy=rail(plain(page).split("Released:")[-1]))
        elif subject == "Monthly Survey of Manufacturing":
            table = table_name(page)
            local = stamp+table
            row.update(table=url+table, **orders((root/local).read_text(), period))
        else:
            raise ValueError(title)
        series.append(row)
    expected = [f"{2015+i//12}-{i%12+1:02d}" for i in range(142)]
    for key in ["orders_mom", "rail_yoy"]:
        if [r["period"] for r in series if key in r] != expected:
            raise ValueError(key)
    return series


def latest(series, key, day):
    cutoff = date.fromisoformat(day)
    return max((r for r in series if key in r and
                0 <= (cutoff-date.fromisoformat(r["released"])).days <= 45),
               default=None, key=lambda r: r["released"])


def replay(series, calls, prints):
    actual = {r["period"]: r for r in prints}
    rows = []
    for c in calls:
        first = actual[c["target"]]
        y = first["growth"] < 0
        if (not c["cutoff"] < first["release"] == c["release"]
                or y != (c["outcome"] == "contraction")):
            raise ValueError("GDP timing or outcome mismatch")
        p = c["probabilities"]["contraction"]
        row = dict(target=c["target"], stage=c["stage"], cutoff=c["cutoff"],
                   release=c["release"], contraction=y, bridge=p, inputs={})
        votes = {}
        for key in ("orders_mom", "rail_yoy", "unfilled_mom"):
            r = latest(series, key, c["cutoff"])
            if r is not None:
                row["inputs"][key] = r["released"]
                votes[key] = 1 if r[key] < 0 else -1
        if {"orders_mom", "rail_yoy"} <= votes.keys():
            votes["joint"] = (votes["orders_mom"] + votes["rail_yoy"])/2
        for key, vote in votes.items():
            row[key] = min(1, max(0, p + .1*vote))
        rows.append(row)
    return rows


def score(rows, key):
    sample = [r for r in rows if key in r]
    result = dict(n=len(sample), contractions=sum(r["contraction"] for r in sample))
    losses = {}
    for field in ("bridge", key):
        losses[field] = [(r[field]-r["contraction"])**2 for r in sample]
        result[field] = dict(brier=mean(losses[field]), mean_probability=mean(r[field] for r in sample),
                             hits=sum(r[field] >= 1/3 and r["contraction"] for r in sample),
                             false_alarms=sum(r[field] >= 1/3 and not r["contraction"] for r in sample))
    delta = [a-b for a, b in zip(losses["bridge"], losses[key], strict=True)]
    result.update(improvement=mean(delta), interval90=regime.interval(delta, 4))
    return result


def build(series, conditional, regimes):
    rows = replay(series, conditional["rows"], regimes["activity"]["forecasts"])
    scores = []
    for stage in range(3):
        for omit in (False, True):
            sample = [r for r in rows if r["stage"] == stage and
                      not (omit and r["target"][:4] in ("2020", "2021"))]
            for key in ("orders_mom", "rail_yoy", "joint", "unfilled_mom"):
                scores.append(dict(stage=stage, omit_2020_21=omit, signal=key, **score(sample, key)))
    return dict(scores=scores, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pulse", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--capture", action="store_true")
    args = parser.parse_args()
    wds.outside_repository(args.out)
    raw = args.out/"raw"
    if args.capture:
        raw.mkdir(parents=True, exist_ok=True)
        for seed in ("261214b", "261222c"):
            capture(raw, seed)
    observed = extract(raw)
    report = build(observed, json.loads((args.pulse/"conditional/report.json").read_text()),
                   json.loads((args.pulse/"regime/regime.json").read_text()))
    for name, data in [("series", observed), ("report", report)]:
        (args.out/f"{name}.json").write_text(json.dumps(data, allow_nan=False, indent=2)+"\n")
