"""Rebuild the relative-price proxy and compare two prior-year supply paths."""
from dataclasses import replace
from decimal import Decimal
from hashlib import sha256
import json
from math import prod
from statistics import fmean

from evidence.ingest.metadata import WDS, coordinate, resolve_wds, unique, wds_objects
from studies.fit.canada import panel
from studies.fit.growing.model import Parameters, _open, fisher
from studies.fit.labour import capital, supply
from studies.fit.shares import nominal

PERIODS = tuple(panel.periods(count=68))


def _selected_levels(spec, records, vector):
    record = unique(records, lambda obj: obj["vectorId"] == vector)
    if (record["productId"], record["coordinate"]) != (spec.table, coordinate(spec.members)):
        raise ValueError(f"unexpected vintage series for vector {vector}")
    selected = [row for row in record["vectorDataPoint"] if row["refPer"] <= PERIODS[-1]]
    return panel.observations(spec, selected, PERIODS)


def _nominal_levels(directory):
    manifest = json.loads((directory / "capture.json").read_text())
    cubes, vectors, records = (nominal._objects(directory, manifest, name, live=False)
                                for name in nominal.REQUESTS)
    if len(cubes) != 1 or len(vectors) != len(nominal.SERIES) or len(records) != len(nominal.SERIES):
        raise ValueError("unexpected number of nominal vintage entries")
    levels = {}
    for key, spec in nominal.SERIES.items():
        resolve_wds((key, spec.table, spec.vector, spec.members, spec.labels, spec.frequency,
                     spec.scale, spec.uom, "CAD at current prices"), cubes, vectors)
        levels[key] = _selected_levels(spec, records, spec.vector)
    return levels, {name: manifest[name]["sha256"] for name in nominal.REQUESTS}


def _real_levels(directory):
    manifest = json.loads((directory / "capture.json").read_text())

    def get(name, method, body=None):
        raw = (directory / f"{name}.json").read_bytes()
        identity = dict(url=WDS + method, body=body, sha256=sha256(raw).hexdigest())
        if any(manifest[name][key] != value for key, value in identity.items()):
            raise ValueError(f"changed input or request for {name}")
        payload = json.loads(raw, parse_float=Decimal)
        return list(wds_objects(payload if isinstance(payload, list) else [payload]))

    cubes = get("cubes", "getCubeMetadata",
                [{"productId": pid} for pid in sorted({s.table for s in panel.SERIES.values()})])
    vectors = get("vectors", "getSeriesInfoFromCubePidCoord",
                  [{"productId": s.table, "coordinate": coordinate(s.members)}
                   for s in panel.SERIES.values()])
    ids = panel.resolve(cubes, vectors)
    keys = ("C9", "Y9")
    query = ("getDataFromVectorByReferencePeriodRange?vectorIds="
             + ",".join(str(ids[key]) for key in keys)
             + "&startRefPeriod=1997-01-01&endReferencePeriod=" + panel.periods(6, 71)[-1])
    objects = get("v9", query)
    if len(objects) != len(keys):
        raise ValueError("unexpected number of real vintage series")
    levels = {key[0]: _selected_levels(panel.SERIES[key], objects, ids[key]) for key in keys}
    return levels, {name: manifest[name]["sha256"] for name in ("cubes", "vectors", "v9")}


def _conversion(nominal_levels, real_levels):
    shares = [nominal_levels["household_consumption"][t] / nominal_levels["gdp"][t]
              for t in PERIODS]
    first, last = PERIODS[0], PERIODS[-1]
    c, y = real_levels["C"], real_levels["Y"]
    volume = (c[last] / c[first]) / (y[last] / y[first])
    relative_price = (shares[-1] / shares[0]) / volume
    mean_share = fmean(shares)
    steps = len(PERIODS) - 1
    conversion = float(relative_price) ** (-1 / (steps * (1 - mean_share))) - 1
    return dict(first_quarter=panel.quarter(first), last_quarter=panel.quarter(last),
                growth_quarters=steps, consumption_share_opening=float(shares[0]),
                consumption_share_closing=float(shares[-1]), consumption_share_mean=mean_share,
                volume_ratio_growth=float(volume - 1), deflator_ratio_growth=float(relative_price - 1),
                conversion_growth=conversion)


def _investment_scope(levels, data):
    first = PERIODS[0]
    investment = levels["fixed_investment"][first]
    domestic = investment + levels["household_consumption"][first] + levels["government_consumption"][first]
    nonresidential = data["investment"]
    return dict(
        opening_quarter=panel.quarter(first),
        total_fixed_investment_share_gdp=float(investment / levels["gdp"][first]),
        total_fixed_investment_share_domestic_basket=float(investment / domestic),
        model_opening_investment_share=Parameters().opening_investment,
        nonresidential_source_table="36-10-0098-01",
        nonresidential_units=capital.UNIT,
        nonresidential_annual_opening=nonresidential["1997"],
        nonresidential_annual_ending=nonresidential["2013"],
        nonresidential_real_growth=nonresidential["2013"] / nonresidential["1997"] - 1,
        comparable_nominal_nonresidential_share=None,
    )


def basis(shares, wds, data):
    """Return the conversion setting and scope diagnostics, with source identities."""
    real_levels, real_hashes = _real_levels(wds)
    nominal_levels, nominal_hashes = _nominal_levels(shares)
    return dict(_conversion(nominal_levels, real_levels), vintage=nominal.RELEASE,
                legacy_conversion_growth=Parameters().conversion_growth,
                investment_scope=_investment_scope(nominal_levels, data),
                sources=dict(nominal_sha256=nominal_hashes, real_sha256=real_hashes))


def path(data, p, *, horizon=90, lag=2):
    """Match the legacy MFP path, changing only the annual contribution year."""
    if lag not in (1, 2):
        raise ValueError("productivity lag must be one or two years")
    rows = supply.path(data, p, horizon=horizon)
    if lag == 2:
        return rows
    start = _open(p)
    conversion = fisher(start.produced, start.purchases, start.produced, start.purchases,
                        1 + p.conversion_growth)
    growth = {}
    for year in range(1996, 1997 + horizon // 4):
        annual_gain = supply.contribution(data, year, "mfp")
        growth[year] = (annual_gain ** .25 / conversion) ** (1 / .75) - 1
    return tuple(replace(row, growth=growth[1996 + i // 4]) for i, row in enumerate(rows))


def timing(data, p, *, horizon=90):
    """Summarize a matched change in annual reference years, using covariates only."""
    lag1 = path(data, p, horizon=horizon, lag=1)
    lag2 = path(data, p, horizon=horizon, lag=2)
    # The opening state is an anchor, so compound only the subsequent increments.
    return dict(
        first_quarter=supply.quarter(1), last_quarter=supply.quarter(horizon),
        last_annual_reference_lag1=1996 + horizon // 4,
        last_annual_reference_lag2=1995 + horizon // 4,
        changed_growth_quarters=sum(a.growth != b.growth for a, b in zip(lag1[1:], lag2[1:], strict=True)),
        max_abs_growth_delta_pp=100 * max(abs(a.growth - b.growth)
                                          for a, b in zip(lag1[1:], lag2[1:], strict=True)),
        compounded_efficiency_growth_lag1=prod(1 + x.growth for x in lag1[1:]) - 1,
        compounded_efficiency_growth_lag2=prod(1 + x.growth for x in lag2[1:]) - 1,
    )
