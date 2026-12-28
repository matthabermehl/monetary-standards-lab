"""Post-fit sensitivity at the two frozen, rejected search minima."""
import json
from math import sqrt
from pathlib import Path
from statistics import mean, stdev

from benchmarks.independent.fiat import FiatConfig, simulate
from .experiment import WORLDS, tape


def replication():
    frozen = json.loads(Path(__file__).with_name("fit-summary.json").read_text())
    worlds = range(42101, 42165)
    if set(worlds).intersection((*WORLDS.search, *WORLDS.replay)):
        raise ValueError("extra worlds reused")
    results = {}
    for mode in ("sticky", "flexible"):
        point = frozen["structures"][mode]["minimum_search_loss"]["parameters"]
        config = FiatConfig(price_mode=mode, wage_response=point["wage_response"])
        means, deviations = [], []
        for world in worlds:
            state = simulate(tape(world, point["amplitude"], .8), config)
            if not state.survived or len(state.quarters) != 71:
                raise ValueError(f"incomplete path in {mode} world {world}")
            if any(q.consumption != q.output or any(q.residuals.values()) for q in state.quarters):
                raise ValueError(f"recheck growth restriction in {mode} world {world}")
            values = [float(100*(b.output/a.output - 1)) for a, b in zip(state.quarters, state.quarters[1:])]
            means.append(mean(values))
            deviations.append(stdev(values))
        results[mode] = dict(worlds=len(worlds), inputs=point, growth_pct=mean(means),
                             se_mean_pp=stdev(means)/sqrt(len(worlds)), avg_sd=mean(deviations),
                             se_sd=stdev(deviations)/sqrt(len(worlds)),
                             max_path_mean=max(means), min_path_mean=min(means))
    return results


if __name__ == "__main__":
    print(json.dumps(replication(), allow_nan=False, indent=2))
