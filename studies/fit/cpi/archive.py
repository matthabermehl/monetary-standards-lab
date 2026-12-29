"""Replay the Canadian CPI levels used by the shared-growth study."""
import argparse
from dataclasses import dataclass
from datetime import date, datetime
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import NamedTemporaryFile
from time import sleep

from studies.fit.cpi import sources
from studies.fit.vintages.daily import HTML_CDN_FOOTER, QuarterlyTable


REPO = Path(__file__).resolve().parents[3]
TRAIN_END = "2014-Q3"
DEV_START, DEV_END = "2014-Q1", "2019-Q3"
SNAPSHOT_FILE = "2015001.pdf"
CHECKSUMS = Path(__file__).with_name("checksums.json")
MONTH_NAMES = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)
DAILY_CAPTION = "Consumer Price Index, major components and special aggregates, Canada – Not seasonally adjusted"
CDN_EMAIL = re.compile(rb'(?<=/cdn-cgi/l/email-protection#)[0-9a-f]+|(?<=data-cfemail=")[0-9a-f]+')


@dataclass(frozen=True)
class Month:
    tenths: int
    available_on: date


@dataclass(frozen=True)
class Quarter:
    level: Fraction
    available_on: date


def month_range(start_year, end_year, end_month):
    return tuple(f"{year}-{month:02d}" for year in range(start_year, end_year + 1)
                 for month in range(1, (end_month if year == end_year else 12) + 1))


def index_tenths(cell):
    if not re.fullmatch(r"[1-9]\d*\.\d", cell):
        raise ValueError("expected a positive monthly CPI index to one decimal")
    return int(cell.replace(".", ""))


def snapshot_months(layout):
    """Read native index levels in the February 2015 release of Table 5."""
    label = "The Consumer Price Index for Canada, All-items CPI, not seasonally adjusted, historical data"
    heading, marker, body = layout.partition("Indexes (v41690973)")
    if (not marker or "The Consumer Price Index – January 2015" not in heading
            or "Table 5" not in heading or label not in heading or "2002=100" not in heading
            or "Jan. Feb. Mar. Apr. May June July Aug. Sept. Oct. Nov. Dec. Annual" not in " ".join(heading.split())):
        raise ValueError("unexpected CPI snapshot identity or column order")
    levels, separator, _ = body.partition("Percentage change from the corresponding month")
    if not separator:
        raise ValueError("CPI snapshot has no boundary after its index panel")
    years = [row.split() for row in levels.splitlines() if row.strip()]
    if ([row[0] for row in years] != [str(year) for year in range(1996, 2016)]
            or any(len(row) != 14 for row in years) or years[-1][2:] != [".."] * 12):
        raise ValueError("unexpected CPI snapshot year or month coverage")
    result = {
        f"{row[0]}-{month:02d}": Month(index_tenths(value), sources.SNAPSHOT_DAY)
        for row in years[1:-1]
        for month, value in enumerate(row[1:13], start=1)
    }
    result["2015-01"] = Month(index_tenths(years[-1][1]), sources.SNAPSHOT_DAY)
    return result


def daily_months(html, period, day):
    """Read the current, previous and prior-year level at their published basis."""
    link = rf'href="dq{day:%y%m%d}[ab]-eng\.htm"'
    if not re.search(link, html):
        raise ValueError("CPI table does not link to its dated release")
    parser = QuarterlyTable()
    parser.feed(html)
    parser.close()
    tables = [rows for caption, rows in parser.tables if caption == DAILY_CAPTION]
    if len(tables) != 1:
        raise ValueError("expected one national unadjusted CPI table")
    headers, units, *rows = tables[0]
    if not headers[1].startswith("Relative importance") or units[2:5] != ["(2002=100)"] * 3:
        raise ValueError("unexpected Daily CPI table units")
    year, month = map(int, period.split("-"))
    previous_year, previous_month = (year, month - 1) if month > 1 else (year - 1, 12)
    expected = ((year - 1, month), (previous_year, previous_month), (year, month))
    if headers[2:5] != [f"{MONTH_NAMES[number - 1]} {y}" for y, number in expected]:
        raise ValueError("CPI table dates do not match the expected reference months")
    all_items = [row for row in rows if row and row[0] == "All-items"]
    if len(all_items) != 1 or len(all_items[0]) != len(headers):
        raise ValueError("expected one complete all-items row at the publisher's index basis")
    return {
        f"{y}-{m:02d}": index_tenths(value)
        for (y, m), value in zip(expected, all_items[0][2:5], strict=True)
    }


def quarter_means(months):
    """Use three equally weighted months and their latest availability date."""
    grouped = {}
    for period, observation in sorted(months.items()):
        if not re.fullmatch(r"\d{4}-(?:0[1-9]|1[0-2])", period):
            raise ValueError("expected a YYYY-MM reference period")
        key = f"{period[:4]}-Q{(int(period[-2:]) - 1) // 3 + 1}"
        grouped.setdefault(key, []).append(observation)
    return {
        quarter: Quarter(Fraction(sum(row.tenths for row in rows), 30), max(row.available_on for row in rows))
        for quarter, rows in grouped.items() if len(rows) == 3
    }


def outside_repo(cache):
    cache = Path(cache).resolve()
    if cache.is_relative_to(REPO):
        raise ValueError("use a private cache outside the repository")
    return cache


def cache_file(cache, name):
    path = cache / name
    if not path.resolve().is_relative_to(cache):
        raise ValueError("source path escapes the private cache")
    return path


def read_snapshot(cache):
    raw = cache_file(cache, SNAPSHOT_FILE).read_bytes()
    if sha256(raw).hexdigest() != sources.SNAPSHOT_SHA256:
        raise ValueError("CPI snapshot checksum does not match the frozen source")
    layout = subprocess.check_output(["pdftotext", "-layout", "-f", "27", "-l", "27", "-", "-"], input=raw)
    return snapshot_months(layout.decode("utf-8"))


def training_levels(cache):
    """Return the 71 quarter means that overlap the frozen growth fit."""
    archive = quarter_means(read_snapshot(outside_repo(cache)))
    return {key: float(row.level) for key, row in archive.items() if key <= TRAIN_END}


def content_hash(raw, name):
    if name.endswith(".html"):
        raw = CDN_EMAIL.sub(b"", HTML_CDN_FOOTER.sub(b"", raw))
    return sha256(raw).hexdigest()


def development_quarters(cache):
    """Return quarterly means and availability dates through 2019Q3, with 2014 lags."""
    cache = outside_repo(cache)
    months = read_snapshot(cache)
    checksums = json.loads(CHECKSUMS.read_text())
    periods = month_range(2015, 2019, 9)
    for period, code in zip(periods, sources.DEVELOPMENT_DAYS, strict=True):
        name = f"{code}.html"
        raw = cache_file(cache, name).read_bytes()
        if content_hash(raw, name) != checksums[code]:
            raise ValueError(f"CPI development table checksum changed for {code}")
        day = datetime.strptime(code, "%y%m%d").date()
        levels = daily_months(raw.decode("utf-8"), period, day)
        for key, value in levels.items():
            if key in months and months[key].tenths != value:
                raise ValueError(f"CPI windows disagree in {code} for {key}")
        months[period] = Month(levels[period], day)
    return {key: value for key, value in quarter_means(months).items() if DEV_START <= key <= DEV_END}


def development_levels(cache):
    """Return quarter means for descriptive checks spanning 2014Q1 to 2019Q3."""
    return {key: float(value.level) for key, value in development_quarters(cache).items()}


def capture(cache):
    """Save the fixed source files for disconnected replay, verifying before use."""
    cache = outside_repo(cache)
    cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    checksums = json.loads(CHECKSUMS.read_text())
    files = [(SNAPSHOT_FILE, sources.SNAPSHOT_PDF, sources.SNAPSHOT_SHA256, sources.SNAPSHOT_REFERER)]
    files.extend((f"{code}.html", sources.daily_url(code), checksums[code], None)
                 for code in sources.DEVELOPMENT_DAYS)
    for name, url, expected, referer in files:
        path = cache_file(cache, name)
        if path.exists() and content_hash(path.read_bytes(), name) == expected:
            continue
        command = ["curl", "--fail", "--silent", "--show-error", "--location", "--proto", "=https",
                   "--proto-redir", "=https", "--max-time", "30", "--max-filesize", "4000000"]
        if referer:
            command.extend(["--referer", referer])
        raw = subprocess.check_output([*command, url])
        sleep(1)
        if content_hash(raw, name) != expected:
            raise ValueError(f"unexpected archived source content at {url}")
        with NamedTemporaryFile(dir=cache, delete=False) as output:
            output.write(raw)
        Path(output.name).replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--fetch", action="store_true", help="fetch missing fixed archived sources before replay")
    args = parser.parse_args()
    if args.fetch:
        capture(args.cache)
    training = training_levels(args.cache)
    development = development_quarters(args.cache)
    print(f"{len(training)} training quarters, {len(development)} development replay quarters including 2014 lags")


if __name__ == "__main__":
    main()
