from unittest import TestCase

from studies.fit.growing import model as original
from .supply import path, quarter, Labour, contribution
from .model import compare


def fixture():
    panel = {key: {str(y): 100. for y in range(1994, 2019)}
             for key in ("labour_input", "capital_services", "mfp", "stock", "investment")}
    for key, level in dict(population=200, participation=60, employment=100, hours=100,
                           jobs=100, productivity=100, real_wage=10).items():
        panel[key] = {quarter(i): level for i in range(-12, 91)}
    return panel


class SupplyTests(TestCase):
    def test_calendar_and_timing(self):
        data = fixture()
        self.assertEqual([quarter(i) for i in (-1, 0, 70, 71, 72, 90)],
                         ["1996Q4", "1997Q1", "2014Q3", "2014Q4", "2015Q1", "2019Q3"])
        p = original.Parameters(conversion_growth=0)
        reference = path(data, p)
        data["employment"]["2015Q1"] = 105
        data["mfp"]["2013"] = 104
        data["hours"]["2015Q1"] = 110
        data["jobs"]["2015Q1"] = 105
        result = path(data, p)
        self.assertEqual(result[:72], reference[:72])
        self.assertEqual(result[72].hours, 1.)
        self.assertAlmostEqual(result[73].hours, 1.1)
        self.assertAlmostEqual(result[72].growth, 1.04 ** (1 / 3) - 1)
        self.assertEqual(result[76].growth, (1 / 1.04) ** (1 / 3) - 1)
        self.assertEqual(result[77].hours, 1.)
        data["mfp"]["2018"] = 111
        data["real_wage"]["2019Q3"] = 999
        self.assertEqual(result, path(data, p))

    def test_no_double_count(self):
        data = fixture()
        data["population"]["1997Q1"] *= 1.05
        data["participation"]["1997Q1"] *= 1.02
        self.assertAlmostEqual(path(data, original.Parameters())[1].hours, 1.)
        data["capital_services"]["1995"] = 120.
        for q in range(4):
            data["productivity"][quarter(q-8)] *= 1.2 ** .25
        self.assertAlmostEqual(contribution(data, 1995, "per_hour"), 1.)
        self.assertAlmostEqual(contribution(data, 1995, "mfp"), 1.)
        data["labour_input"]["1995"] = 110.
        self.assertAlmostEqual(contribution(data, 1995, "mfp"), 1.1 ** .75)
        self.assertAlmostEqual(contribution(data, 1995, "per_hour"), 1.)

    def test_conversion_and_training_split(self):
        p = original.Parameters()
        data = fixture()
        self.assertLess(path(data, p)[1].growth, 0)
        centred = path(data, p, "centred")
        self.assertAlmostEqual(centred[1].growth, p.trend)
        data["employment"]["2014Q4"] *= 1.1
        data["mfp"]["2013"] *= 1.05
        self.assertEqual(centred[:71], path(data, p, "centred")[:71])
        with self.assertRaises(ValueError):
            path(data, p, "unregistered")
        with self.assertRaises(ValueError):
            Labour(0., 1., 0.)

    def test_same_quarters_as_frozen_engine(self):
        p = original.Parameters()
        labour = (Labour(1., 1., p.trend),) * 91
        for law in ("uniform", "downturn"):
            shocks = original.innovations(47001, 90, study=2, law=law)
            result = compare(shocks, p, labour, common=True)
            self.assertEqual(result, original.compare(shocks, p))

    def test_every_arm_uses_hours_and_preserves_books(self):
        p = original.Parameters()
        data = fixture()
        data["employment"]["1997Q1"] *= 1.1
        labour = path(data, p)
        shocks = original.innovations(47002, 90, study=2)
        result = compare(shocks, p, labour)
        self.assertEqual(result["B"], result["K"])
        control = compare(shocks, p, path(fixture(), p))
        for arm, history in result.items():
            self.assertIsNone(history.failure)
            self.assertAlmostEqual(history.rows[1].potential / control[arm].rows[1].potential, 1.1**.75)
            for old, new in zip(history.rows, history.rows[1:]):
                self.assertEqual(old.inventory + new.produced, new.inventory + new.public +
                                 new.investment + new.purchases)
                self.assertEqual(old.capital + new.investment, new.capital + new.wear)
                bank = new.funding
                self.assertEqual(new.book.deposits - old.book.deposits, bank.draw - bank.retained)
                self.assertEqual(new.book.equity - old.book.equity, bank.retained)
                self.assertEqual(new.book.low - old.book.low, new.payroll_low + bank.repo_interest
                                 - new.tax_low - new.low * new.quote)
                self.assertEqual(new.book.high - old.book.high, new.payroll_high + bank.interest
                                 - bank.repo_interest - bank.retained + new.dividend
                                 - new.tax_high - new.high * new.quote)
                self.assertEqual(new.book.firm - old.book.firm, bank.draw - bank.interest
                                 - new.payroll_low - new.payroll_high - new.dividend
                                 + (new.purchases + new.public) * new.quote)
                self.assertEqual(new.public * new.quote, new.tax_high + new.tax_low)
        with self.assertRaises(ValueError):
            compare(shocks[:-1], p, labour)
