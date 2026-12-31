"""Bounded fiscal observations, financial transactions and issuance published by Statistics Canada."""

import argparse
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
import json
from pathlib import Path
from urllib.parse import urlencode

from studies.fit.fiscal import sources
from studies.fit.labour import wds


@dataclass(frozen=True)
class Spec:
    name: str
    pid: int
    coordinate: str
    vector: int
    uom: int
    terminated: int
    labels: tuple[str, ...]


SERIES = (
    Spec('federal_revenue', 36100477, '1.2.2.1.0.0.0.0.0.0', 62425956, 81, 0, ('Canada', 'Unadjusted', 'Federal general government', 'General governments revenue')),
    Spec('federal_expenditure', 36100477, '1.2.2.69.0.0.0.0.0.0', 62426014, 81, 0, ('Canada', 'Unadjusted', 'Federal general government', 'General governments expenditure')),
    Spec('federal_interest', 36100477, '1.2.2.145.0.0.0.0.0.0', 62426080, 81, 0, ('Canada', 'Unadjusted', 'Federal general government', 'Interest on debt')),
    Spec('federal_net_lending', 36100477, '1.2.2.153.0.0.0.0.0.0', 62426088, 81, 0, ('Canada', 'Unadjusted', 'Federal general government', 'Equals: net lending or net borrowing')),
    Spec('federal_investment_income', 36100477, '1.2.2.51.0.0.0.0.0.0', 62425997, 81, 0, ('Canada', 'Unadjusted', 'Federal general government', 'Investment income')),
    Spec('federal_taxes_income', 36100477, '1.2.2.2.0.0.0.0.0.0', 62425957, 81, 0, ('Canada', 'Unadjusted', 'Federal general government', 'Taxes on incomes')),
    Spec('federal_taxes_production', 36100477, '1.2.2.11.0.0.0.0.0.0', 62425966, 81, 0, ('Canada', 'Unadjusted', 'Federal general government', 'Taxes on production and imports')),
    Spec('federal_transfers_received', 36100477, '1.2.2.42.0.0.0.0.0.0', 62425989, 81, 0, ('Canada', 'Unadjusted', 'Federal general government', 'Current transfers from general governments')),
    Spec('federal_capital_acquisition', 36100477, '1.2.2.148.0.0.0.0.0.0', 62426083, 81, 0, ('Canada', 'Unadjusted', 'Federal general government', 'Less: non-financial capital acquisition')),
    Spec('provincial_revenue', 36100477, '1.2.3.1.0.0.0.0.0.0', 62426089, 81, 0, ('Canada', 'Unadjusted', 'Provincial and territorial general governments', 'General governments revenue')),
    Spec('provincial_expenditure', 36100477, '1.2.3.69.0.0.0.0.0.0', 62426116, 81, 0, ('Canada', 'Unadjusted', 'Provincial and territorial general governments', 'General governments expenditure')),
    Spec('provincial_interest', 36100477, '1.2.3.145.0.0.0.0.0.0', 62426137, 81, 0, ('Canada', 'Unadjusted', 'Provincial and territorial general governments', 'Interest on debt')),
    Spec('provincial_net_lending', 36100477, '1.2.3.153.0.0.0.0.0.0', 62426144, 81, 0, ('Canada', 'Unadjusted', 'Provincial and territorial general governments', 'Equals: net lending or net borrowing')),
    Spec('provincial_investment_income', 36100477, '1.2.3.51.0.0.0.0.0.0', 62426106, 81, 0, ('Canada', 'Unadjusted', 'Provincial and territorial general governments', 'Investment income')),
    Spec('provincial_taxes_income', 36100477, '1.2.3.2.0.0.0.0.0.0', 62426090, 81, 0, ('Canada', 'Unadjusted', 'Provincial and territorial general governments', 'Taxes on incomes')),
    Spec('provincial_taxes_production', 36100477, '1.2.3.11.0.0.0.0.0.0', 62426097, 81, 0, ('Canada', 'Unadjusted', 'Provincial and territorial general governments', 'Taxes on production and imports')),
    Spec('provincial_transfers_received', 36100477, '1.2.3.42.0.0.0.0.0.0', 62426102, 81, 0, ('Canada', 'Unadjusted', 'Provincial and territorial general governments', 'Current transfers from general governments')),
    Spec('provincial_capital_acquisition', 36100477, '1.2.3.148.0.0.0.0.0.0', 62426140, 81, 0, ('Canada', 'Unadjusted', 'Provincial and territorial general governments', 'Less: non-financial capital acquisition')),
    Spec('local_revenue', 36100477, '1.2.4.1.0.0.0.0.0.0', 62426145, 81, 0, ('Canada', 'Unadjusted', 'Local general governments', 'General governments revenue')),
    Spec('local_expenditure', 36100477, '1.2.4.69.0.0.0.0.0.0', 62426181, 81, 0, ('Canada', 'Unadjusted', 'Local general governments', 'General governments expenditure')),
    Spec('local_interest', 36100477, '1.2.4.145.0.0.0.0.0.0', 62426217, 81, 0, ('Canada', 'Unadjusted', 'Local general governments', 'Interest on debt')),
    Spec('local_net_lending', 36100477, '1.2.4.153.0.0.0.0.0.0', 62426224, 81, 0, ('Canada', 'Unadjusted', 'Local general governments', 'Equals: net lending or net borrowing')),
    Spec('local_investment_income', 36100477, '1.2.4.51.0.0.0.0.0.0', 62426166, 81, 0, ('Canada', 'Unadjusted', 'Local general governments', 'Investment income')),
    Spec('local_taxes_production', 36100477, '1.2.4.11.0.0.0.0.0.0', 62426146, 81, 0, ('Canada', 'Unadjusted', 'Local general governments', 'Taxes on production and imports')),
    Spec('local_transfers_received', 36100477, '1.2.4.42.0.0.0.0.0.0', 62426159, 81, 0, ('Canada', 'Unadjusted', 'Local general governments', 'Current transfers from general governments')),
    Spec('local_capital_acquisition', 36100477, '1.2.4.148.0.0.0.0.0.0', 62426220, 81, 0, ('Canada', 'Unadjusted', 'Local general governments', 'Less: non-financial capital acquisition')),
    Spec('cpp_revenue', 36100477, '1.2.6.1.0.0.0.0.0.0', 62426281, 81, 0, ('Canada', 'Unadjusted', 'Canada Pension Plan', 'General governments revenue')),
    Spec('cpp_expenditure', 36100477, '1.2.6.69.0.0.0.0.0.0', 62426284, 81, 0, ('Canada', 'Unadjusted', 'Canada Pension Plan', 'General governments expenditure')),
    Spec('cpp_contributions', 36100477, '1.2.6.9.0.0.0.0.0.0', 62426282, 81, 0, ('Canada', 'Unadjusted', 'Canada Pension Plan', 'Contributions to social insurance plans')),
    Spec('cpp_investment_income', 36100477, '1.2.6.51.0.0.0.0.0.0', 62426283, 81, 0, ('Canada', 'Unadjusted', 'Canada Pension Plan', 'Investment income')),
    Spec('cpp_benefits', 36100477, '1.2.6.83.0.0.0.0.0.0', 62426286, 81, 0, ('Canada', 'Unadjusted', 'Canada Pension Plan', 'Current transfers to households')),
    Spec('qpp_revenue', 36100477, '1.2.7.1.0.0.0.0.0.0', 62426289, 81, 0, ('Canada', 'Unadjusted', 'Quebec Pension Plan', 'General governments revenue')),
    Spec('qpp_expenditure', 36100477, '1.2.7.69.0.0.0.0.0.0', 62426292, 81, 0, ('Canada', 'Unadjusted', 'Quebec Pension Plan', 'General governments expenditure')),
    Spec('qpp_contributions', 36100477, '1.2.7.9.0.0.0.0.0.0', 62426290, 81, 0, ('Canada', 'Unadjusted', 'Quebec Pension Plan', 'Contributions to social insurance plans')),
    Spec('qpp_investment_income', 36100477, '1.2.7.51.0.0.0.0.0.0', 62426291, 81, 0, ('Canada', 'Unadjusted', 'Quebec Pension Plan', 'Investment income')),
    Spec('qpp_benefits', 36100477, '1.2.7.83.0.0.0.0.0.0', 62426294, 81, 0, ('Canada', 'Unadjusted', 'Quebec Pension Plan', 'Current transfers to households')),
    Spec('federal_asset_book', 36100580, '1.29.2.14.0.0.0.0.0.0', 62695198, 81, 0, ('Canada', 'Federal general government', 'Book value', 'Total financial assets')),
    Spec('federal_deposits_book', 36100580, '1.29.2.16.0.0.0.0.0.0', 62695200, 81, 0, ('Canada', 'Federal general government', 'Book value', 'Total currency and deposits')),
    Spec('federal_liability_book', 36100580, '1.29.2.50.0.0.0.0.0.0', 62695233, 81, 0, ('Canada', 'Federal general government', 'Book value', 'Total financial liabilities')),
    Spec('federal_asset_transactions', 36100578, '1.29.13.0.0.0.0.0.0.0', 62691566, 81, 0, ('Canada', 'Federal general government', 'Net transactions in financial assets')),
    Spec('federal_deposits_transactions', 36100578, '1.29.15.0.0.0.0.0.0.0', 62691568, 81, 0, ('Canada', 'Federal general government', 'Total currency and deposits')),
    Spec('federal_liability_transactions', 36100578, '1.29.48.0.0.0.0.0.0.0', 62691601, 81, 0, ('Canada', 'Federal general government', 'Net transactions in financial liabilities')),
    Spec('federal_financial_account_net_lending', 36100578, '1.29.12.0.0.0.0.0.0.0', 62691565, 81, 0, ('Canada', 'Federal general government', 'Net financial investment')),
    Spec('provincial_asset_book', 36100580, '1.31.2.14.0.0.0.0.0.0', 62695538, 81, 0, ('Canada', 'Provincial and territorial general governments', 'Book value', 'Total financial assets')),
    Spec('provincial_deposits_book', 36100580, '1.31.2.16.0.0.0.0.0.0', 62695540, 81, 0, ('Canada', 'Provincial and territorial general governments', 'Book value', 'Total currency and deposits')),
    Spec('provincial_liability_book', 36100580, '1.31.2.50.0.0.0.0.0.0', 62695573, 81, 0, ('Canada', 'Provincial and territorial general governments', 'Book value', 'Total financial liabilities')),
    Spec('provincial_asset_transactions', 36100578, '1.31.13.0.0.0.0.0.0.0', 62691730, 81, 0, ('Canada', 'Provincial and territorial general governments', 'Net transactions in financial assets')),
    Spec('provincial_deposits_transactions', 36100578, '1.31.15.0.0.0.0.0.0.0', 62691732, 81, 0, ('Canada', 'Provincial and territorial general governments', 'Total currency and deposits')),
    Spec('provincial_liability_transactions', 36100578, '1.31.48.0.0.0.0.0.0.0', 62691765, 81, 0, ('Canada', 'Provincial and territorial general governments', 'Net transactions in financial liabilities')),
    Spec('provincial_financial_account_net_lending', 36100578, '1.31.12.0.0.0.0.0.0.0', 62691729, 81, 0, ('Canada', 'Provincial and territorial general governments', 'Net financial investment')),
    Spec('social_security_asset_book', 36100580, '1.34.2.14.0.0.0.0.0.0', 62696048, 81, 0, ('Canada', 'Social security funds', 'Book value', 'Total financial assets')),
    Spec('social_security_deposits_book', 36100580, '1.34.2.16.0.0.0.0.0.0', 62696050, 81, 0, ('Canada', 'Social security funds', 'Book value', 'Total currency and deposits')),
    Spec('social_security_liability_book', 36100580, '1.34.2.50.0.0.0.0.0.0', 62696083, 81, 0, ('Canada', 'Social security funds', 'Book value', 'Total financial liabilities')),
    Spec('social_security_asset_transactions', 36100578, '1.34.13.0.0.0.0.0.0.0', 62691976, 81, 0, ('Canada', 'Social security funds', 'Net transactions in financial assets')),
    Spec('social_security_deposits_transactions', 36100578, '1.34.15.0.0.0.0.0.0.0', 62691978, 81, 0, ('Canada', 'Social security funds', 'Total currency and deposits')),
    Spec('social_security_liability_transactions', 36100578, '1.34.48.0.0.0.0.0.0.0', 62692011, 81, 0, ('Canada', 'Social security funds', 'Net transactions in financial liabilities')),
    Spec('social_security_financial_account_net_lending', 36100578, '1.34.12.0.0.0.0.0.0.0', 62691975, 81, 0, ('Canada', 'Social security funds', 'Net financial investment')),
    Spec('federal_bond_transactions', 36100578, '1.29.60.0.0.0.0.0.0.0', 62691613, 81, 0, ('Canada', 'Federal general government', 'Government of Canada bonds')),
    Spec('provincial_bond_transactions', 36100578, '1.31.61.0.0.0.0.0.0.0', 62691778, 81, 0, ('Canada', 'Provincial and territorial general governments', 'Provincial and territorial government bonds')),
    Spec('issue_federal', 10100153, '1.1.2.0.0.0.0.0.0.0', 122261, 81, 0, ('Canada and Abroad', 'Gross new issues', 'Government of Canada direct and guaranteed bonds')),
    Spec('issue_provincial', 10100153, '1.1.3.0.0.0.0.0.0.0', 122264, 81, 0, ('Canada and Abroad', 'Gross new issues', 'Provincial direct and guaranteed bonds')),
    Spec('retire_federal', 10100153, '1.2.2.0.0.0.0.0.0.0', 122283, 81, 0, ('Canada and Abroad', 'Retirements', 'Government of Canada direct and guaranteed bonds')),
    Spec('retire_provincial', 10100153, '1.2.3.0.0.0.0.0.0.0', 122286, 81, 0, ('Canada and Abroad', 'Retirements', 'Provincial direct and guaranteed bonds')),
    Spec('net_issue_federal', 10100153, '1.3.2.0.0.0.0.0.0.0', 122305, 81, 0, ('Canada and Abroad', 'Net new issues', 'Government of Canada direct and guaranteed bonds')),
    Spec('net_issue_provincial', 10100153, '1.3.3.0.0.0.0.0.0.0', 122308, 81, 0, ('Canada and Abroad', 'Net new issues', 'Provincial direct and guaranteed bonds')),
)
TRAINING = ("1997-01-01", "2013-10-01")
BRIDGE = ("2014-01-01", "2014-10-01")
DEVELOPMENT = ("2015-01-01", "2019-07-01")
ISSUANCE = 10100153
ISSUANCE_END = "2017-10-01"


def extract_meta(cubes, vectors):
    cube_index = {int(row["productId"]): row for row in cubes}
    vector_index = {row["vectorId"]: row for row in vectors}
    if (len(cube_index) != len(cubes) or cube_index.keys() != {s.pid for s in SERIES}
            or len(vector_index) != len(vectors) or vector_index.keys() != {s.vector for s in SERIES}):
        raise ValueError("unexpected fiscal source metadata coverage")
    for spec in SERIES:
        cube = cube_index[spec.pid]
        if cube["frequencyCode"] != 9:
            raise ValueError(f"unexpected fiscal cube frequency for {spec.name}")
        dimensions = sorted(cube["dimension"], key=lambda d: d["dimensionPositionId"])
        ids = [int(i) for i in spec.coordinate.split(".") if i != "0"]
        labels = tuple(next(m["memberNameEn"] for m in dim["member"] if m["memberId"] == mid)
                       for dim, mid in zip(dimensions, ids, strict=True))
        row = vector_index[spec.vector]
        fields = ("coordinate", "frequencyCode", "scalarFactorCode", "memberUomCode", "terminated")
        if (int(row["productId"]) != spec.pid
                or tuple(row[k] for k in fields) != (spec.coordinate, 9, 6, spec.uom, spec.terminated)
                or labels != spec.labels
                or tuple(x.strip() for x in row["SeriesTitleEn"].split(";")) != spec.labels):
            raise ValueError(f"unexpected fiscal metadata for {spec.name}")


def extract(rows, specs, bounds):
    expected = sources.expected_dates(bounds, 9)
    vectors = {row["vectorId"]: row for row in rows}
    if len(vectors) != len(rows) or vectors.keys() != {s.vector for s in specs}:
        raise ValueError("unexpected fiscal vector coverage")
    result = {}
    for spec in specs:
        row = vectors[spec.vector]
        if (int(row["productId"]), row["coordinate"]) != (spec.pid, spec.coordinate):
            raise ValueError(f"changed observation identity for {spec.name}")
        values = {}
        for point in row["vectorDataPoint"]:
            first = date.fromisoformat(point["refPer"])
            if first in values or first not in expected:
                raise ValueError(f"unexpected reference date for {spec.name}: {first}")
            raw = date.fromisoformat(point["refPerRaw"])
            if (raw != first.replace(month=first.month + 2) or point["refPer2"] or point["refPerRaw2"]
                    or (point["frequencyCode"], point["scalarFactorCode"], point["securityLevelCode"]) != (9, 6, 0)
                    or point["statusCode"] not in {0, 3, 4, 5, 6, 7}
                    or type(point["value"]) not in (int, Decimal)):
                raise ValueError(f"unusable fiscal observation for {spec.name}: {first}")
            sources._check_release(first, 9, point["releaseTime"], spec.name)
            value = Decimal(point["value"])
            if not value.is_finite() or value != int(value):
                raise ValueError(f"expected whole millions of CAD for {spec.name}: {first}")
            values[first] = int(value)
        if values.keys() != expected:
            raise ValueError(f"incomplete fiscal coverage for {spec.name}")
        result[spec.name] = {f"{first.year}-Q{(first.month - 1)//3 + 1}": value
                             for first, value in sorted(values.items())}
    return result


def groups():
    for split, bounds in (("training", TRAINING), ("bridge", BRIDGE), ("development", DEVELOPMENT)):
        ordinary = tuple(s for s in SERIES if s.pid != ISSUANCE)
        archived = tuple(s for s in SERIES if s.pid == ISSUANCE)
        yield split, ordinary, bounds
        yield split + "-issuance", archived, (bounds[0], min(bounds[1], ISSUANCE_END))


def requests():
    result = {
        "cubes": (sources.WDS + "getCubeMetadata", [{"productId": n} for n in sorted({s.pid for s in SERIES})]),
        "vectors": (sources.WDS + "getSeriesInfoFromCubePidCoord",
                    [{"productId": s.pid, "coordinate": s.coordinate} for s in SERIES]),
    }
    for name, specs, bounds in groups():
        query = urlencode({"vectorIds": ",".join(str(s.vector) for s in specs),
                           "startRefPeriod": bounds[0], "endReferencePeriod": bounds[1]})
        result[name] = (sources.WDS + "getDataFromVectorByReferencePeriodRange?" + query, None)
    return result


def read(get):
    extract_meta(get("cubes"), get("vectors"))
    panel = {}
    for name, specs, bounds in groups():
        for key, values in extract(get(name), specs, bounds).items():
            panel.setdefault(key, {}).update(values)
    return panel


def load(folder):
    wds.outside_repository(folder)
    return wds.replay(folder, requests(), read, require_timezone=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    panel = wds.capture(args.folder, requests(), read) if args.fetch else load(args.folder)
    print(json.dumps({key: [min(values), max(values), len(values)] for key, values in panel.items()}, indent=2))


if __name__ == "__main__":
    main()
