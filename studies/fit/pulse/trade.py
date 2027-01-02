"""Canadian domestic exports, December 2026 vintage. Retrospective only."""
import argparse
import csv
from datetime import date
from hashlib import file_digest
import json
from pathlib import Path
from zipfile import ZipFile

FILE = "12100175-eng.zip"
SHA = "a9754b071b40f776037c068a38bd5e3190f5597345f288aef5d45f61a2d68c2f"
URL = "https://www150.statcan.gc.ca/n1/tbl/csv/" + FILE
CODES = ("ALL", "C11", "C12", "C13", "C14", "C15", "C16", "C17", "C18", "C19", "C21", "C22", "C23")
PARTNERS = ("All countries", "United States")


def compare(now, prior, prior_world):
    """Current CAD thousands. Contribution denominator is all Canadian domestic goods exports."""
    w, u = now
    pw, pu = prior
    if not (0 <= u <= w and w > 0 and 0 < pu < pw <= prior_world):
        raise ValueError("invalid destination split or reference denominator")
    return dict(world_k=w, us_k=u, other_k=w-u, us_share_pct=100*u/w,
                us_yoy_pct=100*(u-pu)/pu, world_yoy_pct=100*(w-pw)/pw,
                other_yoy_pct=100*((w-u)-(pw-pu))/(pw-pu),
                us_contribution_pp=100*(u-pu)/prior_world)


def extract(root):
    path = root / FILE
    with path.open('rb') as stream:
        if file_digest(stream, 'sha256').hexdigest() != SHA:
            raise ValueError("different customs vintage, preserve it separately and recheck release date")
    data, labels = {}, {}
    with ZipFile(path) as z, z.open("12100175.csv") as stream:
        for line in stream:
            if not (b'"2023-' <= line[:6] <= b'"2026-' and line[10:19] == b'"Canada",'
                    and b'"Domestic export"' in line):
                continue
            r = next(csv.reader([line.decode()]))
            month, sector, partner = r[0], r[4], r[5]
            if partner not in PARTNERS:
                continue
            code = 'ALL' if sector == 'Total of all merchandise' else sector[-4:-1]
            key = month, code, partner
            if (key in data or code not in CODES or r[6] != 'Dollars' or r[8] != 'thousands'
                    or not r[12] or r[13] not in ('', 'p')):
                raise ValueError(f"unexpected trade cell {key}")
            labels[code] = sector.split(' [')[0]
            data[key] = int(r[12])
    months = [f'{year}-{m:02}' for year in range(2023, 2027)
              for m in range(1, 11 if year == 2026 else 13)]
    for month in months:
        for p in PARTNERS:
            # Twelve independently rounded sections plus one rounded aggregate.
            if abs(sum(data[month, s, p] for s in CODES[1:]) - data[month, 'ALL', p]) > 6:
                raise ValueError(f"sections disagree with total {month} {p}")
    return data, labels, months


def replay(root):
    data, labels, months = extract(root)

    def totals(period, code):
        return tuple(sum(data[m, code, p] for m in period) for p in PARTNERS)

    def rows(period):
        prior = [str(int(m[:4])-1)+m[4:] for m in period]
        result = []
        for code in CODES:
            world, us = totals(months[12:24], code)
            result.append(dict(code=code, sector=labels[code], pre_us_share_pct=100*us/world,
                               **compare(totals(period, code), totals(prior, code), totals(prior, 'ALL')[0])))
        return result

    monthly = [dict(month=m, **row) for m in months[12:] for row in rows([m])]
    windows = {f'{year}-{start:02} to {year}-{end:02}':
               rows([f'{year}-{m:02}' for m in range(start, end+1)])
               for year in (2024, 2025, 2026)
               for start, end in [(1, 2), (3, 5), (6, 7), (8, 8), (9, 10), (1, 10)]}

    def ex_energy(period):
        def subtract(ms):
            return tuple(sum(data[m, 'ALL', p] - data[m, 'C12', p] for m in ms)
                         for p in PARTNERS)
        prior = [str(int(m[:4])-1)+m[4:] for m in period]
        return compare(subtract(period), subtract(prior), totals(prior, 'ALL')[0])

    return dict(ex_energy=dict(latest=ex_energy(months[-1:]), ytd=ex_energy(months[-10:])),
                as_of='2027-01-02', release='2026-12-08', latest_month=months[-1],
                next_release='2027-01-06', source=dict(url=URL, sha256=SHA,
                table='12-10-0175-01', calendar='https://www150.statcan.gc.ca/n1/release-diffusion/2027-eng.pdf'),
                units='Domestic goods exports, customs basis, current CAD thousands, unadjusted',
                latest=monthly[-13:], monthly=monthly, windows=windows, events=events())


def events():
    """Selected rule changes. None means the date is not assigned here."""
    wh = 'https://www.whitehouse.gov/presidential-actions/'
    ca = 'https://www.canada.ca/en/'
    counter = ca + 'department-finance/programs/international-trade-finance-policy/canadas-response-us-tariffs.html'
    industry = ('https://www.ised-isde.canada.ca/site/ised/en/parliamentary-committee-briefing-materials/'
                'appearance-standing-committee-international-trade-ciit-minister-industry-and-minister-responsible')
    auto = ('https://www.whitehouse.gov/fact-sheets/2025/03/fact-sheet-president-donald-j-trump-adjusts-'
            'imports-of-automobiles-and-automobile-parts-into-the-united-states/')
    metals = wh + '2026/04/strengthening-actions-taken-to-adjust-imports-of-aluminum-steel-and-copper-into-the-united-states/'
    scope = wh + ('2026/10/further-modifying-the-scope-of-products-of-canada-subject-to-the-additional-duties-'
                  'imposed-to-offset-canadian-discrimination-against-the-commerce-of-the-united-states-with-respect-to-motor-vehicles/')
    fall = 'https://international.canada.ca/en/global-affairs/corporate/reports/chief-economist/quarterly/fall-2026'
    records = []

    def add(actor, announced, effective, measure, *sources):
        if announced and effective and date.fromisoformat(announced) > date.fromisoformat(effective):
            raise ValueError('unexpected chronology')
        records.append(dict(actor=actor, announced=announced, effective=effective,
                            measure=measure, sources=list(sources)))

    add('US', '2025-02-01', '2025-03-04', 'Border duties of 25%, energy 10%. On February 3 the planned February 4 start was deferred.',
        wh + '2025/02/progress-on-the-situation-at-our-northern-border/')
    add('CA', None, '2025-03-04', '25% counter-tariff on a C$30 billion US import list.', counter)
    add('US', '2025-03-06', '2025-03-07', 'CUSMA qualifying duty-free entries exempt from border duties. Other potash cut to 10%.',
        wh + '2025/03/amendment-to-duties-to-address-the-flow-of-illicit-drugs-across-our-northern-border-0c3c/')
    add('US', '2025-02-10', '2025-03-12', 'Section 232 steel and aluminum duties of 25% including listed derivatives.', industry, metals)
    add('CA', None, '2025-03-13', '25% on C$29.8 billion list including steel and aluminum.', counter)
    add('US', '2025-03-26', '2025-04-03', '25% on covered vehicles. Qualifying CUSMA vehicles can deduct documented US content.', auto, industry)
    add('CA', None, '2025-04-09', '25% on covered US vehicles. Canadian and Mexican content excluded for qualifying CUSMA vehicles.', counter)
    add('CA', None, '2025-04-16', 'Temporary remission for specified US inputs and critical uses, including eligible imports back to March 4.', counter)
    add('US', '2025-03-26', '2025-05-03', '25% on listed auto parts. Qualifying CUSMA parts initially exempt pending a content procedure.', auto, industry)
    add('US', '2025-06-03', '2025-06-04', 'Covered Canadian steel and aluminum rate raised to 50%.', industry, metals)
    add('US', '2025-07-31', '2025-08-01', '25% border rate raised to 35%. CUSMA exemption continues.',
        'https://www.whitehouse.gov/fact-sheets/2025/07/fact-sheet-president-donald-j-trump-amends-duties-to-address-the-flow-of-illicit-drugs-across-our-northern-border/')
    add('CA', '2025-08-22', '2025-09-01', 'Most March counter-tariffs removed. Steel, aluminum and vehicle measures retained.',
        'https://www.pm.gc.ca/en/news/statements/2025/08/22/statement-prime-minister-can-us', counter)
    add('US', '2025-09-29', '2025-10-14', '10% Section 232 duty on listed softwood timber and lumber, separate from trade remedies.',
        wh + '2025/09/adjusting-imports-of-timber-lumber-and-their-derivative-products-into-the-united-states/')
    add('US', '2026-02-20', '2026-02-24', 'IEEPA termination ordered February 20. Temporary 10% Section 122 surcharge starts February 24 with CUSMA and product exemptions.',
        wh + '2026/02/ending-certain-tariff-actions/',
        wh + '2026/02/imposing-a-temporary-import-surcharge-to-address-fundamental-international-payments-problems/')
    add('US', '2026-04-02', '2026-04-06', 'Section 232 metals moved to full customs value. Annex I-A generally 50%, I-B generally 25%, Annex II removals.', metals)
    add('US', '2026-06-01', '2026-06-08', 'Revised metals lists. Annex I-C qualifying Canadian goods face 25% on non-US content.',
        wh + '2026/06/further-adjusting-the-tariff-regimes-for-imports-of-aluminum-steel-and-copper-into-the-united-states/')
    add('US', '2026-07-23', '2026-07-24', 'New Section 301 duty of 10% for Canada with CUSMA, product and transit exceptions as Section 122 expires.',
        'https://ustr.gov/sites/default/files/files/Press/Releases/2026/FLIP%20301%20Investigation%20Final%20Action%20FRN%207-23-26%20FINAL.pdf',
        ca + 'global-affairs/news/2026/07/statement-by-minister-leblanc-on-the-imposition-by-the-us-of-section-301-tariffs-related-to-forced-labour-practices.html')
    add('US', '2026-07-20', '2026-08-22', 'Section 338 duties of 50% on selected goods. August 18 pause moved the August 19 start by three days.', scope, fall)
    add('CA', '2026-08-22', '2026-09-08', 'Counter-tariff list updated August 26 covering C$27.6 billion at 15%, 25% or 50%. In-transit exception.',
        'https://www.pm.gc.ca/en/news/speeches/2026/08/22/prime-minister-carney-delivers-remarks-canada-us-trade-negotiations',
        ca + 'department-finance/news/2026/08/list-of-products-from-the-united-states-subject-to-counter-tariffs-effective-september-8-2026.html',
        'https://budget.canada.ca/2026/report-rapport/anx1-en.html')
    add('US', '2026-09-08', '2026-09-15', 'Section 338 product coverage changed.',
        wh + '2026/09/modifying-the-scope-of-products-of-canada-subject-to-the-additional-duties-imposed-to-offset-canadian-discrimination-against-the-united-states-with-respect-to-motor-vehicles/')
    add('US', None, '2026-09-29', 'Import bans on selected Canadian products including certain alcohol, dairy and motorcycles.', fall)
    add('US', '2026-10-23', '2026-10-30', 'Section 338 list changed again, with both removals and additions.', scope)
    add('US', '2026-12-31', None, '35% on listed Canadian passenger vehicles and core parts. CUSMA treatment limits the base to non-US content subject to documentation. Clause 4 requires a Federal Register notice to set the date.',
        wh + '2026/12/strengthening-actions-taken-to-adjust-imports-of-automobiles-and-their-parts-into-the-united-states/')
    return records


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    root = parser.parse_args().root
    result = replay(root)
    (root/'trade.json').write_text(json.dumps(result, indent=2) + '\n')
