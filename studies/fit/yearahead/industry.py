"""Industry observations as printed in Statistics Canada's monthly releases."""
import argparse
from datetime import date
from hashlib import sha256
from html import unescape
import json
from pathlib import Path
import re
from statistics import fmean
from subprocess import check_output
from time import sleep

from studies.fit.labour.wds import outside_repository
from studies.fit.rolling.bank import quarter_end
from studies.fit.rolling.targets import DEVELOPMENT, quarter

BASE = "https://www150.statcan.gc.ca/n1/daily-quotidien/"
# Publication date and linked table stem. Reference months start in November 2014.
TABLES = {
    "factory": """
    150120-t150120a001 150213-t150213a001 150317-t150317a001 150415-t150415a001 150515-t150515a001 150615-t150615a001
    150715-t001a 150814-t001a 150916-t001a 151016-t001a 151116-t001a 151215-t001a
    160120-t001a 160216-t001a 160316-t001a 160415-t001a 160517-t001a 160615-t001a
    160715-t001a 160816-t001a 160916-t001a 161018-t001a 161116-t001a 161215-t001a
    170119-t001a 170215-t001a 170317-t001a 170413-t001a 170517-t001a 170615-t001b
    170719-t001a 170817-t001b 170919-t001a 171018-t001a 171116-t001b 171215-t001a
    180119-t001b 180216-t001a 180316-t001a 180417-t001a 180516-t001a 180615-t001b
    180717-t001a 180816-t001a 180918-t001a 181017-t001a 181116-t001b 181218-t001b
    190122-t001b 190214-t001a 190315-t001a 190416-t003a 190516-t001a 190618-t001a
    190717-t001b 190820-t001a 190917-t001a
    """.split(),
    "trade": """
    150107-t150107a002 150205-t150205a002 150306-t150306a002 150402-t150402a002 150505-t150505a002 150603-t150603a002
    150707-t002a 150805-t002a 150903-t002a 151006-t002a 151104-t002a 151204-t002b
    160106-t002a 160205-t002b 160304-t002a 160405-t002a 160504-t002a 160603-t002a
    160706-t002a 160805-t002b 160902-t002a 161005-t002a 161104-t002b 161206-t002a
    170106-t002b 170207-t002a 170307-t002a 170404-t002a 170504-t002a 170602-t002a
    170706-t002a 170804-t002b 170906-t002a 171005-t002a 171103-t002b 171205-t002a
    180105-t002b 180206-t002a 180307-t002a 180405-t002a 180503-t002a 180606-t002a
    180706-t002b 180803-t002a 180905-t002a 181005-t002b 181102-t002b 181206-t002a
    190108-t002a 190306-t002a 190327-t002a 190417-t002b 190509-t002a 190606-t002a
    190703-t002a 190802-t002a 190904-t002a
    """.split(),
}


def _month(year, month):
    shift, index = divmod(month - 1, 12)
    return date(year + shift, index + 1, 1)


def _clean(s):
    return " ".join(unescape(re.sub("<[^>]*>", " ", s)).split())


def _table(doc):
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", doc, re.S):
        yield [_clean(c) for c in re.findall(r"<t[hd]\b[^>]*>(.*?)</t[hd]>", row, re.S)]


def parse(kind, month, released, doc):
    """Read same-edition levels. Check dates, currency basis and trade direction."""
    ref = date.fromisoformat(month + "-01")
    day = date.fromisoformat(released)
    caption = _clean(doc.partition("<caption>")[2].partition("</caption>")[0])
    expected = {"factory": "Manufacturing: Principal statistics",
                "trade": "Merchandise trade: North American Product Classification System"}[kind]
    if (day > date(2019, 9, 30) or day <= ref or not caption.startswith(expected)
            or "Seasonally adjusted" not in caption or "millions of dollars" not in doc
            or not re.search(fr'href="dq{day:%y%m%d}[a-z]-eng.htm"', doc)):
        raise ValueError(f"{month} wrong publication, unit or source")
    rows = iter(_table(doc))
    header = next(rows)
    dates = [_month(ref.year, ref.month + offset).strftime("%B %Y") for offset in (-12, -1, 0)]
    if [s.removesuffix(" p").removesuffix(" r") for s in header[1:4]] != dates:
        raise ValueError(f"{month} wrong comparison periods")
    values = {}
    direction = ""
    for cells in rows:
        label = cells[0]
        if label in ("Total imports", "Total exports"):
            direction = label
        key = direction, label
        if key in values:
            raise ValueError(f"{month} ambiguous row {key}")
        values[key] = cells[1:]

    def read(label, side=""):
        year_ago, previous, now, _, yoy = values[side, label]
        levels = [int(s.replace(",", "")) for s in (year_ago, previous, now)]
        # Levels rounded to millions, rates to tenths of a percentage point.
        if min(levels) <= 0 or abs(100 * (levels[2] / levels[0] - 1) - float(yoy)) > .1:
            raise ValueError(f"{month} inconsistent levels for {label}")
        return levels

    row = dict(month=month, released=released)
    if kind == "trade":
        if "current dollars" not in caption:
            raise ValueError("expected nominal merchandise values")
        energy_old, _, energy = read("Energy products", "Total exports")
        equipment_old, _, equipment = read("Industrial machinery, equipment and parts", "Total imports")
        return dict(row, napcs=2017 if released >= "2018-12-06" else 2007,
                    energy=energy, energy_year_ago=energy_old,
                    equipment=equipment, equipment_year_ago=equipment_old)
    basis = 2012 if released >= "2018-05-16" else 2007
    real_old, _, real = read(f"Manufacturing sales ({basis} constant dollars)")
    _, _, sales = read("Manufacturing sales (current dollars)")
    _, _, orders = read("New orders")
    _, previous, stock = read("Unfilled orders")
    # Flow and stock changes can differ by rounding the four levels to C$ millions.
    if abs((orders - sales) - (stock - previous)) > 2:
        raise ValueError(f"{month} orders and sales do not reconcile with the order book")
    return dict(row, basis=basis, real=real, real_year_ago=real_old, sales=sales,
                orders=orders, stock=stock, previous_stock=previous)


def signals(reports, issue):
    """A fixed three-month window ending two months before the issue month."""
    day = quarter_end(issue)
    required = {_month(day.year, day.month - lag).isoformat()[:7] for lag in (4, 3, 2)}
    current = [r for r in reports if r["month"] in required and date.fromisoformat(r["released"]) <= day]

    def sample(key):
        rows = [r for r in current if key in r]
        months = {r["month"] for r in rows}
        if len(months) != len(rows):
            raise ValueError(f"{issue} duplicate month for {key}")
        return rows if months == required else []

    def annual(rows, key):
        return fmean(100 * (r[key] / r[key + "_year_ago"] - 1) for r in rows)

    result = {}
    if rows := sample("sales"):
        result["factory_sales"] = annual(rows, "real")
        result["order_balance"] = 100 * sum(r["orders"] - r["sales"] for r in rows) / sum(
            r["sales"] for r in rows)
    if rows := sample("energy"):
        result["energy_exports"] = annual(rows, "energy")
        result["machinery_imports"] = annual(rows, "equipment")
    return result


def load(folder, *, capture=False):
    """Read only the archived edition URLs. Check cached bytes against the prior ledger."""
    outside_repository(folder)
    ledger = folder / "observations.json"
    if capture:
        (folder / "raw").mkdir(parents=True, exist_ok=True)
    reports = []
    for kind, tables in TABLES.items():
        for index, stem in enumerate(tables):
            stamp, table = stem.split("-")
            url = f"{BASE}{stamp}/{table}-eng.htm"
            month = _month(2014, 11 + index).isoformat()[:7]
            released = date.fromisoformat("20" + stamp).isoformat()
            path = folder / "raw" / f"{stem}.htm"
            if capture and not path.exists():
                sleep(.3)
                raw = check_output(["curl", "-fsSL", "--retry", "2", "--max-time", "30",
                                    "--max-filesize", "5000000", url])
            else:
                raw = path.read_bytes()
            values = parse(kind, month, released, raw.decode())
            if capture and not path.exists():
                path.write_bytes(raw)
            issue = quarter(DEVELOPMENT.start + index // 3)
            if date.fromisoformat(released) > quarter_end(issue):
                raise ValueError(f"{month} unavailable at {issue}")
            reports.append(dict(values, source=kind, url=url, sha256=sha256(raw).hexdigest(),
                                issue=issue, as_of=quarter_end(issue).isoformat()))
    if ledger.exists() and reports != json.loads(ledger.read_text()):
        raise ValueError("industry sources differ from the archived ledger")
    return reports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--capture", action="store_true")
    args = parser.parse_args()
    outside_repository(args.output)
    reports = load(args.folder, capture=args.capture)
    result = {quarter(q): signals(reports, quarter(q)) for q in DEVELOPMENT}
    (args.folder / "observations.json").write_text(json.dumps(reports, indent=2) + "\n")
    args.output.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
