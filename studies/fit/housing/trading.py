"""Test gradual portfolio rebalancing under the original selection and tapes."""
from dataclasses import replace

from studies.fit.formation.replay import contrast
from . import replay, supplement

SCENARIOS = ("housing", "global_money", "no_haven_premium", "high_inflows", "high_inflows_global")


def scenarios(data, cases):
    return {name: replace(cases[name], policy=replace(cases[name].policy, adjustment_quarters=4))
            for name in SCENARIOS}


def run(**kwargs):
    checksum, samples, records = supplement.evaluate(scenarios, **kwargs)
    pairs = (("global_money", "housing"), ("no_haven_premium", "global_money"),
             ("high_inflows_global", "high_inflows"))
    return dict(
        scope="Additional diagnostic. Close one quarter of each investor's title gap per quarter.",
        calibration_sha256=checksum, worlds=list(replay.DEVELOPMENT_WORLDS), samples=samples,
        contrasts={law: {a+"_minus_"+b: contrast(rows[a], rows[b], len(replay.DEVELOPMENT_WORLDS))
                         for a, b in pairs} for law, rows in records.items()},
    )


if __name__ == "__main__":
    supplement.main(__doc__, run)
