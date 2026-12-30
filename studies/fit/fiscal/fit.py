"""Re-estimate the Canadian fiat grid without any later outcome in selection."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
import json
from pathlib import Path

from studies.fit.labour.supply import quarter
from studies.fit.labour.wds import outside_repository
from studies.fit.public import fit as prior
from . import budgets, model, programs, sources

SEARCH = tuple(range(161001, 161033))
CONFIRM = tuple(range(161033, 161065))
LAWS, grid, select = prior.LAWS, prior.grid, prior.select


class Case(prior.Case):
    engine = model


def signals(employment, census):
    def lag(t):
        return employment[quarter(t)], census[t].total
    return tuple(programs.deterioration_bps(*lag(t-1), *lag(t-5)) if t >= 5 else 0
                 for t in range(1, len(census)))


def prepare(paths, *, development=False, stress=False):
    reference, *other = prior.prepare(paths[:-1], development=development)
    data = other[0] if development else prior.prior.inputs(*paths[:-2])[0]
    panel = sources.load_inputs(paths[-1]/"government")
    gov = prior.sources.load_inputs(paths[-2]/"government")
    p = reference.policy
    basis = budgets.anchors(panel, gov)
    response = programs.estimate(gov["government_ei"], gov["gdp_nominal"], data["employment"],
                                 {x.quarter: x.total for x in p.census})
    design = model.Design(**dict(model.public.items(p), broad_levy=1900, joint_appropriation=True,
                                 rules=budgets.rules(p.rules, basis)), basis=basis, response=response,
                          portfolio_mode="portfolio" if stress else "stock",
                          deterioration=signals(data["employment"], p.census))
    case = Case(design, reference.signals, reference.labour, reference.conversion)
    if development:
        return case, *other
    observed, previous = other
    return case, observed, prior.fingerprint([asdict(case), observed, previous, panel])


def fit(paths, archive, jobs, stress=False):
    outside_repository(archive)
    case, observed, signature = prepare(paths, stress=stress)
    archive.mkdir(mode=0o700, exist_ok=False)
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        fits = {law: prior.search(pool, case, observed, archive, law, search_draws=SEARCH,
                                  confirm_draws=CONFIRM) for law in LAWS}
    return dict(training=observed, training_sha256=signature, grid=grid(), fits=fits,
                search=[SEARCH[0], SEARCH[-1]], confirmation=[CONFIRM[0], CONFIRM[-1]])


def arguments(parser):
    parser.add_argument("paths", nargs=14, type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--jobs", type=int, choices=range(1, 9), default=1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    arguments(parser)
    parser.add_argument("--stress", action="store_true", help="reproduce the uncapped flow experiment")
    print(json.dumps(fit(**vars(parser.parse_args())), indent=2, allow_nan=False))
