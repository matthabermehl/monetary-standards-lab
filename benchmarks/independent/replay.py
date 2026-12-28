"""Run the cited one-asset HANK benchmark from an isolated source checkout."""
import argparse
from importlib.metadata import version
import json
import os
from pathlib import Path
import subprocess
import sys


REVISION = 'eb4ac4c3157357a4cacbea4b5a7a281f5b48cab9'
HORIZONS = (80, 160)
IMPACT = 0.001
PERSISTENCE = 0.8
RESIDUAL_TOL = 1e-7
HORIZON_TOL = 1e-4
MARKETS = ('asset_mkt', 'goods_mkt', 'labor_mkt')
FLOWS = ('A', 'C', 'Div', 'NE', 'Tax', 'Y', 'r', 'w')


def check_source(source):
    def git(*args):
        command = ('git', '--no-optional-locks', '-c', 'core.fsmonitor=false', '-C', str(source), *args)
        return subprocess.check_output(command, stderr=subprocess.PIPE, text=True).strip()

    try:
        compatible = (Path(git('rev-parse', '--show-toplevel')).resolve() == source
                      and git('rev-parse', 'HEAD') == REVISION
                      and not git('status', '--porcelain'))
    except subprocess.CalledProcessError:
        compatible = False
    if not compatible:
        raise ValueError('expected a clean checkout at the cited Sequence-Jacobian revision')


def steady_residuals(ss):
    return {
        **{name: float(ss[name]) for name in MARKETS},
        'price_condition': float(ss['nkpc_res']),
        'household_flow': float(ss['C'] + ss['A'] - (
            (1 + ss['r']) * ss['A'] + ss['w'] * ss['NE'] + ss['Div'] - ss['Tax'])),
        'public_flow': float(ss['B'] - ((1 + ss['r']) * ss['B'] - ss['Tax'])),
    }


def nominal_rule_diagnostic(real_rates, ss):
    """Recover implied first-order inflation from a fixed pre-shock inflation rate."""
    inflation = peak = 0.0
    for rate in real_rates:
        inflation = (ss['phi'] * inflation - rate) / (1 + ss['r'])
        peak = max(peak, abs(float(inflation)))
    return peak


def transition(model, ss, unknowns, targets, horizon, np, *, flexible=False):
    dz = IMPACT * ss['Z'] * PERSISTENCE ** np.arange(horizon)
    outputs = [*FLOWS, *MARKETS]
    if not flexible:
        outputs.append('nkpc_res')
    path = model.solve_impulse_linear(ss, unknowns, targets, {'Z': dz}, outputs=outputs)
    if not all(np.isfinite(path[name]).all() for name in outputs):
        raise ValueError('non-finite transition')
    lagged_assets = np.concatenate(([0.], path['A'][:-1]))
    household_income = ((1 + ss['r']) * lagged_assets + ss['A'] * path['r']
                        + ss['w'] * path['NE'] + ss['NE'] * path['w'] + path['Div'] - path['Tax'])
    price = ((path['w'] - (ss['w'] / ss['Z']) * dz) / ss['Z'] if flexible else path['nkpc_res'])
    gaps = {
        **{name: path[name] for name in MARKETS},
        'price_condition': price,
        'household_flow': path['C'] + path['A'] - household_income,
        'public_flow': path['Tax'] - ss['B'] * path['r'],
    }
    residuals = {name: float(np.max(np.abs(series))) for name, series in gaps.items()}
    check_residuals(residuals)
    responses = {name: (100 * path[name][:4] / ss[name]).tolist() for name in ('C', 'Y')}
    return responses, residuals, path['r']


def check_residuals(gaps):
    for name, gap in gaps.items():
        if not abs(gap) <= RESIDUAL_TOL:
            raise ValueError(f'{name} gap {gap:g} exceeds {RESIDUAL_TOL:g}')


def summarize(model, ss, unknowns, targets, np, *, flexible=False):
    first, longer = (transition(model, ss, unknowns, targets, horizon, np, flexible=flexible)
                     for horizon in HORIZONS)
    responses, residuals, _ = first
    differences = {name: max(abs(v - w) for v, w in zip(series, longer[0][name], strict=True))
                   for name, series in responses.items()}
    if max(differences.values()) > HORIZON_TOL:
        raise ValueError(f'{model.name} first four quarters change at the longer horizon: {differences}')
    result = {
        'quarterly_percent': responses,
        'impact_percent': {name: series[0] for name, series in responses.items()},
        'four_quarter_percent_quarters': {name: sum(series) for name, series in responses.items()},
        'residuals': {name: max(gap, longer[1][name]) for name, gap in residuals.items()},
        'horizon_comparison_max_pp': differences,
    }
    if flexible:
        result['implied_inflation_peak_rate_under_lagged_rule'] = {
            str(horizon): nominal_rule_diagnostic(case[2], ss)
            for horizon, case in zip(HORIZONS, (first, longer), strict=True)
        }
    return result


def run(source):
    source = source.resolve()
    check_source(source)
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
    residuals = steady_residuals(ss)
    check_residuals(residuals)
    return {
        'upstream_revision': REVISION,
        'environment': {'python': sys.version.split()[0],
                        **{name: version(name) for name in ('numpy', 'scipy', 'numba', 'llvmlite')}},
        'steady_state': {'output': float(ss['Y']), 'consumption': float(ss['C']),
                         'asset_supply': float(ss['B']), 'household_assets': float(ss['A']),
                         'borrowing_floor': float(ss.internals['hh']['a_grid'][0]),
                         'real_rate': float(ss['r']), 'tax': float(ss['Tax']), 'residuals': residuals},
        'shock': {'variable': 'Z', 'impact_level': IMPACT * ss['Z'], 'persistence': PERSISTENCE,
                  'horizons_quarters': HORIZONS},
        'models': {'upstream_sticky': summarize(sticky, ss, unknowns, targets, np),
                   'flexible_real': summarize(flex, ss, ['Y', 'r'], ['asset_mkt', 'goods_mkt'],
                                              np, flexible=True)},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.source), allow_nan=False, indent=2, sort_keys=True))
    except (ValueError, ImportError, OSError, subprocess.SubprocessError) as error:
        parser.exit(1, f'G02 replay: {error}\n')


if __name__ == '__main__':
    main()
