"""Sequential paired simulations with a recorded design and complete event traces."""
import csv
import gzip
import hashlib
import json
import platform
import subprocess
from dataclasses import asdict, replace
from pathlib import Path

from studies.fit.growing.model import LOTS, PRICE, innovations
from .model import Scenario, simulate

WORLDS = tuple(range(53001, 53033))
STUDY = 6
QUARTERS = 400
ARMS = ("F", "B", "K")
LAW = "downturn"


def design():
    for fertility in (2.1, 1.6, 1.2, .8, 2.5, 3.0):
        yield f"base-{fertility}", Scenario(fertility)
    for name, changes in (
        ("outflow", dict(migration="negative")), ("inflow", dict(migration="positive")),
        ("replace_workers", dict(migration="replacement")), ("longer_life", dict(longevity="substantial")),
        ("flat", dict(productivity=0.)), ("faster", dict(productivity=.02)),
        ("same_prior", dict(prior="common")), ("fixed_quote", dict(pricing="fixed")),
        ("no_mortgage", dict(pricing="none")), ("stress", dict(stress=True)),
        ("stress_buffer", dict(stress=True, buffer=True)),
        ("stress_no_debt", dict(stress=True, pricing="none")),
        ("stress_no_covenant", dict(stress=True, covenant=False)),
        ("stress_births", dict(stress=True, feedback=True)),
        ("undamped", dict(damped=False)), ("current_income", dict(smoothing=False)),
        ("pilot", dict(smoothing=False, damped=False)),
    ):
        for fertility in (2.1, 1.6):
            yield f"{name}-{fertility}", replace(Scenario(fertility), **changes)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def persist(path, payload):
    path.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n")


def record(flow):
    s = flow.state
    p, b = s.people, s.book
    return dict(
        quarter=s.period, workers=p.workers, children=p.children, retirees=p.retirees,
        population=p.total, need_low=p.needs[0], need_high=p.needs[1], need_retired=p.needs[2],
        low=flow.delivered[0], high=flow.delivered[1], retired=flow.delivered[2],
        cash_gap=flow.cash_gap, supply_gap=flow.supply_gap, public=flow.public, output=s.produced,
        potential=s.potential, investment=s.investment, inventory=s.inventory, capital=s.capital,
        orders=s.orders, price=s.quote, signal=flow.price_signal, expected=flow.expected, rate=s.annual_rate,
        payroll=flow.payroll, payroll_low=s.payroll_low, dividend=flow.dividend,
        pension_owed=flow.pension_owed, pension_paid=flow.pension_paid, decision=flow.decision,
        new_mortgage=flow.new_mortgage, mortgage_rate=flow.mortgage_rate, mortgage=b.household,
        due=flow.due, paid=flow.paid, accrued=flow.accrued, loss=flow.loss,
        target=flow.requested_credit, credit_gap=flow.credit_gap, firm_draw=flow.firm_draw,
        interest=flow.interest, coupon=flow.coupon, payout=flow.payout, firm=b.firm,
        low_cash=b.low, high_cash=b.high, retired_cash=b.retired, loan=b.loan,
        equity=b.equity, reserves=b.reserves, advance=b.advance)


def summarize(history, scenario):
    """Summaries describe the observed prefix only. A stop never completes a horizon."""
    rows = history.rows
    data = dict(quarters=len(rows), stop=history.stop)
    if not rows:
        return data
    last = rows[-1].state
    need = sum(sum(r.state.people.needs) for r in rows)
    retired_need = sum(r.state.people.needs[2] for r in rows)
    retired_gap = sum(max(0, r.state.people.needs[2] - r.delivered[2]) for r in rows)
    initial = scenario.people(0)
    missing = sum(r.unmet for r in rows)
    owed = sum(r.pension_owed / r.state.quote for r in rows)
    data.update(
        needs=need, missing=missing, gap_pct=100 * missing / need,
        unaffordable_pct=100 * sum(r.cash_gap for r in rows) / need,
        retired_gap_pct=100 * retired_gap / retired_need,
        pension_gap_pct=100 * sum((r.pension_owed - r.pension_paid) / r.state.quote for r in rows) / owed,
        population_pct=100 * last.people.total / initial.total,
        workers_pct=100 * last.people.labour,
        output_pct=100 * last.produced / LOTS,
        per_person_pct=100 * last.produced * initial.total / (LOTS * last.people.total),
        investment_share_pct=100 * sum(r.state.investment for r in rows) / sum(r.state.produced for r in rows),
        inflation_pct=100 * ((last.quote / PRICE) ** (4 / len(rows)) - 1),
        accepted=sum(r.decision == "accepted" for r in rows),
        denied=sum(r.decision in ("capacity", "affordability", "no_income") for r in rows),
        defaults=sum(bool(r.loss) for r in rows), loss_in_opening_output=sum(r.loss / r.state.quote for r in rows) / LOTS,
        rationed_quarters=sum(r.credit_gap > 0 for r in rows))
    for threshold in (80, 90, 95):
        streak = 0
        data[f"below_{threshold}"] = 0
        for r in rows:
            n = sum(r.state.people.needs)
            streak = streak + 1 if 100 * (n - r.unmet) < threshold * n else 0
            if streak >= 12:
                data[f"below_{threshold}"] = 1
                break
    return data


def run(directory):
    directory = Path(directory)
    directory.mkdir(mode=0o700, exist_ok=False)
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    modified = bool(subprocess.check_output(["git", "status", "--porcelain"]))
    scenarios = list(design())
    plan = dict(scope="synthetic linked development", revision=revision, modified=modified,
                python=platform.python_version(), study=STUDY, law=LAW, quarters=QUARTERS,
                worlds=WORLDS, arms=ARMS, cases={key: asdict(s) for key, s in scenarios})
    persist(directory / "plan.json", plan)
    tapes = {w: innovations(w, QUARTERS, study=STUDY, law=LAW) for w in WORLDS}
    summaries = []
    writer = None
    with gzip.open(directory / "quarters.csv.gz", "xt", compresslevel=1, newline="") as output:
        for key, scenario in scenarios:
            print(key, flush=True)
            for world, shocks in tapes.items():
                bitcoin = None
                for arm in ARMS:
                    address = dict(case=key, world=world, arm=arm)
                    try:
                        h = simulate(arm, scenario, shocks)
                        if arm == "B":
                            bitcoin = h
                        elif arm == "K" and bitcoin != h:
                            raise ArithmeticError("fixed-base twin diverged")
                        summaries.append(dict(**address, **summarize(h, scenario)))
                        if arm != "K":  # Entire K histories checked above, same trace as B.
                            for row in h.rows:
                                values = dict(**address, **record(row))
                                if writer is None:
                                    writer = csv.DictWriter(output, fieldnames=list(values))
                                    writer.writeheader()
                                writer.writerow(values)
                    except Exception as exc:
                        persist(directory / "failure.json", dict(**address, error=repr(exc)))
                        raise
    with (directory / "worlds.csv").open("x", newline="") as target:
        fields = list(dict.fromkeys(k for row in summaries for k in row))
        table = csv.DictWriter(target, fieldnames=fields)
        table.writeheader()
        table.writerows(summaries)
    files = ("plan.json", "worlds.csv", "quarters.csv.gz")
    persist(directory / "complete.json", dict(paths=len(summaries), hashes={n: digest(directory / n) for n in files}))
