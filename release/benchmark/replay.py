"""Regenerate the draft benchmark exhibits from bundled synthetic inputs."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import subprocess
import sys

from lab.statistics import (
    ArmOutcome, H1Design, LiquidityTable, Support, WorldPlan, analyze, plan_worlds,
    projected_liquidity_distance, reduce_worlds,
)
from studies.cohort import DISCOUNT_RATE, credit_fixture, replay, replay_all

from .figure import render


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def c04_report(command):
    result = subprocess.run(
        [sys.executable, "-B", "-S", str(ROOT / "evidence" / "baselines" / command)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    report = json.loads(result.stdout)
    if report["data_class"] != "synthetic":
        raise ValueError("C04 report must contain synthetic inputs")
    return report


def summarize_arm(arm):
    return {
        "funded_needs": sum(row.funded_ticks > 0 for row in arm.approvals),
        "eligible_needs": len(arm.opportunities),
        "person_quarters": arm.hardship.person_quarters,
        "mean_shortfall": str(arm.hardship.mean_shortfall),
        "collections_ticks": sum(row.collections_ticks for row in arm.fund_quarters),
        "recovery_ticks": sum(row.recoveries_ticks for row in arm.fund_quarters),
        "pool_cost_ticks": sum(row.costs_ticks for row in arm.fund_quarters),
        "unsold_face_ticks": sum(row.face for row in arm.terminal.claims),
        "terminal_claims": [
            asdict(row) | {"accrual_carry_ticks": str(row.accrual_carry_ticks)}
            for row in arm.terminal.claims
        ],
        "subscription_ticks": arm.fund_quarters[0].contribution_ticks,
        "distributions_ticks": sum(row.payouts_ticks for row in arm.fund_quarters),
        "unit_weight_net_baskets": str(arm.valuation.unit_real),
        "discounted_net_baskets": round(float(arm.valuation.discounted), 8),
        "breach_count": len(arm.breaches),
    }


def level_home_two(level):
    outcomes = [row for row in level.households if row.approval.household_id == 2]
    sale = next(row for row in outcomes if row.outcome.displaced)
    after_sale = [row.outcome for row in outcomes if row.outcome.quarter >= sale.outcome.quarter]
    housing = [(outcome.quarter, delivery.quantity) for outcome in after_sale
               for delivery in outcome.delivered if delivery.service == "housing"]
    first_delivery = next(quarter for quarter, quantity in housing if quantity)
    return {
        "sale_quarter": sale.outcome.quarter,
        "sale_ticks": sale.auction.sale_ticks,
        "recovery_ticks": sum(move.paid_ticks for move in sale.auction.movements),
        "move_quarter": next(outcome.quarter for outcome in after_sale if outcome.move_paid_ticks),
        "first_rental_service_quarter": first_delivery,
        "housing_gap_quarters": [quarter for quarter, quantity in housing if not quantity],
    }


def cohort_report():
    arms = replay_all()
    arms["cap_40"] = replay("cap", cap_extension=False)
    arms["share_no_rebound"] = replay("share", rebound=False)
    cap = arms["cap"]
    return {
        "data_class": "synthetic",
        "basket_price_ticks": cap.basket_price_ticks,
        "discount_rate_per_quarter": str(DISCOUNT_RATE),
        "arms": {name: summarize_arm(arm) for name, arm in arms.items()},
        "level_home_2": level_home_two(arms["level"]),
        "credit_pilot": [asdict(row) for row in credit_fixture()],
    }


def summarize_standard(result):
    return {
        "liquidity_counts": asdict(result.liquidity),
        "absolute_risks_c_then_x": result.liquidity.absolute_risks,
        "bounds": {
            name: asdict(bound) | {
                "margin": bound.margin,
                "precision": bound.precision,
                "meets_margin": bound.meets_margin,
                "meets_precision": bound.meets_precision,
            }
            for name, bound in result.bounds.items()
        },
    }


def inference_report():
    fixture = read_json(HERE / "pilot.json")
    if fixture["data_class"] != "synthetic":
        raise ValueError("H01 pilot fixture must be synthetic")
    design = H1Design(
        fixture["training_mean_request_baskets"],
        Support(*fixture["normalized_investor_support"]),
        fixture["support_basis"],
    )
    plans = [
        WorldPlan(i, f"invented-cohort-{i}", fixture["eligible_households_per_world"])
        for i in range(fixture["worlds"])
    ]
    outcomes = [
        ArmOutcome(plan.world_id, arm, plan.cohort_id, **row)
        for plan in plans
        for arm, row in fixture["per_world_outcomes"].items()
    ]
    sample = reduce_worlds(plans, outcomes, design)
    bounds = analyze(sample)
    assumptions = fixture["hypothetical_planning"]
    planning = plan_worlds(sample, max_worlds=assumptions["max_worlds"])
    sensitivity = LiquidityTable(**assumptions["higher_discordance"])
    distance = None
    if planning.selected_worlds is not None:
        distance = projected_liquidity_distance(sensitivity, planning.selected_worlds)
    return {
        "data_class": fixture["data_class"],
        "fixture_version": fixture["fixture_version"],
        "fixture_analysis": {
            "worlds": len(sample.worlds),
            "standards": {standard: summarize_standard(result) for standard, result in bounds.items()},
        },
        "hypothetical_planning": {
            "ceiling_worlds": assumptions["max_worlds"],
            "first_precision_world_count": planning.selected_worlds,
            "confirmation_world_count": None,
            "higher_discordance_table": asdict(sensitivity),
            "higher_discordance_distance_at_selected_count": distance,
            "steps": [
                {"worlds": step.worlds, "distances": {
                    standard: dict(distances) for standard, distances in step.distances.items()
                }}
                for step in planning.steps
            ],
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    out = parser.parse_args().output_dir
    try:
        report = {
            "manifest": read_json(HERE / "manifest.json"),
            "cohort": cohort_report(),
            "forecasts": c04_report("score.py"),
            "benchmark_exhibits": c04_report("exhibits.py"),
            "inference": inference_report(),
        }
        results = json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False)
        figure = render(report["cohort"]["arms"])
        out.mkdir(parents=True, exist_ok=True)
        (out / "results.json").write_text(results + "\n", encoding="utf-8", newline="\n")
        (out / "figure.svg").write_text(figure, encoding="utf-8", newline="\n")
    except (KeyError, OSError, TypeError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Benchmark replay failed: {error}\n")


if __name__ == "__main__":
    main()
