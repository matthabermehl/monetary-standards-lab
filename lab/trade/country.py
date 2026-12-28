"""Regional ownership views of the actual F04 country replay."""

from collections import Counter, defaultdict
from dataclasses import dataclass, fields
from typing import Mapping

from lab.country import BANK, BUYER, FACTORY, FIRM, HOUSEHOLDS, RESERVE, TREASURY, CountryRun
from lab.country.accounts import BASE_ASSEMBLY_WAGE, BASE_GOODS_PRICE, BASE_MATERIAL_PRICE
from lab.ledger import require


@dataclass(frozen=True, slots=True)
class CountryTotals:
    base_ticks: int = 0
    transaction_ticks: int = 0
    person_quarters: int = 0
    household_goods: int = 0
    housing_services: int = 0
    public_goods: int = 0
    factory_inventory: int = 0
    factory_materials: int = 0
    housing_units: int = 0
    nominal_value_added: int = 0
    real_value_added: int = 0
    working_credit_assets: int = 0
    working_credit_liabilities: int = 0
    public_bond_assets: int = 0
    public_bond_liabilities: int = 0


@dataclass(frozen=True, slots=True)
class RegionQuarter:
    region: str
    quarter: int
    totals: CountryTotals


def reaggregate(rows: tuple[RegionQuarter, ...]):
    quarters = defaultdict(Counter)
    for row in rows:
        quarter = quarters[row.quarter]
        for field in fields(CountryTotals):
            quarter[field.name] += getattr(row.totals, field.name)
    return tuple((period, CountryTotals(**counts)) for period, counts in sorted(quarters.items()))


def _control(report):
    return CountryTotals(
        base_ticks=report.money.stock, transaction_ticks=report.money.transaction_money,
        person_quarters=report.hardship.person_quarters,
        household_goods=sum(h.delivered[1].quantity for h in report.households),
        housing_services=sum(h.delivered[0].quantity for h in report.households),
        public_goods=report.public_goods_delivered, factory_inventory=report.factory.inventory_close,
        factory_materials=report.factory.materials_close, housing_units=report.housing_stock,
        nominal_value_added=report.accounts.value_added_ticks,
        real_value_added=report.accounts.real_value_added,
        working_credit_assets=report.credit.outstanding_ticks,
        working_credit_liabilities=report.credit.outstanding_ticks,
        public_bond_assets=report.fiscal.bond_principal_ticks,
        public_bond_liabilities=report.fiscal.bond_principal_ticks)


def partition_country(country: CountryRun, residence: Mapping[int, str]) -> tuple[RegionQuarter, ...]:
    """Assign intact F04 actors and their balances to regions under unchanged matching."""
    require(isinstance(country, CountryRun) and bool(country.quarters), 'completed F04 country replay required')
    base_owners = {a.account_id: a.owner for a in country.quarters[0].money.locations}
    expected_owners = {f'household-{actor}': actor for actor in HOUSEHOLDS}
    expected_owners.update({FACTORY: FIRM, RESERVE: BANK, 'treasury': TREASURY, 'bond-buyer': BUYER})
    require(base_owners == expected_owners, 'F04 wallet ownership does not match the country chart')
    require(set(residence) == set(base_owners.values())
            and all(type(name) is str and bool(name.strip()) for name in residence.values()),
            'each F04 actor requires exactly one region')
    regions = sorted(set(residence.values()))
    by_quarter = defaultdict(list)
    for entry in country.journal:
        by_quarter[entry.event.when.period.quarter].extend(entry.postings)
    balances = Counter()
    loans, debts = Counter(), Counter()

    def replay(quarter):
        for posting in by_quarter.pop(quarter, ()):
            if posting.account_id in base_owners:
                balances[posting.account_id] += posting.debit_ticks - posting.credit_ticks
            if posting.claim_id and posting.claim_id.startswith('working-capital-'):
                key = posting.claim_id
                if posting.account_id == key:
                    loans[key] += posting.debit_ticks - posting.credit_ticks
                else:
                    require(posting.account_id == f'{key}-debt', 'unidentified F04 loan posting')
                    debts[key] += posting.credit_ticks - posting.debit_ticks

    replay(0)
    rows = []
    for period, report in enumerate(country.quarters, 1):
        require(report.quarter == period, 'F04 quarter order does not reconcile')
        replay(period)
        close = {a.account_id: a.ticks for a in report.money.locations}
        require(len(close) == len(report.money.locations)
                and {a.account_id: a.owner for a in report.money.locations} == base_owners
                and all(close[wallet] == balances[wallet] for wallet in base_owners)
                and close == dict(report.close_cash), 'F04 posted cash and regional opening chart do not reconcile')
        values = {name: Counter() for name in regions}
        require(loans == debts and all(face >= 0 for face in loans.values()), 'unmatched F04 working credit')
        for wallet, owner in base_owners.items():
            values[residence[owner]]['base_ticks'] += balances[wallet]
        # F04 requires its temporary borrower deposit to be zero at every close.
        for wallet, ticks in report.money.transaction_balances:
            if wallet in base_owners:
                values[residence[base_owners[wallet]]]['transaction_ticks'] += ticks
            else:
                require(wallet == 'settlement-deposit' and ticks == 0, 'unallocated F04 transaction balance')
        for household in report.households:
            actor = household.state.household_id
            require(household.state.liquid_ticks == balances[f'household-{actor}'],
                    'F04 household cash differs from its posted wallet')
            group = values[residence[actor]]
            group['person_quarters'] += household.state.people
            group['household_goods'] += household.delivered[1].quantity
            group['housing_services'] += household.delivered[0].quantity
        values[residence[FIRM]].update(
            factory_inventory=report.factory.inventory_close, factory_materials=report.factory.materials_close,
            housing_units=report.housing_stock, working_credit_liabilities=sum(debts.values()),
            nominal_value_added=(report.accounts.manufacturing_value_added_ticks
                                 + report.accounts.construction_value_added_ticks
                                 + report.accounts.rental_services_ticks),
            real_value_added=((report.factory.output + sum(v['housing_services'] for v in values.values()))
                              * BASE_GOODS_PRICE - report.factory.materials_used * BASE_MATERIAL_PRICE
                              + report.housing_started * BASE_ASSEMBLY_WAGE))
        values[residence[BANK]]['working_credit_assets'] += sum(loans.values())
        values[residence[TREASURY]].update(
            public_goods=report.public_goods_delivered, public_bond_liabilities=report.fiscal.bond_principal_ticks)
        for bond in report.bonds:
            values[residence[bond.holder]]['public_bond_assets'] += bond.principal_ticks
        slices = tuple(RegionQuarter(name, period, CountryTotals(**values[name])) for name in regions)
        require(reaggregate(slices) == ((period, _control(report)),), 'F04 regional totals do not reaggregate')
        rows.extend(slices)
    require(not by_quarter, 'F04 posting falls outside the replay quarters')
    return tuple(rows)
