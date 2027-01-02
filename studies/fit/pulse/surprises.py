"""Dated, descriptive Bank of Canada Market Participants Survey replay."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import html
import json
from pathlib import Path
import re
import shutil
from statistics import mean
import subprocess
from tempfile import TemporaryDirectory

from studies.fit.cpi import archive
from studies.fit.labour.wds import outside_repository
from studies.fit.signals import acquire, prices

BANK = "https://www.bankofcanada.ca"
INDEX = BANK + "/?content_type=market-participants-survey&post_type%5B0%5D=post&post_type%5B1%5D=page"
RATES = BANK + "/core-functions/monetary-policy/key-interest-rate/"
# The Bank rolls old rows off its summary. Read the dated decisions themselves.
DAYS = (
    "221207 230125 230308 230412 230607 230712 230906 231025 231206 "
    "240124 240306 240410 240605 240724 240904 241023 241211 "
    "250129 250312 250416 250604 250730 250917 251029 251210 "
    "260128 260318 260429 260610 260715 260902 261028 261209"
).split()


def save(path, data):
    path.write_text(json.dumps(data, allow_nan=False, indent=2, sort_keys=True) + "\n")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def survey_links(page):
    return set(re.findall(
        r'https://www.bankofcanada.ca/\d{4}/\d{2}/markets?-participants-survey-[a-z]+-quarter-of-\d{4}/',
        page))


def rate_table(page):
    return dict(re.findall(r'<th data-date="([\d-]+)">[^<]+</th>\s*<td>([\d.]+)</td>', page))


def capture(root, signals, extra_dates):
    urls = {}

    def download(name, url):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        urls[name] = url
        subprocess.run(["curl", "-fsSL", "--proto", "=https", "--max-time", "40",
                        "--retry", "2", url, "-o", str(path)], check=True)
        return path.read_text()

    page, url, links = 0, INDEX, set()
    while url:
        page += 1
        body = download(f"list/{page}.html", url)
        batch = survey_links(body)
        if not batch or batch & links:
            raise ValueError("missing or duplicated survey index page")
        links |= batch
        nxt = re.findall(r'class="next page-numbers" href="(https://www.bankofcanada.ca/[^"]+)"', body)
        url = html.unescape(nxt[0]) if nxt else None
    for url in sorted(links):
        download(f"surveys/{url.split('/')[-2]}.html", url)
    decisions = {datetime.strptime(day, "%y%m%d").date().isoformat() for day in DAYS}
    decisions.update(rate_table(download("rates.html", RATES)))
    for day in sorted(decisions):
        download(f"decisions/{day}.html", f"{BANK}/{day[:4]}/{day[5:7]}/fad-press-release-{day}/")
    for year in range(2024, 2027):
        name = f"{year}Q1"
        source = signals / "volumes" / name
        if source.exists():
            shutil.copytree(source, root / "volumes" / name)
        else:
            acquire.capture_volumes(name, root / "volumes" / name)
    for folder in sorted((signals / "volumes").glob("20??Q1")):
        if folder.name >= "2027Q1":
            shutil.copytree(folder, root / "volumes" / folder.name)
    for period, code in prices.RELEASES.items():
        if "2022-10" <= period and period[-2:] in ("10", "11", "12"):
            name = f"prices/{period}.html"
            (root / "prices").mkdir(exist_ok=True)
            source = signals / "prices" / f"{code}.html"
            if source.exists():
                shutil.copyfile(source, root / name)
                urls[name] = prices._url(code)
            else:
                download(name, prices._url(code))
    for i, codes in enumerate(extra_dates):
        for month, code in zip((10, 11, 12), codes.split(","), strict=True):
            datetime.strptime(code, "%y%m%d")
            download(f"prices/{2026+i}-{month}.html", prices._url(code))
    save(root / "manifest.json", dict(
        captured=datetime.now(timezone.utc).isoformat(), urls=urls,
        files={str(p.relative_to(root)): digest(p) for p in sorted(root.rglob("*")) if p.is_file()}))


def cells(table):
    # Early HTML puts a second year header outside any row.
    return [" ".join(html.unescape(re.sub("<[^>]+>", " ", cell)).split()).replace("−", "-")
            for cell in re.findall(r"<t[hd]\b[^>]*>(.*?)</t[hd]>", table, re.S)]


def survey(path):
    text = path.read_text()
    quarter, year = re.search(r"survey-(\w+)-quarter-of-(\d{4})", path.name).groups()
    q = ["first", "second", "third", "fourth"].index(quarter) + 1
    start, first, end, last, y = re.search(
        r"survey conducted from (\w+) (\d+) to (?:(\w+) )?(\d+), (\d{4})",
        " ".join(html.unescape(text).split())).groups()
    def date(m, d, y):
        return datetime.strptime(f"{m} {d} {y}", "%B %d %Y").date().isoformat()

    meta = dict(issue=f"{year}Q{q}", field_start=date(start, first, year),
                field_end=date(end or start, last, y),
                published=re.search(r'name="publication_date" content="([\d-]+)"', text)[1],
                modified=re.search(r'name="last_modified_date" content="([\d-]+)"', text)[1])
    if not meta["field_start"] <= meta["field_end"] < meta["published"]:
        raise ValueError("invalid survey dates")
    tables = re.findall(r"<table\b.*?</table>", text, re.S)
    entries = []
    for key, marker in (("gdp", "forecast for real GDP"), ("cpi", "forecast for annual total CPI")):
        table, = [cells(t) for t in tables if marker in t]
        targets = [cell[7:11] + "Q4" for cell in table if cell.startswith("End of ")]
        if len(targets) != 2 or targets[1] != f"{int(targets[0][:4])+1}Q4":
            raise ValueError(f"unexpected annual headings {targets}")
        if key == "cpi" and "four-quarter (year-over-year) consumer price index" not in text:
            if meta["issue"] != "2022Q4":
                raise ValueError("check CPI horizon")
            continue
        if key == "gdp" and "growth rate based on the end of Q4" not in text:
            raise ValueError("check GDP horizon")
        pos = table.index("Median of responses")
        entries.extend((key, t, float(table[pos+i])) for i, t in enumerate(targets, 1))
    table, = [cells(t) for t in tables if "Policy interest rate (%)" in t]
    if table.index("Median of responses") + 2 != table.index("Number of responses"):
        raise ValueError("unexpected rate columns")
    year = None
    rates = []
    for i, label in enumerate(table):
        if re.fullmatch(r"20\d\d", label):
            year = label
        elif label in archive.MONTH_NAMES:
            rates.append(("rate", f"{year}-{archive.MONTH_NAMES.index(label)+1:02d}", float(table[i+2])))
    if len(rates) != 8 or len(set(t for _, t, _ in rates)) != 8:
        raise ValueError(f"expected eight decision months in {path.name}")
    return meta, entries + rates


def outcomes(root, urls):
    rates, gdp, cpi = {}, {}, {}
    for path in sorted((root / "decisions").glob("*.html")):
        text = html.unescape(path.read_text())
        day = path.stem
        if f'name="publication_date" content="{day}"' not in text or day[:7] in rates:
            raise ValueError(f"invalid decision date {day}")
        match = re.search(r"target for the overnight rate (?:by \d+\s+basis points )?(?:at|to) "
                          r"([\d.]+)([¼½¾]?)%", text)
        value = float(match[1]) + {"": 0., "¼": .25, "½": .5, "¾": .75}[match[2]]
        rates[day[:7]] = day, value
    recent = rate_table((root / "rates.html").read_text())
    if not recent or any(rates[d[:7]] != (d, float(v)) for d, v in recent.items()):
        raise ValueError("rate table and announcements disagree")
    for path in sorted((root / "volumes").glob("*Q1")):
        snap = acquire.replay_volumes(path)
        year = int(path.name[:4])-1
        target = f"{year}Q4"
        if snap["issue"] != path.name or max(snap["history"]) != target:
            raise ValueError("wrong GDP vintage")
        levels = snap["history"]
        gdp[target] = snap["release"], 100 * (levels[target]["Y"]/levels[f"{year-1}Q4"]["Y"] - 1)
    months = {}
    for path in sorted((root / "prices").glob("*.html")):
        code = urls[f"prices/{path.name}"].split("/")[-2]
        raw = path.read_bytes()
        day = datetime.strptime(code, "%y%m%d").date().isoformat()
        if re.findall(r'name="dcterms[.]issued"[^>]*content="([^"]+)"', raw.decode()) != [day]:
            raise ValueError(f"wrong CPI issue for {path.name}")
        modified = re.findall(r'name="dcterms[.]modified"[^>]*content="([^"]+)"', raw.decode())
        if modified and modified != [day]:
            raise ValueError(f"check later changes to {path.name}")
        prices._add(months, path.stem, code, raw)
    quarters = archive.quarter_means(months)
    if len(quarters)*3 != len(months):
        raise ValueError("incomplete Q4 CPI")
    for target, end in sorted(quarters.items()):
        year = int(target[:4])
        if year > 2022:
            base = quarters[f"{year-1}-Q4"]
            cpi[f"{year}Q4"] = end.available_on.isoformat(), float(100*(end.level/base.level-1))
    if min(len(cpi), len(gdp)) < 3:
        raise ValueError("require dated 2023–25 macro releases")
    return dict(rate=rates, gdp=gdp, cpi=cpi)


def compare(meta, metric, target, median, history):
    day, actual = history.get(target, (None, None))
    if day and day <= meta["field_end"]:
        raise ValueError("outcome known during survey")
    if day is None and target <= max(history):
        raise ValueError(f"missing {metric} outcome for {target}")
    known = bool(day and day <= meta["published"])

    def control(clock):
        if metric == "rate":
            return max((d, v) for d, v in history.values() if d < clock)[1]
        return 2.

    public = control(meta["published"]) if not known else control(meta["field_end"])
    return dict(**meta, metric=metric, target=target, median=median, control=public,
                field_control=control(meta["field_end"]), actual=actual, released=day,
                surprise=None if actual is None else actual - median,
                status="pending" if not day else "already_known" if known else "scored")


def score(rows):
    return dict(n=len(rows), targets=len({r["target"] for r in rows}),
                mae=mean(abs(r["surprise"]) for r in rows),
                bias_actual_minus_median=mean(r["surprise"] for r in rows),
                control_mae=mean(abs(r["actual"]-r["control"]) for r in rows),
                field_control_mae=mean(abs(r["actual"]-r["field_control"]) for r in rows),
                wins=sum(abs(r["surprise"]) < abs(r["actual"]-r["control"]) for r in rows),
                ties=sum(abs(r["surprise"]) == abs(r["actual"]-r["control"]) for r in rows))


def replay(folder):
    root = folder / "archive"
    manifest = json.loads((root / "manifest.json").read_text())
    files = {str(p.relative_to(root)): digest(p) for p in root.rglob("*")
             if p.is_file() and p != root / "manifest.json"}
    if files != manifest["files"]:
        raise ValueError("archive file inventory or SHA-256 mismatch")
    actuals = outcomes(root, manifest["urls"])
    rows, issues = [], []
    for path in sorted((root / "surveys").glob("*.html")):
        meta, forecasts = survey(path)
        meta["source"] = manifest["urls"][f"surveys/{path.name}"]
        issues.append(meta["issue"])
        nth = 0
        for metric, target, median in forecasts:
            row = compare(meta, metric, target, median, actuals[metric])
            if metric == "rate":
                nth += int(row["status"] != "already_known")
                row["horizon"] = nth
            else:
                row["horizon"] = 4*(int(target[:4])-int(meta["issue"][:4]))+4-int(meta["issue"][-1])
            rows.append(row)
    expected = [f"{2022+i//4}Q{i%4+1}" for i in range(3, len(issues)+3)]
    if sorted(issues) != expected or len(issues) < 16:
        raise ValueError("incomplete survey history")
    rows.sort(key=lambda r: (r["published"], r["metric"], r["target"]))
    scores = {}
    for metric in actuals:
        group = [r for r in rows if r["metric"] == metric and r["status"] == "scored"]
        scores[metric] = score(group)
        scores[metric]["by_horizon"] = {str(h): score([r for r in group if r["horizon"] == h])
                                        for h in sorted({r["horizon"] for r in group})}
        scores[metric]["latest_per_target"] = score(list({r["target"]: r for r in group}.values()))
    return dict(captured=manifest["captured"], manifest_sha256=digest(root / "manifest.json"),
                latest_release={k: max(x[0] for x in v.values()) for k, v in actuals.items()},
                scores=scores, rows=rows, latest=max(issues), issues=len(issues),
                pending=[r for r in rows if r["status"] == "pending" and r["issue"] == max(issues)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--signals", type=Path, default=Path("../signal-run"))
    parser.add_argument("--cpi-days", action="append", default=[], help="next Q4 issue codes YYMMDD,...")
    args = parser.parse_args()
    outside_repository(args.folder)
    if args.refresh:
        args.folder.mkdir(exist_ok=True, parents=True)
        if (args.folder / "archive").exists():
            parser.error("refresh into a new folder to preserve prior captures")
        with TemporaryDirectory(dir=args.folder) as tmp:
            stage = Path(tmp)
            capture(stage / "archive", args.signals, args.cpi_days)
            replay(stage)
            (stage / "archive").rename(args.folder / "archive")
    data = replay(args.folder)
    save(args.folder / "summary.json", data)
    print(data["latest"], len(data["rows"]), "forecast rows")


if __name__ == "__main__":
    main()
