"""Protect the information clock, annual endpoints, pairing and ledger measures."""
from types import SimpleNamespace
import unittest

from studies.fit.rolling.targets import quarter
from . import structural as study


def history(q):
    return {quarter(t): dict(X=100 + t + (t%3), USCANPFX=.9 - t/1000,
                             C=80 + t, PCPI=30 + t) for t in range(q)}


class StructuralTest(unittest.TestCase):
    def test_five_steps_and_last_year_growth(self):
        points = [dict(Y=y, C=100*1.02**i, CPI=90*1.01**i)
                  for i, y in enumerate((100, 90, 120, 105, 110))]
        result = study.annual(points)
        self.assertAlmostEqual(result["Y"], 10)
        self.assertAlmostEqual(result["C"], 8.243216)
        self.assertAlmostEqual(result["gap"], -1.756784)
        self.assertAlmostEqual(result["CPI"], 4.060401)
        with self.assertRaises(ValueError):
            study.annual(points[:-1])

    def test_unseen_forecast_and_lagged_response(self):
        snapshot = history(90)
        basis = SimpleNamespace(energy_share=.2)
        expected = study.project(snapshot, 90, basis)
        snapshot["2019Q3"] = snapshot["2020Q3"] = None
        self.assertEqual(study.project(snapshot, 90, basis), expected)
        snapshot["2019Q2"]["X"] *= .8
        revised = study.project(snapshot, 90, basis)
        self.assertEqual(revised[:-5], expected[:-5])
        self.assertLess(revised[-5][0], expected[-5][0])
        self.assertNotEqual(revised[-1][0], expected[-1][0])
        self.assertEqual(revised[-1][1], expected[-1][1])

    def test_no_survivor_only_mean(self):
        rows = [dict(world=1, value={"Y": 1.}, failure=None),
                dict(world=2, value=None, failure="failed")]
        self.assertIsNone(study.summary(rows, (1, 2))["means"])
        with self.assertRaises(ValueError):
            study.summary(rows[:1], (1, 2))

    def test_zero_base_is_missing_for_that_component(self):
        points = [dict(Y=100, C=100, H=0)] + [dict(Y=100, C=100, H=20)]*4
        result = study.annual(points)
        self.assertIsNone(result["H"])
        rows = [dict(world=1, value=result, failure=None),
                dict(world=2, value=result | {"H": 5.}, failure=None)]
        means = study.summary(rows, (1, 2))["means"]
        self.assertEqual(means, result)

    def test_forecast_calendar_and_actual_transactions(self):
        from fractions import Fraction
        from studies.fit.fiscal import budgets, model, programs
        from studies.fit.public.test_model import synthetic

        seed = synthetic(67, broad_levy=1900, joint_appropriation=True)
        basis = budgets.Basis(Fraction(3, 2), Fraction(6, 5), Fraction(7, 100),
                              Fraction(6, 100), Fraction(3, 100), 6200, 3800, 4900, 2000, 2700)
        response = programs.EIResponse(2., -4., -.02, .02, 63, "1998Q2", "2013Q4", .08, "synthetic")
        policy = model.Design(**dict(model.public.items(seed.policy),
                                     rules=budgets.rules(seed.policy.rules, basis)),
                              basis=basis, response=response, deterioration=(100,)*67)
        training = study.fit.Case(policy, seed.oil, seed.labour, seed.p.conversion_growth)
        for q in (72, 90):
            old = study.published.prepare(training, history(q), q-1)
            pair = study.designs(training, history(q) | {quarter(q): None}, q)
            overlap = min(q+4, 90)
            self.assertEqual(pair["baseline"].policy.signals[:overlap], old.policy.signals[:overlap])
            self.assertEqual(pair["baseline"].engine, old.engine)
            for case in pair.values():
                self.assertEqual(len(case.signals), q+4)
                self.assertEqual(case.policy.census[-1].quarter, quarter(q+4))
                self.assertEqual(max(case.engine.news), q-1)
                self.assertEqual(case.policy.signals[:67], training.policy.signals)

        draws = study.prior.tape("uniform", 163001, q+4, 2)
        params = study.fit.grid()[24]
        original, updated = (case.run(draws, params) for case in pair.values())
        self.assertIsNone(original.failure)
        self.assertIsNone(updated.failure)
        self.assertEqual(original.rows[:68], updated.rows[:68])
        self.assertNotEqual(original.details[-1].trade, updated.details[-1].trade)
        points = study.levels(updated, q)
        self.assertEqual([p["B"] for p in points], [a[1] for a in updated.allocations[-5:]])
        year = study.annual(points)
        self.assertAlmostEqual(year["CPI"], 100*(updated.details[-1].consumer_prices[-1] /
                                                updated.details[-5].consumer_prices[-1]-1))
        self.assertAlmostEqual(year["X"], 100*(sum(updated.details[-1].trade.exports) /
                                               sum(updated.details[-5].trade.exports)-1))

    def test_training_persistence_recurses_on_changes_and_excludes_later_fit(self):
        # CAD/USD quarterly log changes alternate sign throughout training.
        # The through-zero coefficient is then -1, even after a large new move.
        snapshot = history(72)
        for t in range(72):
            snapshot[quarter(t)].update(USCANPFX=2.0 if t%2 else 1.0, X=100.)
        snapshot["2014Q4"]["USCANPFX"] = 4.
        projection = study.project(snapshot, 72, SimpleNamespace(energy_share=.2))
        self.assertEqual([round(rate, 8) for _, rate in projection[-5:]], [.25, 1, .25, 1, .25])
        # The training export residual is constant, so a surprise has no persistence.
        self.assertGreater(projection[-5][0], 1)
        self.assertEqual([order for order, _ in projection[-4:]], [1.]*4)
        with self.assertRaises(ValueError):
            study.project(snapshot, 91, SimpleNamespace(energy_share=.2))
