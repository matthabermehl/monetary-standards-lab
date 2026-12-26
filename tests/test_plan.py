import re
from pathlib import Path
import subprocess
import sys
import unittest
from tools.plan import ROOT, index, read, ready, reviewed, study_check


class ProtocolTest(unittest.TestCase):
    def setUp(self):
        self.work = read(ROOT / "protocol/work.json")
        self.tasks = index(self.work)
        self.receipt = dict(decision="pass", builder="model", reviewer="review",
                            revision="example", evidence="sample")

    def test_graph(self):
        done = reviewed(self.tasks, read(ROOT / "protocol/reviewed.json"))
        self.assertIn("K02", self.tasks)
        self.assertEqual(set(ready(self.tasks, set())), {"A01", "A02", "A03"})
        self.assertIn("B01", ready(self.tasks, {"A01"}))
        self.assertEqual(ready(self.tasks, set(self.tasks)), [])
        self.assertTrue(done.isdisjoint(ready(self.tasks, done)))

    def test_reviewed_deliveries_exist(self):
        for key, record in read(ROOT / "protocol/reviewed.json").items():
            with self.subTest(task=key):
                self.assertRegex(record["revision"], r"^[0-9a-f]{40}$")
                self.assertTrue((ROOT / self.tasks[key]["area"]).is_dir())
                self.assertTrue((ROOT / self.tasks[key]["test"]).is_file())
                if not record["evidence"].startswith("https://"):
                    evidence = (ROOT / record["evidence"]).resolve()
                    self.assertTrue(evidence.is_relative_to(ROOT) and evidence.is_file(), evidence)

    def test_broken_graphs(self):
        for field, bad in (("id", "A02"), ("requires", ["BAD"]), ("requires", ["K02"]),
                           ("area", "../outside"), ("area", "evidence/catalog/sub"),
                           ("read", ["docs/missing.md"]), ("test", "anything.py")):
            with self.subTest(field=field, bad=bad):
                work = read(ROOT / "protocol/work.json")
                work["tasks"][0][field] = bad
                with self.assertRaises(ValueError):
                    index(work)

    def test_approval(self):
        self.assertEqual(reviewed(self.tasks, {"A01": self.receipt}), {"A01"})
        for bad in ({"B01": self.receipt}, {"A01": dict(self.receipt, reviewer="MODEL")},
                    {"A01": dict(self.receipt, evidence="")}, {"A01": dict(self.receipt, decision="fail")}):
            with self.assertRaises(ValueError):
                reviewed(self.tasks, bad)

    def test_study(self):
        s = read(ROOT / "protocol/study.json")
        study_check(s)
        s["inference"]["tail"] = .05
        with self.assertRaises(ValueError):
            study_check(s)
        s = read(ROOT / "protocol/study.json")
        s["calendar"]["evaluation"][0] = 2018
        with self.assertRaises(ValueError):
            study_check(s)

    def test_no_false_green(self):
        for i, task in self.tasks.items():
            if not (ROOT / task["test"]).is_file():
                result = subprocess.run([sys.executable, "-B", "tools/plan.py", "verify", i],
                                        cwd=ROOT, capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("not implemented", result.stderr)
                break

    def test_markdown_links(self):
        guides = [ROOT / t["area"] / "README.md" for t in self.tasks.values()]
        for p in [*ROOT.glob("*.md"), *(ROOT / "docs").rglob("*.md"), *(g for g in guides if g.is_file())]:
            for target in re.findall(r'\]\(([^)\s]+)\)', p.read_text(encoding="utf-8")):
                if not target.startswith(("http:", "https:", "#")):
                    resolved = (p.parent / target.split("#")[0]).resolve()
                    self.assertTrue(resolved.is_relative_to(ROOT) and resolved.exists(), (p, target))
