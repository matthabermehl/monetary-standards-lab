import unittest
from dataclasses import dataclass, replace

from studies.fit.fiscal import external
from studies.fit.housing.demography import Population
from studies.fit.labour.supply import Labour
from studies.fit.public.model import Staff
from studies.fit.rolling import published
from studies.fit.yearahead.structural import prior, quarter
from . import mechanism as m


@dataclass(frozen=True)
class FixturePolicy:
    census: tuple
    staff: tuple


def example():
    census, staff, labour = [], [], []
    for t in range(77):
        k = min(t, prior.END)
        census.append(Population(quarter(t), round(10000*1.01**k), 0, 0, 40, 0, 1, ""))
        staff.append(Staff(round(20000*1.02**k), 3000, 5000, 800))
        labour.append(Labour(1.03**k, 1.02**k, .01 if k < prior.END else 0.))
    p = FixturePolicy(census=tuple(census), staff=tuple(staff))
    return published.Case(p, (), tuple(labour), 0., published.Extension({}))


class MechanismTest(unittest.TestCase):
    def test_unchanged_nowcast_and_timing(self):
        case = example()
        late = m.perturb(case, 72, "hours_late")
        self.assertEqual(case.labour[:73], late.labour[:73])
        self.assertEqual(case.policy.staff[:73], late.policy.staff[:73])
        self.assertAlmostEqual(late.labour[76].hours / case.labour[76].hours, 1.02**4)
        self.assertEqual(late.policy.staff[76].market_hours,
                         round(20000 * (round(20000 * 1.02**67) / 20000)**(71/67)))
        self.assertEqual(case.policy.census, late.policy.census)
        self.assertEqual(m.perturb(case, 72, "baseline"), case)
        with self.assertRaises(ValueError):
            m.perturb(case, 72, "typo")

    def test_isolation_and_training_only_rates(self):
        case = example()
        rows = case.labour[:68] + (Labour(11., 22., .19),)*9
        result = m.perturb(replace(case, labour=rows), 72, "people_efficiency")
        self.assertEqual(result.labour[:68], rows[:68])
        self.assertEqual(result.policy.census[:68], case.policy.census[:68])
        self.assertAlmostEqual(result.labour[-1].hours, 1.02**76)
        self.assertAlmostEqual(result.labour[-1].workers, 1.03**76)
        self.assertAlmostEqual((1+result.labour[-1].growth)**67, 1.01**66)
        self.assertEqual(result.policy.census[-1].total, round(10000*1.01**76))
        self.assertEqual(m.perturb(case, 72, "workers").policy, case.policy)
        self.assertEqual(m.perturb(case, 72, "staff").labour, case.labour)
        self.assertEqual(m.perturb(case, 72, "population").labour, case.labour)

    def test_cash_is_reallocated_once(self):
        state = external.State(50, 35, 1000)
        moved = m.release(state, 1000)
        self.assertEqual(moved, external.State(85, 0, 0))
        self.assertEqual(external.settle(moved, imports=7, exports=92).cash, 0)
        with self.assertRaises(ValueError):
            external.settle(moved, imports=7, exports=93)

    def test_control_mismatch(self):
        control = dict(issue='2015Q1', world=163001, levels=[], value={"Y": 1})
        m.match(control, control)
        with self.assertRaises(ValueError):
            m.match(control, dict(control, levels=[1]))
        with self.assertRaises(ValueError):
            m.match(control, dict(control, world=163002))

    def test_population_channels(self):
        case = example()
        growing = m.perturb(case, 72, "population")
        fiscal = m.perturb(case, 72, "population_fiscal")
        homes = m.perturb(case, 72, "population_housing")
        self.assertNotEqual(case.policy.census[-1].total, growing.policy.census[-1].total)
        self.assertEqual(fiscal.policy, growing.policy)
        self.assertEqual(homes.policy, case.policy)
        self.assertEqual(fiscal.engine.housing_census, case.policy.census)
        self.assertEqual(homes.engine.housing_census, growing.policy.census)

    def test_reject_incomplete_archive_and_wrong_sign(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp:
            (Path(tmp)/"paths.jsonl").touch()
            with self.assertRaises(ValueError):
                m.read_paths(Path(tmp))
        self.assertEqual(m.metrics([1, 1], [0, 4]), dict(mean=1, mae=2, bias=-1))
