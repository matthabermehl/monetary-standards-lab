"""Regional housing pipelines and resource income, from bounded Canadian data."""

import argparse
from dataclasses import dataclass
import json
from math import isfinite, sqrt
from pathlib import Path
from statistics import fmean

import numpy as np

from studies.fit.investment import oil
from studies.fit.labour.wds import outside_repository
from .regions_data import PRODUCERS, PROVINCES, load, quarters

TRAIN_END = "2013-10-01"
DEVELOPMENT = "2015-01-01"
ANNUAL = ("2010-01-01", "2011-01-01", "2012-01-01", "2013-01-01")
DOLLARS = 1_000_000


@dataclass(frozen=True)
class Settlement:
    retained: dict
    trade: dict
    grants: dict

    def income(self):
        return {
            place: self.retained[place] + sum(value for (_, buyer), value in self.grants.items() if buyer == place)
            + sum(value for (_, supplier), value in self.trade.items() if supplier == place)
            for place in self.retained
        }


def split(amount, weights):
    """Largest-remainder allocation of nonnegative integer dollars."""
    if type(amount) is not int or amount < 0 or any(type(w) is not int or w < 0 for w in weights.values()):
        raise ValueError("cash and weights must be nonnegative integer amounts")
    divisor = sum(weights.values())
    if not divisor:
        if amount:
            raise ValueError("cannot settle cash without eligible accounts")
        return dict.fromkeys(weights, 0)
    shares = {place: divmod(amount * weight, divisor) for place, weight in weights.items()}
    paid = {place: value for place, (value, _) in shares.items()}
    unpaid = amount - sum(paid.values())
    for place in sorted(paid, key=lambda p: (-shares[p][1], p))[:unpaid]:
        paid[place] += 1
    return paid


def settle(receipts, suppliers, grant_weights, *, input_bps=2500, royalty_bps=1000):
    """Route a finite export payment to suppliers, pooled grants and owners.

    The fiscal channel models a marginal grant financed by royalty cash.
    Observed federal grants determine geography and not the tax rate.
    """
    if (not all(type(rate) is int and rate >= 0 for rate in (input_bps, royalty_bps))
            or input_bps + royalty_bps > 10_000):
        raise ValueError("claims on export cash exceed funding")
    if set(receipts) != set(suppliers) or any(
            source not in grant_weights or source in sellers or sellers.keys() - grant_weights.keys()
            for source, sellers in suppliers.items()):
        raise ValueError("unmatched source or supplier account")
    retained = dict.fromkeys(grant_weights, 0)
    trade = {}
    grants = {}
    for source, cash in receipts.items():
        if type(cash) is not int or cash < 0:
            raise ValueError("invalid export receipt")
        trade_cash = cash * input_bps // 10_000
        grant_cash = cash * royalty_bps // 10_000
        trade.update({(source, seller): paid for seller, paid in split(trade_cash, suppliers[source]).items()})
        grants.update({(source, recipient): paid for recipient, paid in split(grant_cash, grant_weights).items()})
        retained[source] = cash - trade_cash - grant_cash
    ledger = Settlement(retained, trade, grants)
    if sum(ledger.income().values()) != sum(receipts.values()):
        raise ArithmeticError("regional postings do not balance")
    return ledger


@dataclass(frozen=True)
class Pipeline:
    opening: int
    starts: int
    completed: int
    closing: int


def advance(opening, requested, completion_rate):
    """Close existing homes before new starts enter the pipeline."""
    if (type(opening) is not int or opening < 0 or not isfinite(requested)
            or not isfinite(completion_rate) or not 0 <= completion_rate <= 1):
        raise ValueError("invalid construction pipeline inputs")
    starts = max(0, round(requested))
    completions = min(opening, round(opening * completion_rate))
    return Pipeline(opening, starts, completions, opening + starts - completions)


def _average_panel(panel, *keys):
    return fmean(panel[keys][year] for year in ANNUAL)


@dataclass(frozen=True)
class Network:
    gdp: dict
    foreign: dict
    suppliers: dict
    grant_weights: dict

    def income(self, oil_index, **channels):
        if not isfinite(oil_index) or oil_index < 0:
            raise ValueError("invalid oil price index")
        receipts = {place: round(value * oil_index) for place, value in self.foreign.items()}
        return settle(receipts, self.suppliers, self.grant_weights, **channels).income()


def network(panel):
    return Network(
        {place: _average_panel(panel, "gdp", place) * DOLLARS for place in PROVINCES},
        {place: _average_panel(panel, "export", place) * DOLLARS for place in PRODUCERS},
        {buyer: {place: round(_average_panel(panel, "supplier", buyer, place) * DOLLARS)
                 for place in PROVINCES if place != buyer} for buyer in PRODUCERS},
        {place: round(_average_panel(panel, "grants", place) * DOLLARS) for place in PROVINCES},
    )


def quarter_label(date):
    return f"{date[:4]}Q{1 + (int(date[5:7]) - 1) // 3}"


def price_reference(prices):
    """Match the nominal export basket's four training years."""
    return fmean(prices[quarter_label(day)] for day in quarters(2010, 2013))


def _value(panel, measure, place, day):
    if place == "Canada":
        # The pooled comparator uses the same provincial perimeter.
        return sum(panel[(measure, province)][day] for province in PROVINCES)
    return panel[(measure, place)][day]


def _covariates(panel, places, days, income, gdp, *, pipeline):
    samples = []
    for t in range(5, len(days)):
        day, previous, seasonal, prior_year = days[t], days[t - 1], days[t - 4], days[t - 5]
        for place in places:
            v = lambda measure, date: _value(panel, measure, place, date)
            base = max(1, v("starts", seasonal))
            last_start = v("starts", previous)
            prior_start = v("starts", prior_year)
            stock = v("stock", previous)
            lag_stock = v("stock", prior_year)
            base_completions = v("completions", seasonal)
            features = [1., (last_start - prior_start) / max(1, prior_start),
                        (income[previous][place] - income[prior_year][place]) / gdp[place]]
            if pipeline:
                features.append((stock - lag_stock) / max(1, lag_stock))
            samples.append((day, place, base, stock, base_completions, lag_stock, features,
                            v("starts", day), v("completions", day), v("stock", day)))
    return samples


def _score(rows):
    measures = ("starts", "completions", "under_construction")
    return {
        measure: {
            "mae_units": fmean(abs(prediction[i] - actual[i]) for prediction, actual in rows),
            "rmse_units": sqrt(fmean((prediction[i] - actual[i]) ** 2 for prediction, actual in rows)),
            "bias_units": fmean(prediction[i] - actual[i] for prediction, actual in rows),
            "wape_pct": (100 * sum(abs(prediction[i] - actual[i]) for prediction, actual in rows)
                         / sum(actual[i] for _, actual in rows)),
        }
        for i, measure in enumerate(measures)
    }


def forecast(panel, prices, basis, *, pooled=False, pipeline=False, frozen_hazard=False,
             naive=False, input_bps=0, royalty_bps=0):
    """Fit a single set of coefficients through 2013 Q4 and replay rolling starts."""
    days = quarters(1997, 2019)
    price_base = price_reference(prices)
    income = {}
    for day in days[:-1]:
        local = basis.income(prices[quarter_label(day)] / price_base,
                             input_bps=input_bps, royalty_bps=royalty_bps)
        income[day] = local | {"Canada": sum(local.values())}
    places = ("Canada",) if pooled else PROVINCES
    samples = _covariates(panel, places, days, income, basis.gdp | {"Canada": sum(basis.gdp.values())},
                         pipeline=pipeline)
    training = [row for row in samples if row[0] <= TRAIN_END]
    actual_growth = [(starts - base) / max(1, base) for _, _, base, _, _, _, _, starts, _, _ in training]
    # Scale by seasonal starts so that small denominators do not drive the fit.
    weights = np.sqrt([max(1, row[2]) for row in training])
    fields = np.asarray([row[6] for row in training])
    coefficients, _, rank, _ = np.linalg.lstsq(fields * weights[:, None],
                                               actual_growth * weights, rcond=None)
    if rank != fields.shape[1]:
        raise ValueError("regional design is not identified in training")
    rates = {}
    if frozen_hazard:
        for place in places:
            for month in (1, 4, 7, 10):
                rows = [row for row in training if row[1] == place and int(row[0][5:7]) == month]
                exposure = sum(row[3] for row in rows)
                if not exposure:
                    raise ValueError(f"unidentified completion rate for {place} in month {month}")
                rates[place, month] = min(1., sum(row[8] for row in rows) / exposure)

    predictions = {}
    for day, place, base, stock, base_completions, lag_stock, features, starts, completed, closing in samples:
        if day < DEVELOPMENT:
            continue
        requested = base if naive else base * (1 + np.dot(coefficients, features))
        if frozen_hazard:
            completion_rate = rates[place, int(day[5:7])]
        else:
            denominator = lag_stock if pipeline else stock
            completion_rate = min(1., base_completions / max(1, denominator))
        out = advance(stock, requested, completion_rate)
        predictions[day, place] = ((out.starts, out.completed, out.closing), (starts, completed, closing))

    national = []
    for day in days:
        if day < DEVELOPMENT:
            continue
        national.append(tuple(tuple(sum(predictions[day, place][k][i] for place in places)
                                    for i in range(3)) for k in range(2)))
    return {"quarters": len(national), "training_samples": len(training),
            "coefficients": None if naive else list(coefficients), "national": _score(national),
            "regions": {place: {measure + "_mae_units": scores["mae_units"]
                                for measure, scores in _score(
                                    [row for (_, region), row in predictions.items() if region == place]).items()}
                        for place in places}}, predictions


def _year_change(panel, measure, place, first, last):
    if measure in ("starts", "completions"):
        change = lambda year: sum(n for day, n in panel[(measure, place)].items() if day[:4] == str(year))
    else:
        change = lambda year: panel[(measure, place)][f"{year}-01-01"]
    return 100 * (change(last) / change(first) - 1)


def _diagnose(panel, basis, predictions):
    days = quarters(1997, 2019)
    observed_mismatch = []
    for previous, current in zip(days, days[1:]):
        if current < DEVELOPMENT:
            continue
        for place in PROVINCES:
            expected = (_value(panel, "stock", place, previous) + _value(panel, "starts", place, current)
                        - _value(panel, "completions", place, current))
            observed_mismatch.append(_value(panel, "stock", place, current) - expected)
    sensitivities = {}
    for name, channels in (
        ("direct", {"input_bps": 0, "royalty_bps": 0}),
        ("with_trade_and_grants", {}),
    ):
        initial, half_price = basis.income(1., **channels), basis.income(.5, **channels)
        sensitivities[name] = {
            place: 100 * (half_price[place] - initial[place]) / basis.gdp[place]
            for place in PROVINCES
        }
    return {
        "observed_stock_adjustments": {
            "nonzero": sum(value != 0 for value in observed_mismatch),
            "records": len(observed_mismatch),
            "maximum_abs_units": max(map(abs, observed_mismatch)),
        },
        "2014_to_2016_pct": {
            place: {measure: _year_change(panel, measure, place, 2014, 2016)
                    for measure in ("starts", "completions", "business", "residential")}
            for place in PROVINCES
        },
        "2015_starts": {
            place: {
                "actual": sum(row[1][0] for (day, region), row in predictions.items()
                              if day.startswith("2015") and region == place),
                "projection": sum(row[0][0] for (day, region), row in predictions.items()
                                  if day.startswith("2015") and region == place),
            }
            for place in PROVINCES
        },
        "half_price_gross_receipts_exposure_pct_of_gdp": sensitivities,
    }


def run(folder, oil_folder):
    panel = load(folder)
    prices = oil.load(oil_folder)["oil"]
    basis = network(panel)
    scores = {}
    for name, controls in {
        "seasonal_naive": {"pooled": True, "naive": True},
        "pooled": {"pooled": True},
        "pooled_pipeline": {"pooled": True, "pipeline": True},
        "regional_direct": {},
        "regional_pipeline": {"pipeline": True},
        "regional_trade": {"input_bps": 2500},
        "regional_grants": {"royalty_bps": 1000},
        "regional_network": {"input_bps": 2500, "royalty_bps": 1000},
        "regional_network_frozen_hazard": {"input_bps": 2500, "royalty_bps": 1000, "pipeline": True,
                                           "frozen_hazard": True},
        "regional_network_pipeline": {"input_bps": 2500, "royalty_bps": 1000, "pipeline": True},
    }.items():
        scores[name], paths = forecast(panel, prices, basis, **controls)
        if name == "regional_network_pipeline":
            diagnostics = _diagnose(panel, basis, paths)
    return {"designs": scores, "diagnostics": diagnostics}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("oil_folder", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.output is not None:
        outside_repository(args.output)
    result = json.dumps(run(args.folder, args.oil_folder), indent=2, allow_nan=False) + "\n"
    if args.output:
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(result)
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
