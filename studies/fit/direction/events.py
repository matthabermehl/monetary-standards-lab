"""Retrospective Canadian trade contrasts. Never estimate tariff rates from sections."""
import argparse
import csv
import json
from hashlib import file_digest
from pathlib import Path
from zipfile import ZipFile

from ..pulse import trade

INDEX = '12100168-eng.zip'
DIGEST = '389ca628ab5dfb457e42addecc9b6eeb040590ac777786c613c53124b27e881b'
DETAIL = {'C14': ['311', '312', '321', '327', '324'], 'C16': ['241'], 'C19': ['411', '413']}
DONORS = ('C11', 'C15', 'C17', 'C21')
# Effective dates select US actions. One unit per package, never sum across packages.
PACKAGES = {
    'metals': ('C14', ['2025-03-12']),
    'vehicles': ('C19', ['2025-04-03', '2025-05-03']),
    'lumber': ('C16', ['2025-10-14']),
    'metals_revision': ('C14', ['2026-04-06', '2026-06-08']),
    'scope': ('C19', ['2026-08-22', '2026-09-15', '2026-10-30']),
    'vehicle_notice': ('C19', [None]),
}
RELEASE = {'2025-06': '2025-08-05', '2025-08': '2025-10-07',
           '2026-01': '2026-03-12', '2026-09': '2026-11-04', '2026-10': '2026-12-08'}
WATCH = {'2026-11': '2027-01-07', '2026-12': '2027-02-04', '2027-01': '2027-03-09',
         '2027-02': '2027-04-06', '2027-03': '2027-05-05', '2027-04': '2027-06-09'}


def shift(m, n):
    year, month = divmod(int(m[:4])*12 + int(m[5:7])-1+n, 12)
    return f'{year}-{month+1:02}'


def windows(announcement, last, cutoff, first=None):
    a = announcement[:7]
    result = dict(early=[shift(a, i) for i in range(-6, -3)],
                  before=[shift(a, i) for i in range(-3, 0)])
    if last is None:
        return dict(**result, announcement=[], rollout=[], post=None, missing=None)
    start = (first or last)[:7]
    end = last[:7]
    if not a <= start <= end:
        raise ValueError('chronology')
    m = a
    result.update(announcement=[], rollout=[], post=[], missing=[])
    while m <= end and m <= cutoff:
        result['announcement' if m < start else 'rollout'].append(m)
        m = shift(m, 1)
    for n in (1, 2, 3):
        m = shift(end, n)
        result['post' if m <= cutoff else 'missing'].append(m)
    return result


def inputs(folder, root):
    payload = json.loads((folder/'trade.json').read_text())
    if payload != trade.replay(folder):
        raise ValueError('pulse artifact does not reproduce')
    # Add two earlier years to cover same-window placebo denominators.
    data = {(r['month'], r['code']): (r['world_k'], r['us_k']) for r in payload['monthly']}
    raw = {}
    with ZipFile(folder/trade.FILE) as z, z.open('12100175.csv') as stream:
        for line in stream:
            if (b'"2022-' <= line[:6] <= b'"2023-' and line[10:19] == b'"Canada",'
                    and b'"Domestic export"' in line):
                r = next(csv.reader([line.decode()]))
                if r[5] in trade.PARTNERS and r[4][-4:-1] in (*DETAIL, *DONORS):
                    key = r[0], r[4][-4:-1], r[5]
                    if key in raw or r[6] != 'Dollars' or r[8] != 'thousands' or r[13]:
                        raise ValueError(key)
                    raw[key] = int(r[12])
    for i in range(24):
        m = shift('2022-01', i)
        for code in (*DETAIL, *DONORS):
            data[m, code] = tuple(raw[m, code, p] for p in trade.PARTNERS)
    with (root/INDEX).open('rb') as f:
        if file_digest(f, 'sha256').hexdigest() != DIGEST:
            raise ValueError('different price and volume vintage')
    indices, labels = {}, {}
    codes = set(DETAIL).union(*DETAIL.values())
    with ZipFile(root/INDEX) as z, z.open('12100168.csv') as stream:
        for line in stream:
            if b'"Export","Customs","Unadjusted"' not in line:
                continue
            r = next(csv.reader([line.decode()]))
            code = r[8][-4:-1]
            if code not in codes or (r[6], r[7]) not in {
                    ('Price index', 'Paasche current weighted'), ('Volume index', 'Laspeyres fixed weighted')}:
                continue
            key = r[0], code, r[6]
            if key in indices or r[9] != 'Index, 2017=100' or r[16] not in ('', 'p'):
                raise ValueError(key)
            labels[code] = r[8]
            indices[key] = float(r[15])
    return payload, data, indices, labels


def totals(data, months, code):
    cells = [data[m, code] for m in months]
    if not cells or any(not 0 < us < world for world, us in cells):
        raise ValueError('invalid destination split')
    return tuple(map(sum, zip(*cells)))


def growth(x, y):
    return 100*(x-y)/y


def change(data, months, code):
    w, u = totals(data, months, code)
    pw, pu = totals(data, [shift(m, -12) for m in months], code)
    other = w-u-(pw-pu)
    return dict(us_change_k=u-pu, other_change_k=other, world_change_k=w-pw,
                offset_pct=100*other/(pu-u) if u < pu else None,
                us_pct=growth(u, pu), other_pct=growth(w-u, pw-pu),
                gap_pp=growth(u, pu)-growth(w-u, pw-pu))


def episode(actions, data, indices, code, dates, cutoff):
    selected = [x for x in actions if x['actor'] == 'US' and x['effective'] in dates]
    if [x['effective'] for x in selected] != dates:
        raise ValueError('unmatched action')
    announcement = selected[0]['announced']
    w = windows(announcement, dates[-1], cutoff, dates[0])
    base = w['early'] + w['before']
    if dates[-1] is None or base[-1] > cutoff:
        return dict(announcement=announcement, effective=dates, contrast=None,
                    missing_baseline=[m for m in base if m > cutoff], code=code,
                    status='await implementation notice' if dates[-1] is None else 'incomplete baseline')

    def exposure(c):
        world, us = totals(data, base, c)
        return 100*us/world

    match = min(DONORS, key=lambda c: abs(exposure(c)-exposure(code)))

    def compare(ms):
        target, control = (change(data, ms, c) for c in (code, match))
        return dict(months=ms, target=target, control=control,
                    relative_gap_pp=target['gap_pp']-control['gap_pp'])

    def context(ms, c, kind):
        return growth(sum(indices[m, c, kind] for m in ms),
                      sum(indices[shift(m, -12), c, kind] for m in ms))

    periods = {}
    for name, ms in w.items():
        if not ms or name == 'missing':
            continue
        periods[name] = dict(**compare(ms), world_all_exports_yoy_pct={
            c: {k: context(ms, c, k) for k in ('Price index', 'Volume index')}
            for c in [code, *DETAIL[code]]})

    def difference(left, right):
        return dict(gap_pp=right['target']['gap_pp']-left['target']['gap_pp'],
                    matched_pp=right['relative_gap_pp']-left['relative_gap_pp'])

    contrast = placebo = released = None
    if not w['missing'] and w['post']:
        contrast = difference(periods['before'], periods['post'])
        placebo = difference(*(compare([shift(m, -12) for m in w[p]]) for p in ('before', 'post')))
        released = RELEASE[w['post'][-1]]
    return dict(code=code, announcement=announcement, effective=dates, periods=periods,
                status='incomplete follow-up' if w['missing'] else 'observed',
                expected_gap='negative' if dates[0] in {'2025-03-12', '2025-04-03', '2025-10-14'} else None,
                match=match, pre_us_pct={c: exposure(c) for c in (code, *DONORS)},
                pretrend=difference(periods['early'], periods['before']), contrast=contrast,
                prior_year_placebo=placebo, missing=w['missing'], released_by=released,
                concurrent=[x for x in actions if x not in selected and x['effective']
                            and base[0] <= x['effective'][:7] <= (w['post'] or w['rollout'] or base)[-1]])


EXPANSION_WATCH = dict(
    announced='2026-12-31', clause='1(c)',
    source=('https://www.whitehouse.gov/presidential-actions/2026/12/further-strengthening-american-'
            'automotive-manufacturing-and-adjusting-imports-of-automobiles-and-automobile-parts-into-the-united-states/'),
    alternatives_pct={'comparable_autos_or_engines_inclusive_column_1_and_auto_232': 10,
                      'cusma_automobiles_non_us_content': 20},
    verify=['approved US expansion plan', 'comparable products', 'annual allocation tied to added US capacity',
            'benefit period and milestones', 'origin and content documentation', 'actual entries'],
    uptake=None, additive=False)


def replay(folder, root):
    payload, data, indices, labels = inputs(folder, root)
    actions = payload['events']
    return dict(as_of=payload['as_of'], vintage=payload['release'], cutoff=payload['latest_month'],
                units=payload['units'], customs=payload['source'], index_labels=labels,
                index_source=dict(url=trade.URL.replace(trade.FILE, INDEX), sha256=DIGEST),
                actions=actions, watch=WATCH, vehicle_expansion_watch=EXPANSION_WATCH,
                superseded_next_release=payload['next_release'],
                release_sources={m: f'https://www150.statcan.gc.ca/n1/daily-quotidien/{s}/dq{s}a-eng.htm'
                                 for m, d in RELEASE.items() for s in [d[2:].replace('-', '')]},
                episodes={k: episode(actions, data, indices, c, ds, payload['latest_month'])
                          for k, (c, ds) in PACKAGES.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trade', type=Path)
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    (args.root/'report.json').write_text(json.dumps(replay(args.trade, args.root), indent=2)+'\n')
