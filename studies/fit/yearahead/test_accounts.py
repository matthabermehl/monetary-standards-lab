"""Synthetic examples for the origin, comparator and publication clocks."""
from datetime import date
from decimal import Decimal
from fractions import Fraction
from unittest import TestCase
from unittest.mock import patch

from studies.fit.cpi.archive import Quarter
from studies.fit.rolling.targets import MEMBERS, quarter
from . import accounts


def example():
    # Distinct vintages permit an explicit revision test. Every level is invented.
    panels = {v: [{k: Decimal(100) for k in MEMBERS} for _ in range(v + 1)]
              for v in range(71, 91)}
    panels[71][-1]["Y"] = Decimal(77)
    panels[72][-1]["Y"] = Decimal(50)
    panels[76][72]["Y"] = Decimal(80)
    panels[76][76].update(Y=Decimal(82), C=Decimal(110), N=Decimal(90))
    panels[90][76]["Y"] = Decimal(120)
    prices = {quarter(i): Quarter(Fraction(105 if i == 76 else 100), date(2015, 1, 1))
              for i in range(91)}
    staff = {quarter(v): {quarter(t): dict(PCPI=Decimal("1.2"), USCANPFX=Decimal(".8"),
                                           URATE=Decimal(".06"), GDP=Decimal(400))
                          for t in range(min(v + 5, 91))} for v in range(72, 91)}
    staff["2015Q1"]["2015Q1"].update(GDP=Decimal(200), PCPI=Decimal("2"))
    staff["2015Q1"]["2016Q1"].update(GDP=Decimal(204), PCPI=Decimal("2.1"))
    return panels, prices, staff


class AccountsTest(TestCase):
    def test_target_calendar(self):
        self.assertEqual(accounts.released("2015Q1"), "2016-05-31")
        self.assertEqual(accounts.released("2018Q3"), "2019-11-29")
        for label in ("2014Q4", "2018Q4", "2019Q3", "2015Q5"):
            with self.assertRaises(ValueError):
                accounts.released(label)

    def test_different_denominators_for_model_staff_and_actual(self):
        panels, prices, staff = example()
        with patch.object(accounts, "_volumes", return_value=panels), \
                patch.object(accounts, "_prices", return_value=prices), \
                patch.object(accounts.bank, "load_levels", return_value=staff):
            history, observations, forecasts = accounts.load(None, None, None)
            revisions = accounts.revised(None, None)
            proxies = accounts.proxy_actuals(None)
        self.assertEqual((len(history), len(observations), len(forecasts)), (19, 15, 15))
        for v in range(72, 91):
            self.assertEqual(list(history[quarter(v)]), list(map(quarter, range(v))))
        self.assertEqual(observations.keys(), forecasts.keys())
        self.assertEqual(set(observations), set(map(quarter, range(72, 87))))
        latest = history["2015Q1"]["2014Q4"]
        self.assertEqual([latest[k] for k in ("Y", "CPI", "FX", "U")], [77, 100, 1.25, 6])
        self.assertEqual(history["2015Q2"]["2015Q1"]["Y"], 50)
        first = observations["2015Q1"]
        self.assertEqual([first[k] for k in ("Y", "C", "gap", "CPI")], [2.5, 10, 7.5, 5])
        self.assertEqual(revisions["2015Q1"]["Y"], 20)
        self.assertEqual(revisions["2018Q3"], observations["2018Q3"])
        self.assertEqual(proxies["2015Q1"]["C"], 0)
        self.assertEqual(proxies["2015Q1"]["gap"], -2.5)
        # No government, investment, or consumption projection was provided.
        self.assertEqual(forecasts["2015Q1"], {"Y": 2, "CPI": 5})

    def test_staff_uses_its_own_nowcast_and_no_substitute_for_gi(self):
        _, _, staff = example()
        staff["2015Q1"]["2015Q1"].update(C=Decimal(100), G=Decimal(80), I=Decimal(40))
        staff["2015Q1"]["2016Q1"].update(C=Decimal(103), G=Decimal(84), I=Decimal(36))
        self.assertEqual(accounts._forecast(72, staff), {
            "Y": 2, "CPI": 5, "C": 3, "G": 5, "B": -10, "gap": 1,
        })
        del staff["2015Q1"]["2015Q1"]["C"]
        self.assertEqual(accounts._forecast(72, staff), {"Y": 2, "CPI": 5, "G": 5, "B": -10})
        staff["2015Q1"]["2016Q1"]["I"] = Decimal(0)
        with self.assertRaisesRegex(ValueError, "nonpositive"):
            accounts._forecast(72, staff)

    def test_missing_history_and_late_cpi_are_never_filled(self):
        panels, prices, staff = example()
        del staff["2015Q1"]["2014Q4"]["USCANPFX"]
        with self.assertRaisesRegex(ValueError, "history"):
            accounts._history(72, panels, staff, prices)
        prices["2014Q4"] = Quarter(Fraction(120), date(2015, 4, 1))
        with self.assertRaisesRegex(ValueError, "CPI"):
            accounts._history(72, panels, staff, prices)
        prices["2016Q1"] = Quarter(Fraction(120), date(2016, 6, 1))
        with self.assertRaisesRegex(ValueError, "CPI"):
            accounts._outcomes(panels, prices)
