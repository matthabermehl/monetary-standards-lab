"""Pre-2014 Canadian deposit composition and household purchase authority."""
import argparse
from dataclasses import asdict, dataclass
from fractions import Fraction
from functools import lru_cache
import json
from pathlib import Path
from statistics import median

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique
from studies.fit.labour import wds
from studies.fit.renewal import household

BANKS = 10100109
CUBES = {
    BANKS: 'Chartered banks, assets and liabilities, month-end, Bank of Canada',
    household.EXPENDITURE: household.CUBES[household.EXPENDITURE],
}
SERIES = {
    key: (BANKS, vector, (1, member), ('Canada', label), 6)
    for key, vector, member, label in (
        ('personal_deposits', 41552774, 112, 'Chartered bank deposits, personal'),
        ('chequable', 41552775, 113, 'Chartered bank deposits, personal, chequable'),
        ('notice', 36818, 56, 'Chartered bank deposits, personal, non-chequable, notice'),
        ('term', 36823, 61, 'Chartered bank deposits, personal, term'),
    )
}
EXPENDITURE = 'household_final_consumption_expenditure'
SERIES[EXPENDITURE] = household.SERIES[EXPENDITURE]


def _range_request(frequency, periods):
    vectors = ','.join(str(vector) for _, vector, _, _, code in SERIES.values() if code == frequency)
    return (WDS + f'getDataFromVectorByReferencePeriodRange?vectorIds={vectors}'
            f'&startRefPeriod={periods[0]}&endReferencePeriod={periods[-1]}', None)


REQUESTS = {
    'cubes': (WDS + 'getCubeMetadata', [{'productId': pid} for pid in CUBES]),
    'vectors': (WDS + 'getSeriesInfoFromCubePidCoord',
                [{'productId': pid, 'coordinate': coordinate(ids)}
                 for pid, _, ids, _, _ in SERIES.values()]),
    'monthly': _range_request(6, household.MONTHS),
    'quarterly': _range_request(9, household.QUARTERS),
}


@lru_cache(maxsize=32)
def _ratio(value):
    return Fraction(str(value)).as_integer_ratio()


@dataclass(frozen=True, slots=True)
class SavingsRule:
    term_share: float
    liquid_quarters: float
    maturity: int = 4

    def __post_init__(self):
        if (not 0 <= self.term_share <= 1 or not 0 <= self.liquid_quarters < float('inf')
                or type(self.maturity) is not int or self.maturity < 1):
            raise ValueError('invalid restricted savings rule')

    def target(self, total, quarterly_spending):
        _amounts(total, quarterly_spending)
        part, whole = _ratio(self.term_share)
        cap = part * total // whole
        part, whole = _ratio(self.liquid_quarters)
        protected = -(-part * quarterly_spending // whole)
        return min(cap, max(0, total - protected))


def _amounts(*ticks):
    if any(type(amount) is not int or amount < 0 for amount in ticks):
        raise ValueError('expected nonnegative integer savings ticks')


@dataclass(frozen=True, slots=True)
class Savings:
    # Each bucket is released at a quarter opening, earliest first.
    due: tuple[int, ...]

    def __post_init__(self):
        if not isinstance(self.due, tuple) or not self.due:
            raise ValueError('missing savings maturity buckets')
        _amounts(*self.due)

    @property
    def locked(self):
        return sum(self.due)


@dataclass(frozen=True, slots=True)
class PurchaseFunds:
    liquid: int
    income: int
    released: int
    savings: Savings


def open_savings(total, quarterly_spending, rule):
    """Stagger the opening classification across the first four quarters by default."""
    locked = rule.target(total, quarterly_spending)
    quotients = (locked * i // rule.maturity for i in range(rule.maturity + 1))
    cumulative = tuple(quotients)
    return Savings(tuple(end - start for start, end in zip(cumulative, cumulative[1:])))


def prepare(total, savings, income, tax):
    """Release the current tranche and post wage/distribution income net of tax."""
    _amounts(total, income, tax)
    if savings.locked > total:
        raise ValueError('restricted savings exceed household deposits')
    released = savings.due[0]
    remaining = Savings(savings.due[1:] + (0,))
    net_income = income - tax
    liquid = total - remaining.locked + net_income
    if liquid < 0:
        raise ValueError('household tax exceeds liquid funds')
    return PurchaseFunds(liquid, net_income, released, remaining)


def close_savings(funds, spending, dividend, quarterly_spending, rule):
    """Settle purchases, credit the closing dividend, and classify fresh savings."""
    _amounts(spending, dividend)
    if spending > funds.liquid:
        raise ValueError('household spending exceeds purchase authority')
    if len(funds.savings.due) != rule.maturity:
        raise ValueError('changed savings maturity calendar')
    locked = funds.savings.locked
    total = funds.liquid + locked - spending + dividend
    new_savings = max(0, funds.income - spending) + dividend
    addition = min(new_savings, max(0, rule.target(total, quarterly_spending) - locked))
    return Savings(funds.savings.due[:-1] + (addition,))


def _read(get):
    cubes, vectors = get('cubes'), get('vectors')
    if len(cubes) != len(CUBES) or len(vectors) != len(SERIES):
        raise ValueError('unexpected savings metadata count')
    for product, title in CUBES.items():
        cube = unique(cubes, lambda row: int(row['productId']) == product)
        if cube['cubeTitleEn'] != title:
            raise ValueError('changed savings cube title')
    quarterly, monthly = get('quarterly'), get('monthly')
    if len(quarterly) != 1 or len(monthly) != len(SERIES) - 1:
        raise ValueError('unexpected savings observation series count')
    source, levels = {}, {}
    for key, (pid, vector, ids, labels, frequency) in SERIES.items():
        source[key] = resolve_wds((key, pid, vector, ids, labels, frequency, 6, 81, household.UNIT),
                                  cubes, vectors)
        data = unique(quarterly if frequency == 9 else monthly, lambda row: row['vectorId'] == vector)
        if (data['productId'], data['coordinate']) != (pid, coordinate(ids)):
            raise ValueError('changed savings observation series identity')
        levels[key] = household._points(data['vectorDataPoint'], frequency)

    buckets = ('chequable', 'notice', 'term')
    for month in household.MONTHS:
        total = levels['personal_deposits'][month]
        if total <= 0 or total != sum(levels[key][month] for key in buckets):
            raise ValueError('personal deposit components do not add to a positive total')

    quarters = {}
    for period in household.QUARTERS:
        month = household.quarter_end_month(period)
        row = {key: levels[key][month] for key in (*buckets, 'personal_deposits')}
        expenditure = levels[EXPENDITURE][period]
        if expenditure <= 0:
            raise ValueError('nonpositive quarterly household expenditure')
        row[EXPENDITURE] = expenditure
        row['nonterm'] = row['chequable'] + row['notice']
        for key in buckets:
            row[key + '_share'] = row[key] / row['personal_deposits']
        for key in (*buckets, 'nonterm', 'personal_deposits'):
            row[key + '_to_expenditure'] = row[key] / expenditure
        quarters[household._quarter(period)] = row

    summary = {}
    for key in next(iter(quarters.values())):
        if key.endswith(('_share', '_to_expenditure')):
            values = [row[key] for row in quarters.values()]
            summary[key] = dict(min=min(values), median=median(values), max=max(values))
    rule = SavingsRule(summary['term_share']['median'], summary['nonterm_to_expenditure']['median'])
    return dict(sample=dict(first=next(iter(quarters)), last=next(reversed(quarters)), quarters=len(quarters)),
                vintage='revised historical observations', level_unit=household.UNIT,
                series=source, quarterly=quarters, training_summary=summary, rule=asdict(rule))


def capture(folder: Path):
    wds.capture(folder, REQUESTS, _read)
    return load(folder)


def load(folder: Path):
    """Replay the bounded capture with publisher identities and response fingerprints verified."""
    wds.outside_repository(folder)
    report = wds.replay(folder, REQUESTS, _read, require_timezone=True)
    manifest = json.loads((folder / 'capture.json').read_text())
    report['fingerprints'] = {key: manifest[key]['sha256'] for key in REQUESTS}
    report['retrieved_utc'] = {key: manifest[key]['retrieved_utc'] for key in REQUESTS}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--offline', action='store_true', help='replay without network access')
    args = parser.parse_args()
    print(json.dumps(load(args.folder) if args.offline else capture(args.folder), indent=2))


if __name__ == '__main__':
    main()
