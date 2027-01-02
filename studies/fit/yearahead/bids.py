"""Post hoc, paired foreign-bid sensitivity. No parameter fitting or forecast replacement."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from fractions import Fraction
from functools import partial
import json
from pathlib import Path
from statistics import fmean
from types import SimpleNamespace
from unittest.mock import patch

from studies.fit.fiscal import external, fit, issuers, model, replay
from studies.fit.labour.wds import outside_repository
from studies.fit.rolling import published
from studies.fit.rolling.targets import quarter
from . import accounts, structural

RULES = ("original", "spread", "regional")
CASES = ("baseline", "informed")
WIDTH = Fraction(50, 10000)


def prepare(rule, state, *, rate, **kwargs):
    """Keep the federal target and transfer. Change only net-new bid eligibility."""
    plan = external.prepare(state, rate=rate, **kwargs)
    if rule not in RULES or kwargs.get("mode", "portfolio") not in ("stock", "portfolio"):
        raise ValueError("unsupported bid experiment")
    width = WIDTH if rule == "spread" else 0
    gap = Fraction(str(rate)) - plan.minimum_rate
    if rule == "regional":
        gap += WIDTH
    if width:
        share = min(1, max(0, (gap+width)/(2*width)))
    else:
        share = int(gap >= 0)
    return replace(plan, bid=int(plan.state.investor*share))


def variant(rule):
    """Substitute a local reference only in the fiscal model of this worker process."""
    proxy = SimpleNamespace(**(vars(external) | {"prepare": partial(prepare, rule)}))
    return patch.object(model, "external", proxy)


@dataclass(frozen=True)
class Experiment(published.Extension):
    issue: int
    rule: str

    def step(self, *args, t, **kwargs):
        if t < self.issue:
            return super().step(*args, t=t, **kwargs)
        with variant(self.rule):
            return super().step(*args, t=t, **kwargs)


def audit(run, t):
    prev, detail = run.details[t-1:t+1]
    a, p = detail.auction, detail.portfolio
    new = a.issued_foreign-a.matured_foreign
    closing = (prev.foreign.cash + a.interest_foreign - new
               + sum(detail.trade.import_cost) - detail.trade.export_receipts)
    if not (new <= p.bid <= p.state.investor and 0 <= p.bid
            and p.state.cash == prev.foreign.cash and closing == detail.foreign.cash
            and closing == detail.trade.state.cash):
        raise ArithmeticError("foreign cash or auction cap mismatch")
    federal, regional = issuers.coupons(run.rows[t].annual_rate, run.states[t].expected)
    if regional-federal != WIDTH:
        raise ArithmeticError("regional premium differs from 50 bp")
    return dict(reference=float(federal), regional=float(regional), hurdle=float(p.minimum_rate),
                investor=p.state.investor, bid=p.bid, net_issued=new,
                federal_issued=sum(b.principal for b in detail.treasury.federal.bonds
                                   if b.maturity == t+20),
                regional_issued=sum(b.principal for b in detail.treasury.provincial.bonds
                                    if b.maturity == t+20),
                lots=[i.capital_lots for i in detail.paid])


def one(task):
    q, name, case, params, world, rule = task
    engine = Experiment(case.engine.news, q, rule)
    run = replace(case, engine=engine).run(structural.prior.tape("uniform", world, q+4, 2), params)
    points = structural.levels(run, q) if len(run.rows) > q else []
    return dict(issue=quarter(q), target=quarter(q+4), case=name, world=world, rule=rule,
                last=quarter(len(run.rows)-1), failure=run.failure, levels=points,
                value=None if run.failure else structural.annual(points),
                auctions=[audit(run, t) for t in range(q, len(run.rows))])


def score(grid, actual, key):
    """Full-sample scores only. A missing forecast prevents a complete score."""
    pairs = [(grid[i]["means"][key], a[key]) for i, a in actual.items()
             if grid[i]["means"] and grid[i]["means"][key] is not None]
    if len(pairs) != len(actual):
        return dict(count=len(pairs), mae=None, direction=None)
    return dict(count=len(pairs), mae=fmean(abs(x-y) for x, y in pairs),
                direction=sum((x < 0) == (y < 0) for x, y in pairs))


def forecast(paths, archive, jobs, bank, releases, cpi, originals, worlds):
    outside_repository(archive)
    draws = replay.DEVELOPMENT[:worlds]
    if not 1 <= worlds == len(draws):
        raise ValueError("invalid world count")
    training, selected, panel = structural._diagnostic_inputs(paths, bank)
    cases = {q: structural.designs(training, panel[quarter(q)], q) for q in accounts.ISSUES}
    source = {}
    with originals.open() as f:
        for line in f:
            row = json.loads(line)
            if row["law"] == "uniform" and row["world"] in draws:
                source[row["issue"], row["case"], row["world"]] = row
    tasks = [(q, name, case, selected["uniform"], w, rule) for q, pair in cases.items()
             for name, case in pair.items() for w in draws for rule in RULES]
    archive.mkdir(mode=0o700, parents=True, exist_ok=False)
    groups = {rule: {case: {quarter(q): [] for q in accounts.ISSUES}
                     for case in CASES} for rule in RULES}
    failures = []
    with ProcessPoolExecutor(max_workers=jobs) as pool, (archive/"paths.jsonl").open("x") as out:
        for r in pool.map(one, tasks, chunksize=3):
            k, name, issue = r["rule"], r["case"], r["issue"]
            orig = source[issue, name, r["world"]]
            if k == "original" and any(r[i] != orig[i] for i in ("levels", "value", "last", "failure", "target")):
                raise ArithmeticError("zero-width control disagrees with the original forecast")
            if r["failure"]:
                failures.append({i: r[i] for i in ("rule", "issue", "case", "world", "failure", "last")}
                                | {"new": orig["failure"] is None})
            groups[k][name][issue].append(r)
            out.write(json.dumps(r, allow_nan=False)+"\n")
    _, actual, _ = accounts.load(bank, releases, cpi)
    report = dict(post_hoc=True, law="uniform", worlds=draws, attempts=len(tasks),
                  failures=failures, actual=actual, groups={})
    for rule, pairs in groups.items():
        report["groups"][rule] = {}
        for name, issues in pairs.items():
            grid = {i: structural.summary(rows, draws) for i, rows in issues.items()}
            scores = {k: score(grid, actual, k) for k in ("GI", "Y")}
            report["groups"][rule][name] = dict(grid=grid, scores=scores)
    (archive/"report.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    return {rule: {name: group["scores"] for name, group in pairs.items()}
            for rule, pairs in report["groups"].items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    fit.arguments(parser)
    for name in ("bank", "releases", "cpi", "originals"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--worlds", type=int, default=8)
    print(json.dumps(forecast(**vars(parser.parse_args())), indent=2))
