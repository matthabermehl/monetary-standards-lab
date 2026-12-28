"""Build the first public exhibit tables using only synthetic upstream fixtures."""
import json
from fractions import Fraction
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from evidence.population import synthetic_population


def synthetic_report(script, cutoff):
    process = subprocess.run([sys.executable, "-B", str(ROOT / "evidence" / script),
                              "--as-of", cutoff], cwd=ROOT, capture_output=True, text=True)
    if process.returncode:
        raise ValueError("required synthetic upstream report failed")
    report = json.loads(process.stdout)
    if report["data_class"] != "synthetic" or report["split"] != "development":
        raise ValueError("exhibits require synthetic development inputs")
    return report


def fixed_payment(panel):
    nominal = 1000
    base = panel[0]["cpi_index"]
    return [
        {"quarter": row["quarter"], "fictional_nominal_payment_cad": nominal,
         "reference_basket_payment_cad": float(Fraction(nominal * base, row["cpi_index"])),
         "synthetic_cpi_index": row["cpi_index"], "actual_median_earnings_cad": None,
         "actual_debt_service_pct": None, "actual_arrears_pct": None, "actual_reset_exposure_pct": None}
        for row in panel
    ]


def joint_exposure(population):
    exposed = sum((cell.weight for cell in population.cells
                   if cell.household.secured_debt_ticks > 0
                   and cell.household.liquid_buffer_ticks == 0), Fraction(0))
    return exposed / population.total_weight


def buffer_margins(populations):
    need_cents = 200000
    for structure, population in populations.items():
        keys = sorted({(cell.household.tenure, cell.household.quarterly_earnings_ticks)
                       for cell in population.cells})
        for tenure, income in keys:
            cells = [cell for cell in population.cells
                     if (cell.household.tenure, cell.household.quarterly_earnings_ticks) == (tenure, income)]
            within_group_weight = sum(cell.weight for cell in cells)
            by_months = {}
            for cell in cells:
                months = Fraction(cell.household.liquid_buffer_ticks, need_cents)
                by_months[months] = by_months.get(months, 0) + cell.weight
            yield {
                "synthetic_structure": structure, "tenure": tenure, "quarterly_earnings_cad": income / 100,
                "assumed_monthly_needs_after_obligations_cad": need_cents / 100,
                "months_of_buffer": [
                    {"months": float(months), "household_share_within_group": float(weight / within_group_weight)}
                    for months, weight in sorted(by_months.items())
                ],
                "person_weighted_results": None,
            }


def main():
    try:
        cpi = synthetic_report("ingest/quarterly.py", "2016-10-01T00:00:00Z")
        finance = synthetic_report("finance/moments.py", "2019-07-20T00:00:00Z")
        delayed = synthetic_report("finance/moments.py", "2019-07-08T00:00:00Z")
        populations = {name: synthetic_population(name) for name in ("concentrated", "dispersed")}
        shares = sorted(float(joint_exposure(pop)) for pop in populations.values())
        report = {
            "data_class": "synthetic",
            "fixed_payment": fixed_payment(cpi["quarters"]),
            "buffer_margins": list(buffer_margins(populations)),
            "discrepancies": [
                {"moment": "scheduled debt service", "catalog_source": "household-debt-service",
                 "synthetic_period_end": finance["period_end"], "synthetic_value_pct": finance["debt_service"]["scheduled_service_pct"],
                 "observed_value": None, "observed_uncertainty": None, "calibration_status": "unvalidated",
                 "gap": "Match schedule and income denominator before assessing borrower burden."},
                {"moment": "count mortgage delinquency at 90 days", "catalog_source": "mortgage-delinquency",
                 "synthetic_period_end": finance["period_end"],
                 "synthetic_range_pct": delayed["delinquency"]["count_rate_bounds_pct"],
                 "observed_value": None, "observed_uncertainty": None, "calibration_status": "unvalidated",
                 "gap": "Match lender coverage, fiscal quarters and calendar-day definitions before assessing credit risk."},
                {"moment": "payment relief and subsequent hardship", "catalog_source": None,
                 "synthetic_value": None, "observed_value": None, "observed_uncertainty": None,
                 "calibration_status": "missing_behavioral_test",
                 "gap": "Comparable borrower-level observations are required to assess payment relief."},
                {"moment": "joint debt and liquidity exposure", "catalog_source": "sfs-pumf",
                 "synthetic_zero_buffer_and_secured_debt_share_range": shares,
                 "observed_value": None, "observed_uncertainty": None, "calibration_status": "unvalidated",
                 "gap": "The fixture varies dependence at fixed margins. A weighted joint historical sample is still required."},
            ],
        }
        print(json.dumps(report, indent=2))
    except (KeyError, OSError, TypeError, ValueError) as exc:
        sys.exit(f"Could not prepare synthetic exhibits: {exc}")


if __name__ == "__main__":
    main()
