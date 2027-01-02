"""Synthetic tests for the announcement and execution ledgers."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from studies.fit.disclosure import funding


class FundingTest(unittest.TestCase):
    def test_issue_date_and_federal_column(self):
        page = """<meta name="dcterms.modified" content="2017-01-01">
            <meta name="dcterms.issued" content="2017-01-02">
            Public Transit Infrastructure Fund
            <tr><th>Federal Funding</th><th>Anticipated Start Date</th></tr>
            <tr><td>Town</td><td>Bus &amp; shelter</td>
            <td>$ 1,200</td><td>January 1, 2017</td></tr>"""
        with tempfile.TemporaryDirectory() as tmp, patch.object(funding, "TABLES", (1,)):
            path = Path(tmp) / "1.html"
            path.write_text(page)
            row, = funding.link(funding.announcements(path.parent))
            self.assertEqual((row["dollars"], row["lag_days"]), (1200, 1))
            path.write_text(page.replace("Federal Funding", "Total Cost"))
            with self.assertRaises(ValueError):
                list(funding.announcements(path.parent))

    def test_nested_release_and_later_approval(self):
        first = dict(issued="2017-03-31", source=312, row=1, recipient="Town",
                     title="Bus ( A )", dollars=9, planned="April 1, 2017")
        events = [first, dict(first, source=17, title="Bus (A)."),
                  dict(first, issued="2017-05-05", source=57),
                  dict(first, issued="2017-05-05", source=57, row=2, dollars=8)]
        result = funding.link(reversed(events))
        self.assertEqual([r["status"] for r in result],
                         ["first_seen", "parallel", "repeat", "first_seen"])
        self.assertEqual([r["lag_days"] for r in result], [-1, -1, 34, 34])
        self.assertEqual(sum(r["first_seen_dollars"] for r in result), 17)
        self.assertEqual(result[-1]["related_prior"], "312/1")

    def test_invalid_date_retains_money_and_uncertain_recipient(self):
        event = dict(issued="2017-03-31", source=312, row=1, recipient="City",
                     title="Repair", dollars=9, planned="April 31, 2017")
        a, b = funding.link([event, dict(event, source=17, recipient="County")])
        self.assertIsNone(a["lag_days"])
        self.assertEqual(b["first_seen_dollars"], 9)
        with self.assertRaises(ValueError):
            funding.link([event, event])

    def test_closing_residual_and_as_of(self):
        rows = [dict(series="item", march_end=y, public_by=f"{y}-02-15",
                     actual_public_by=f"{y}-10-15", plan="12", apr_dec="7",
                     oct_dec="3", actual=str(y-2000)) for y in (2010, 2011)]
        a, b = funding.closes(rows)
        self.assertEqual(a["residual"], 3)
        self.assertEqual(b["prior_close_error"], 1)
        self.assertEqual(b["plan_error"], 1)
        rows[0]["actual_public_by"] = "2011-02-16"
        self.assertIsNone(funding.closes(rows)[1]["prior_close_error"])

    def test_transfer_identity(self):
        row = dict(main=10, brought_forward=0, supplementary=2, adjustments=-1,
                   available=11, used=5, variance=3, carried_forward=3)
        self.assertEqual(funding.execution(row)["unused"], 6)
        with self.assertRaises(ValueError):
            funding.execution(dict(row, variance=6))
