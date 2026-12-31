"""Compare a vintage's last historical entries to the contemporaneous Daily."""
import argparse
import json
from pathlib import Path
from statistics import fmean

from studies.fit.rolling import bank
from studies.fit.vintages import daily


COMPONENTS = {
    "GDP": ("GDP", ("gross domestic product at market prices",)),
    "X": ("X", ("exports of goods and services",)),
    "M": ("M", ("less: imports of goods and services",)),
    "IRES": ("IRES", ("residential structures",)),
    "C_household_and_nonprofit": (
        "C", ("household final consumption expenditure",
              "non-profit institutions serving households' final consumption expenditure")),
    "G_consumption_and_fixed_capital": (
        "G", ("general governments final consumption expenditure",
              "general governments gross fixed capital formation")),
    "I_nonresidential_including_IP": (
        "I", ("non-residential structures, machinery and equipment", "intellectual property products")),
    "I_nonresidential_excluding_IP": ("I", ("non-residential structures, machinery and equipment",)),
    "I_total_fixed_capital": ("I", ("gross fixed capital formation",)),
}


def real_pairs(source, info):
    """Read the two most recent level columns from the real quarterly table."""
    doc = daily.QuarterlyTable()
    doc.feed(source.decode("utf-8"))
    doc.close()
    (caption, rows), = [(caption, table) for caption, table in doc.tables
                        if "real gross domestic product by expenditure account, quarterly change"
                        in caption.lower()]
    if daily.SAAR not in caption.lower():
        raise ValueError("expected seasonally adjusted real table")
    labels, units = rows[:2]
    level_columns = [i for i, unit in enumerate(units) if unit.lower() == "millions of dollars"]
    previous, current = level_columns[-2:]
    dates = []
    for i in (previous, current):
        name, _, year = labels[i].split()
        dates.append(daily.handle_quarter(name, year))
    if dates != [info.quarter - 1, info.quarter]:
        raise ValueError("comparison dates disagree with release inventory")
    values = {row[0].lower(): tuple(daily.number(row[i]) for i in (previous, current))
              for row in rows[2:] if row and row[0]}
    return values


def compare(bank_folder, daily_folder):
    levels = bank.load_levels(bank_folder)
    inventory = json.loads((daily.HERE / "releases.json").read_text(encoding="utf-8"))
    entries = {entry["quarter"]: entry for entry in inventory["releases"]}
    output = {}
    for vintage in bank.quarters("2015Q1", bank.END):
        latest = bank.quarter_index(vintage) - 1
        info = daily.release(entries[bank.period(latest)])
        if not bank.quarter_end(bank.period(latest)) < info.day <= bank.quarter_end(vintage):
            raise ValueError("prior-quarter release falls outside staff origin quarter")
        _, raw, digest = daily.source_bytes(info, daily_folder, fetch=False)
        targets = real_pairs(raw, info)
        comparisons = {}
        for key, (code, components) in COMPONENTS.items():
            first, last = (levels[vintage][bank.period(i)][code] for i in (latest - 1, latest))
            proxy_first, proxy_last = (sum(targets[label][i] for label in components)
                                       for i in (0, 1))
            comparisons[key] = {
                "last_level_difference": float(last - proxy_last),
                "qoq_growth_difference_pp": float(100 * (last / first - proxy_last / proxy_first)),
            }
        output[vintage] = {
            "reference": bank.period(latest), "source_day": info.day.isoformat(),
            "source_url": info.source_url, "source_sha256": digest, "comparisons": comparisons,
        }
    return output


def summary(report):
    measures = {}
    for key in COMPONENTS:
        rows = [entry["comparisons"][key] for entry in report.values()]
        levels = [abs(row["last_level_difference"]) for row in rows]
        growth = [abs(row["qoq_growth_difference_pp"]) for row in rows]
        measures[key] = {"n": len(rows), "level_max_abs_difference": max(levels),
                         "growth_mae_pp": fmean(growth), "growth_max_abs_pp": max(growth)}
    return measures


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bank", type=Path)
    parser.add_argument("daily", type=Path)
    parser.add_argument("--summary", action="store_true")
    args = parser.parse_args()
    result = compare(args.bank, args.daily)
    print(json.dumps(summary(result) if args.summary else result, indent=2, allow_nan=False))
