from fractions import Fraction
import unittest

from . import reference


class Cohorts(unittest.TestCase):
    def test_closed_form_forty_year_control(self):
        # At year 40 the working ages include 25 original and 20 new cohorts.
        for fertility in (1.4, 2., 2.4):
            r = Fraction(str(fertility)) / 2
            row = reference.run(fertility, .01, 'fixed_spending', 40)
            self.assertAlmostEqual(row['workers'], float(25 + 20*r))
            self.assertAlmostEqual(row['population'], float(40 + 40*r + Fraction(19, 2)*r*(r - 1)))
            self.assertEqual(row['retirees'], 15)

    def test_price_path_changes_only_nominal_claim(self):
        a, b = [reference.run(1.4, .01, rule, 40) for rule in ('fixed_spending', 'target_250')]
        self.assertEqual(a['output_index'], b['output_index'])
        self.assertAlmostEqual(b['inherited_payment_share'], .2/(1.025*1.01)**40)
