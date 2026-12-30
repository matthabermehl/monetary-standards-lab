"""Capture bounded OSB national business filing rates; replay offline with hashes."""
import argparse
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess

from studies.fit.labour.wds import outside_repository


URL = ('https://ised-isde.canada.ca/site/office-superintendent-bankruptcy/en/'
       'statistics-and-research/annual-business-insolvency-rates-province-and-economic-region')
DEFINITIONS = ('https://ised-isde.canada.ca/site/office-superintendent-bankruptcy/en/'
               'statistics-and-research/annual-insolvency-rates')
PERIODS = tuple(str(y) for y in range(1998, 2019))
FIELDS = {'Insolvency': 'insolvency_per_1000', 'Bankruptcy': 'bankruptcy_per_1000',
          'Proposal': 'proposal_per_1000'}
UNIT = 'formal business filings per 1,000 businesses per calendar year'


class _Tables(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables = []
        self.table = None
        self.row = None
        self.cell = None
        self.caption = None

    def handle_starttag(self, tag, attrs):
        if tag == 'table':
            self.table = {'caption': '', 'rows': []}
        elif self.table is not None:
            if tag == 'caption':
                self.caption = []
            elif tag == 'tr':
                self.row = []
            elif tag in ('td', 'th'):
                self.cell = []

    def handle_data(self, data):
        if self.caption is not None:
            self.caption.append(data)
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if self.table is None:
            return
        if tag == 'caption':
            self.table['caption'] = ' '.join(''.join(self.caption).split())
            self.caption = None
        elif tag in ('td', 'th') and self.cell is not None:
            if self.row is not None:
                self.row.append(' '.join(''.join(self.cell).split()))
            self.cell = None
        elif tag == 'tr' and self.row is not None:
            self.table['rows'].append(self.row)
            self.row = None
        elif tag == 'table':
            self.tables.append(self.table)
            self.table = None


def _validate(annual):
    if set(annual) != set(PERIODS):
        raise ValueError('unexpected business annual coverage; require 1998–2018 only')
    for year, measures in annual.items():
        if set(measures) != set(FIELDS.values()):
            raise ValueError(f'unexpected measures for {year}')
        for value in measures.values():
            if not isinstance(value, str) or not re.fullmatch(r'\d+\.\d', value):
                raise ValueError('expected published nonnegative one-decimal rate')
        total, bankrupt, proposal = (Decimal(measures[field]) for field in FIELDS.values())
        # Each of three separately rounded values has at most 0.05 rounding error.
        if abs(total - bankrupt - proposal) > Decimal('0.15'):
            raise ValueError(f'filing components fail to reconcile in {year}')


def extract(html):
    """Discard all non-Canada rows and periods outside 1998–2018 in memory."""
    parser = _Tables()
    parser.feed(html)
    annual = {}
    for table in parser.tables:
        if not table['caption'].startswith('Annual Business Insolvency Rates by Province'):
            continue
        rows = table['rows']
        if not rows:
            continue
        years = rows[0][2:]
        if not set(years) & set(PERIODS):
            continue
        canada = [i for i, row in enumerate(rows) if row and row[0] == 'Canada']
        if len(canada) != 1:
            raise ValueError('missing or ambiguous Canada row')
        first = canada[0]
        for offset, (name, field) in enumerate(FIELDS.items()):
            row = rows[first + offset]
            if offset == 0:
                row = row[1:]
            if len(row) != len(years) + 1 or row[0] != name:
                raise ValueError('unexpected business rate table structure')
            for year, value in zip(years, row[1:]):
                if year not in PERIODS:
                    continue
                entry = annual.setdefault(year, {})
                if field in entry:
                    raise ValueError('duplicate business observation')
                entry[field] = value
    _validate(annual)
    return dict(sorted(annual.items()))


def save(folder, raw, retrieved_utc):
    """Retain a derived source slice, never the bundled later outcomes."""
    outside_repository(folder)
    if folder.exists():
        raise ValueError('choose a new capture folder')
    annual = extract(raw.decode('utf-8'))
    payload = (json.dumps(annual, indent=2, sort_keys=True) + '\n').encode()
    manifest = {'schema': 1, 'source_url': URL, 'definitions_url': DEFINITIONS,
                'retrieved_utc': retrieved_utc,
                'full_response_sha256': sha256(raw).hexdigest(),
                'source_slice_sha256': sha256(payload).hexdigest(),
                'slice': 'Canada; three filing types; annual 1998–2018; published strings',
                'full_response_retained': False}
    folder.mkdir(mode=0o700, parents=True)
    (folder / 'source-slice.json').write_bytes(payload)
    (folder / 'capture.json').write_text(json.dumps(manifest, indent=2) + '\n')


def capture(folder):
    raw = subprocess.check_output(['curl', '--fail', '--silent', '--show-error',
                                   '--retry', '2', '--max-time', '45',
                                   '--max-filesize', '5000000', URL])
    save(folder, raw, datetime.now(timezone.utc).isoformat())


def load(folder):
    """Return JSON-serializable annual rates, split lists, definitions and provenance."""
    folder = Path(folder)
    outside_repository(folder)
    meta = json.loads((folder / 'capture.json').read_text())
    raw = (folder / 'source-slice.json').read_bytes()
    if meta.get('source_slice_sha256') != sha256(raw).hexdigest():
        raise ValueError('changed source slice fingerprint')
    if (meta.get('schema'), meta.get('source_url'), meta.get('definitions_url')) != (1, URL, DEFINITIONS):
        raise ValueError('changed source identity')
    if datetime.fromisoformat(meta['retrieved_utc']).utcoffset() is None:
        raise ValueError('missing retrieval timezone')
    annual = json.loads(raw)
    _validate(annual)
    return {'annual': {year: {k: float(v) for k, v in row.items()}
                       for year, row in annual.items()},
            'training': [y for y in PERIODS if y <= '2013'],
            'comparison': [y for y in PERIODS if y >= '2014'],
            'metadata': meta | {'unit': UNIT, 'geography': 'Canada',
                'population': 'businesses, including individuals with >=50% business liabilities',
                'numerator': 'OSB formal insolvency filings: bankruptcies plus proposals',
                'denominator': 'publisher business population; denominator counts not supplied here',
                'denominator_break': {'year': 2015,
                    'reason': 'Statistics Canada business-unit count change added about 1 million businesses'},
                'unavailable': ['1997'], 'retrospective_vintage': True,
                'first_release_dates': None,
                'interpretation': 'aggregate formal filing incidence; not a firm or loan default probability'}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--offline', action='store_true')
    args = parser.parse_args()
    if not args.offline:
        capture(args.folder)
    result = load(args.folder)
    print(json.dumps({'training_n': len(result['training']),
                      'comparison_n': len(result['comparison']),
                      'unit': UNIT, 'annual': result['annual'],
                      'metadata': result['metadata']}, indent=2))


if __name__ == '__main__':
    main()
