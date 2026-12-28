"""Exercise CPU draw addressing with invented actors and synthetic fixtures."""
from dataclasses import asdict, replace
import json
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest

from lab.draws import (
    ADDRESS_VERSION, CHANNELS, FIELD_WIDTHS, PARTITIONS, DrawAddress, draw, draw_batch,
    initial_actor_id, potential_entrant_id, validate_addresses,
)

ROOT = Path(__file__).resolve().parents[1]
PUBLISHED = DrawAddress(1, 17, 42, 0, 9, 2, 0)


class DrawStreams(unittest.TestCase):
    def test_published_draw_survives_policy_order_exit_and_batches(self):
        a41 = replace(PUBLISHED, actor=41)
        a43 = replace(PUBLISHED, actor=43)
        extra = replace(PUBLISHED, actor=43, slot=71)
        first_policy = (a41, PUBLISHED, a43)
        second_policy = (a43, extra, PUBLISHED)
        for policy in (first_policy, second_policy, tuple(reversed(first_policy))):
            expected = dict(zip(policy, draw_batch(policy), strict=True))
            self.assertEqual(expected[PUBLISHED][0], 7952242816061143944)
            for batch_size in (1, 2, len(policy)):
                split = [result for i in range(0, len(policy), batch_size)
                         for result in draw_batch(policy[i:i+batch_size])]
                self.assertEqual(tuple(split), tuple(expected.values()))
        self.assertEqual(draw(PUBLISHED), expected[PUBLISHED])

    def test_checkpoint_can_resume_from_addresses(self):
        tape = (replace(PUBLISHED, actor=41), PUBLISHED, replace(PUBLISHED, slot=1))
        uninterrupted = draw_batch(tape)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "checkpoint.json"
            path.write_text(json.dumps({"next": 1, "tape": [asdict(item) for item in tape]}))
            resumed = subprocess.run([sys.executable, "-B", "-c", """
import json
from pathlib import Path
import sys
from lab.draws import DrawAddress, draw_batch, validate_addresses
checkpoint = json.loads(Path(sys.argv[1]).read_text())
addresses = validate_addresses(DrawAddress(**item) for item in checkpoint["tape"])
print(json.dumps(draw_batch(addresses[checkpoint["next"]:])))
""", str(path)], cwd=ROOT, capture_output=True, text=True, check=True)
            self.assertEqual(draw_batch(tape[:1]) + tuple(map(tuple, json.loads(resumed.stdout))),
                             uninterrupted)

    def test_entrant_ids_survive_skipped_candidates(self):
        proposed = [(3, 17, 0), (2, 17, 1), (2, 18, 0), (2, 17, 0)]
        allocated = {item: potential_entrant_id(*item) for item in proposed}
        self.assertEqual(len(set(allocated.values())), len(proposed))
        self.assertTrue(all(2**63 <= actor < 2**64 for actor in allocated.values()))
        self.assertEqual(potential_entrant_id(2, 17, 1), allocated[(2, 17, 1)])

    def test_golden_vectors_and_allocated_mechanisms(self):
        golden = json.loads((ROOT / "lab/draws/golden.json").read_text())
        self.assertEqual(golden["address_version"], ADDRESS_VERSION)
        self.assertEqual(tuple(golden["field_order"]), tuple(FIELD_WIDTHS))
        self.assertEqual(PARTITIONS, {"training": 1, "development": 2, "held_out": 3})
        self.assertEqual(CHANNELS["global_shock"], 1)
        self.assertEqual(CHANNELS["earnings"], 2)
        self.assertEqual(CHANNELS["durable_failure"], 3)
        self.assertEqual(CHANNELS["credit_lottery"], 4)
        self.assertEqual(len(set(CHANNELS.values())), len(CHANNELS))
        for vector in golden["vectors"]:
            with self.subTest(address=vector["address"]):
                raw, uniform = draw(DrawAddress(*vector["address"]))
                self.assertEqual(raw, vector["raw"])
                self.assertEqual(uniform.hex(), vector["uniform_hex"])
                self.assertTrue(0 < uniform < 1)

    def test_overflow_and_coercion_fail_for_every_field(self):
        for field, bits in FIELD_WIDTHS.items():
            for invalid in (2**bits, -1, 1.0, True):
                with self.subTest(field=field, invalid=invalid):
                    with self.assertRaisesRegex(ValueError, field):
                        replace(PUBLISHED, **{field: invalid})

    def test_duplicate_plan_fails_even_when_draws_would_run_in_separate_batches(self):
        other = replace(PUBLISHED, slot=1)
        repeated = (PUBLISHED, other, PUBLISHED)
        with self.assertRaisesRegex(ValueError, "duplicate draw address"):
            validate_addresses(repeated)
        with self.assertRaisesRegex(ValueError, "duplicate draw address"):
            draw_batch(repeated)
        self.assertEqual(draw_batch(()), ())

    def test_entrant_bounds_cannot_wrap_into_another_actor_namespace(self):
        self.assertEqual(initial_actor_id(2**63 - 1), 2**63 - 1)
        self.assertEqual(potential_entrant_id(0, 0, 0), 2**63)
        self.assertEqual(potential_entrant_id(4095, 2**32 - 1, 2**19 - 1), 2**64 - 1)
        for invalid in ((4096, 0, 0), (0, 2**32, 0), (0, 0, 2**19), (0, -1, 0)):
            with self.subTest(id_parts=invalid):
                with self.assertRaises(ValueError):
                    potential_entrant_id(*invalid)
        for invalid in (0, 2**63):
            with self.assertRaises(ValueError):
                initial_actor_id(invalid)
