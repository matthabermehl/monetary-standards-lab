"""Compare linear and nonlinear transitions in the isolated G02 HANK example."""
import argparse
from importlib.metadata import version
import json
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import replay
sys.path.pop(0)


IMPACT_PERCENT = 100 * replay.IMPACT
SIZES_PERCENT = (0.0, IMPACT_PERCENT, -IMPACT_PERCENT, IMPACT_PERCENT / 2, -IMPACT_PERCENT / 2)
SOLVER_TOL = 1e-11
SOLVER_MAXIT = 30
ENDPOINTS = ('C', 'Y')


def peaks(paths, np):
    return {name: float(np.max(np.abs(path))) for name, path in paths.items()}


def level_checks(ss, path, np, *, flexible):
    A, C, Div, NE, Tax, Y, r, w = (ss[name] + path[name] for name in replay.FLOWS)
    B, mu, kappa = (ss[name] for name in ('B', 'mu', 'kappa'))
    Z = ss['Z'] + path['Z']
    L = ss['L'] + path['L']
    pi = np.full_like(Y, ss['pi']) if flexible else ss['pi'] + path['pi']
    lag_assets = np.r_[ss['A'], A[:-1]]
    adjustment = mu / (2 * kappa * (mu - 1)) * np.log1p(pi)**2 * Y
    gaps = {
        'asset_mkt': A - B,
        'goods_mkt': Y - C - adjustment,
        'labor_mkt': NE - L,
        'household_flow': C + A - ((1 + r) * lag_assets + w * NE + Div - Tax),
        'public_flow': B - ((1 + r) * B - Tax),
        'firm_flow': Y - w * L - adjustment - Div,
    }
    if flexible:
        gaps['price_condition'] = (w / Z) - (1 / mu)
    else:
        next_Y = np.r_[Y[1:], ss['Y']]
        next_r = np.r_[r[1:], ss['r']]
        next_pi = np.r_[pi[1:], ss['pi']]
        lag_pi = np.r_[ss['pi'], pi[:-1]]
        gaps['price_condition'] = (kappa * (w / Z - 1 / mu)
                                   + (next_Y / Y) * np.log1p(next_pi) / (1 + next_r)
                                   - np.log1p(pi))
        gaps['monetary_rule'] = (1 + r) * (1 + pi) - (1 + ss['rstar'] + ss['phi'] * lag_pi)
    maxima = peaks(gaps, np)
    replay.check_residuals(maxima)
    return maxima, float(pi[0])


def solve(model, ss, unknowns, targets, horizon, size, np, *, flexible):
    shock = {'Z': size / 100 * ss['Z'] * replay.PERSISTENCE ** np.arange(horizon)}
    outputs = [*replay.FLOWS, *replay.MARKETS, 'L', 'Z']
    if not flexible:
        outputs += ['pi', 'nkpc_res']
    try:
        nonlinear = model.solve_impulse_nonlinear(
            ss, unknowns, targets, shock, outputs=outputs,
            tol=SOLVER_TOL, maxit=SOLVER_MAXIT, verbose=False,
        )
        linear = model.solve_impulse_linear(ss, unknowns, targets, shock, outputs=list(ENDPOINTS))
        if not all(np.isfinite(nonlinear[name]).all() for name in outputs):
            raise ValueError('non-finite nonlinear transition')
        if not all(np.isfinite(linear[name]).all() for name in ENDPOINTS):
            raise ValueError('non-finite linear responses')
        residuals, inflation = level_checks(ss, nonlinear, np, flexible=flexible)
    except (ValueError, FloatingPointError, np.linalg.LinAlgError) as error:
        raise ValueError(f'{model.name}, {horizon} quarters, shock {size:+g}%: {error}') from error
    return {
        'linear': {name: 100 * linear[name][:4] / ss[name] for name in ENDPOINTS},
        'nonlinear': {name: 100 * nonlinear[name][:4] / ss[name] for name in ENDPOINTS},
        'level_residuals': residuals,
        'solver_target_deviations': peaks({name: nonlinear[name] for name in targets}, np),
        'impact_inflation_decimal': inflation,
    }


def responses(paths):
    return {
        'quarterly_percent': {name: path.tolist() for name, path in paths.items()},
        'impact_percent': {name: float(path[0]) for name, path in paths.items()},
        'four_quarter_percent_quarters': {name: float(sum(path)) for name, path in paths.items()},
    }


def run_cases(model, ss, unknowns, targets, np, *, flexible=False):
    short, long = (
        {size: solve(model, ss, unknowns, targets, horizon, size, np, flexible=flexible)
         for size in SIZES_PERCENT}
        for horizon in replay.HORIZONS
    )
    results = {}
    for size, first in short.items():
        longer = long[size]
        linear, nonlinear = first['linear'], first['nonlinear']
        centered = {name: nonlinear[name] - short[0.0]['nonlinear'][name] for name in ENDPOINTS}
        horizon_differences = {}
        for method in ('linear', 'nonlinear'):
            differences = peaks({name: first[method][name] - longer[method][name]
                                 for name in ENDPOINTS}, np)
            if max(differences.values()) > replay.HORIZON_TOL:
                raise ValueError(f'{model.name}, shock {size:+g}%: {method} horizon gap {differences}')
            horizon_differences[method] = differences
        results[str(size)] = {
            'linear': responses(linear),
            'nonlinear': responses(nonlinear),
            'nonlinear_minus_placebo': responses(centered),
            'linearization_max_pp': peaks({name: nonlinear[name] - linear[name] for name in ENDPOINTS}, np),
            'linearization_max_pp_after_placebo': peaks(
                {name: centered[name] - linear[name] for name in ENDPOINTS}, np),
            'horizon_max_pp': horizon_differences,
            'impact_inflation_decimal': first['impact_inflation_decimal'],
        }
        for category in ('level_residuals', 'solver_target_deviations'):
            results[str(size)][category] = {name: max(value, longer[category][name])
                                            for name, value in first[category].items()}
    return results


def run(source):
    source = source.resolve()
    replay.check_source(source)
    for env in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS',
                'NUMBA_NUM_THREADS'):
        os.environ[env] = '1'
    sys.path.insert(0, str(source / 'src'))
    try:
        import numpy as np
        from sequence_jacobian import create_model
        from sequence_jacobian.examples import hank
    finally:
        sys.path.pop(0)
    if not Path(hank.__file__).resolve().is_relative_to(source / 'src'):
        raise ValueError('Sequence-Jacobian was loaded from outside the cited checkout')

    _, ss, sticky, unknowns, targets, _ = hank.dag()
    flex = create_model([sticky['hh'], hank.firm, hank.fiscal, hank.mkt_clearing, hank.nkpc_ss],
                        name='Flexible-price real allocation')
    residuals = replay.steady_residuals(ss)
    replay.check_residuals(residuals)
    return {
        'upstream_revision': replay.REVISION,
        'environment': {'python': sys.version.split()[0],
                        **{name: version(name) for name in ('numpy', 'scipy', 'numba', 'llvmlite')}},
        'steady_state': {'output': float(ss['Y']), 'consumption': float(ss['C']),
                         'asset_supply': float(ss['B']), 'household_assets': float(ss['A']),
                         'borrowing_floor': float(ss.internals['hh']['a_grid'][0]),
                         'real_rate': float(ss['r']), 'tax': float(ss['Tax']), 'residuals': residuals},
        'shock': {'variable': 'Z', 'productivity_impact_percent': SIZES_PERCENT,
                  'persistence': replay.PERSISTENCE, 'horizons_quarters': replay.HORIZONS},
        'numerical_checks': {'solver_target_tolerance': SOLVER_TOL, 'solver_max_iterations': SOLVER_MAXIT,
                             'level_residual_tolerance': replay.RESIDUAL_TOL,
                             'horizon_tolerance_percentage_points': replay.HORIZON_TOL},
        'models': {'upstream_sticky': run_cases(sticky, ss, unknowns, targets, np),
                   'flexible_real': run_cases(flex, ss, ['Y', 'r'], ['asset_mkt', 'goods_mkt'], np,
                                              flexible=True)},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.source), allow_nan=False, indent=2, sort_keys=True))
    except (ValueError, ImportError, OSError, subprocess.SubprocessError) as error:
        parser.exit(1, f'G02 nonlinear replay: {error}\n')


if __name__ == '__main__':
    main()
