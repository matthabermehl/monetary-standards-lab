"""Exercise the standalone replay against the cited public checkout."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


SCRIPT = Path(__file__).with_name('replay.py')


def replay(source):
    return subprocess.run([sys.executable, '-I', '-B', str(SCRIPT), '--source', source],
                          capture_output=True, text=True, timeout=90)


class ReplayTests(unittest.TestCase):
    def test_public_calibration_productivity_impulse_and_stock_flow(self):
        output = replay(os.environ['HANK_SOURCE'])
        self.assertEqual(output.returncode, 0, output.stderr)
        report = json.loads(output.stdout)
        self.assertEqual(report['upstream_revision'], 'eb4ac4c3157357a4cacbea4b5a7a281f5b48cab9')
        self.assertEqual(report['steady_state']['asset_supply'], 5.6)
        self.assertEqual(report['steady_state']['borrowing_floor'], 0)
        self.assertEqual(report['shock']['impact_level'], 0.001)
        self.assertEqual(report['shock']['persistence'], 0.8)
        self.assertEqual(report['shock']['horizons_quarters'], [80, 160])
        self.assertLess(max(map(abs, report['steady_state']['residuals'].values())), 1e-7)
        expected = {'upstream_sticky': (0.0256813, 0.145301), 'flexible_real': (0.0737684, 0.216985)}
        self.assertEqual(report['models'].keys(), expected.keys())
        for name, (impact, cum) in expected.items():
            with self.subTest(model=name):
                result = report['models'][name]
                for variable in ('C', 'Y'):
                    series = result['quarterly_percent'][variable]
                    self.assertEqual(len(series), 4)
                    self.assertAlmostEqual(series[0], impact, delta=1e-6)
                    self.assertAlmostEqual(sum(series), cum, delta=1e-6)
                    self.assertEqual(series[0], result['impact_percent'][variable])
                    self.assertEqual(sum(series), result['four_quarter_percent_quarters'][variable])
                self.assertLess(max(result['residuals'].values()), 1e-7)
                self.assertLess(max(result['horizon_comparison_max_pp'].values()), 1e-4)

        nominal = report['models']['flexible_real']['implied_inflation_peak_rate_under_lagged_rule']
        self.assertGreater(nominal['80'], 1)
        self.assertGreater(nominal['160'], nominal['80'])

    def test_wrong_source_rejected_before_importing_numerical_dependencies(self):
        with TemporaryDirectory() as non_git:
            for source in (str(SCRIPT.resolve().parents[2]), non_git):
                with self.subTest(source=source):
                    outcome = replay(source)
                    self.assertEqual(outcome.returncode, 1)
                    self.assertEqual(outcome.stderr, 'G02 replay: expected a clean checkout at the cited '
                                                    'Sequence-Jacobian revision\n')
                    self.assertEqual(outcome.stdout, '')
