"""Exercise the nonlinear CLI with the cited upstream source."""
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import unittest


SCRIPT = Path(__file__).resolve().with_name('nonlinear.py')


def replay(source):
    return subprocess.run([sys.executable, '-I', '-B', str(SCRIPT), '--source', source],
                          capture_output=True, text=True, timeout=90)


class NonlinearReplayTests(unittest.TestCase):
    def test_common_shocks_and_level_budget(self):
        output = replay(os.environ['HANK_SOURCE'])
        self.assertEqual(output.returncode, 0, output.stderr)
        report = json.loads(output.stdout)
        self.assertEqual(report['upstream_revision'], 'eb4ac4c3157357a4cacbea4b5a7a281f5b48cab9')
        self.assertEqual(report['steady_state']['asset_supply'], 5.6)
        self.assertEqual(report['steady_state']['borrowing_floor'], 0)
        self.assertEqual(report['shock']['persistence'], 0.8)
        self.assertEqual(report['shock']['horizons_quarters'], [80, 160])
        self.assertEqual(report['shock']['productivity_impact_percent'], [0.0, 0.1, -0.1, 0.05, -0.05])
        self.assertEqual(report['steady_state']['output'], 1.0)
        self.assertAlmostEqual(report['steady_state']['consumption'], 1.0, delta=1e-7)
        self.assertLess(max(map(abs, report['steady_state']['residuals'].values())), 1e-7)

        anchors = {'upstream_sticky': (0.0256813, 0.145301),
                   'flexible_real': (0.0737684, 0.216985)}
        self.assertEqual(report['models'].keys(), anchors.keys())
        for model, (reference_impact, reference_sum) in anchors.items():
            cases = report['models'][model]
            self.assertEqual(set(cases), {'0.0', '0.1', '-0.1', '0.05', '-0.05'})
            for size, case in cases.items():
                with self.subTest(model=model, shock=size):
                    scale = float(size) / 0.1
                    for method in ('linear', 'nonlinear'):
                        self.assertLess(max(case['horizon_max_pp'][method].values()), 1e-4)
                    self.assertLess(max(case['level_residuals'].values()), 1e-7)
                    self.assertLess(max(case['solver_target_deviations'].values()), 1e-11)
                    for variable in ('C', 'Y'):
                        linear = case['linear']['quarterly_percent'][variable]
                        raw = case['nonlinear']['quarterly_percent'][variable]
                        centered = case['nonlinear_minus_placebo']['quarterly_percent'][variable]
                        placebo = cases['0.0']['nonlinear']['quarterly_percent'][variable]
                        self.assertEqual(len(raw), 4)
                        self.assertAlmostEqual(linear[0], scale * reference_impact, delta=1e-6)
                        self.assertAlmostEqual(sum(linear), scale * reference_sum, delta=1e-6)
                        self.assertEqual(raw[0], case['nonlinear']['impact_percent'][variable])
                        self.assertAlmostEqual(sum(raw), case['nonlinear']['four_quarter_percent_quarters'][variable])
                        for actual, absolute, baseline in zip(centered, raw, placebo, strict=True):
                            self.assertAlmostEqual(actual, absolute - baseline, delta=1e-14)
                        if scale:
                            self.assertGreater(scale * raw[0], 0)
                            self.assertGreater(scale * sum(raw), 0)
                        else:
                            self.assertLess(max(map(abs, raw)), 1e-6)
                    nonlinear = case['nonlinear']['quarterly_percent']
                    production = 1 + nonlinear['Y'][0] / 100
                    consumption = report['steady_state']['consumption'] * (1 + nonlinear['C'][0] / 100)
                    # The upstream markup of 1.2 and kappa of 0.1 imply a coefficient of 30.
                    pi = case['impact_inflation_decimal']
                    self.assertAlmostEqual(production - consumption, 30 * math.log1p(pi)**2 * production,
                                           delta=1e-7)
                    if model == 'upstream_sticky' and scale:
                        self.assertGreater(production - consumption, 5e-7)
                    if model == 'flexible_real':
                        self.assertEqual(pi, 0)
            for full, half in [('0.1', '0.05'), ('-0.1', '-0.05')]:
                for variable in ('C', 'Y'):
                    self.assertLess(cases[half]['linearization_max_pp_after_placebo'][variable],
                                    cases[full]['linearization_max_pp_after_placebo'][variable])

    def test_wrong_source_rejected_before_numerical_imports(self):
        output = replay(str(SCRIPT.parents[3]))
        self.assertEqual(output.returncode, 1)
        self.assertIn('expected a clean checkout at the cited Sequence-Jacobian revision', output.stderr)
        self.assertEqual(output.stdout, '')


if __name__ == '__main__':
    unittest.main()
