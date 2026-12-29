"""Materialize the ordered experimental design before invoking the first cell."""
import csv
import hashlib
import json
import math
import platform
import subprocess
from datetime import datetime, timezone
from importlib import import_module
from itertools import zip_longest
from pathlib import Path


ORDER = ('expectations', 'credit', 'choice', 'transfers', 'liquidity', 'money', 'transition', 'venture',
         'resources', 'reference', 'demography', 'pensions', 'mobility')


def modules():
    return {name: import_module(f'.{name}', __package__) for name in ORDER}


def fingerprint(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def record(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def now():
    return datetime.now(timezone.utc).isoformat()


def checked(row, columns):
    if not row or list(row) != columns:
        raise ValueError('missing or changed columns')
    for key, value in row.items():
        if not key.isidentifier() or key == 'id' or type(value) not in (str, int, float, bool):
            raise ValueError(f'invalid field {key}')
        if type(value) is float and not math.isfinite(value):
            raise ValueError(f'nonfinite value in {key}')


def identities(name, module):
    seen = set()
    fields = None
    for number, case in enumerate(module.cases(), 1):
        if fields is None:
            fields = list(case)
        checked(case, fields)
        key = tuple(map(str, case.values()))
        if key in seen:
            raise ValueError(f'duplicate condition in {name}')
        seen.add(key)
        yield f'{name}-{number:06d}', case
    if not seen:
        raise ValueError(f'empty family {name}')


def design(root, engines):
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    try:
        revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
        if subprocess.check_output(['git', 'status', '--porcelain']):
            revision += ' (modified)'
    except (OSError, subprocess.CalledProcessError):
        revision = 'unversioned'
    counts = {}
    with (root / 'grid.csv').open('x', newline='', encoding='utf-8') as f:
        out = csv.writer(f)
        out.writerow(['sequence', 'family', 'id', 'conditions_json'])
        total = 0
        for name, module in engines.items():
            n = 0
            for uid, case in identities(name, module):
                total += 1
                n += 1
                out.writerow([total, name, uid, json.dumps(case, separators=(',', ':'))])
            counts[name] = n
    plan = dict(scope='synthetic development', created=now(), revision=revision,
                python=platform.python_version(), families=counts, total=total,
                grid_sha256=fingerprint(root / 'grid.csv'))
    record(root / 'plan.json', plan)
    return plan


def execute(root, engines):
    plan = design(root, engines)
    print(f"Plan saved before execution: {plan['total']:,} cases", flush=True)
    started = now()
    receipts = {}
    with (root / 'grid.csv').open(newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for name, module in engines.items():
            path = root / (name + '.csv')
            start = now()
            print(start, name, 'start', flush=True)
            with path.open('x', newline='', encoding='utf-8') as out:
                for i in range(plan['families'][name]):
                    item = next(reader)
                    if item['family'] != name:
                        raise ValueError('changed family order')
                    case = json.loads(item['conditions_json'])
                    try:
                        result = module.run(**case)
                        if i == 0:
                            fields = list(result)
                            if case.keys() & result.keys():
                                raise ValueError('result overwrote a condition')
                            writer = csv.DictWriter(out, fieldnames=['id', *case, *fields])
                            writer.writeheader()
                        checked(result, fields)
                        writer.writerow({'id': item['id'], **case, **result})
                    except Exception as exc:
                        record(root / 'failure.json', dict(case=item, error=repr(exc)))
                        raise
            receipts[name] = dict(started=start, finished=now(), rows=i + 1,
                                  conditions=list(case), outputs=fields, sha256=fingerprint(path))
            record(root / 'progress.json', receipts)
            print(now(), name, i + 1, 'recorded', flush=True)
    count = verify(root, engines, receipts)
    record(root / 'complete.json', dict(started=started, finished=now(), rows=count,
                                        plan_sha256=fingerprint(root / 'plan.json'), families=receipts))


def verify(root, engines, receipts=None):
    """Reconstruct the requested conditions and check every ID and associated input."""
    plan = json.loads((root / 'plan.json').read_text())
    if receipts is None:
        receipt = json.loads((root / 'complete.json').read_text())
        if (receipt['plan_sha256'] != fingerprint(root / 'plan.json')
                or receipt['rows'] != plan['total']):
            raise ValueError('plan changed')
        receipts = receipt['families']
    if list(plan['families']) != list(engines) or list(receipts) != list(engines):
        raise ValueError('family mismatch')
    if plan['grid_sha256'] != fingerprint(root / 'grid.csv'):
        raise ValueError('design changed')
    n = 0
    with (root / 'grid.csv').open(newline='', encoding='utf-8') as grid:
        reader = csv.DictReader(grid)
        prior = None
        for name, module in engines.items():
            table = root / (name + '.csv')
            part = receipts[name]
            if fingerprint(table) != part['sha256']:
                raise ValueError('changed result: ' + name)
            if part['started'] > part['finished'] or (prior and part['started'] < prior):
                raise ValueError('overlapping time intervals')
            prior = part['finished']
            before = n
            with table.open(newline='', encoding='utf-8') as f:
                results = csv.DictReader(f)
                if results.fieldnames != ['id', *part['conditions'], *part['outputs']]:
                    raise ValueError('changed schema')
                for row, pair in zip_longest(results, identities(name, module)):
                    item = next(reader, None)
                    n += 1
                    if row is None or pair is None or item is None or None in row or None in row.values():
                        raise ValueError('missing or extra observations')
                    uid, case = pair
                    if (item['sequence'] != str(n) or item['id'] != uid or item['family'] != name
                            or row['id'] != uid or json.loads(item['conditions_json']) != case
                            or any(row[k] != str(v) for k, v in case.items())):
                        raise ValueError('condition mismatch: ' + uid)
            if n - before != part['rows'] or n - before != plan['families'][name]:
                raise ValueError('family count mismatch')
        if n != plan['total'] or next(reader, None):
            raise ValueError('total count mismatch')
    return n
