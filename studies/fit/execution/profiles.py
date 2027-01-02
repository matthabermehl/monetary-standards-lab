"""Federal vote-level fiscal quarter timing. Python stdlib, local archives."""
import argparse
import csv
import hashlib
import html
import json
import re
from urllib.parse import urljoin, urlsplit
from urllib.request import urlopen
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
from statistics import mean

BASE = "https://open.canada.ca/data/dataset/a35cf382-690c-4221-a971-cf0fd189a46f/resource/"
SOURCES = {
    "annual.csv": BASE + "3bafde71-8cb8-460e-93e2-691295221063/download/eav_eac_en.csv",
    "check.csv": BASE + "e62ecde5-36cb-438c-88e2-ce93f97ef302/download/organizations_voted_spending.csv",
}
VOTES = {1: ("Operating/Program", 1), 5: ("Capital", 2), 10: ("Grants & Contributions", 3)}
MONTHS = {'jun': 1, 'sep': 2, 'dec': 3}


DIRECTORIES = {
    1: "https://agriculture.canada.ca/en/about-our-department/transparency-and-corporate-reporting/financial-reports",
    26: "https://www.cbsa-asfc.gc.ca/agency-agence/reports-rapports/menu-eng.html",
    46: "https://www.canada.ca/en/revenue-agency/programs/about-canada-revenue-agency-cra/canada-revenue-agency-quarterly-financial-report.html",
    65: "https://inspection.canada.ca/en/about-cfia/transparency/corporate-management-reporting/reports-parliament/financial-reporting",
    95: "https://www.asc-csa.gc.ca/eng/publications/qfr.asp",
    117: "https://www.canada.ca/en/correctional-service/corporate/transparency/reporting.html",
    125: "https://www.dfo-mpo.gc.ca/about-notre-sujet/publications/reports-rapports-eng.htm#qfr",
    127: "https://www.canada.ca/en/health-canada/corporate/about-health-canada/accountability-performance-financial-reporting/estimates/quarterly-financial-reports.html",
    129: "https://www.rcaanc-cirnac.gc.ca/eng/1537895387412/1537895417837",
    130: "https://ised-isde.canada.ca/site/planning-performance-reporting/en/planning-and-performance-reporting/departmental-results-reports/quarterly-financial-reports",
    133: "https://www.canada.ca/en/department-national-defence/corporate/reports-publications/quarterly-financial.html",
    137: "https://www.canada.ca/en/environment-climate-change/corporate/transparency/finances/quarterly-financial-reports.html",
    237: "https://housing-infrastructure.canada.ca/pub/index-eng.html",
    263: "https://parks.canada.ca/agence-agency/dp-pd/rft-qfr",
    348: "https://www.sac-isc.gc.ca/eng/1536161023712/1536161049938",
}


def links(page, url):
    for path, text in re.findall(r"""<a\b[^>]*?href=["']([^"']+)["'][^>]*>(.*?)</a>""",
                                 page, re.I | re.S):
        target = urljoin(url, html.unescape(path)).replace('http:', 'https:')
        host = urlsplit(target).hostname or ''
        if target.startswith('https://') and host.endswith(('.canada.ca', '.gc.ca')):
            yield target, clean(text)


def discover(fetch):
    """Reconstruct links for the 15 reporting institutions in this panel."""
    # Fixed retrospective cohort. Q1 to Q3 all fall in the fiscal start year.
    todo = {}
    for org, base in DIRECTORIES.items():
        index = fetch(str(org), base)
        candidates = [(url, t) for url,t in links(index, base)
                      if re.search('quarter|qfr|rft|june|september|december|2023-24',url+t,re.I)
                      and '.pdf' not in url and '#' not in url]
        for i, (url, t) in enumerate(candidates):
            if not re.search('201[6-9]|202[0-5]', t+url) or not re.search('quarter|qfr|rft', t+url, re.I):
                continue
            key = f'q{org}_{i}'
            todo[key] = url
            page = fetch(key, url)
            if org == 133:
                for target, label in links(page, url):
                    if re.search('table 1.*statement of authorities', label, re.I) and '#' not in target:
                        todo[key+'s'] = target
                        fetch(key+'s', target)
    return todo


def acquire(folder):
    folder.mkdir(parents=True, exist_ok=False)

    def fetch(key, url):
        with urlopen(url, timeout=60) as response:
            raw = response.read()
        (folder/key).write_bytes(raw)
        return raw.decode(errors='replace')

    for key, url in SOURCES.items():
        fetch(key, url)
    (folder/'todo.json').write_text(json.dumps(discover(fetch), indent=1))


def clean(s):
    s = re.sub(r'<sup\b.*?</sup>', '', s, flags=re.S | re.I)
    return ' '.join(html.unescape(re.sub('<[^>]*>', ' ', s)).split())


def number(s):
    text = re.sub(r'[, $]', '', s).replace('−', '-')
    return int(re.sub(r'^\((\d+)\)$', r'-\1', text))


def extract(page):
    """Resolve each quarter by its own column labels, including prior comparatives."""
    records = []
    for table in re.finditer(r'<table\b.*?</table>', page, re.S | re.I):
        part = table.group()
        context = clean(page[max(0, table.start()-850):table.start()] + part[:2100])
        if not re.search(r'thousand|\$\s*000|000[’\x27]s', context, re.I):
            continue
        rows = [[clean(c) for c in re.findall(r'<t[dh]\b[^>]*>(.*?)</t[dh]>', r, re.S | re.I)]
                for r in re.findall(r'<tr\b.*?</tr>', part, re.S | re.I)]
        for i, header in enumerate(rows[:4]):
            h = [col.lower() for col in header]
            if not any('available' in col or 'main estimates' in col for col in h):
                continue
            if len(h) == 5 and not h[-1]:
                h = h[:-1]
            n = len(h) // 3 * 3
            if n not in (3, 6):
                continue
            h = h[-n:]
            if i+1 < len(rows) and len(rows[i+1]) == n and 'mar' in rows[i+1][0].lower():
                h = [a + ' ' + b.lower() for a, b in zip(h, rows[i+1])]
            for off in range(0, n, 3):
                cols = h[off:off+3]
                if 'available' not in cols[0] and 'main estimates' not in cols[0]:
                    continue
                y = [j for j in (1, 2) if re.search('year[ -]+to[ -]+date', cols[j])]
                if len(y) != 1:
                    continue
                j = 3-y[0]
                stamp = re.search(r'(jun|sep|dec)\w*\.?\s+3[01][, ]+\s*(20\d\d)', cols[j])
                if not stamp or 'quarter' not in cols[j]:
                    continue
                year = int(stamp[2])
                fiscal = re.search(r'fiscal year (20\d\d)', cols[0])
                if (fiscal and int(fiscal[1]) != year) or str(year+1) not in cols[0]:
                    continue
                for r in rows[i+1:]:
                    if len(r) == n+2:
                        r = r[:-1] if not r[-1] else [' '.join(r[:2])] + r[2:]
                    if len(r) != n+1:
                        continue
                    label = r[0].lower()
                    vote = re.match(r'(?:net )?vote\s*(1|5|10)\b', label)
                    if not vote:
                        continue
                    v = int(vote[1])
                    terms = [k for k, word in [(1,'operating'), (5,'capital'), (10,'grant')] if word in label]
                    if terms != [v]:
                        continue
                    try:
                        amounts = [number(c) for c in r[off+1:off+4]]
                    except ValueError:
                        continue
                    records.append(dict(year=year, quarter=MONTHS[stamp[1]], vote=v, label=r[0],
                                        reference=amounts[0], used=amounts[j], ytd=amounts[y[0]]))
    return records


def close_year(rows, annual):
    if len(rows) != 3 or annual <= 0:
        raise ValueError("missing quarterly or annual total")
    prior = 0
    amounts = []
    for r in rows:
        delta = r['ytd'] - prior
        if abs(delta - r['used']) > 1 or (not amounts and delta != r['used']):
            raise ValueError("inconsistent quarter vs cumulative")
        amounts.append(delta * 1000)
        prior = r['ytd']
    return amounts + [annual - sum(amounts)]


def average(rows):
    return [mean(col) for col in zip(*(r['shares'] for r in rows))]


def predict(panel, target):
    past = [r for r in panel if r['year'] <= target['year']-2]
    same = [r for r in past if r['vote'] == target['vote']]
    # The department created in June 2024 explicitly restarts its reporting history.
    own = [r for r in same if r['org'] == target['org'] and
           (r['org'] != 237 or (r['year'] < 2024) == (target['year'] < 2024))]
    peers = [r for r in same if r['org'] != target['org']]
    if not own or not peers:
        return {}
    return dict(even=[.25]*4, pooled=average(past), peers=average(peers),
                own=average(own), last=max(own, key=lambda r: r['year'])['shares'],
                blend=[(a+b)/2 for a,b in zip(average(peers), average(own))])


def annuals(folder):
    checks = defaultdict(list)
    with (folder/'check.csv').open(encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            key = (r['year'], r['organization_id'], r['vote_number'])
            checks[key].append((r['vote_type_id'], r['expenditure']))
    with (folder/'annual.csv').open(encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            # The leading year in FY 2025-26 is 2025.
            yr, org, vote = r['fy_ef'][3:7], r['org_id'], r['vote_and_statutory']
            if not vote.isdigit() or int(vote) not in VOTES or not '2016' <= yr <= '2025':
                continue
            label, code = VOTES[int(vote)]
            if r['description'] != label:
                continue
            values = checks[yr, org, vote]
            cross = None
            if len(values)==1 and values[0][0]==str(code):
                cross = Decimal(values[0][1])
            if r['expenditures'] == '.':
                continue
            annual = Decimal(r['expenditures'])
            yield dict(year=int(yr), org=int(org), vote=int(vote), name=r['org_name'],
                       annual=int(annual) if annual == int(annual) else float(annual),
                       crosscheck=(int(cross) if cross == int(cross) else float(cross))
                       if annual == cross else None)


def reports(folder):
    current, comparative = defaultdict(list), defaultdict(list)
    sources = {}
    for k, url in (SOURCES | json.loads((folder/'todo.json').read_text())).items():
        f = folder/k
        data = f.read_bytes()
        sources[k] = dict(url=url, sha256=hashlib.sha256(data).hexdigest())
        if k in SOURCES:
            continue
        page = data.decode(errors='replace')
        rows = extract(page)
        title = re.search('<title[^>]*>(.*?)</title>', page, re.S | re.I)
        heading = clean(title[1]) if title else ''
        mod = re.search(r'dcterms.modified[^>]*content="(\d{4}-\d\d-\d\d)', page, re.I)
        modified = mod[1] if mod else None
        sources[k].update(title=heading, modified=modified, parsed=len(rows))
        if not rows:
            continue
        years = re.findall(r'20\d\d', heading)
        if not years:
            date = re.search(r'quarter ended (?:June|September|December) 3[01],? (20\d\d)', clean(page), re.I)
            if not date:
                continue
            years = [date[1]]
        year = int(years[0])
        org = int(k.split('_')[0][1:])
        for r in rows:
            key = (r['year'], org, r['vote'], r['quarter'])
            month = re.search(r'(jun|sep|dec)\w*\s+3[01]', heading.lower())
            if month and MONTHS[month[1]] != r['quarter']:
                continue
            if r['year'] in (year-1, year):
                db = current if r['year']==year else comparative
                db[key].append(dict(r, source=k, modified=modified))
    return current, comparative, sources


def analyse(folder):
    current, comparative, sources = reports(folder)
    panel, dropped, revisions = [], [], []
    for key, group in current.items():
        if len(group)==1 and len(comparative[key])==1:
            a, b = group[0], comparative[key][0]
            revisions.append(dict(key=key, original=a['source'], later=b['source'],
                                  used=b['used']-a['used'], ytd=b['ytd']-a['ytd']))
    seen = set()
    for a in annuals(folder):
        key = (a['year'], a['org'], a['vote'])
        if key in seen:
            raise ValueError(f'duplicate annual vote {key}')
        seen.add(key)
        groups = [current[key+(q,)] for q in (1,2,3)]
        try:
            if a['org']==237 and a['year']==2024:
                raise ValueError("department changed June 2024")
            if a['crosscheck'] is None:
                raise ValueError("unmatched annual")
            if any(len(g)!=1 for g in groups):
                raise ValueError("missing or ambiguous report")
            rows = [g[0] for g in groups]
            amounts = close_year(rows, a['annual'])
        except ValueError as exc:
            dropped.append(dict(a, reason=str(exc), matches=[len(g) for g in groups]))
            continue
        panel.append(dict(a, reports=rows, quarters=amounts, shares=[x/a['annual'] for x in amounts]))
    scores = score(panel)
    strict = score(panel, dated=True)
    stable = score([r for r in panel if not (r['year']==2025 and r['org'] in (125,133))])
    positive = score([r for r in panel if min(r['quarters']) >= 0])
    return dict(panel=panel, dropped=dropped, revisions=sorted(revisions, key=lambda r: r["key"]), sources=sources,
                quarterly=[r for group in current.values() for r in group],
                comparatives=[r for group in comparative.values() for r in group],
                scores=scores, dated=strict, nonnegative=positive,
                summary={label: summarize(rows) for label, rows in
                         [('main', scores), ('dated', strict), ('nonnegative', positive), ('without_transfer_pair', stable)]})


def plausible_date(r, origin):
    for quarter in r['reports']:
        close = ('06-30','09-30','12-31')[quarter['quarter']-1]
        if not f"{r['year']}-{close}" <= (quarter['modified'] or '') < f"{origin}-04-01":
            return False
    return True


def score(panel, dated=False):
    scores = []
    for r in panel:
        if r['year'] < 2022:
            continue
        history = [x for x in panel if x['year'] <= r['year']-2 and
                   (not dated or plausible_date(x, r['year']))]
        estimates = predict(history, r)
        if not estimates:
            continue
        errors = {k:mean(abs(a-b)*100 for a,b in zip(r['shares'],v)) for k,v in estimates.items()}
        scores.append(dict(year=r['year'], org=r['org'], vote=r['vote'], annual=r['annual'],
                           train=[[x['year'],x['org'],x['vote']] for x in history],
                           shares=r['shares'], estimates=estimates, mae=errors))
    return scores


def summarize(scores):
    metrics = {}
    for vote in VOTES:
        rows = [r for r in scores if r['vote']==vote]
        if not rows:
            continue
        groups = {'all': rows, 'excluding_defence': [r for r in rows if r['org']!=133]}
        for year in range(2022,2026):
            groups[str(year)] = [r for r in rows if r['year']==year]
        for org in sorted({r['org'] for r in rows}):
            groups[f'org_{org}'] = [r for r in rows if r['org']==org]
        metrics[vote] = {}
        for label, sample in groups.items():
            if not sample:
                continue
            total = sum(r['annual'] for r in sample)
            keys = sample[0]['mae']
            metrics[vote][label] = dict(
                n=len(sample), orgs=len({r['org'] for r in sample}), total=total,
                profile=average(sample),
                mae={k: mean(r['mae'][k] for r in sample) for k in keys},
                weighted={k: sum(r['mae'][k]*r['annual'] for r in sample)/total for k in keys},
                own_wins={k: sum(r['mae']['own'] < r['mae'][k] for r in sample) for k in keys},
                observed_quarters_mae={k: mean(abs(r['shares'][i]-r['estimates'][k][i])*100
                                              for r in sample for i in range(3)) for k in keys})
    return metrics


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--acquire', action='store_true', help='download into a new external directory')
    options = parser.parse_args()
    folder = options.archive
    if options.acquire:
        acquire(folder)
    result = analyse(folder)
    (folder/'profiles.json').write_text(json.dumps(result, indent=1, allow_nan=False))
    for name in ('panel', 'scores'):
        print(name, Counter(r['org'] for r in result[name] if r['vote']==5))
