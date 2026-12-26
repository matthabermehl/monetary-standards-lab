"""Check exact country recovery and the shared housing mechanism."""
from dataclasses import replace
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.speed.__main__ import check_population
from benchmarks.speed.cohort import CASES, POPULATIONS, read_pair, run_cohort, run_housing


def cohort(folder, *options):
    return subprocess.run([sys.executable, '-B', '-m', 'benchmarks.speed', 'cohort',
                           str(folder), *options], capture_output=True, text=True, timeout=30)


class SpeedChecks(unittest.TestCase):
    def test_housing_smoke_has_both_housed_and_waiting_families(self):
        self.assertEqual(run_housing(13), {
            'households': 13, 'slots_per_quarter': 1, 'quarters': 8,
            'person_quarters': 208, 'without_housing': 136,
            'headcount_share': '17/26', 'mean_shortfall': '17/104', 'closing_cash_ticks': 2040,
        })

    def test_shared_queue_meets_frozen_population_thresholds(self):
        outcomes = [run_housing(size) for size in POPULATIONS]
        largest = check_population(outcomes)[-1]
        self.assertEqual((largest['person_quarters'], largest['without_housing']), (34128, 18792))
        self.assertEqual((largest['headcount_limit_gap'], largest['shortfall_limit_gap']),
                         ('1/1580', '1/6320'))
        outcomes[-1] = run_housing(2139)
        with self.assertRaisesRegex(ValueError, 'population stability threshold'):
            check_population(outcomes)

    def test_reordered_workers_and_restart_reproduce_every_saved_field(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            reference = root / 'reference'
            complete = cohort(reference)
            self.assertEqual(complete.returncode, 0, complete.stderr)
            traces = {case: read_pair(reference, case) for case in CASES}
            freeze = json.loads(traces['credit-freeze'])
            self.assertEqual(set(freeze), {'B', 'K'})
            for label, country in freeze.items():
                self.assertEqual(country['regime'], label)
                self.assertEqual([q['quarter'] for q in country['quarters']], list(range(1, 7)))
                self.assertTrue(all(country[name] for name in ('journal', 'money_events', 'fiscal_journal')))
                self.assertEqual(country['quarters'][0]['credit']['draw_ticks'], 900)
                self.assertEqual(country['quarters'][2]['credit']['reason'], 'no_lenders')
                self.assertEqual(country['quarters'][4]['credit']['overdue_ticks'], 95)

            reordered = root / 'reordered'
            reverse = cohort(reordered, '--workers', '2', '--reverse')
            self.assertEqual(reverse.returncode, 0, reverse.stderr)
            self.assertEqual(json.loads(reverse.stdout)['submitted'], list(reversed(CASES)))
            self.assertEqual({case: read_pair(reordered, case) for case in CASES}, traces)

            for stage, freeze_committed in (('between-arms', False), ('during-write', False),
                                             ('after-replace', True)):
                with self.subTest(stage=stage):
                    resumed = root / stage
                    interrupted = cohort(resumed, '--interrupt', stage)
                    self.assertEqual(interrupted.returncode, 75, interrupted.stderr)
                    self.assertEqual(read_pair(resumed, 'baseline'), traces['baseline'])
                    self.assertEqual((resumed / 'credit-freeze.json').exists(), freeze_committed)
                    self.assertEqual((resumed / '.credit-freeze.next').exists(), stage == 'during-write')
                    recovered = cohort(resumed, '--resume', '--workers', '2', '--reverse')
                    self.assertEqual(recovered.returncode, 0, recovered.stderr)
                    expected_reuse = ['baseline', 'credit-freeze'] if freeze_committed else ['baseline']
                    self.assertEqual(json.loads(recovered.stdout)['reused'], expected_reuse)
                    self.assertFalse((resumed / '.credit-freeze.next').exists())
                    self.assertEqual({case: read_pair(resumed, case) for case in CASES}, traces)
                    self.assertEqual(sorted(p.stem for p in resumed.glob('*.json')),
                                     sorted((*CASES, 'manifest')))

    def test_recovery_rejects_a_changed_event_in_a_completed_pair(self):
        with tempfile.TemporaryDirectory() as scratch:
            folder = Path(scratch) / 'damaged'
            interrupted = cohort(folder, '--interrupt', 'between-arms')
            self.assertEqual(interrupted.returncode, 75, interrupted.stderr)
            checkpoint = folder / 'baseline.json'
            saved = json.loads(checkpoint.read_bytes())
            saved['trace']['B']['journal'].reverse()
            checkpoint.write_text(json.dumps(saved), encoding='utf-8')
            recovered = cohort(folder, '--resume')
            self.assertEqual(recovered.returncode, 2, recovered.stderr)
            self.assertIn('checkpoint identity or checksum mismatch for baseline', recovered.stderr)
            self.assertFalse((folder / 'credit-freeze.json').exists())

    def test_recovery_rejects_a_valid_pair_from_another_configuration(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            config, shocks = CASES['baseline']
            with patch.dict(CASES, baseline=(replace(config, bank_cash=20), shocks)):
                run_cohort(root / 'old')
            run_cohort(root / 'current')
            pair = 'baseline.json'
            (root / 'current' / pair).write_bytes((root / 'old' / pair).read_bytes())
            with self.assertRaisesRegex(ValueError, 'checkpoint identity or checksum mismatch for baseline'):
                run_cohort(root / 'current', resume=True)
