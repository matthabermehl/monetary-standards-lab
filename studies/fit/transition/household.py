"""Legacy household mortgage fund positions and bounded Canadian evidence."""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass, replace
import json
from math import isfinite
from pathlib import Path
from statistics import median

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique
from studies.fit.continuity import savings
from studies.fit.labour import wds
from studies.fit.renewal import household as historical


@dataclass(frozen=True, slots=True)
class HouseholdRule:
    housing_to_spending: float
    mortgage_to_spending: float
    interest_rate: float
    principal_rate: float
    deposit_to_spending: float

    def __post_init__(self):
        ratios = (self.housing_to_spending, self.mortgage_to_spending,
                  self.deposit_to_spending, self.interest_rate)
        if (any(not isfinite(value) or value < 0 for value in ratios)
                or not 0 < self.principal_rate <= 1):
            raise ValueError('invalid household balance-sheet rule')


@dataclass(frozen=True, slots=True)
class Balance:
    housing: int
    principal: int
    principal_arrears: int = 0
    interest_arrears: int = 0

    def __post_init__(self):
        savings._amounts(self.housing, self.principal, self.principal_arrears, self.interest_arrears)
        if self.principal_arrears > self.principal:
            raise ValueError('household principal arrears exceed the principal owed')

    @property
    def liability(self):
        return self.principal + self.interest_arrears

    @property
    def fund_asset(self):
        """Mortgage asset held by the nonbank fund at outstanding face value."""
        return self.liability

    @property
    def fund_units(self):
        """Outstanding principal of the fund units held by the investing household."""
        return self.principal

    @property
    def creditor_asset(self):
        """Investor's fund interest at face, including the pending interest pass-through."""
        return self.fund_units + self.interest_arrears

    def remark(self, residential_value):
        """Value the existing housing interest without a cash or mortgage posting."""
        return replace(self, housing=residential_value)


@dataclass(frozen=True, slots=True)
class Service:
    balance: Balance
    interest_accrued: int
    interest_due: int
    principal_due: int
    interest_paid: int
    principal_paid: int

    @property
    def paid(self):
        return self.interest_paid + self.principal_paid

    @property
    def cash_postings(self):
        """Debit the borrower and credit the creditor the same amount."""
        return -self.paid, self.paid


def _floor(ticks, ratio):
    part, whole = savings._ratio(ratio)
    return ticks * part // whole


def open_balance(residential_value, quarterly_spending, rule):
    """Open a legacy mortgage held by a funded nonbank pass-through fund."""
    savings._amounts(residential_value, quarterly_spending)
    principal = min(residential_value, _floor(quarterly_spending, rule.mortgage_to_spending))
    return Balance(residential_value, principal)


def deposit_gap(deposits, quarterly_spending, rule):
    """Return measured minus modeled deposit coverage in ticks, without funding it."""
    savings._amounts(deposits, quarterly_spending)
    return _floor(quarterly_spending, rule.deposit_to_spending) - deposits


def service(balance, liquid, rule, *, residential_value=None):
    """Use available deposits for interest then principal, with unpaid amounts carried forward."""
    savings._amounts(liquid)
    interest_accrued = _floor(balance.principal, rule.interest_rate)
    interest_due = balance.interest_arrears + interest_accrued
    outstanding = balance.principal - balance.principal_arrears
    new_due = min(outstanding, max(1, _floor(balance.principal, rule.principal_rate)))
    principal_due = balance.principal_arrears + new_due
    interest_paid = min(liquid, interest_due)
    principal_paid = min(liquid - interest_paid, principal_due)
    closing = Balance(balance.housing if residential_value is None else residential_value,
                      balance.principal - principal_paid, principal_due - principal_paid,
                      interest_due - interest_paid)
    return Service(closing, interest_accrued, interest_due, principal_due,
                   interest_paid, principal_paid)


BALANCE_SHEET = historical.BALANCE_SHEET
DEBT_SERVICE = 11100065
CUBES = {BALANCE_SHEET: historical.CUBES[BALANCE_SHEET],
         DEBT_SERVICE: 'Debt service indicators of households, national balance sheet accounts'}
SERIES = {
    key: (BALANCE_SHEET, vector, (1, 4, 1, member), ('Canada', 'Households', 'Market value', label))
    for key, vector, member, label in (
        ('dwellings', 62693922, 4, 'Dwellings'),
        ('land_under_dwellings', 1290926710, 114, 'Land underlying dwellings'),
        ('all_mortgage_liabilities', 62693988, 70, 'Mortgages'),
        ('residential_mortgage_liabilities', 1222013141, 105, 'Residential mortgages'),
        ('residential_mortgage_assets', 1222013139, 103, 'Residential mortgages'),
    )
} | {
    key: (DEBT_SERVICE, vector, (1, 1, member), ('Canada', 'Seasonally adjusted at annual rates', label))
    for key, vector, member, label in (
        ('mortgage_principal_saar', 1001696808, 17, 'Obligated mortgage principal payments'),
        ('mortgage_interest_saar', 1001696811, 20, 'Mortgage interest paid'),
    )
}
VECTOR_IDS = ','.join(str(vector) for _, vector, _, _ in SERIES.values())
REQUESTS = {
    'cubes': (WDS + 'getCubeMetadata', [{'productId': pid} for pid in CUBES]),
    'vectors': (WDS + 'getSeriesInfoFromCubePidCoord', [
        {'productId': pid, 'coordinate': coordinate(ids)} for pid, _, ids, _ in SERIES.values()]),
    'quarterly': (WDS + f'getDataFromVectorByReferencePeriodRange?vectorIds={VECTOR_IDS}'
                  f'&startRefPeriod={historical.QUARTERS[0]}&endReferencePeriod={historical.QUARTERS[-1]}', None),
}


def _read(get):
    cubes, vectors, observations = get('cubes'), get('vectors'), get('quarterly')
    if len(cubes) != len(CUBES) or len(vectors) != len(SERIES) or len(observations) != len(SERIES):
        raise ValueError('unexpected household balance-sheet series count')
    for product, title in CUBES.items():
        if unique(cubes, lambda row: int(row['productId']) == product)['cubeTitleEn'] != title:
            raise ValueError('changed household balance-sheet cube title')
    source, levels = {}, {}
    for key, (pid, vector, ids, labels) in SERIES.items():
        unit = historical.UNIT + (' at annual rates' if pid == DEBT_SERVICE else '')
        source[key] = resolve_wds((key, pid, vector, ids, labels, 9, 6, 81, unit), cubes, vectors)
        record = unique(observations, lambda row: row['vectorId'] == vector)
        if (record['productId'], record['coordinate']) != (pid, coordinate(ids)):
            raise ValueError('changed household balance-sheet observation identity')
        levels[key] = historical._points(record['vectorDataPoint'], 9)
    return source, levels


def _summary(values):
    return {'min': min(values), 'median': median(values), 'max': max(values)}


def _report(source, levels, deposits):
    rows = {}
    previous_mortgages = None
    for period in historical.QUARTERS:
        quarter = historical._quarter(period)
        deposit = deposits['quarterly'][quarter]
        spending = deposit[savings.EXPENDITURE]
        row = {key: series[period] for key, series in levels.items()}
        housing = row['dwellings'] + row['land_under_dwellings']
        residential = row['residential_mortgage_liabilities']
        direct = row['residential_mortgage_assets']
        mortgages = row['all_mortgage_liabilities']
        if not (housing > 0 and spending > 0 and mortgages >= residential > 0 and 0 <= direct <= residential):
            raise ValueError('inconsistent household housing, deposits or mortgage observations')
        if previous_mortgages is not None:
            row['interest_rate'] = row['mortgage_interest_saar'] / (4 * previous_mortgages)
            row['principal_rate'] = row['mortgage_principal_saar'] / (4 * previous_mortgages)
        previous_mortgages = mortgages
        rows[quarter] = row | {
            'housing': housing, 'spending': spending, 'deposits': deposit['personal_deposits'],
            'housing_to_spending': housing / spending,
            'mortgage_to_spending': residential / spending,
            'mortgage_to_housing': residential / housing,
            'direct_mortgage_share': direct / residential,
            'deposit_to_spending': deposit['personal_deposits'] / spending,
        }
    keys = (*HouseholdRule.__dataclass_fields__, 'mortgage_to_housing', 'direct_mortgage_share')
    summary = {key: _summary([row[key] for row in rows.values() if key in row]) for key in keys}
    rule = HouseholdRule(**{key: summary[key]['median'] for key in HouseholdRule.__dataclass_fields__})
    return {'sample': deposits['sample'], 'vintage': deposits['vintage'], 'series': source,
            'quarterly': rows, 'training_summary': summary, 'rule': asdict(rule),
            'savings_fingerprints': deposits['fingerprints']}


def load(folder: Path, savings_folder: Path):
    """Replay verified publisher responses without network access."""
    wds.outside_repository(folder)
    source, levels = wds.replay(folder, REQUESTS, _read, require_timezone=True)
    report = _report(source, levels, savings.load(savings_folder))
    manifest = json.loads((folder / 'capture.json').read_text())
    report['fingerprints'] = {key: manifest[key]['sha256'] for key in REQUESTS}
    report['retrieved_utc'] = {key: manifest[key]['retrieved_utc'] for key in REQUESTS}
    return report


def capture(folder: Path, savings_folder: Path):
    """Capture only observations dated 1997Q1 through 2013Q4."""
    deposits = savings.load(savings_folder)
    wds.capture(folder, REQUESTS, lambda get: _report(*_read(get), deposits))
    return load(folder, savings_folder)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('savings_folder', type=Path)
    parser.add_argument('--offline', action='store_true')
    args = parser.parse_args()
    run = load if args.offline else capture
    print(json.dumps(run(args.folder, args.savings_folder), indent=2))


if __name__ == '__main__':
    main()
