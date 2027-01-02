"""Compare dated Canadian GDP advances with the following industry's first print."""
import argparse
import calendar
from datetime import date, datetime, timezone
from hashlib import sha256
from html import unescape
import json
from pathlib import Path
import re
import subprocess
from statistics import mean

from studies.fit.labour import wds

SPECIAL = "https://www150.statcan.gc.ca/n1/pub/11-621-m/11-621-m2022010-eng.htm"


def period(offset):
    year, month = divmod(2020 * 12 + 11 + offset, 12)
    return date(year, month + 1, 1)


def parse(page, day, target):
    if not re.search(r'<meta name="dcterms.issued"[^>]*content="' + day + '"', page):
        raise ValueError(day + " publication mismatch")
    body = " ".join(unescape(re.sub(r"<[^>]*>", " ", page)).split())
    reference = date.fromordinal(target.toordinal() - 1)
    title = f"Gross domestic product by industry, {calendar.month_name[reference.month]} {reference.year}"
    if title not in body or date.fromisoformat(day) <= target:
        raise ValueError(day + " wrong industry month")
    if day == "2022-06-30" and "11-621-M2022010" in page and target == date(2022, 5, 1):
        # The maintenance notice links to a separate issue. Hand-checked real GDP.
        return -0.2, "manual"
    pattern = r"(?:Preliminary|Advanced?|Early) information indicates .*?[.](?=\s|$)"
    leads = [s for s in re.findall(pattern, body, re.I) if "real GDP" in s
             and re.search(r"\b" + calendar.month_name[target.month] + r"\b", s)]
    if len(leads) != 1:
        raise ValueError(day + " unresolved advance")
    lead = leads[0]
    if "essentially unchanged" in lead and "%" not in lead:
        return None, "qualitative"
    match = re.search(r"(\d+\.\d+)%", lead)
    if not match:
        raise ValueError(day + " missing magnitude")
    # Some 2021 issues put the direction just after the number.
    fragment = lead[:match.end() + 11]
    up = re.search(r"\b(?:increase|increased|expansion|up|rose|grew)\b", fragment)
    down = re.search(r"\b(?:decrease|decreased|decline|declined|down|fell)\b", fragment)
    if bool(up) == bool(down):
        raise ValueError(day + " unclear direction")
    return float(match[1]) * (-1 if down else 1), "corrected" if "correction" in lead else "numeric"


def score(rows):
    candidates = ("advance", "flat", "last", "mean")
    errors = {key: [abs(r[key] - r["actual"]) for r in rows] for key in candidates}
    return dict(n=len(rows), mae={k: mean(v) for k, v in errors.items()},
                wins=sum(a < b for a, b in zip(errors["advance"], errors["flat"])),
                negative=sum(r["actual"] < 0 for r in rows),
                caught=sum(r["actual"] < 0 and r["advance"] < 0 for r in rows),
                false_alarms=sum(r["actual"] >= 0 and r["advance"] < 0 for r in rows))


def urls(day):
    code = day[2:].replace("-", "")
    root = f"https://www150.statcan.gc.ca/n1/daily-quotidien/{code}/dq{code}"
    return [root + suffix + "-eng.htm" for suffix in "ab"]


def capture(folder, levels):
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    days = sorted(d for d in levels if "2021-01-29" <= d <= "2026-12-23")
    for i, day in enumerate(days):
        path = folder / (day + ".htm")
        if path.exists():
            continue
        for url in urls(day):
            raw = subprocess.check_output(["curl", "-fsS", "--retry", "2", "--max-time", "40", url])
            title = re.search("<title>(.*?)</title>", raw.decode(), re.S)
            if title and "Gross domestic product by industry" in title[1]:
                parse(raw.decode(), day, period(i))
                meta = dict(day=day, url=url, sha256=sha256(raw).hexdigest(),
                            retrieved=datetime.now(timezone.utc).isoformat())
                with path.with_suffix(".json").open("x") as f:
                    json.dump(meta, f)
                with path.open("xb") as f:
                    f.write(raw)
                break
        else:
            raise ValueError(day + " industry bulletin missing")


def replay(folder, levels):
    days = sorted(d for d in levels if "2020-08-28" <= d <= "2026-12-23")
    if len(days) != 77 or days[5] != "2021-01-29" or days[-1] != "2026-12-23":
        raise ValueError("need five lead-in issues and 72 consecutive industry releases")
    growth = {d: 100 * (levels[d][-1] / levels[d][-2] - 1) for d in days}
    rows = []
    for i, day in enumerate(days[5:]):
        target = period(i)
        entry = json.loads((folder / (day + ".json")).read_bytes())
        page = (folder / (day + ".htm")).read_bytes()
        if entry["url"] not in urls(day) or entry["sha256"] != sha256(page).hexdigest():
            raise ValueError(day + " issue metadata mismatch")
        value, kind = parse(page.decode(), day, target)
        following = days[i+6] if i+6 < len(days) else None
        rows.append(dict(published=day, target=target.isoformat(), kind=kind, advance=value,
                         source=SPECIAL if kind == "manual" else entry["url"],
                         flat=0, last=growth[day], mean=mean(growth[d] for d in days[i:i+6]),
                         released=following, actual=growth.get(following)))
    available = [r for r in rows if r["released"] and r["kind"] != "corrected"]
    numeric = [r for r in available if r["advance"] is not None]
    return dict(rows=rows, scores=dict(
        numeric=score(numeric),
        automatic=score([r for r in numeric if r["kind"] == "numeric"]),
        recent=score([r for r in numeric if r["target"] >= "2023"]),
        qualitative_as_flat=score([dict(r, advance=r["advance"] or 0) for r in available])))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("levels", type=Path)
    parser.add_argument("--capture", action="store_true")
    args = parser.parse_args()
    wds.outside_repository(args.folder)
    levels = json.loads(args.levels.read_bytes())
    if args.capture:
        capture(args.folder, levels)
    result = replay(args.folder, levels)
    (args.folder / "report.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result["scores"]))
