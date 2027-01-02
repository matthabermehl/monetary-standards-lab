"""Retrospective Canadian issuer cases. Nominal C$ millions, PDF sheet numbers."""
import argparse
import csv
from datetime import date
from pathlib import Path
from statistics import mean

from studies.fit.disclosure.company import panel, reports


# FY cash purchases and H1 cash purchases (C$ thousands), awards (C$ millions)
# then FY and interim cash pages, FY and interim award pages, interim date.
AECON = {
    2013: (45725, 16747, 2413, 1052, 49, 30, 24, 11, "2013-08-13"),
    2014: (28466, 12555, 3495, 1969, 50, 31, 23, 9, "2014-08-11"),
    2015: (30286, 8947, 3526, 1104, 54, 34, 24, 11, "2015-08-10"),
    2016: (33140, 15820, 4156, 3158, 58, 34, 28, 12, "2016-08-03"),
    2017: (37327, 16877, 2849, 1522, 50, 30, 13, 10, "2017-07-27"),
    2018: (47353, 15931, 5840, 3494, 51, 30, 14, 11, "2018-07-26"),
}


def second_half(full, first, awards, first_awards):
    if not 0 <= first <= full:
        raise ValueError("Inconsistent gross cash purchases")
    return (full - first) / 1000, awards - first_awards


def aecon_sources():
    for report in reports():
        if report.firm != "Aecon":
            continue
        full, first, awards, first_awards, fy, h1, ap, hp, stamp = AECON[report.year]
        yield dict(year=report.year, fy_thousands=full, h1_thousands=first,
                   awards_m=awards, h1_awards_m=first_awards,
                   annual_date=report.dated, interim_date=stamp, annual=report.url,
                   interim=report.url.replace("annual-report", "q2-report"),
                   cash_page=fy, h1_cash_page=h1, awards_page=ap, h1_awards_page=hp,
                   due_in_12m=report.scheduled, schedule_page=report.schedule_page,
                   sales_page=report.financial_page, outlook_page=report.outlook_page)


def contractor():
    halves = {y: second_half(*values[:4]) for y, values in AECON.items()}
    for call in panel():
        if call["firm"] != "Aecon" or call["schedule"] is None:
            continue
        y = call["year"]
        prior, prior_awards = halves[y-1]
        actual, awards = halves[y]
        row = dict(year=y, cutoff=call["origin"], transition=call["transition"],
                   prior_awards=prior_awards, awards=awards,
                   prior_sales=call["financial"], sales=call["actual"],
                   financial=prior, momentum=prior**2 / halves[y-2][0], actual=actual)
        for arm in ("schedule", "change", "schedule_change"):
            row[arm] = prior * call[arm] / call["financial"]
        yield row


# Prior Q3 release, YTD cash, next-year committed and total, actual,
# outcome release and Q3 cash, Q3 plan and outcome cash pages.
AIR = {
    2013: ("2012-11-08", 368, 549, 805, 962, "2014-02-12", 33, 35, 47),
    2014: ("2013-11-08", 618, 766, 1126, 1501, "2015-02-11", 38, 40, 50),
    2015: ("2014-11-06", 1115, 936, 1317, 1815, "2016-02-17", 43, 45, 53),
    2016: ("2015-11-05", 1201, 2553, 3142, 2921, "2017-02-17", 40, 42, 48),
    2017: ("2016-11-07", 2691, 1945, 2417, 2422, "2018-02-16", 29, 31, 47),
    2018: ("2017-10-25", 1990, 1666, 2107, 2197, "2019-02-15", 27, 29, 46),
}


def autumn(y, origin, ytd, committed, plan, actual, released):
    if not (date(y-1, 9, 30) < date.fromisoformat(origin) < date(y, 1, 1)
            and date(y, 12, 31) < date.fromisoformat(released)
            and 0 <= committed <= plan):
        raise ValueError("Inconsistent period or commitment")
    return dict(year=y, cutoff=origin, nine_month_cash=ytd, financial=ytd*4/3,
                committed=committed, plan=plan, half_cut=(committed+plan)/2,
                actual=actual, gap_to_committed=actual-committed, released=released)


def airline():
    base = "https://www.aircanada.com/content/dam/aircanada/portal/documents/PDF/en/"
    for y, values in AIR.items():
        row = autumn(y, *values[:6])
        q3 = base + f"quarterly-result/{y-1}/{y-1}_MDA_q3.pdf"
        fy = base + ("annual-report/2014_ar.pdf" if y == 2014
                     else f"quarterly-result/{y}/{y}_MDA_q4.pdf")
        # Previous calendar Q4 plus nine months already reported at the cutoff.
        q4, page = {2013: (56, 40), 2014: (94, 43), 2015: (344, 47),
                    2016: (386, 50), 2017: (614, 53), 2018: (230, 48)}[y]
        prev = base + ("annual-report/2014_ar.pdf" if y == 2016
                       else f"quarterly-result/{y-2}/{y-2}_MDA_q4.pdf")
        yield dict(**row, trailing=row["nine_month_cash"]+q4, prior_q4=q4,
                   prior_source=f"{prev}#page={page}", cash_source=f"{q3}#page={values[6]}",
                   plan_source=f"{q3}#page={values[7]}", outcome=f"{fy}#page={values[8]}")


def oil():
    # Same owner. Later annual comparatives serve only as outcomes and history.
    for segment, first, second, history in (
        ("Foster Creek and Christina Lake", (700+800, 750+860), (350+425, 400+475),
         (796+794, 403+647, 263+282)),
        ("Conventional oil", (400, 450), (175, 225), (338+474, 63+168, 44+117)),
        ("Narrows Lake", (60, 75), (15, 25), (175, 47, 7)),
        ("Conventional gas", (30, 35), (25, 35), (28, 13, 10)),
        ("Company including other uses", (2500, 2700), (1400, 1600), (3051, 1714, 1026)),
    ):
        for i, (stamp, (low, high)) in enumerate([("2014-12-11", first), ("2015-12-10", second)]):
            midpoint = (low + high) / 2
            prior, actual = history[i:i+2]
            yield dict(segment=segment, budget_date=stamp, year=2015+i, low=low, high=high,
                       midpoint=midpoint, prior=prior, actual=actual,
                       actual_over_plan_pct=100*actual/midpoint,
                       yoy_pct=100*(actual/prior-1))


def scores(rows, arms):
    for arm in arms:
        errors = [abs(r[arm] - r["actual"]) for r in rows]
        yield dict(arm=arm, n=len(rows), mae_cad_m=mean(errors),
                   wins=sum(e < abs(r["financial"] - r["actual"])
                            for e, r in zip(errors, rows)),
                   mae_without_2016=mean(e for e, r in zip(errors, rows) if r["year"] != 2016))


def write(folder, name, rows):
    rows = list(rows)
    with (folder / (name + ".csv")).open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    folder = parser.parse_args().output
    folder.mkdir(parents=True, exist_ok=True)
    write(folder, "cenovus", oil())
    write(folder, "aecon-sources", aecon_sources())
    for name, data, arms in (
        ("aecon", contractor(), ("financial", "momentum", "schedule", "change", "schedule_change")),
        ("air-canada", airline(), ("financial", "trailing", "committed", "half_cut", "plan")),
    ):
        rows = list(data)
        write(folder, name, rows)
        write(folder, name+"-scores", scores(rows, arms))


if __name__ == "__main__":
    main()
