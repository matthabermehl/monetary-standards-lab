"""Print the default coupled benchmark and the accounting checks as JSON."""
import json

from . import FiatConfig, productivity_path, simulate


def benchmark():
    results = {}
    for mode in ('sticky', 'flexible'):
        config = FiatConfig(price_mode=mode)
        baseline = simulate((0,) * 200, config)
        short = simulate(productivity_path(80), config)
        long = simulate(productivity_path(160), config)
        stress = simulate((-0.25,) * 5, config)
        rows = (*baseline.quarters, *short.quarters, *long.quarters, *stress.quarters)
        responses = {
            name: [float(100 * (getattr(row, name) / getattr(long.steady, name) - 1))
                   for row in long.quarters[:4]]
            for name in ('consumption', 'output')
        }
        results[mode] = {
            'survived': long.survived,
            'quarterly_percent': responses,
            'four_quarter_percent_quarters': {name: sum(path) for name, path in responses.items()},
            'first_eighty_quarters_match': long.quarters[:80] == short.quarters,
            'baseline_cash_stationary': all(row.closing_cash_ticks == baseline.steady.closing_cash_ticks
                                            for row in baseline.quarters),
            'baseline_real_activity_stationary': all(row.output == row.consumption == 1
                                                    for row in baseline.quarters),
            'max_absolute_residuals': {
                name: float(max(abs(row.residuals[name]) for row in rows))
                for name in long.quarters[0].residuals
            },
            'max_absolute_quote_gap': float(max(abs(row.price_gap) for row in rows)),
            'last_shock_output': float(long.quarters[-1].output),
            'stress_status': stress.quarters[-1].status,
            'stress_quarters': len(stress.quarters),
            'stress_unpaid_interest_ticks': stress.quarters[-1].unpaid_interest_ticks,
        }
    return results


if __name__ == '__main__':
    print(json.dumps(benchmark(), allow_nan=False, indent=2, sort_keys=True))
