import unittest

from studies.fit.direction import industry as i


class Industry(unittest.TestCase):
    def test_rail_annual_headline_not_commodity(self):
        early = ("The volume of rail freight carried in Canada totalled 25.8 million tonnes "
                 "in January, down 1.3% from the same month last year.")
        self.assertEqual(i.rail(early), -1.3)
        html = ("Railway carloadings, total tonnage 30.0 million metric tonnes April 2020 "
                "<span>-1</span>0.0%&#160;(12-month change) Wheat +5.2%")
        self.assertEqual(i.rail(i.plain(html)), -10.)
        with self.assertRaises(ValueError):
            i.rail("Wheat +5.2% (12-month change)")

    def test_monthly_change_with_revised_comparator(self):
        table = ('Seasonally adjusted<th id="hdt001r1c4">May<span title="preliminary">p</span></th>'
                 '<th id="hdt001r1c5">April to May 2021</th>'
                 '<tr><th>New orders</th><td>38,729</td><td>56,405</td>'
                 '<td>54,138<span title="use with caution"><sup>E</sup></span></td>'
                 '<td>-4.0</td><td>39.8</td></tr><tr><th>Unfilled orders</th>'
                 '<td>80</td><td>100</td><td>102</td><td>2.0</td><td>27.5</td></tr>')
        result = i.orders(table, "May 2021")
        self.assertEqual(result["orders_mom"], -4)
        self.assertTrue(result["orders_mom_caution"])
        self.assertEqual(result["unfilled_mom"], 2)
        for bad in ("preliminary", "April to May", "-4.0"):
            with self.assertRaises(ValueError):
                i.orders(table.replace(bad, "1"), "May 2021")

    def test_dated_votes_and_first_outcome(self):
        call = dict(target="2025Q1", stage=1, cutoff="2025-03-31", release="2025-05-30",
                    probabilities={"contraction": .96}, outcome="contraction")
        first = dict(period=call["target"], release=call["release"], growth=-.2)
        series = [dict(released="2025-02-14", rail_yoy=-1),
                  dict(released="2025-04-01", rail_yoy=2),
                  dict(released="2025-03-31", orders_mom=0)]
        row = i.replay(series, [call], [first])[0]
        self.assertEqual(row["rail_yoy"], 1)
        self.assertEqual(row["joint"], .96)
        self.assertAlmostEqual(row["orders_mom"], .86)
        series[0]["released"] = "2025-02-13"
        self.assertNotIn("joint", i.replay(series, [call], [first])[0])
        for edit in ({"growth": .1}, {"release": call["cutoff"]}):
            with self.assertRaises(ValueError):
                i.replay(series, [call], [dict(first, **edit)])

    def test_paired_score(self):
        result = i.score([dict(bridge=.25, joint=.35, contraction=True),
                          dict(bridge=.25, contraction=False)], "joint")
        self.assertEqual(result["n"], 1)
        self.assertEqual(result["joint"]["hits"], 1)
        self.assertAlmostEqual(result["improvement"], .14)
