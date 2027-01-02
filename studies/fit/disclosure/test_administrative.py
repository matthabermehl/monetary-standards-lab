"""Synthetic expense rows, strict publication cutoffs and fiscal endpoints."""
import unittest
from studies.fit.disclosure import administrative as admin


def table(*rows):
    return ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in row) + '</tr>' for row in rows)


class AdministrativeTests(unittest.TestCase):
    def test_current_year_not_prior_month_or_budget(self):
        march = 'The Fiscal Monitor - March 2020' + table(
            ['Total other expenses', 8, 9, 1, 888, '1,000', 2])
        annual = 'Annual Financial Report of the Government of Canada Fiscal Year 2019-2020' + table(
            ['Other expenses, excluding net actuarial losses (Note 3)', '2,000', '940', '950'],
            ['Net actuarial losses (Note 3)', '(50)', '(80)', '(65)'])
        self.assertEqual(admin.expenses(march, 2020, False), (1000, None))
        self.assertEqual(admin.expenses(annual, 2020, True), (1020, 940))
        with self.assertRaises(ValueError):
            admin.expenses(annual, 2021, True)
        with self.assertRaises(ValueError):
            admin.expenses(annual + annual, 2020, True)

    def test_actuarial_sensitivity_and_duplicate_conflict(self):
        base = 'The Fiscal Monitor - March 2022' + table(
            ['Total other expenses', 1, 2, 3, 4, 55, 6], ['Net actuarial losses', 1, 2, 3, 4, 7, 6])
        self.assertEqual(admin.expenses(base, 2022, False), (62, 55))
        with self.assertRaises(ValueError):
            admin.expenses(base + table(['Net actuarial losses', 1, 2, 3, 4, 9, 6]), 2022, False)

    def test_calendar_and_coverage(self):
        rows = []
        for age, target in enumerate(['2023Q2', '2023Q1', '2022Q4', '2022Q3', '2022Q2'], 1):
            for key in ('G', 'Y'):
                rows.append(dict(previous_release='2023-09-01', release='2023-11-30',
                                 target=target, series=key, age=age, revision=age if age > 1 else 100))
        dates = ('2023-05-26', '2023-10-24')
        r = admin.compare(rows, 2023, dates, (77, 68), (75, 70))
        self.assertEqual((r['G'], r['Y'], r['change'], r['ex_losses']), (3.5, 3.5, -2, 2))
        for day in ('2023-09-01', '2023-11-30', '2023-12-01'):
            late = admin.compare(rows, 2023, (dates[0], day), (77, 68), (999, 1))
            self.assertIsNone(late['change'])
            self.assertIsNone(late['ex_losses'])
        for bad in (rows[:-1], rows + rows[-1:]):
            with self.assertRaises(ValueError):
                admin.compare(bad, 2023, dates, (77, 68), (75, 70))
