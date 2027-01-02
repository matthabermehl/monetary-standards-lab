"""Retrospective Vote 10 reconciliations. Source rows and dates in authority.md."""
import json


def bridge(december, used, january, final, charged, lapsed, frozen):
    """Dollars. No carry-forward on these votes. January is a partial snapshot."""
    if final != charged + lapsed or not 0 <= frozen <= lapsed:
        raise ValueError("check reported lapse, frozen rows and carry-forward")
    gross = december - used
    return {
        "gross_at_december": gross,
        "conditional_ceiling": None if january is None else gross - january,
        "closing_quarter_use": charged - used,
        "authority_change": final - december,
        "additional_freeze": None if january is None else frozen - january,
        "lapse": lapsed,
        "frozen": frozen,
        "unfrozen_lapse": lapsed - frozen,
    }


def program(initial, approved, paid):
    """Cumulative programme differences, never annual spending authority."""
    return {"approved_less_paid": approved - paid, "initial_less_approved": initial - approved}


def report():
    # March year end. December QFR authority and cumulative use in thousands.
    # January permanent freeze, closing allotment, charge, lapse and frozen lines in dollars.
    votes = {
        2023: (6_805_354, 1_701_345, 719_907_425, 6_813_265_885, 4_280_895_492,
               2_532_370_393, 2_432_778_122 + 96_459_401 + 2_500_000 + 632_869),
        2024: (7_162_793, 1_694_364, 1_686_190_203 + 316_279_407, 7_162_793_282,
               4_930_969_163, 2_231_824_119, 1_915_544_687 + 316_279_407),
        2025: (5_149_048, 1_028_253, None, 5_152_568_360, 4_707_130_812,
               445_437_548, 379_559_429),
    }
    rows = {year: bridge(limit * 1000, used * 1000, *rest)
            for year, (limit, used, *rest) in votes.items()}
    # Note 12, significant transfer obligations, March 2024, thousands of dollars.
    schedule = (9_045_945, 7_743_681, 5_885_110, 4_849_388, 6_913_563)
    if sum(schedule) != 34_437_687:
        raise ValueError("check obligation schedule")
    return {
        "vote_10": rows,
        "total_lapsed": sum(row["lapse"] for row in rows.values()),
        "total_frozen": sum(row["frozen"] for row in rows.values()),
        "department_transfer_obligations": sum(schedule) * 1000,
        "due_next_fiscal_year_estimate": schedule[0] * 1000,
        "ICIP": program(31_640_740_720, 28_868_117_968, 11_768_447_516),
        "GICB": program(1_430_491_794, 1_885_761_295, 1_084_974_038),
    }


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
