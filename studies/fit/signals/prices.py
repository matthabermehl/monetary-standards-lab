"""Extend the 2019Q3 CPI archive with bounded, dated Statistics Canada releases."""
import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import NamedTemporaryFile
from time import sleep

from studies.fit.cpi import archive, sources


# Release dates, in reference-month order. The table itself must confirm
# the issue date, reference month, geography, adjustment and index scale.
DAYS = (
    "191120 191218 200122 "
    "200219 200318 200422 200520 200617 200722 200819 200916 201021 201118 201216 210120 "
    "210217 210317 210421 210519 210616 210728 210818 210915 211020 211117 211215 220119 "
    "220216 220316 220420 220518 220622 220720 220816 220920 221019 221116 221221 230117 "
    "230221 230321 230418 230516 230627 230718 230815 230919 231017 231121 231219 240116 "
    "240220 240319 240416 240521 240625 240716 240820 240917 241015 241119 241217 250121 "
    "250218 250318 250415 250520 250624 250715 250819 250916 251021 251117 251215 260119 "
    "260217 260316 260420 260519 260622 260720 260817 260914 261019"
).split()
RELEASES = dict(zip(archive.month_range(2019, 2026, 9)[9:], DAYS, strict=True))


def _slot(code):
    # Wholesale sales took the first slot on August 19, 2020.
    return "b" if code == "200819" else "a"


def _url(code):
    return f"{sources.DAILY}/{code}/t001{_slot(code)}-eng.htm"


def _compact_levels(html, period):
    """July–September 2026 no longer include the relative importance column."""
    parser = archive.QuarterlyTable()
    parser.feed(html)
    parser.close()
    tables = [rows for caption, rows in parser.tables if caption == archive.DAILY_CAPTION]
    if len(tables) != 1:
        raise ValueError("expected one national unadjusted CPI table")
    headers, units, *rows = tables[0]
    year, month = map(int, period.split("-"))
    periods = ((year - 1, month), (year, month - 1), (year, month))
    labels = [f"{archive.MONTH_NAMES[m - 1]} {y}" for y, m in periods]
    if headers[1:4] != labels or units[1:4] != ["(2002=100)"] * 3:
        raise ValueError("unexpected CPI periods or units")
    matches = [row for row in rows if row and row[0] == "All-items"]
    if len(matches) != 1 or len(matches[0]) != len(headers):
        raise ValueError("expected one complete all-items row")
    return {f"{y}-{m:02d}": archive.index_tenths(value)
            for (y, m), value in zip(periods, matches[0][1:4], strict=True)}


def _add(history, period, code, raw):
    day = datetime.strptime(code, "%y%m%d").date()
    html = raw.decode("utf-8")
    if period in RELEASES:
        issued = re.findall(r'<meta name="dcterms[.]issued"[^>]*content="([^"]+)"', html)
        modified = re.findall(r'<meta name="dcterms[.]modified"[^>]*content="([^"]+)"', html)
        if modified and modified != issued:
            raise ValueError(f"CPI table modified after publication for {period}")
        if issued != [day.isoformat()] or f'href="dq{code}{_slot(code)}-eng.htm"' not in html:
            raise ValueError(f"wrong CPI issue date for {period}")
    if code == "210120":
        # The December 2020 issue omitted the hyphen on the national row.
        html = html.replace(">All items<", ">All-items<")
    if period >= "2026-07":
        levels = _compact_levels(html, period)
    else:
        levels = archive.daily_months(html, period, day)
    for key, value in levels.items():
        if key in history and history[key].tenths != value:
            raise ValueError(f"CPI windows disagree in {code} for {key}")
    history[period] = archive.Month(levels[period], day)


def _base(folder, last_month):
    history = archive.read_snapshot(folder)
    hashes = json.loads(archive.CHECKSUMS.read_text())
    periods = archive.month_range(2015, 2019, 9)
    for period, code in zip(periods, sources.DEVELOPMENT_DAYS, strict=True):
        if period > last_month:
            break
        name = f"{code}.html"
        raw = archive.cache_file(folder, name).read_bytes()
        if archive.content_hash(raw, name) != hashes[code]:
            raise ValueError(f"CPI development table checksum changed for {code}")
        _add(history, period, code, raw)
    return {key: row for key, row in history.items() if key <= last_month}


def _fetch(url):
    raw = subprocess.check_output([
        "curl", "--fail", "--silent", "--show-error", "--proto", "=https",
        "--max-time", "30", "--max-filesize", "1000000", "--retry", "2", url,
    ])
    sleep(1)
    return raw


def _save(path, raw):
    with NamedTemporaryFile(dir=path.parent, delete=False) as output:
        output.write(raw)
    Path(output.name).replace(path)


def _read(folder, last_month, fetch):
    if not re.fullmatch(r"\d{4}-(?:0[1-9]|1[0-2])", last_month) or not "1997-01" <= last_month <= "2026-09":
        raise ValueError("expected a CPI month from 1997-01 through 2026-09")
    folder = archive.outside_repo(folder)
    history = _base(folder, last_month)
    for period, code in RELEASES.items():
        if period > last_month:
            break
        page = archive.cache_file(folder, f"{code}.html")
        receipt = archive.cache_file(folder, f"{code}.json")
        url = _url(code)
        new = fetch and not receipt.exists() and not page.exists()
        raw = _fetch(url) if new else page.read_bytes()
        record = dict(url=url, period=period, sha256=sha256(raw).hexdigest())
        if not new and json.loads(receipt.read_text()) != record:
            raise ValueError(f"CPI source or checksum changed for {period}")
        _add(history, period, code, raw)
        if new:
            _save(page, raw)
            _save(receipt, (json.dumps(record, sort_keys=True) + "\n").encode())
    return history


def months(folder, last_month):
    """Offline. Return monthly index tenths and release dates through YYYY-MM."""
    return _read(folder, last_month, False)


def capture(folder, last_month):
    """Save missing monthly extensions after checking the existing base archive."""
    return _read(folder, last_month, True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--through", required=True)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    history = (capture if args.fetch else months)(args.cache, args.through)
    quarters = archive.quarter_means(history)
    print(f"{len(history)} months through {args.through}, {len(quarters)} complete quarters")


if __name__ == "__main__":
    main()
