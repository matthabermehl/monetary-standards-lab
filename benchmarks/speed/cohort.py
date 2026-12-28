"""CPU reference workloads and publication of complete matched traces."""
from dataclasses import dataclass, fields, is_dataclass, replace
from fcntl import LOCK_EX, flock
from fractions import Fraction
from importlib.metadata import version
import json
import os
from pathlib import Path
from resource import RUSAGE_SELF, getrusage
import sys
from time import perf_counter

from lab.clock.checkpoint import digest, encode, sync_directory
from lab.country import Config, DEFAULT_SHOCKS, Shock, run
from tools.replay_housing import replay


ROOT = Path(__file__).resolve().parents[2]
CASES = {
    'baseline': (Config(), DEFAULT_SHOCKS),
    'credit-freeze': (
        Config(factory_cash=0, treasury_cash=0, buyer_cash=0, initial_goods=0),
        (Shock(demand=20),) + (Shock(demand=20, credit_open=False),) * 5,
    ),
    'labour-stop': (Config(), DEFAULT_SHOCKS[:2] + (Shock(workers=0),) + DEFAULT_SHOCKS[3:]),
    'reserve-limit': (Config(bank_cash=20), DEFAULT_SHOCKS),
}
POPULATIONS = (33, 133, 533, 2133)
QUARTERS = 8
INTERRUPT_CASE = 'credit-freeze'
INTERRUPT_STAGES = ('between-arms', 'during-write', 'after-replace')


def _json_record(value):
    if isinstance(value, Fraction):
        return {'numerator': value.numerator, 'denominator': value.denominator}
    if is_dataclass(value):
        return {field.name: getattr(value, field.name) for field in fields(value)}
    raise TypeError(f'unsupported trace value: {type(value).__name__}')


def _record_bytes(value):
    return (json.dumps(value, default=_json_record, separators=(',', ':'), sort_keys=True,
                       allow_nan=False) + '\n').encode('utf-8')


def peak_rss_bytes():
    rss = getrusage(RUSAGE_SELF).ru_maxrss
    if sys.platform == 'darwin':
        return rss
    if sys.platform.startswith('linux'):
        return rss * 1024
    raise RuntimeError('RSS measurement requires macOS or Linux')


@dataclass(frozen=True)
class Pair:
    case: str
    trace: bytes
    simulation_seconds: float
    validation_seconds: float
    encoding_seconds: float
    pid: int
    peak_rss_bytes: int


def _run_pair(case, *, interrupt=False):
    config, shocks = CASES[case]
    start = perf_counter()
    bitcoin = run(config, shocks)
    if interrupt:
        os._exit(75)
    conventional = run(replace(config, regime='K'), shocks)
    simulated = perf_counter()
    if replace(bitcoin, regime='K') != conventional:
        raise ValueError(f'{case} changes under the fixed-base label control')
    for arm in (bitcoin, conventional):
        if len(arm.quarters) != len(shocks) or any(
            row.cash_gap_ticks or row.accounts.gap_ticks or row.accounts.real_gap for row in arm.quarters
        ):
            raise ValueError(f'{case} has an incomplete or unreconciled arm')
    validated = perf_counter()
    trace = _record_bytes({'B': bitcoin, 'K': conventional})
    return Pair(case, trace, simulated - start, validated - simulated, perf_counter() - validated,
                os.getpid(), peak_rss_bytes())


def _configuration():
    packages = ('bank', 'clock', 'contracts', 'country', 'draws', 'households', 'ledger', 'market',
                'money', 'policy', 'pool', 'production', 'quotes', 'resolution', 'state', 'workout')
    sources = [source for package in packages for source in (ROOT / 'lab' / package).glob('*.py')]
    sources.extend((ROOT / 'lab' / 'draws' / 'requirements.txt', Path(__file__).resolve()))
    return _record_bytes({
        'format': 1, 'cases': CASES, 'python': sys.version.split()[0],
        'platform': sys.platform, 'numpy': version('numpy'),
        'source': {source.relative_to(ROOT).as_posix(): digest(source.read_bytes()) for source in sources},
    })


def _publish(path, contents, *, partial=False):
    temporary = path.with_name(f'.{path.stem}.next')
    with temporary.open('wb') as output:
        output.write(contents[:len(contents) // 2] if partial else contents)
        output.flush()
        os.fsync(output.fileno())
        if partial:
            os._exit(75)
    os.replace(temporary, path)
    sync_directory(path.parent)


def read_pair(folder, case):
    """Read the complete canonical payload and check its case and checksum."""
    if case not in CASES:
        raise ValueError(f'unknown pair {case}')
    record = json.loads((folder / f'{case}.json').read_bytes())
    trace = encode(record['trace'])
    configuration_sha256 = digest((folder / 'manifest.json').read_bytes())
    if (record['case'] != case or record['sha256'] != digest(trace)
            or record['configuration_sha256'] != configuration_sha256):
        raise ValueError(f'checkpoint identity or checksum mismatch for {case}')
    return trace


def run_cohort(folder, *, executor=None, reverse=False, resume=False, interrupt=None):
    """Publish pairs under one writer lock. Reuse only complete verified pairs."""
    started = perf_counter()
    if not resume:
        folder.mkdir()
        sync_directory(folder.parent)
    with (folder / '.writer.lock').open('a+b') as writer:
        flock(writer, LOCK_EX)
        manifest = folder / 'manifest.json'
        configuration = _configuration()
        configuration_sha256 = digest(configuration)
        if resume:
            if manifest.read_bytes() != configuration:
                raise ValueError('checkpoint configuration differs')
        else:
            _publish(manifest, configuration)
        existing = {path.stem for path in folder.glob('*.json')} - {'manifest'}
        if existing - CASES.keys():
            raise ValueError('checkpoint contains an unknown pair')
        for case in sorted(existing):
            read_pair(folder, case)
        planned = [case for case in CASES if case not in existing]
        if reverse:
            planned.reverse()
        if executor is None:
            completed = (_run_pair(case, interrupt=(case == INTERRUPT_CASE and interrupt == 'between-arms'))
                         for case in planned)
        else:
            completed = executor.map(_run_pair, planned)
        simulation = validation = encoding = publication = 0.0
        worker_peaks = {}
        for pair in completed:
            before_publish = perf_counter()
            target = pair.case == INTERRUPT_CASE
            contents = encode({'case': pair.case, 'sha256': digest(pair.trace),
                               'configuration_sha256': configuration_sha256,
                               'trace': json.loads(pair.trace)})
            _publish(folder / f'{pair.case}.json', contents, partial=target and interrupt == 'during-write')
            if target and interrupt == 'after-replace':
                os._exit(75)
            publication += perf_counter() - before_publish
            simulation += pair.simulation_seconds
            validation += pair.validation_seconds
            encoding += pair.encoding_seconds
            worker_peaks[pair.pid] = max(worker_peaks.get(pair.pid, 0), pair.peak_rss_bytes)
        worker_peaks.pop(os.getpid(), None)
        storage = sum(path.stat().st_size for path in folder.glob('*.json'))
        return {
            'wall_seconds': perf_counter() - started,
            'simulation_summed_seconds': simulation, 'validation_summed_seconds': validation,
            'encoding_summed_seconds': encoding, 'publication_seconds': publication,
            'coordinator_peak_rss_bytes': peak_rss_bytes(),
            'worker_peak_rss_bytes_sum': sum(worker_peaks.values()),
            'workers_observed': len(worker_peaks), 'checkpoint_bytes': storage,
            'reused': sorted(existing), 'submitted': planned,
        }


def run_housing(households):
    """Execute the shared D04 queue and validate it against independent sums."""
    slots = households // 10
    result = replay(households=households, slots=slots, quarters=QUARTERS)
    person_quarters = 2 * households * QUARTERS
    waiting = households * QUARTERS - slots * QUARTERS * (QUARTERS + 1) // 2
    headcount = Fraction(2 * waiting, person_quarters)
    if (result.person_quarters, result.without_housing, result.mean_shortfall, result.closing_cash) != (
        person_quarters, 2 * waiting, headcount / 4, 30 * waiting
    ):
        raise ValueError(f'housing queue totals differ at {households} households')
    return {
        'households': households, 'slots_per_quarter': slots, 'quarters': QUARTERS,
        'person_quarters': person_quarters, 'without_housing': result.without_housing,
        'headcount_share': str(headcount), 'mean_shortfall': str(result.mean_shortfall),
        'closing_cash_ticks': result.closing_cash,
    }
