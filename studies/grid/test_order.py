from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from .runner import execute, verify


class Order(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name) / 'experiment'
        self.trace = []

    def family(self, label):
        def cases():
            for i in (1, 2):
                yield {'a': i}
        def run(a):
            self.trace.append((label, a))
            return {'observed': a - 1}
        return SimpleNamespace(cases=cases, run=run)

    def test_order_and_missing_result(self):
        engines = {k: self.family(k) for k in ('second', 'first')}
        execute(self.root, engines)
        self.assertEqual(self.trace, [('second', 1), ('second', 2), ('first', 1), ('first', 2)])
        self.assertEqual(verify(self.root, engines), 4)
        with self.assertRaises(FileExistsError):
            execute(self.root, engines)
        table = self.root / 'first.csv'
        table.write_text(table.read_text().splitlines(keepends=True)[0])
        with self.assertRaises(ValueError):
            verify(self.root, engines)

    def test_failed_row_stops_later_runs(self):
        broken = self.family('broken')
        broken.run = lambda a: {'bad': float('nan')}
        with self.assertRaises(ValueError):
            execute(self.root, {'broken': broken, 'next': self.family('next')})
        self.assertFalse(self.trace)
        self.assertTrue((self.root / 'failure.json').exists())
        self.assertFalse((self.root / 'complete.json').exists())

    def test_duplicate_conditions_rejected_before_any_run(self):
        dup = self.family('dup')
        dup.cases = lambda: iter([{'a': 1}, {'a': 1}])
        with self.assertRaises(ValueError):
            execute(self.root, {'dup': dup})
        self.assertFalse(self.trace)
