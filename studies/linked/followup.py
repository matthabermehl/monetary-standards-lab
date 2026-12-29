"""Post hoc controls for the birth response and the 0.8 fertility result."""
import argparse
import csv
from dataclasses import asdict
from pathlib import Path

from .model import Scenario, simulate
from .report import read_run
from .run import ARMS, LAW, QUARTERS, STUDY, WORLDS, innovations, summarize, persist


def controls():
    yield "births-2.1", Scenario(2.1, feedback=True)
    yield "births-1.6", Scenario(1.6, feedback=True)
    yield "same_prior-0.8", Scenario(.8, prior="common")
    yield "no_mortgage-0.8", Scenario(.8, pricing="none")
    yield "fixed_quote-0.8", Scenario(.8, pricing="fixed")
    yield "buffer-0.8", Scenario(.8, buffer=True)
    yield "no_covenant-0.8", Scenario(.8, covenant=False)
    yield "inflow-0.8", Scenario(.8, migration="positive")
    yield "flat-0.8", Scenario(.8, productivity=0.)
    yield "stress-0.8", Scenario(.8, stress=True)


def control(root, out):
    """Add a matched control after the original grid. Never overwrite it."""
    primary = read_run(root)
    out.mkdir(mode=0o700, exist_ok=False)
    results = []
    persist(out / "controls.json", {name: asdict(sc) for name, sc in controls()})
    for name, sc in controls():
        print(name, flush=True)
        fertility = sc.fertility
        for w in WORLDS:
            tape = innovations(w, QUARTERS, study=STUDY, law=LAW)
            bitcoin = None
            for arm in ARMS:
                h = simulate(arm, sc, tape)
                if arm == "B":
                    bitcoin = h
                if arm == "K" and bitcoin != h:
                    raise ArithmeticError("control label mismatch")
                result = summarize(h, sc)
                if sc.feedback:
                    matched = [primary[f"{case}-{fertility}", w, arm]
                               for case in ("stress_births", "stress", "base")]
                    both, stress, base = matched
                    for metric in ("population_pct", "output_pct", "per_person_pct", "gap_pct"):
                        delta = None
                        if not h.stop and all(not row["stop"] for row in matched):
                            delta = ((float(both[metric]) - float(stress[metric]))
                                     - (result[metric] - float(base[metric])))
                        result["interaction_" + metric] = delta
                results.append(dict(case=name, fertility=fertility, world=w, arm=arm, **result))
    with (out / "controls.csv").open("x", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(dict.fromkeys(k for r in results for k in r)))
        writer.writeheader()
        writer.writerows(results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    control(args.run, args.out)
