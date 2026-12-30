"""Archived Canadian corporate balances with an explicit payroll measurement bridge."""
from contextlib import ExitStack
from dataclasses import asdict, dataclass, fields
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from io import BytesIO, TextIOWrapper
from pathlib import Path
import argparse
import csv
import json
import subprocess
from zipfile import ZipFile

from studies.fit.labour.wds import outside_repository
from studies.fit.network.allocation import KEYS, split


QUARTERLY = "33100044"
ANNUAL = "33100011"
PRODUCTIVITY = "36100310"
BASE_QUARTERS = ("1994-01", "1994-04", "1994-07", "1994-10")
FIRST_QUARTER = "1995-01"
YEARS = ("1994", "1995")
URL = "https://www150.statcan.gc.ca/n1/tbl/csv/{table}-eng.zip"
NATIONAL = "Total, non-financial industries"
NATIONAL_ANNUAL = "Total non-financial industries"

# Enterprise sector groups from the quarterly SIC-C table. Other is the
# published nonfinancial total less these disjoint groups.
ENTERPRISE_GROUPS = (
    ("Petroleum and natural gas",),
    ("Building materials and construction",),
    ("Beverages and tobacco", "Wood and paper", "Chemicals, chemical products and textiles",
     "Iron, steel and related products", "Non-ferrous metals and primary metal products",
     "Fabricated metal products", "Machinery and equipment (except electrical machinery)",
     "Motor vehicles, parts and accessories, and tires", "Other transportation equipment",
     "Household appliances and electrical products", "Electronic equipment and computer services"),
    ("Transportation services",),
)

# Signed aggregation on SIC industry member IDs. A negative member removes an
# industry included in a published aggregate. Use the published [R] services
# parent (49) because its child 52 exceeds it in the nominal input series.
PRODUCTION_GROUPS = (
    (6, 29, 35), (32,), (9, -10, -22, -29, 3), (33, -35),
    (1, 2, 4, -6, 10, 22, 37, 40, 41, 45, 47, 48, 49),
)

QUARTERLY_FIELDS = (
    "Cash and deposits", "Accounts receivable and accrued revenue", "Inventories",
    "Accounts payable and accrued liabilities", "Borrowings", "From banks",
    "Sales of goods and services", "Operating revenue", "Operating expenses",
    "Other operating expenses", "Operating profit", "Interest on borrowings",
)
ANNUAL_FIELDS = (*QUARTERLY_FIELDS[:5], "Loans and overdrafts from banks", *QUARTERLY_FIELDS[6:])
PRODUCTION_FIELDS = {17: "Gross output", 19: "Labour compensation", 21: "Cost of intermediate inputs"}
PRODUCTION_INDUSTRIES = {
    1: "Agricultural and related services industries",
    2: "Fishing and trapping industries",
    3: "Logging and forestry industries",
    4: "Mining (including milling), quarrying and oil well industries",
    6: "Crude petroleum and natural gas industries",
    9: "Manufacturing industries",
    10: "Food industries",
    22: "Printing, publishing and allied industries",
    29: "Refined petroleum and coal products industries",
    32: "Construction industries",
    33: "Transportation and storage industries",
    35: "Pipeline transport industries",
    37: "Communication and other utility industries",
    40: "Wholesale trade industries",
    41: "Retail trade industries",
    45: "Business service industries",
    47: "Health and social service industries",
    48: "Accommodation, food and beverage service industries",
    49: "Other service industries",
}


@dataclass(frozen=True, slots=True)
class Enterprise:
    """CAD millions. The first six items are stocks, the rest period flows."""
    cash: int
    receivables: int
    inventory: int
    payables: int
    borrowings: int
    bank_loans: int
    sales: int
    revenue: int
    expenses: int
    nondepreciation_expenses: int
    earnings: int
    interest: int

    def __post_init__(self):
        if (any(type(getattr(self, f.name)) is not int for f in fields(self))
                or min(self.cash, self.sales, self.revenue, self.nondepreciation_expenses, self.interest) <= 0
                or min(self.receivables, self.inventory, self.payables, self.bank_loans) < 0
                or self.bank_loans > self.borrowings or self.nondepreciation_expenses > self.expenses):
            raise ValueError("invalid Canadian enterprise stocks or flows")


@dataclass(frozen=True, slots=True)
class Production:
    """Current CAD tenths of millions, from the separate productivity accounts."""
    gross_output: int
    compensation: int
    intermediate: int

    def __post_init__(self):
        if (any(type(x) is not int for x in (self.gross_output, self.compensation, self.intermediate))
                or not 0 < self.compensation < self.gross_output or self.intermediate <= 0):
            raise ValueError("invalid Canadian production account")

    @property
    def labour_share(self) -> Fraction:
        return Fraction(self.compensation, self.compensation + self.intermediate)


@dataclass(frozen=True, slots=True)
class Sector:
    name: str
    corporate: Enterprise
    production: Production

    @property
    def cash_to_payroll(self) -> Fraction:
        corporate = self.corporate
        quarters_of_cost = Fraction(4 * corporate.cash, corporate.nondepreciation_expenses)
        return quarters_of_cost / self.production.labour_share


@dataclass(frozen=True, slots=True)
class FinanceBasis:
    sectors: tuple[Sector, ...]
    national: Enterprise
    opening_quarter: Enterprise
    annual: tuple[Enterprise, Enterprise]
    sources_sha256: tuple[tuple[str, str], ...]

    def __post_init__(self):
        if tuple(row.name for row in self.sectors) != KEYS or len(self.annual) != len(YEARS):
            raise ValueError("unexpected Canadian opening finance basis")
        for field in fields(Enterprise):
            if sum(getattr(row.corporate, field.name) for row in self.sectors) != getattr(self.national, field.name):
                raise ValueError(f"Canadian industry totals do not reconcile for {field.name}")


def _rows(table, data, dates):
    with ZipFile(BytesIO(data)) as archive, TextIOWrapper(archive.open(f"{table}.csv"), "utf-8-sig") as source:
        for row in csv.DictReader(source):
            if row["REF_DATE"] in dates:
                yield row


def _value(row, precision):
    if (row["GEO"], row["DGUID"], row["UOM"], row["SCALAR_FACTOR"], row["DECIMALS"]) != (
            "Canada", "2016A000011124", "Dollars", "millions", str(precision)):
        raise ValueError("unexpected Canadian finance geography or measurement units")
    if row["STATUS"] or row["SYMBOL"] or row["TERMINATED"] or not row["VALUE"]:
        raise ValueError(f"unavailable Canadian finance observation {row['VECTOR']}")
    value = Decimal(row["VALUE"]) * 10**precision
    if not value.is_finite() or value != value.to_integral_value():
        raise ValueError("unexpected Canadian finance precision")
    return int(value)


def _store(result, key, row, precision):
    if key in result:
        raise ValueError(f"duplicate Canadian finance observation {key}")
    result[key] = _value(row, precision)


def _enterprise_rows(table, data, dates, industries, measures, component):
    result = {}
    for row in _rows(table, data, dates):
        industry, measure = row["Industry"], row[component]
        if industry in industries and measure in measures:
            _store(result, (row["REF_DATE"], industry, measure), row, 0)
    expected = {(date, industry, measure) for date in dates for industry in industries for measure in measures}
    missing = expected - result.keys()
    if missing:
        raise ValueError(f"missing Canadian enterprise observations {sorted(missing)}")
    return result


def _quarterly(data):
    industries = (NATIONAL,) + tuple(name for group in ENTERPRISE_GROUPS for name in group)
    values = _enterprise_rows(QUARTERLY, data, BASE_QUARTERS, industries, QUARTERLY_FIELDS,
                              "Balance sheet and income statement components")

    def annual(industry):
        return tuple(values[BASE_QUARTERS[-1], industry, name] if n < 6
                     else sum(values[date, industry, name] for date in BASE_QUARTERS)
                     for n, name in enumerate(QUARTERLY_FIELDS))

    total = annual(NATIONAL)
    groups = tuple(tuple(map(sum, zip(*(annual(i) for i in group), strict=True)))
                   for group in ENTERPRISE_GROUPS)
    other = tuple(x - used for x, used in zip(total, map(sum, zip(*groups, strict=True)), strict=True))
    start = _enterprise_rows(QUARTERLY, data, (FIRST_QUARTER,), (NATIONAL,), QUARTERLY_FIELDS,
                             "Balance sheet and income statement components")
    quarter = Enterprise(*(start[FIRST_QUARTER, NATIONAL, name] for name in QUARTERLY_FIELDS))
    return tuple(map(lambda v: Enterprise(*v), (*groups, other))), Enterprise(*total), quarter


def _annual(data):
    values = _enterprise_rows(ANNUAL, data, YEARS, (NATIONAL_ANNUAL,), ANNUAL_FIELDS,
                              "Financial and taxation components")
    return tuple(Enterprise(*(values[year, NATIONAL_ANNUAL, field] for field in ANNUAL_FIELDS))
                 for year in YEARS)


def _production(data):
    industries = {abs(i) for group in PRODUCTION_GROUPS for i in group}
    values = {}
    for row in _rows(PRODUCTIVITY, data, (YEARS[0],)):
        geo, variable, industry = map(int, row["COORDINATE"].split("."))
        if geo == 1 and industry in industries and variable in PRODUCTION_FIELDS:
            if (row["Multifactor productivity and related variables"], row["Standard Industrial Classification (SIC)"]) != (
                    PRODUCTION_FIELDS[variable], PRODUCTION_INDUSTRIES[industry]):
                raise ValueError("unexpected Canadian KLEMS measure or industry")
            _store(values, (variable, industry), row, 1)
    if len(values) != len(industries) * len(PRODUCTION_FIELDS):
        raise ValueError("missing Canadian KLEMS observations")
    return tuple(Production(*(sum(values[v, abs(i)] * (1 if i > 0 else -1) for i in group)
                              for v in PRODUCTION_FIELDS)) for group in PRODUCTION_GROUPS)


def _decode(files):
    companies, total, first = _quarterly(files[QUARTERLY])
    sectors = tuple(Sector(key, company, production) for key, company, production in
                    zip(KEYS, companies, _production(files[PRODUCTIVITY]), strict=True))
    hashes = tuple((table, sha256(data).hexdigest()) for table, data in sorted(files.items()))
    return FinanceBasis(sectors, total, first, _annual(files[ANNUAL]), hashes)


def load(folder: Path) -> FinanceBasis:
    """Replay only the 1994 and 1995 opening observations from three official captures."""
    return _decode({table: (folder / f"{table}-eng.zip").read_bytes()
                    for table in (QUARTERLY, ANNUAL, PRODUCTIVITY)})


def capture(folder: Path) -> FinanceBasis:
    """Capture the three entirely historical public tables outside the repository."""
    outside_repository(folder)
    if folder.exists():
        raise ValueError("choose a new finance capture folder")
    files = {table: subprocess.check_output([
        "curl", "--fail", "--silent", "--show-error", "--location", "--retry", "2",
        "--max-time", "45", "--max-filesize", "5000000", URL.format(table=table),
    ]) for table in (QUARTERLY, ANNUAL, PRODUCTIVITY)}
    basis = _decode(files)
    with ExitStack() as rollback:
        folder.mkdir(mode=0o700, parents=True)
        rollback.callback(folder.rmdir)
        for table, raw in files.items():
            path = folder / f"{table}-eng.zip"
            with path.open("xb") as target:
                rollback.callback(path.unlink)
                target.write(raw)
        rollback.pop_all()
    return basis


def basis_dict(basis: FinanceBasis) -> dict:
    return asdict(basis)


def basis_from_dict(data: dict) -> FinanceBasis:
    sectors = tuple(Sector(s["name"], Enterprise(**s["corporate"]), Production(**s["production"]))
                    for s in data["sectors"])
    return FinanceBasis(sectors, Enterprise(**data["national"]), Enterprise(**data["opening_quarter"]),
                        tuple(Enterprise(**a) for a in data["annual"]),
                        tuple(tuple(digest) for digest in data["sources_sha256"]))


def opening_cash(basis: FinanceBasis, quarterly_payroll: tuple[int, ...], quarterly_external_sales: tuple[int, ...],
                 total_deposits: int, *, method: str = "payroll") -> tuple[int, ...]:
    """Allocate opening firm ticks, leaving a positive residual for households."""
    if method not in ("payroll", "revenue"):
        raise ValueError("unknown corporate cash basis")
    if (len(quarterly_payroll) != 2 * len(KEYS) or len(quarterly_external_sales) != 2 * len(KEYS)
            or any(type(x) is not int or x < 0 for x in (*quarterly_payroll, *quarterly_external_sales))):
        raise ValueError("expected nonnegative integer payroll and sales for ten firms")
    if type(total_deposits) is not int or total_deposits <= 0:
        raise ValueError("expected positive integer deposits")
    result = []
    for n, sector in enumerate(basis.sectors):
        corporate = sector.corporate
        if method == "payroll":
            ratio, exposure = sector.cash_to_payroll, quarterly_payroll
        else:
            ratio, exposure = Fraction(4 * corporate.cash, corporate.sales), quarterly_external_sales
        pair = exposure[2*n:2*n+2]
        result.extend(split(round(ratio * sum(pair)), pair))
    if sum(result) >= total_deposits:
        raise ValueError("corporate cash basis would exhaust household deposits")
    return tuple(result)


def _ratios(company, periods):
    return dict(cash_to_quarterly_sales=periods * company.cash / company.sales,
                cash_to_quarterly_revenue=periods * company.cash / company.revenue,
                cash_to_quarterly_nondepreciation_expenses=periods * company.cash / company.nondepreciation_expenses,
                receivables_to_quarterly_revenue=periods * company.receivables / company.revenue,
                payables_to_quarterly_revenue=periods * company.payables / company.revenue,
                inventory_to_quarterly_revenue=periods * company.inventory / company.revenue,
                bank_loans_to_quarterly_sales=periods * company.bank_loans / company.sales,
                borrowings_to_quarterly_sales=periods * company.borrowings / company.sales,
                operating_margin=company.earnings / company.revenue,
                interest_coverage=company.earnings / company.interest)


def summary(basis: FinanceBasis) -> dict:
    """Return observed inputs, ratios and separately labelled imputed payrolls."""
    sectors = {}
    for row in basis.sectors:
        p = row.production
        sectors[row.name] = dict(
            corporate_millions=asdict(row.corporate),
            productivity_millions={key: value/10 for key, value in asdict(p).items()},
            **_ratios(row.corporate, 4), labour_share_operating_inputs=float(p.labour_share),
            labour_share_gross_output=p.compensation / p.gross_output,
            imputed_quarterly_payroll_millions=float(row.corporate.nondepreciation_expenses * p.labour_share / 4),
            cash_to_imputed_quarterly_payroll=float(row.cash_to_payroll),
        )
    annual = {year: dict(corporate_millions=asdict(record), **_ratios(record, 4))
              for year, record in zip(YEARS, basis.annual, strict=True)}
    return dict(sectors=sectors, national_1994=dict(corporate_millions=asdict(basis.national), **_ratios(basis.national, 4)),
                national_1995_q1=dict(corporate_millions=asdict(basis.opening_quarter), **_ratios(basis.opening_quarter, 1)),
                annual_corporate=annual, sources_sha256=dict(basis.sources_sha256))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("capture", "replay"))
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    basis = capture(args.folder) if args.operation == "capture" else load(args.folder)
    print(json.dumps(summary(basis), indent=2))


if __name__ == "__main__":
    main()
