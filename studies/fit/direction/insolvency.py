"""Recover dated Canadian business insolvency highlights from the federal archive."""
import argparse
import calendar
from datetime import date, datetime, timezone
from hashlib import sha256
from html import unescape
import json
from pathlib import Path
import re
import subprocess
import time

from studies.fit.labour.wds import outside_repository

ROOT = "https://ised-isde.canada.ca/site/office-superintendent-bankruptcy/en/"
INDEX = ROOT + "insolvency-and-ccaa-statistics-canada"


def links(page):
    result = {}
    for year, body in re.findall('<h3 id="monthly(20..)"[^>]*>(.*?)(?=</ul>)', page, re.S):
        for url, label in re.findall('<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>', body):
            if not "2015" <= year <= "2026":
                continue
            month = datetime.strptime(unescape(label).strip(), "%B %Y").strftime("%Y-%m")
            if month > "2026-10":
                continue
            if re.fullmatch(r"/site/office-superintendent-bankruptcy/node/\d+", url):
                url = "https://ised-isde.canada.ca" + url
            elif not url.startswith(ROOT):
                raise ValueError("unexpected source")
            if month in result or year != month[:4]:
                raise ValueError("unexpected archive entry " + label)
            result[month] = url
    if len(result) != 142:
        raise ValueError("incomplete monthly archive")
    return result


def page(folder, key, url, capture):
    path = folder / (key + ".html")
    receipt = folder / (key + ".json")
    if capture and not path.exists():
        raw = subprocess.check_output(["curl", "-fsSL", "--retry", "2", "--max-time", "30",
                                       "--max-filesize", "5000000", url])
        info = dict(url=url, sha256=sha256(raw).hexdigest(),
                    captured=datetime.now(timezone.utc).isoformat())
        with receipt.open("x") as f:
            json.dump(info, f)
        with path.open("xb") as f:
            f.write(raw)
        time.sleep(.15)
    data = path.read_bytes()
    meta = json.loads(receipt.read_text())
    if meta["url"] != url or sha256(data).hexdigest() != meta["sha256"]:
        raise ValueError("edition mismatch " + key)
    return data.decode()


def collect(folder, capture):
    urls = links(page(folder, "index", INDEX, capture))
    return {month: (url, page(folder, month, url, capture)) for month, url in sorted(urls.items())}


def extract(month, url, raw):
    yr, mo = map(int, month.split("-"))
    month_name = calendar.month_name[mo]
    end = date(yr, mo, calendar.monthrange(yr, mo)[1])
    stamp = re.findall(r'dcterms.modified[^>]*content="([0-9-]+)"', raw)
    if len(stamp) != 1:
        raise ValueError("missing page date " + month)
    modified = date.fromisoformat(stamp[0])
    text = " ".join(unescape(re.sub("<[^>]*>", " ", raw)).split())
    if f"{month_name} {yr}" not in text[:700] or modified <= end:
        raise ValueError("unexpected date " + month)
    if month == "2022-09":
        table = text.split("Table 3: BIA Insolvencies Filed by Businesses")[-1]
        if "Canada 285 279 208 2.2 37.0" not in table:
            raise ValueError("check September 2022 Table 3")
        growth = round(100*(285/208-1), 1)
    else:
        m = re.search(r"business insolvencies (increased|decreased) by ([0-9.]+)\s*(?:percent|%)",
                      text, re.I)
        if not m or f"{month_name} {yr-1}" not in text[m.start()-230:m.start()]:
            raise ValueError("not the monthly year-on-year comparison " + month)
        growth = float(m[2]) * (-1 if m[1].lower() == "decreased" else 1)
    return dict(period=month, modified=str(modified), business_yoy=growth, url=url,
                eligible=(modified-end).days <= 120)


def run(folder, capture=False):
    outside_repository(folder)
    (folder/"archive").mkdir(parents=True, exist_ok=True)
    pages = collect(folder/"archive", capture)
    rows = [extract(month, url, html) for month, (url, html) in pages.items()]
    series = [dict(r, released=r["modified"]) for r in rows if r["eligible"]]
    for name, data in (("pages", rows), ("series", series)):
        (folder/(name+".json")).write_text(json.dumps(data, indent=2)+"\n")
    return len(rows), len(series)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--capture", action="store_true")
    args = parser.parse_args()
    print(run(args.folder, args.capture))
