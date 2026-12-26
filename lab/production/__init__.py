"""Independent five-quarter real production comparison with BeforeIT."""

from dataclasses import dataclass, fields, replace
from itertools import zip_longest
from math import fsum, isfinite
from pathlib import Path
import csv
import io
import os
import shutil
import subprocess
import tomllib


HERE = Path(__file__).resolve().parent
DEFAULT_FIXTURE = HERE / "microcase.toml"
BENCHMARK = HERE.parents[1] / "benchmarks" / "beforeit"
JULIA_VERSION = "1.10.11"
BEFOREIT_REVISION = "f1fea1d4e6ab02f9240074895557207392f2a470"


@dataclass(frozen=True)
class Firm:
    firm_id: int
    sector: int
    employment: int
    base_productivity: float
    capital_productivity: float
    material_productivity: float
    base_wage: float
    depreciation: float
    price: float
    capital: float
    materials: float
    inventory: float


@dataclass(frozen=True)
class Quarter:
    quarter: int
    prior_demand: tuple[float, ...]
    expected_growth: float
    expected_inflation: float
    household_price_index: float
    capital_price_index: float
    sector_prices: tuple[float, ...]
    sales: tuple[float, ...]
    materials_delivered: tuple[float, ...]
    capital_delivered: tuple[float, ...]


@dataclass(frozen=True)
class Fixture:
    firms: tuple[Firm, ...]
    quarters: tuple[Quarter, ...]
    input_shares: tuple[tuple[float, ...], ...]
    payroll_tax: float
    workers: int


@dataclass(frozen=True)
class TraceRow:
    quarter: int
    firm_id: int
    employment_open: int
    capital_open: float
    materials_open: float
    inventory_open: float
    price_open: float
    expected_demand: float
    desired_workers: int
    desired_investment: float
    desired_materials: float
    posted_price: float
    employment: int
    hires: int
    separations: int
    unemployed: int
    wage: float
    binding: str
    output: float
    sales: float
    transaction_price: float | None
    capital_close: float
    materials_close: float
    inventory_close: float


def load_fixture(path: Path = DEFAULT_FIXTURE) -> Fixture:
    with path.open("rb") as stream:
        data = tomllib.load(stream)
    return Fixture(
        firms=tuple(Firm(**row) for row in data["firms"]),
        quarters=tuple(
            Quarter(**{key: tuple(value) if isinstance(value, list) else value
                       for key, value in row.items()})
            for row in data["quarters"]
        ),
        input_shares=tuple(map(tuple, data["technology"]["input_shares"])),
        payroll_tax=data["payroll_tax"],
        workers=data["workers"],
    )


def _close(actual: float, reference: float) -> bool:
    return isfinite(actual) and isfinite(reference) and (
        abs(actual - reference) <= 1e-10 + 1e-9 * abs(reference)
    )


def _valid_values(values: tuple[float, ...], *, positive: bool = False) -> bool:
    return all(type(x) in (int, float) and isfinite(x) and
               (x > 0 if positive else x >= 0) for x in values)


def _validate(fixture: Fixture) -> None:
    firms = fixture.firms
    n = len(firms)
    sectors = len(fixture.input_shares)
    if tuple(firm.firm_id for firm in firms) != tuple(range(1, n + 1)):
        raise ValueError("fixture firm IDs must be consecutive and in order")
    if type(fixture.workers) is not int or fixture.workers < sum(f.employment for f in firms):
        raise ValueError("initial employment exceeds the active labour force")
    if not _valid_values((fixture.payroll_tax,)):
        raise ValueError("payroll tax must be finite and nonnegative")
    if any(len(row) != sectors or not _valid_values(row) for row in fixture.input_shares):
        raise ValueError("input weights must form a square nonnegative sector matrix")
    for column in zip(*fixture.input_shares, strict=True):
        if not _close(fsum(column), 1.0):
            raise ValueError("each sector input basket must sum to one")
    for firm in firms:
        positive = (firm.base_productivity, firm.capital_productivity,
                    firm.material_productivity, firm.price)
        nonnegative = (firm.base_wage, firm.capital, firm.materials, firm.inventory)
        if (type(firm.sector) is not int or not 1 <= firm.sector <= sectors
                or type(firm.employment) is not int or firm.employment < 0
                or not _valid_values(positive, positive=True) or not _valid_values(nonnegative)
                or not _valid_values((firm.depreciation,)) or firm.depreciation > 1):
            raise ValueError(f"invalid technology or opening stocks for firm {firm.firm_id}")
    for index, quarter in enumerate(fixture.quarters, 1):
        vectors = (quarter.prior_demand, quarter.sales,
                   quarter.capital_delivered, quarter.materials_delivered)
        if (quarter.quarter != index or any(len(v) != n or not _valid_values(v) for v in vectors)
                or len(quarter.sector_prices) != sectors
                or not _valid_values((*quarter.sector_prices, quarter.household_price_index,
                                      quarter.capital_price_index), positive=True)
                or not _valid_values((1 + quarter.expected_growth,))
                or not _valid_values((1 + quarter.expected_inflation,), positive=True)):
            raise ValueError(f"invalid inputs at quarter {index}")


def _allocate(before: tuple[int, ...], desired: tuple[int, ...], workers: int, quarter: int):
    retained = [min(have, want) for have, want in zip(before, desired, strict=True)]
    employed = retained.copy()
    available = workers - sum(retained)
    while available:
        vacancies = [i for i, want in enumerate(desired) if employed[i] < want]
        if not vacancies:
            break
        if available < len(vacancies):
            raise ValueError(f"quarter {quarter}: aggregate allocation depends on vacancy shuffle")
        for i in vacancies:
            employed[i] += 1
        available -= len(vacancies)
    return retained, employed, available


def _price(firm: Firm, quarter: Quarter, fixture: Fixture) -> float:
    sector = firm.sector - 1
    material_price = fsum(prices * shares[sector] for prices, shares in
                         zip(quarter.sector_prices, fixture.input_shares, strict=True))
    weights = ((1 + fixture.payroll_tax) * firm.base_wage / firm.base_productivity,
               1 / firm.material_productivity, firm.depreciation / firm.capital_productivity)
    benchmarks = (quarter.household_price_index, material_price, quarter.capital_price_index)
    # Apply weighted price gaps in levels, then the common expected inflation multiplier.
    unit_cost_pressure = fsum(weight * (level - firm.price)
                             for weight, level in zip(weights, benchmarks, strict=True))
    return (firm.price + unit_cost_pressure) * (1 + quarter.expected_inflation)


def python_trace(fixture: Fixture) -> tuple[TraceRow, ...]:
    """Replay the closed physical slice using the same opening inputs and dated tape."""
    _validate(fixture)
    firms = fixture.firms
    trace = []
    for quarter in fixture.quarters:
        targets = tuple(demand * (1 + quarter.expected_growth) for demand in quarter.prior_demand)
        capital_limits = tuple(firm.capital * firm.capital_productivity for firm in firms)
        # v0.6.0 compares entire vectors when planning; production applies per-firm limits.
        planned = min(targets, capital_limits)
        desired = tuple(max(1, round(quantity / firm.base_productivity))
                        for quantity, firm in zip(planned, firms, strict=True))
        opening = tuple(firm.employment for firm in firms)
        retained, employed, idle = _allocate(opening, desired, fixture.workers, quarter.quarter)
        closing = []
        for i, firm in enumerate(firms):
            path = f"quarter {quarter.quarter}, firm {firm.firm_id}"
            capacity = capital_limits[i]
            materials = firm.materials * firm.material_productivity
            base_labour = firm.base_productivity * employed[i]
            other_limits = min(targets[i], capacity, materials)
            if base_labour == 0 and other_limits == 0:
                raise ValueError(f"{path}: undefined upstream utilization with zero labour and demand or inputs")
            wage_factor = min(1.5, other_limits / base_labour) if base_labour else 1.5
            limits = (targets[i], 1.5 * base_labour, capacity, materials)
            output = min(limits)
            binding = "+".join(name for name, limit in
                               zip(("demand", "labour", "capital", "materials"), limits, strict=True)
                               if _close(limit, output))
            sold = quarter.sales[i]
            available = firm.inventory + output
            if sold > available and not _close(sold, available):
                raise ValueError(f"{path}: sale exceeds opening inventory and production")
            price = _price(firm, quarter, fixture)
            if not isfinite(price) or price <= 0:
                raise ValueError(f"{path}: nonpositive or nonfinite posted price")
            stock = replace(
                firm, employment=employed[i], price=price,
                capital=firm.capital + quarter.capital_delivered[i]
                - output * firm.depreciation / firm.capital_productivity,
                materials=firm.materials + quarter.materials_delivered[i]
                - output / firm.material_productivity,
                inventory=available - sold,
            )
            closing.append(stock)
            trace.append(TraceRow(
                quarter=quarter.quarter, firm_id=firm.firm_id, employment_open=firm.employment,
                capital_open=firm.capital, materials_open=firm.materials, inventory_open=firm.inventory,
                price_open=firm.price, expected_demand=targets[i], desired_workers=desired[i],
                desired_investment=planned[i] * firm.depreciation / firm.capital_productivity,
                desired_materials=min(targets[i], capacity) / firm.material_productivity,
                posted_price=price,
                employment=employed[i], hires=employed[i] - retained[i],
                separations=firm.employment - retained[i], unemployed=idle,
                wage=firm.base_wage * wage_factor, binding=binding, output=output, sales=sold,
                transaction_price=price if sold else None,
                capital_close=stock.capital, materials_close=stock.materials, inventory_close=stock.inventory,
            ))
        firms = tuple(closing)
    return tuple(trace)


def _read_trace(stdout: str) -> tuple[TraceRow, ...]:
    schema = fields(TraceRow)
    reader = csv.DictReader(io.StringIO(stdout))
    if reader.fieldnames != [field.name for field in schema]:
        raise ValueError("unexpected BeforeIT trace columns")
    result = []
    for number, row in enumerate(reader, 1):
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f"incomplete BeforeIT trace row {number}")
        values = {}
        for field in schema:
            raw = row[field.name]
            if field.type is str:
                values[field.name] = raw
            elif field.type is int:
                values[field.name] = int(raw)
            else:
                values[field.name] = None if not raw and field.name == "transaction_price" else float(raw)
        result.append(TraceRow(**values))
    return tuple(result)


def julia_trace(fixture: Path = DEFAULT_FIXTURE) -> tuple[TraceRow, ...]:
    """Run unmodified BeforeIT methods from the existing offline benchmark project."""
    julia = shutil.which("julia")
    if julia is None or not os.environ.get("JULIA_DEPOT_PATH"):
        raise ValueError("Prepare the locked Julia 1.10.11 benchmark and set JULIA_DEPOT_PATH")
    with (BENCHMARK / "Manifest.toml").open("rb") as stream:
        lock = tomllib.load(stream)
    beforeit, = lock["deps"]["BeforeIT"]
    if lock["julia_version"] != JULIA_VERSION or beforeit["repo-rev"] != BEFOREIT_REVISION:
        raise ValueError("unexpected Julia or BeforeIT revision in benchmark manifest")
    result = subprocess.run(
        [julia, "--startup-file=no", "--threads=1", f"--project={BENCHMARK}",
         str(HERE / "beforeit.jl"), str(fixture.resolve())],
        env=os.environ | {"JULIA_LOAD_PATH": "@:@stdlib", "JULIA_PKG_OFFLINE": "true",
                          "OPENBLAS_NUM_THREADS": "1"},
        capture_output=True, text=True, timeout=120,
    )
    if result.returncode:
        raise RuntimeError(f"BeforeIT trace failed with exit {result.returncode}\n{result.stderr}")
    return _read_trace(result.stdout)


def compare_traces(python: tuple[TraceRow, ...], julia: tuple[TraceRow, ...]) -> None:
    """Report the first missing or divergent row and field in period and firm order."""
    for proposed, reference in zip_longest(python, julia):
        if proposed is None or reference is None:
            available = reference if proposed is None else proposed
            origin = "Python" if proposed is None else "BeforeIT"
            raise ValueError(f"missing {origin} trace at quarter {available.quarter}, firm {available.firm_id}")
        path = f"quarter {reference.quarter}, firm {reference.firm_id}"
        for field in fields(TraceRow):
            actual = getattr(proposed, field.name)
            expected = getattr(reference, field.name)
            if type(expected) is float:
                equal = type(actual) is float and _close(actual, expected)
            else:
                equal = type(actual) is type(expected) and actual == expected
            if not equal:
                raise ValueError(f"{path}, {field.name}: Python {actual!r}, BeforeIT {expected!r}")
