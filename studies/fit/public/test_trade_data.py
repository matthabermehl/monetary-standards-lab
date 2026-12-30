"""Verify the series split and strictly lagged development checkout."""
from copy import deepcopy
from dataclasses import replace
import unittest

from studies.fit.adaptive.trade import quarter as quarter_of_date
from studies.fit.labour.supply import quarter
from . import trade_data


def levels():
    external = {quarter_of_date(stamp) for stamp in trade_data.EXTERNAL}
    training = {quarter_of_date(stamp) for stamp in trade_data.TRAINING}
    return {
        "exports": dict.fromkeys(training, 400),
        "imports": dict.fromkeys(training, 330),
        "household": dict.fromkeys(training, 600),
        "gdp": dict.fromkeys(training, 1000),
        "energy": dict.fromkeys(training, 18),
        "crude": dict.fromkeys(training, 12),
        "refined": dict.fromkeys(training, 3),
        "cad_per_usd": dict.fromkeys(external, 1.2),
        "GDPC1": {quarter(i): 10_000*1.006**i for i in range(-8, 91)},
        "GDPDEF": {quarter(i): 90*1.005**i for i in range(-8, 91)},
    }


class DataTest(unittest.TestCase):
    def test_basis_uses_quarterly_energy_against_quarterly_exports(self):
        result = trade_data.basis(levels())
        self.assertAlmostEqual(result.export_share, .4)
        self.assertAlmostEqual(result.import_share, .55)
        self.assertAlmostEqual(result.energy_share, .18)
        self.assertAlmostEqual(result.petroleum_share, 5/6)
        self.assertAlmostEqual(result.fx, 1.2)

    def test_external_signals_use_prior_quarter_and_ignore_domestic_outcomes(self):
        panel = levels()
        oil = dict.fromkeys(panel["GDPC1"], 40)
        first = trade_data.signals(panel, oil, 90)
        altered = deepcopy(panel)
        for key in ("exports", "imports", "household", "gdp", "energy", "crude", "refined"):
            altered[key][quarter(72)] = 999_999
        self.assertEqual(trade_data.basis(altered), trade_data.basis(panel))
        self.assertEqual(trade_data.signals(altered, oil, 90), first)

        altered["GDPC1"][quarter(72)] *= 1.20
        altered["GDPDEF"][quarter(72)] *= 1.10
        altered["cad_per_usd"][quarter(72)] *= 1.15
        oil[quarter(72)] *= .5
        changed = trade_data.signals(altered, oil, 90)
        self.assertEqual(changed[:72], first[:72])
        self.assertGreater(changed[72].foreign_demand, first[72].foreign_demand)
        self.assertAlmostEqual(changed[72].fx, 1.38)
        self.assertAlmostEqual(changed[72].import_prices/first[72].import_prices, 1.10)
        self.assertAlmostEqual(changed[72].oil, .5**.25)
        self.assertEqual(trade_data.signals(altered, oil, 67), first[:67])

    def test_external_parser_rejects_extra_observations_and_bad_units(self):
        raw = ("observation_date,GDPC1\n"
               + "".join(f"{stamp},5000.321\n" for stamp in trade_data.EXTERNAL)).encode()
        self.assertEqual(len(trade_data._read_us("GDPC1", raw)), 99)
        with self.assertRaisesRegex(ValueError, "out-of-window"):
            trade_data._read_us("GDPC1", raw+b"2019-10-01,5001.111\n")
        with self.assertRaisesRegex(ValueError, "series"):
            trade_data._read_us("GDPDEF", raw)
        with self.assertRaisesRegex(ValueError, "invalid"):
            trade_data._read_us("GDPC1", raw.replace(b"5000.321", b"NA", 1))

    def test_canadian_release_cannot_precede_end_of_month_or_quarter(self):
        for key, start, end in (("energy", "2000-02-01", "2000-02-29"),
                                ("gdp", "1997-01-01", "1997-03-31")):
            with self.subTest(series=key):
                spec = replace(trade_data.SERIES[key], periods=(start,))
                row = {
                    "refPer": start, "value": 321, "releaseTime": start + "T08:30",
                    "frequencyCode": spec.frequency, "scalarFactorCode": spec.scale,
                    "decimals": spec.decimals, "symbolCode": 0, "securityLevelCode": 0, "statusCode": 0,
                }
                with self.assertRaisesRegex(ValueError, "invalid release chronology"):
                    trade_data._values(spec, [row])
                row["releaseTime"] = end + "T08:30"
                self.assertEqual(trade_data._values(spec, [row]), {start: 321})

    def test_bad_monthly_scale_fails_semantic_validation(self):
        energy = trade_data.SERIES["energy"]
        for wrong_scale in (0, 3):
            with self.assertRaisesRegex(ValueError, "units"):
                trade_data._values(energy, [{
                    "refPer": energy.periods[0], "value": 321,
                    "releaseTime": "2026-12-08T08:30",
                    "frequencyCode": 6, "scalarFactorCode": wrong_scale, "decimals": 1,
                    "symbolCode": 0, "securityLevelCode": 0, "statusCode": 0,
                }])


if __name__ == "__main__":
    unittest.main()
