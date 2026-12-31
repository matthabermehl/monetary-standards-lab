"""Replay fiscal policy changes holding PR #19's operations and bid envelopes fixed."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
import json
from pathlib import Path
from statistics import fmean
from unittest.mock import patch

from studies.fit.fiscal import fit, issuers, replay, sources
from studies.fit.growing.credit import FundingError
from studies.fit.public import fit as public, volume
from . import finance, finance_accounts, finance_sources


ARMS = {
    "pr19": frozenset(),
    "interest": frozenset(("interest",)),
    "maturity": frozenset(("maturity",)),
    "assets": frozenset(("assets",)),
    "liquidity": frozenset(("liquidity",)),
    "joint": frozenset(("interest", "maturity", "assets", "liquidity")),
}
WINDOWS = {"payoff_comparison": range(1, 41), "training": range(1, 68),
           "bridge": range(68, 72), "development": range(72, 91)}


def seasonal_stamp(index):
    return f"{1997 + index//4}-Q{index%4 + 1}"


def fit_rules(panel, book_bonds, gdp):
    # Growth and claims are not refitted using development; calibration moments end 2013 Q4.
    dates = [q for q in sorted(gdp) if q <= "2013-Q4"]
    income = sum(Fraction(gdp[q]) / 10**6 for q in dates)
    settings = []
    for issuer in finance_accounts.ISSUERS:
        quarters = finance_accounts.stock_years(book_bonds[issuer], dates, panel["retire_" + issuer])
        asset_rate = sum(panel[issuer + "_asset_transactions"][q] -
                         panel[issuer + "_deposits_transactions"][q] for q in dates) / income
        issue_rate = sum(panel["issue_" + issuer][q] for q in dates) / income
        coverage = Fraction(panel[issuer + "_liability_book"][dates[0]], book_bonds[issuer][dates[0]])
        settings.append(dict(maturity=round(quarters), asset_rate=max(Fraction(0), asset_rate),
                             issue_rate=issue_rate, coverage_multiplier=coverage))
    return settings


def run_one(job):
    case, law, world, values, settings = job
    envelopes = []
    original = issuers.settle

    def capture(treasury, **kwargs):
        result = original(treasury, **kwargs)
        envelopes.append(kwargs)
        return result

    # Instrument only the issuer call and verify the unchanged accounting on replay
    # for every world. Worker processes are isolated and run one capture at a time.
    with patch.object(issuers, "settle", capture):
        run = case.run(public.tape(law, world, 90, 2), values)
    if run.failure:
        return {name: dict(failure=run.failure, quarter=len(run.rows)) for name in ARMS}
    if len(envelopes) != 90 or len(run.details) != 91:
        raise ValueError("missing a reference auction")
    periods = volume.measure(run.rows, run.details)
    y = [x.nominal.output for x in periods]
    issuer_names = finance_accounts.ISSUERS
    out = {}
    for name, controls in ARMS.items():
        terms = tuple(s["maturity"] if "maturity" in controls else 20 for s in settings)
        bill = tuple(s["coverage_multiplier"] for s in settings) if "interest" in controls else False
        treasury = finance.opening(case.policy.basis, y[0], ladders=terms, covered_interest=bill)
        if name == "pr19" and treasury != run.details[0].treasury:
            raise ArithmeticError("unexpected reference opening treasury")
        rows = {}
        for t, kwargs in enumerate(envelopes, 1):
            d = run.details[t]
            operating_paid = (d.paid[0].spending_ticks + kwargs["grant"], d.paid[1].spending_ticks)
            rules = tuple(finance.Rule(term, round(y[t-1] * spec["asset_rate"]) if "assets" in controls else 0,
                                       round(y[t-1] * spec["issue_rate"]) if "liquidity" in controls else 0)
                          for term, spec in zip(terms, settings, strict=True))
            try:
                pair = finance.settle(treasury, rules, operating_paid, **kwargs)
            except FundingError as error:
                out[name] = dict(failure=str(error), quarter=t)
                break
            treasury = pair.state
            if name == "pr19" and treasury != d.treasury:
                raise ArithmeticError(f"reference treasury diverges at {seasonal_stamp(t)}")
            rows[t] = {}
            for leg, paid in zip(issuer_names, operating_paid, strict=True):
                row = getattr(pair, leg)
                s = row.auction
                rows[t][leg] = dict(gross_interest=s.interest, gross_issue=s.issued,
                                    redemptions=s.matured, asset_purchase=row.asset_purchase,
                                    missed_gross_goal=row.unmet_gross_goal, primary_balance=s.revenue - row.operating_paid,
                                    reduced_operating_payments=paid - row.operating_paid,
                                    closing_bonds=row.state.principal, closing_cash=row.state.cash)
        else:
            result = {}
            for window, dates in WINDOWS.items():
                denominator = sum(y[t] for t in dates)
                block = {}
                for leg in issuer_names:
                    last = dates[-1]
                    block[leg] = {
                        key: 100 * sum(rows[t][leg][key] for t in dates) / denominator
                        for key in rows[last][leg] if not key.startswith("closing_")
                    } | {key: 100 * rows[last][leg][key] / (4 * y[last])
                         for key in ("closing_cash", "closing_bonds")}
                result[window] = block
            result["first_zero_federal"] = next(
                (seasonal_stamp(t) for t in rows if not rows[t]["federal"]["closing_bonds"]), None)
            out[name] = result
    return out


def analyze(paths, data, calibration, jobs, worlds):
    panel = finance_sources.load(data)
    fiscal = paths[-1] / "government"
    book = sources.load_inputs(fiscal)
    later = sources.load_inputs(fiscal, split="retrospective")
    book_bonds = {name: {q: int(v / 10**6) for q, v in (book[name+"_bonds_book"] |
                   later[name+"_bonds_book"]).items()} for name in finance_accounts.ISSUERS}
    early, observations, signature = fit.prepare(paths)
    values = replay.selection(fit, json.loads(calibration.read_text()), signature, observations)
    case, _, _, government, *_ = fit.prepare(paths, development=True)
    replay.check_prefix(early, case)
    gov_dir = paths[-2] / "government"
    from studies.fit.public import sources as public_sources
    nominal_gdp = (public_sources.load_inputs(gov_dir)["gdp_nominal"] |
                   public_sources.load_inputs(gov_dir, split="retrospective")["gdp_nominal"])
    if nominal_gdp.keys() != government["gdp_nominal"].keys():
        raise ValueError("different fiscal and model calendars")
    settings = fit_rules(panel, book_bonds, nominal_gdp)
    summary = dict(units="percent of window GDP except closing stocks as percent of annualized GDP",
                   coverage=dict(first=min(nominal_gdp), last=max(nominal_gdp),
                                 gross_through=max(panel["issue_federal"])),
                   controls={key: [k for k in sorted(val)] for key, val in ARMS.items()},
                   training_signature=signature,
                   observations_signature=public.fingerprint([panel, book_bonds, nominal_gdp]),
                   fitted_rules={key: {k: float(v) for k, v in spec.items()}
                                 for key, spec in zip(finance_accounts.ISSUERS, settings, strict=True)},
                   history=finance_accounts.history(panel, book_bonds, nominal_gdp), laws={})
    origins = replay.DEVELOPMENT[:worlds]
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for law in fit.LAWS:
            tasks = [(case, law, world, values[law], settings) for world in origins]
            samples = list(pool.map(run_one, tasks))
            summary["laws"][law] = {}
            for arm in ARMS:
                rows = [row[arm] for row in samples]
                failures = [(row["quarter"], row["failure"]) for row in rows if "failure" in row]
                complete = [row for row in rows if "failure" not in row]
                med = dict(worlds=len(rows), complete=len(complete),
                           failures=[dict(quarter=seasonal_stamp(q), reason=why, count=count)
                                     for (q, why), count in sorted(Counter(failures).items())])
                if not failures:
                    med["first_zero_federal"] = dict(
                        Counter(row["first_zero_federal"] or "never" for row in complete))
                    med["windows"] = {
                        n: {leg: {k: fmean(s[n][leg][k] for s in rows) for k in rows[0][n][leg]}
                            for leg in finance_accounts.ISSUERS} for n in WINDOWS
                    }
                summary["laws"][law][arm] = med
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs=14, type=Path)
    parser.add_argument("data", type=Path)
    parser.add_argument("--jobs", type=int, choices=range(1, 9), default=1)
    parser.add_argument("--worlds", type=int, choices=range(1, 129), default=8)
    parser.add_argument("--calibration", type=Path, default=replay.HERE / "calibration.json")
    print(json.dumps(analyze(**vars(parser.parse_args())), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
