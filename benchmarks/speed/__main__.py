"""Profile the CPU country cohort and the shared rental queue."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from contextlib import nullcontext
from fractions import Fraction
from importlib.metadata import version
import json
import multiprocessing
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

from .cohort import (CASES, INTERRUPT_STAGES, POPULATIONS, peak_rss_bytes, read_pair, run_cohort,
                     run_housing)


WARM_REPETITIONS = 5
THREADS = {'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1',
           'MKL_NUM_THREADS': '1', 'VECLIB_MAXIMUM_THREADS': '1'}


def worker_pool(workers):
    if workers == 1:
        return nullcontext()
    return ProcessPoolExecutor(max_workers=workers, mp_context=multiprocessing.get_context('spawn'))


def cohort_traces(folder):
    return {case: read_pair(folder, case) for case in CASES}


def sample(folder, mode, repetitions):
    folder.mkdir()
    country = mode in ('serial', 'two-workers')
    workers = 2 if mode == 'two-workers' else 1
    results = []
    reference = None
    with worker_pool(workers) as executor:
        for index in range(repetitions):
            started = perf_counter()
            destination = folder / str(index)
            if country:
                phases = run_cohort(destination, executor=executor, reverse=workers == 2)
                compared = perf_counter()
                output = cohort_traces(destination)
                if reference is not None and output != reference:
                    raise ValueError(f'{mode} diverges from its initial full trace')
                phases['replay_validation_seconds'] = perf_counter() - compared
                phases['coordinator_peak_rss_bytes'] = peak_rss_bytes()
                phases['rss_envelope_bytes'] = (phases['coordinator_peak_rss_bytes']
                                                + phases['worker_peak_rss_bytes_sum'])
            else:
                output = run_housing(int(mode))
                simulated = perf_counter()
                if reference is not None and output != reference:
                    raise ValueError(f'housing output changes at {mode} households')
                contents = (json.dumps(output, sort_keys=True) + '\n').encode('utf-8')
                destination.mkdir()
                (destination / 'housing.json').write_bytes(contents)
                phases = {'simulation_and_validation_seconds': simulated - started,
                          'publication_seconds': perf_counter() - simulated,
                          'checkpoint_bytes': len(contents), 'rss_envelope_bytes': peak_rss_bytes()}
            phases['wall_seconds'] = perf_counter() - started
            if reference is None:
                reference = output
            results.append(phases)
    return results


def child_sample(folder, mode, repetitions):
    started = perf_counter()
    child = subprocess.run([sys.executable, '-B', '-m', 'benchmarks.speed', '_sample',
                            str(folder), mode, str(repetitions)], env=os.environ | THREADS,
                           check=True, stdout=subprocess.PIPE, text=True, timeout=120)
    elapsed = perf_counter() - started
    return json.loads(child.stdout), elapsed


def summarize(cold, cold_process_seconds, warm, *, pairs=0):
    times = [row['wall_seconds'] for row in warm]
    summary = {
        'cold_process_seconds': cold_process_seconds, 'cold': cold, 'warm': warm,
        'warm_seconds': {'median': median(times), 'min': min(times), 'max': max(times)},
        'peak_rss_envelope_bytes': max(row['rss_envelope_bytes'] for row in [cold, *warm]),
        'checkpoint_bytes_per_run': cold['checkpoint_bytes'],
    }
    if pairs:
        summary['warm_paired_worlds_per_hour'] = 3600 * pairs / median(times)
    return summary


def check_population(rows):
    errors = [abs(Fraction(row['headcount_share']) - Fraction(11, 20)) for row in rows]
    depth_errors = [abs(Fraction(row['mean_shortfall']) - Fraction(11, 80)) for row in rows]
    if (any(left <= right for left, right in zip(errors, errors[1:]))
            or any(left <= right for left, right in zip(depth_errors, depth_errors[1:]))
            or errors[-1] > Fraction(1, 1000) or depth_errors[-1] > Fraction(1, 4000)):
        raise ValueError('housing population stability threshold failed')
    return [row | {'headcount_limit_gap': str(head), 'shortfall_limit_gap': str(depth)}
            for row, head, depth in zip(rows, errors, depth_errors, strict=True)]


def profile():
    country = {}
    housing = {}
    population = []
    reference = None
    with TemporaryDirectory(prefix='h02-') as temporary:
        root = Path(temporary)
        for mode in ('serial', 'two-workers', *(str(n) for n in POPULATIONS)):
            cold_dir = root / f'{mode}-cold'
            warm_dir = root / f'{mode}-warm'
            (cold,), seconds = child_sample(cold_dir, mode, 1)
            _, *warm = child_sample(warm_dir, mode, WARM_REPETITIONS + 1)[0]
            if mode in ('serial', 'two-workers'):
                trace = cohort_traces(cold_dir / '0')
                if trace != cohort_traces(warm_dir / '0') or (reference is not None and trace != reference):
                    raise ValueError(f'{mode} diverges from the serial cold trace')
                reference = trace
                country[mode] = summarize(cold, seconds, warm, pairs=len(CASES))
            else:
                output = (cold_dir / '0' / 'housing.json').read_bytes()
                if output != (warm_dir / '0' / 'housing.json').read_bytes():
                    raise ValueError(f'cold and warm housing outputs differ at {mode} households')
                population.append(json.loads(output))
                housing[mode] = summarize(cold, seconds, warm)
    return {'python': sys.version.split()[0], 'numpy': version('numpy'), 'country': country,
            'housing': housing, 'population': check_population(population)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest='action', required=True)
    actions.add_parser('profile', help='run the full bounded CPU profile')
    cohort = actions.add_parser('cohort', help='write or resume full paired country traces')
    cohort.add_argument('folder', type=Path)
    cohort.add_argument('--workers', type=int, choices=(1, 2), default=1)
    cohort.add_argument('--reverse', action='store_true')
    cohort.add_argument('--resume', action='store_true')
    cohort.add_argument('--interrupt', choices=INTERRUPT_STAGES)
    child = actions.add_parser('_sample', help='execute one isolated profile component')
    child.add_argument('folder', type=Path)
    child.add_argument('mode', choices=('serial', 'two-workers', *(str(n) for n in POPULATIONS)))
    child.add_argument('repetitions', type=int, choices=(1, WARM_REPETITIONS + 1))
    args = parser.parse_args()
    try:
        if args.action == 'profile':
            result = profile()
        elif args.action == '_sample':
            result = sample(args.folder, args.mode, args.repetitions)
        else:
            if args.interrupt and (args.workers != 1 or args.resume):
                parser.error('interrupt requires a fresh serial cohort')
            with worker_pool(args.workers) as executor:
                result = run_cohort(args.folder, executor=executor, reverse=args.reverse,
                                    resume=args.resume, interrupt=args.interrupt)
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as error:
        parser.exit(2, f'H02: {error}\n')
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == '__main__':
    main()
